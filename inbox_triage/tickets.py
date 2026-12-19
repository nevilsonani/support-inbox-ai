"""Find service-request and order numbers, and look tickets up exactly.

The rule that matters most here: never guess. "SR-4011" is not SR-40112, and a
number that isn't in the export is not "probably" the nearest one. A guess
would send one customer another customer's appointment.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import Ticket

TICKET_DIGITS = 5  # every ticket in the export is "SR-" followed by five digits

_DASHES = "-\u2010\u2011\u2012\u2013\u2014\u2212"  # hyphen, plus the dashes phones and Word insert
_TICKET_REF = re.compile(rf"\bSR\s*[{_DASHES}#:.]?\s*(\d+)\b", re.IGNORECASE)
_ORDER_REF = re.compile(rf"\bKH\s*[{_DASHES}]?\s*(\d+)\b", re.IGNORECASE)


@dataclass(frozen=True)
class TicketRef:
    written: str  # as the customer wrote it, e.g. "sr 40133"
    number: str | None  # "SR-40133", or None when it isn't a complete ticket number


@dataclass(frozen=True)
class TicketLookup:
    """What we could establish about the ticket an email is about."""

    outcome: str  # found | not_found | incomplete | ambiguous | none
    refs: tuple[TicketRef, ...] = ()
    ticket: Ticket | None = None

    @property
    def written(self) -> str:
        return ", ".join(ref.written for ref in self.refs)

    @property
    def number(self) -> str | None:
        """The ticket number, when the email names exactly one complete number."""
        if len(self.refs) == 1:
            return self.refs[0].number
        return None


def find_ticket_refs(text: str) -> list[TicketRef]:
    refs: list[TicketRef] = []
    seen: set[str] = set()
    for match in _TICKET_REF.finditer(text):
        digits = match.group(1)
        number = f"SR-{digits}" if len(digits) == TICKET_DIGITS else None
        key = number or match.group(0).upper()
        if key not in seen:
            seen.add(key)
            refs.append(TicketRef(match.group(0).strip(), number))
    return refs


def find_order_numbers(text: str) -> list[str]:
    return list(dict.fromkeys(f"KH-{digits}" for digits in _ORDER_REF.findall(text)))


def look_up(refs: list[TicketRef], tickets: dict[str, Ticket]) -> TicketLookup:
    if not refs:
        return TicketLookup("none")
    if len(refs) > 1:
        return TicketLookup("ambiguous", tuple(refs))
    ref = refs[0]
    if ref.number is None:
        return TicketLookup("incomplete", (ref,))
    ticket = tickets.get(ref.number)  # exact match only
    return TicketLookup("found" if ticket else "not_found", (ref,), ticket)


def one_digit_away(written: str, numbers: list[str]) -> list[str]:
    """Real ticket numbers that a number with one digit missing could have been.

    Used only to warn the team how risky a guess would be. Never to pick one.
    """
    digits = re.sub(r"\D", "", written)
    matches = []
    for number in numbers:
        candidate = number.removeprefix("SR-")
        if len(candidate) == len(digits) + 1 and any(
            candidate[:i] + candidate[i + 1 :] == digits for i in range(len(candidate))
        ):
            matches.append(number)
    return sorted(matches)
