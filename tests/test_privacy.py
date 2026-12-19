"""Personal data is hidden before anything else happens, and never reaches an output file."""

import json

import pytest

from inbox_triage.privacy import redact
from inbox_triage.report import build_report, markdown, review_page


def test_hides_the_aadhaar_and_phone_numbers_in_the_sample():
    result = redact("Aadhaar no 4521 8890 1234. Call me on +91 90000 11223.")
    assert "4521" not in result.text and "11223" not in result.text
    assert result.removed == ("phone number", "Aadhaar number")


@pytest.mark.parametrize("phone", ["+91 90000 11223", "9000011223", "+91-90000-11223", "090000 11223"])
def test_hides_phone_numbers_however_they_are_written(phone):
    assert redact(f"call me on {phone} today").removed == ("phone number",)


def test_hides_a_card_number_whole_rather_than_half_of_it():
    result = redact("please refund to card 4111 1111 1111 1111")
    assert "1111" not in result.text
    assert result.removed == ("card number",)


def test_hides_email_addresses_and_pan():
    result = redact("I'm priya.k@example.com, PAN ABCDE1234F")
    assert "priya" not in result.text and "ABCDE1234F" not in result.text
    assert set(result.removed) == {"email address", "PAN"}


def test_keeps_the_numbers_the_assistant_needs():
    text = "SR-40112, order KH-77821, invoice 2291 (Lot 14), ₹500, at 9:40, model KMW-25, between 10 and 1"
    result = redact(text)
    assert result.text == text
    assert result.removed == ()


def test_no_personal_data_from_the_sample_reaches_any_output(inbox, results):
    report = build_report(results, inbox, "data/client-inbox.json")
    everything = json.dumps(report, ensure_ascii=False) + markdown(report) + review_page(report)
    for secret in ("4521 8890 1234", "4521", "90000 11223", "11223"):
        assert secret not in everything
