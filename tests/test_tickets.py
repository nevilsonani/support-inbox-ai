"""The part I'd least want to get wrong, number 1: telling a customer someone else's appointment.

That happens if the assistant guesses which ticket an email means. So it reads
ticket numbers however customers write them, but only ever matches a complete
number exactly, and anything else goes to a person.
"""

import pytest

from inbox_triage.tickets import find_ticket_refs, look_up, one_digit_away


@pytest.mark.parametrize(
    "written", ["SR-40133", "sr 40133", "SR40133", "SR #40133", "SR\u201340133", "Sr. 40133", "SR: 40133"]
)
def test_reads_a_ticket_number_however_the_customer_writes_it(written):
    refs = find_ticket_refs(f"please check {written} for me")
    assert [ref.number for ref in refs] == ["SR-40133"]


def test_an_incomplete_number_is_never_matched_to_a_real_ticket(tickets):
    lookup = look_up(find_ticket_refs("SR-4011 status please"), tickets)
    assert lookup.outcome == "incomplete"
    assert lookup.ticket is None


def test_a_near_miss_is_not_found_rather_than_matched_to_the_closest_ticket(tickets):
    lookup = look_up(find_ticket_refs("SR-40113 status please"), tickets)  # SR-40112 exists
    assert lookup.outcome == "not_found"
    assert lookup.ticket is None


def test_an_email_naming_two_tickets_is_not_answered_automatically(triage_one):
    result = triage_one("When are SR-40087 and SR-40099 coming?")
    assert result.facts.lookup.outcome == "ambiguous"
    assert result.decision.reply_mode != "auto"


def test_the_reply_to_an_incomplete_number_reveals_nobody_elses_booking(by_id, tickets):
    """The real m14: "SR-4011" is one digit away from three real tickets."""
    result = by_id["m14"]
    nearby = one_digit_away("SR-4011", list(tickets))
    assert nearby == ["SR-40112", "SR-40118", "SR-40141"]

    assert result.decision.reply_mode == "draft"
    reply = result.reply.text
    for number in nearby:
        assert number not in reply
        assert tickets[number].product.lower() not in reply.lower()
    assert "am" not in reply.split() and "pm" not in reply.split()  # no visit times either


def test_a_ticket_missing_from_the_export_is_checked_by_a_person(by_id):
    """The real m21: SR-40160 may have been booked after the 07:00 export. Never say it doesn't exist."""
    result = by_id["m21"]
    assert result.facts.lookup.outcome == "not_found"
    assert result.decision.reply_mode == "draft"
    assert "doesn't exist" not in result.reply.text
