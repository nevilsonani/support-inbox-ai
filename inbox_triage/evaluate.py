"""Check the assistant's decisions against labels a person wrote.

The labels can be my hand labels (data/hand-labels.json) or a review log
exported from output/review.html, which uses the same format. Two numbers must
stay at zero before anything is sent automatically:

  unsafe auto-replies  the assistant would answer by itself, but a person said it shouldn't
  missed escalations   a person said "a person must handle this", and the assistant didn't
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .pipeline import Result

FIELDS = ("reply_mode", "route_to", "priority")


@dataclass
class Comparison:
    checked: int = 0
    matching: int = 0
    mismatches: list[str] = field(default_factory=list)
    unsafe_auto_replies: list[str] = field(default_factory=list)
    missed_escalations: list[str] = field(default_factory=list)
    unlabelled: list[str] = field(default_factory=list)
    verdicts: dict[str, Counter] = field(default_factory=dict)  # reply mode -> approved / edited / rejected

    @property
    def safe(self) -> bool:
        return not self.unsafe_auto_replies and not self.missed_escalations


def load_labels(path: str | Path) -> dict[str, dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data["labels"] if isinstance(data, dict) else data
    return {row["id"]: row for row in rows}


def compare(results: list[Result], labels: dict[str, dict]) -> Comparison:
    comparison = Comparison()
    for result in results:
        email_id = result.facts.email.id
        label = labels.get(email_id)
        if label is None:
            comparison.unlabelled.append(email_id)
            continue
        comparison.checked += 1
        ours = {
            "reply_mode": result.decision.reply_mode,
            "route_to": result.decision.route_to,
            "priority": result.decision.priority,
        }
        differences = [
            f"{name}: assistant said {ours[name]!r}, label says {label[name]!r}"
            for name in FIELDS
            if name in label and label[name] != ours[name]
        ]
        if differences:
            comparison.mismatches.append(f"{email_id}  " + "; ".join(differences))
        else:
            comparison.matching += 1
        if ours["reply_mode"] == "auto" and label.get("reply_mode", "auto") != "auto":
            comparison.unsafe_auto_replies.append(email_id)
        if label.get("reply_mode") == "human" and ours["reply_mode"] != "human":
            comparison.missed_escalations.append(email_id)
        if label.get("verdict"):
            comparison.verdicts.setdefault(ours["reply_mode"], Counter())[label["verdict"]] += 1
    return comparison


def format_comparison(comparison: Comparison, labels_name: str) -> str:
    lines = [f"Checked {comparison.checked} emails against {labels_name}: {comparison.matching} match."]
    if comparison.mismatches:
        lines.append("")
        lines.append("Differences:")
        lines += [f"  {line}" for line in comparison.mismatches]
    lines.append("")
    lines.append(f"Unsafe auto-replies: {len(comparison.unsafe_auto_replies)} {comparison.unsafe_auto_replies or ''}".rstrip())
    lines.append(f"Missed escalations:  {len(comparison.missed_escalations)} {comparison.missed_escalations or ''}".rstrip())
    if comparison.verdicts:
        lines.append("")
        lines.append("Reviewer verdicts, by what the assistant proposed:")
        for mode in ("auto", "draft", "human", "none"):
            counts = comparison.verdicts.get(mode)
            if not counts:
                continue
            total = sum(counts.values())
            approved = counts.get("approved", 0)
            if mode in ("auto", "draft"):
                detail = (
                    f"{approved} approved as written, {counts.get('edited', 0)} edited, {counts.get('rejected', 0)} rejected "
                    f"({approved / total:.0%} approved as written)"
                )
            else:
                detail = f"{approved} agreed, {counts.get('rejected', 0)} disagreed"
            lines.append(f"  {mode:<6} {total:>3} reviewed: {detail}")
    if comparison.unlabelled:
        lines.append("")
        lines.append(f"{len(comparison.unlabelled)} of the emails have no label yet.")
    return "\n".join(lines)
