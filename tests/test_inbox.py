"""The whole sample inbox, end to end."""

import json
from pathlib import Path

from inbox_triage.__main__ import main
from inbox_triage.evaluate import compare, load_labels
from inbox_triage.report import build_report

ROOT = Path(__file__).resolve().parent.parent


def test_every_email_gets_a_decision_with_a_reason(results):
    assert len(results) == 24
    for result in results:
        assert result.decision.reply_mode in {"auto", "draft", "human", "none"}
        assert result.decision.why


def test_decisions_match_the_hand_labels_i_wrote_before_the_rules(results):
    comparison = compare(results, load_labels(ROOT / "data" / "hand-labels.json"))
    assert comparison.checked == 24
    assert comparison.mismatches == []
    assert comparison.unsafe_auto_replies == []
    assert comparison.missed_escalations == []


def test_the_emails_from_the_same_customer_are_counted_in_order(by_id):
    assert [by_id[i].facts.contact_number for i in ("m01", "m07", "m15")] == [1, 2, 3]
    assert [by_id[i].facts.contact_number for i in ("m12", "m22")] == [1, 2]


def test_the_output_in_the_repository_is_up_to_date(inbox, results):
    committed = json.loads((ROOT / "output" / "decisions.json").read_text(encoding="utf-8"))
    fresh = json.loads(json.dumps(build_report(results, inbox, "data/client-inbox.json"), ensure_ascii=False))
    assert committed == fresh, "output/ is stale: run `python -m inbox_triage` and commit the result"


def test_the_command_line_runs_and_writes_three_files(tmp_path, capsys):
    assert main(["run", "--out", str(tmp_path)]) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["decisions.json", "review.html", "summary.md"]
    assert "Auto-reply: 6" in capsys.readouterr().out


def test_the_eval_command_passes_on_the_hand_labels(capsys):
    assert main(["eval"]) == 0
    assert "24 match" in capsys.readouterr().out
