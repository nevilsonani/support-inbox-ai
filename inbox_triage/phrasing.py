"""Small helpers that write dates, times, products and quotes the way people read them.

Weekday and month names are spelled out here rather than taken from the
computer's locale, so a reply never comes out in the wrong language.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from .models import Ticket

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
LANGUAGE_NAMES = {"en": "English", "hinglish": "Hinglish", "hi": "Hindi"}
_ORDINALS = {1: "First", 2: "Second", 3: "Third", 4: "Fourth", 5: "Fifth"}


def day_and_date(d: date) -> str:
    """date(2026, 12, 12) -> 'Saturday 12 December'"""
    return f"{WEEKDAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


def relative_day(visit: date, today: date) -> str:
    """'today, Friday 11 December', 'tomorrow, Saturday 12 December' or 'Tuesday 15 December'."""
    days = (visit - today).days
    if days == 0:
        return f"today, {day_and_date(visit)}"
    if days == 1:
        return f"tomorrow, {day_and_date(visit)}"
    return day_and_date(visit)


def clock(hhmm: str) -> str:
    """'14:00' -> '2 pm', '10:30' -> '10:30 am'"""
    hours, minutes = (int(part) for part in hhmm.strip().split(":"))
    suffix = "am" if hours < 12 else "pm"
    hours = hours % 12 or 12
    return f"{hours} {suffix}" if minutes == 0 else f"{hours}:{minutes:02d} {suffix}"


def window(slot: str) -> tuple[str, str]:
    """'10:00-13:00' -> ('10 am', '1 pm')"""
    start, end = slot.split("-")
    return clock(start), clock(end)


def visit_window_text(ticket: Ticket, today: date) -> str:
    """'tomorrow, Saturday 12 December, 2 pm–5 pm'"""
    assert ticket.visit_date is not None and ticket.slot
    start, end = window(ticket.slot)
    return f"{relative_day(ticket.visit_date, today)}, {start}–{end}"


def product_name(product: str) -> str:
    """'Split AC' -> 'split AC', 'Front-load washer' -> 'front-load washer'"""
    return " ".join(word if word.isupper() and len(word) > 1 else word.lower() for word in product.split())


def describe_ticket(ticket: Ticket) -> str:
    """One line for the reviewer about what the export says."""
    what = f"{ticket.number} ({product_name(ticket.product)})"
    visit = day_and_date(ticket.visit_date) if ticket.visit_date else None
    if ticket.slot and visit:
        start, end = window(ticket.slot)
        visit = f"{visit}, {start}–{end}"
    if ticket.status == "scheduled" and visit:
        return f"{what} is scheduled for {visit}"
    if ticket.status == "closed":
        return f"{what} is marked closed" + (f"; last visit {day_and_date(ticket.visit_date)}" if ticket.visit_date else "")
    if ticket.status == "unassigned":
        return f"{what} has no technician assigned"
    if ticket.status == "awaiting_part":
        return f"{what} is waiting for a part"
    if ticket.status == "awaiting_documents":
        return f"{what} is waiting for documents"
    return f"{what} has status '{ticket.status}'"


def quote(words: Iterable[str]) -> str:
    """('rude', 'extra in cash') -> '“rude”, “extra in cash”'"""
    return ", ".join(f"“{w}”" for w in words)


def ordinal(n: int) -> str:
    return _ORDINALS.get(n, f"{n}th")


def with_article(kinds: Iterable[str]) -> str:
    """('Aadhaar number', 'phone number') -> 'an Aadhaar number and a phone number'"""
    return " and ".join(f"{'an' if kind[0].lower() in 'aeiou' else 'a'} {kind}" for kind in kinds)


def capitalise(text: str) -> str:
    return text[:1].upper() + text[1:]
