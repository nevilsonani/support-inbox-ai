"""Dates, times and wording in the replies."""

from datetime import date

import pytest

from inbox_triage.phrasing import day_and_date, product_name, window


def test_writes_the_weekday_and_date_in_full():
    assert day_and_date(date(2026, 12, 12)) == "Saturday 12 December"


@pytest.mark.parametrize(
    "slot, expected",
    [("10:00-13:00", ("10 am", "1 pm")), ("14:00-17:00", ("2 pm", "5 pm")), ("09:30-12:00", ("9:30 am", "12 pm"))],
)
def test_writes_time_windows_the_way_people_say_them(slot, expected):
    assert window(slot) == expected


def test_product_names_read_naturally_mid_sentence():
    assert product_name("Split AC") == "split AC"
    assert product_name("Front-load washer") == "front-load washer"


def test_answers_yes_when_asked_about_tomorrow_and_it_is_tomorrow(by_id):
    opening = by_id["m17"].reply.text.split("\n\n")[1]
    assert opening.startswith("Yes, ")
    assert "tomorrow, Saturday 12 December, between 2 pm and 5 pm" in opening


def test_corrects_the_customer_when_the_visit_is_not_tomorrow(triage_one):
    result = triage_one("Is SR-40133 tomorrow?")  # it's on Monday 14 December; asked on Friday
    assert "Monday 14 December" in result.reply.text
    assert "not tomorrow" in result.reply.text


def test_today_and_tomorrow_are_worked_out_from_when_the_email_arrived(triage_one):
    on_friday = triage_one("SR-40133 status?", received="2026-12-11T10:00:00+05:30")
    on_sunday = triage_one("SR-40133 status?", received="2026-12-13T10:00:00+05:30")
    assert "tomorrow" not in on_friday.reply.text
    assert "tomorrow, Monday 14 December" in on_sunday.reply.text


def test_a_visit_due_today_tells_the_customer_what_to_do_if_nobody_comes(by_id):
    reply = by_id["m01"].reply.text
    assert "today, Friday 11 December, between 10 am and 1 pm" in reply
    assert "hasn't arrived by 1 pm" in reply


def test_a_hinglish_email_gets_a_hinglish_draft_with_english_for_the_reviewer(by_id):
    reply = by_id["m24"].reply
    assert reply.language == "hinglish"
    assert reply.text.startswith("Namaste")
    assert "SR-40133" in reply.text and "Monday, 14 December" in reply.text
    assert reply.english.startswith("Hello")


def test_a_draft_with_a_gap_to_fill_is_marked_so_it_cannot_go_out_as_is(by_id):
    reply = by_id["m23"].reply
    assert reply.has_gaps
    assert "[ADD:" in reply.text


def test_only_automatic_replies_say_they_were_written_automatically(results):
    for result in results:
        if result.reply:
            says_automatic = "written automatically" in result.reply.text
            assert says_automatic == (result.decision.reply_mode == "auto"), result.facts.email.id
