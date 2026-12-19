"""The part I'd least want to get wrong, number 2: an automatic reply to an email that needs a person.

Each made-up email below names SR-40087, a ticket that's cleanly scheduled, so
on its own it would get an automatic answer. Adding one warning sign must
take that away. These are phrasings the sample inbox doesn't contain, to check
the rules aren't just memorising Friday's 24 emails.
"""

import pytest

from inbox_triage.phrasing import day_and_date, window

SCHEDULED = "SR-40087"  # Saturday 12 December, 2 pm to 5 pm


def test_baseline_a_plain_status_question_is_answered_automatically(triage_one):
    result = triage_one(f"Hi, what's the status of {SCHEDULED}?")
    assert result.decision.reply_mode == "auto"


@pytest.mark.parametrize(
    "body",
    [
        f"{SCHEDULED}: the AC is sparking near the plug. Is it safe to switch on?",
        f"{SCHEDULED}: there is smoke coming from the indoor unit",
        f"{SCHEDULED} status? If it isn't sorted I will file a case in the consumer court.",
        f"{SCHEDULED}: I have asked my lawyer to send you a legal notice.",
        f"{SCHEDULED}: your technician demanded ₹800 in cash before starting.",
        f"{SCHEDULED}: the technician was rude and misbehaved with my father.",
        f"{SCHEDULED}: this is the third visit and it is still not working.",
    ],
)
def test_warning_signs_go_to_a_person_and_the_assistant_writes_nothing(triage_one, body):
    result = triage_one(body)
    assert result.decision.reply_mode == "human"
    assert result.reply is None


@pytest.mark.parametrize(
    "body",
    [
        f"{SCHEDULED} kab aayega technician? Jaldi batao.",  # Hinglish
        f"Following up on my earlier email. {SCHEDULED} status?",  # chasing
        f"{SCHEDULED} status?? This is ridiculous!!",  # upset
        f"{SCHEDULED} status? My Aadhaar is 2345 6789 0123 if you need it.",  # personal data
    ],
)
def test_a_correct_answer_still_waits_for_a_person_when_something_else_is_going_on(triage_one, body):
    result = triage_one(body)
    assert result.decision.reply_mode == "draft"


def test_a_closed_ticket_never_gets_a_status_reply(triage_one):
    result = triage_one("SR-40093 status please")  # marked closed in the export
    assert result.decision.reply_mode == "human"
    assert result.reply is None


def test_a_visit_under_way_is_not_answered_automatically(triage_one):
    # SR-40112 is today, 10 am to 1 pm. At 11:30 the customer is waiting at home.
    result = triage_one("SR-40112 where is the technician?", received="2026-12-11T11:30:00+05:30")
    assert result.decision.reply_mode == "draft"
    assert result.decision.route_to == "Scheduling"


def test_a_missed_visit_goes_to_a_person_urgently(triage_one):
    result = triage_one("SR-40112 nobody came", received="2026-12-11T14:00:00+05:30")
    assert (result.decision.reply_mode, result.decision.priority) == ("human", "urgent")


def test_a_customer_with_a_ticket_is_never_ignored_as_a_supplier(triage_one):
    result = triage_one(f"{SCHEDULED}: my refund is overdue, please arrange payment")
    assert result.decision.reply_mode != "none"


def test_every_automatic_reply_in_the_sample_says_exactly_what_the_ticket_says(results):
    automatic = [r for r in results if r.decision.reply_mode == "auto"]
    assert len(automatic) == 6
    for result in automatic:
        ticket = result.facts.ticket
        assert result.facts.lookup.outcome == "found"
        assert ticket.status == "scheduled"
        assert ticket.visit_date >= result.facts.email.received.date()
        start, end = window(ticket.slot)
        assert ticket.number in result.reply.text
        assert day_and_date(ticket.visit_date) in result.reply.text
        assert f"between {start} and {end}" in result.reply.text
        assert not result.reply.has_gaps


def test_nothing_in_the_four_urgent_sample_emails_gets_an_ai_reply(by_id):
    for email_id in ("m03", "m11", "m15", "m20"):  # legal threat, burning smell, third chaser, cash demand
        result = by_id[email_id]
        assert result.decision.reply_mode == "human", email_id
        assert result.decision.priority == "urgent", email_id
        assert result.reply is None, email_id
        assert result.team_note, email_id
