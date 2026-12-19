"""Command line.

    python -m inbox_triage            triage the sample inbox and write output/
    python -m inbox_triage eval       check the decisions against data/hand-labels.json
    python -m inbox_triage eval review-log.json
                                      ...or against a review log exported from output/review.html
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .evaluate import compare, format_comparison, load_labels
from .models import load_inbox
from .pipeline import triage
from .report import build_report, terminal_table, write_all

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INBOX = ROOT / "data" / "client-inbox.json"
DEFAULT_LABELS = ROOT / "data" / "hand-labels.json"
DEFAULT_OUT = ROOT / "output"


def main(argv: list[str] | None = None) -> int:
    # Customer emails contain characters like ₹; never crash on a terminal that can't show them.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(prog="python -m inbox_triage", description="Triage a support inbox.")
    parser.add_argument("--inbox", type=Path, default=DEFAULT_INBOX, help="the client's inbox export (JSON)")
    commands = parser.add_subparsers(dest="command")
    run = commands.add_parser("run", help="triage the inbox and write the output files (the default)")
    run.add_argument("--out", type=Path, default=DEFAULT_OUT, help="where to write the output files")
    check = commands.add_parser("eval", help="compare the decisions with labels a person wrote")
    check.add_argument("labels", type=Path, nargs="?", default=DEFAULT_LABELS)
    args = parser.parse_args(argv)

    inbox = load_inbox(args.inbox)
    results = triage(inbox)

    if args.command == "eval":
        comparison = compare(results, load_labels(args.labels))
        print(format_comparison(comparison, _display(args.labels)))
        return 0 if comparison.safe else 1

    out_dir = getattr(args, "out", DEFAULT_OUT)
    report = build_report(results, inbox, _display(args.inbox))
    paths = write_all(report, out_dir)
    print(terminal_table(report))
    print()
    print("Wrote " + ", ".join(_display(p) for p in paths))
    print(f"Open {_display(paths[-1])} in a browser to review the replies.")
    return 0


def _display(path: Path) -> str:
    """Show paths relative to the project when we can: shorter, and no personal folder names."""
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


if __name__ == "__main__":
    sys.exit(main())
