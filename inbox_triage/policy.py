"""Decide what happens to each email.

Read it top to bottom: the first rule that applies decides. Answering
automatically is the exception at the very end, and only a visit question
with a clean, exact ticket match and nothing else going on can reach it.
Anything unusual falls through to a person.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

from .classify import Reading
from .models import Email, Ticket
from .phrasing import LANGUAGE_NAMES, describe_ticket, ordinal, quote, visit_window_text, with_article
from .tickets import TicketLookup

AUTO, DRAFT, HUMAN, NONE = "auto", "draft", "human", "none"
URGENT, HIGH, NORMAL, LOW = "urgent", "high", "normal", "low"


@dataclass(frozen=True)
class Facts:
    """Everything known about one email at the moment it arrived."""

    email: Email  # subject and body already have personal data hidden
    reading: Reading
    lookup: TicketLookup
    orders: tuple[str, ...]
    personal_data: tuple[str, ...]  # kinds of personal data that were hidden
    contact_number: int  # 1 for a first email; 3 for a customer's third email about the same ticket
    earlier: tuple[Email, ...]  # this customer's earlier emails about the same ticket
    tickets_exported_at: datetime
    all_ticket_numbers: tuple[str, ...]

    @property
    def ticket(self) -> Ticket | None:
        return self.lookup.ticket


@dataclass(frozen=True)
class Decision:
    reply_mode: str  # auto | draft | human | none
    route_to: str  # Support | Scheduling | Refunds | Warranty | Escalations | Accounts payable | Archive
    priority: str  # urgent | high | normal | low
    kind: str  # the situation; it picks the wording of the reply and of the team note
    why: str  # the main reason, in one line
    also: tuple[str, ...] = ()  # anything else worth knowing


def decide(f: Facts) -> Decision:
    s = f.reading.signals
    noticed = _noticed(f)

    def decision(mode: str, team: str, priority: str, kind: str, why: str, *covered: str) -> Decision:
        also = tuple(text for key, text in noticed.items() if key not in covered)
        return Decision(mode, team, priority, kind, why, also)

    # 1. Warning signs. A person handles these, and the assistant writes nothing to the customer.
    if "safety" in s:
        return decision(HUMAN, "Escalations", URGENT, "safety", f"Possible safety hazard: {quote(s['safety'])}", "safety")
    if "legal" in s:
        return decision(HUMAN, "Escalations", URGENT, "legal", f"Legal threat: {quote(s['legal'])}", "legal")
    if "misconduct" in s:
        return decision(
            HUMAN, "Escalations", URGENT, "misconduct", f"Complaint about a technician: {quote(s['misconduct'])}", "misconduct"
        )
    if "repeat_failure" in s:
        return decision(
            HUMAN, "Escalations", HIGH, "repeat_failure", f"Same fault again: {quote(s['repeat_failure'])}", "repeat_failure"
        )

    # 2. Not from a customer: nothing goes out from the support inbox.
    if f.reading.topic == "supplier":
        return decision(NONE, "Accounts payable", NORMAL, "supplier", f"From a supplier, not a customer: {quote(s['supplier'])}")
    if f.reading.topic == "sales":
        return decision(NONE, "Archive", LOW, "sales", f"Sales pitch: {quote(s['sales'])}")

    # 3. A customer chasing. By their third email, or their second if they're upset, a person takes over.
    if f.contact_number >= 3 or (f.contact_number >= 2 and "frustration" in s):
        about = f.lookup.number or "the same thing"
        upset = ", and the customer is upset" if "frustration" in s else ""
        team = {"refund": "Refunds", "documents": "Warranty"}.get(f.reading.topic, "Scheduling" if f.ticket else "Support")
        return decision(
            HUMAN, team, URGENT, "chaser", f"{ordinal(f.contact_number)} email about {about}{upset}", "repeat_contact", "frustration"
        )

    # 4. What the customer wants.
    topic = f.reading.topic
    if topic == "documents":
        what = f"for {f.lookup.number}" if f.lookup.number else "with no ticket number"
        return decision(DRAFT, "Warranty", NORMAL, "documents", f"Sent documents {what}", "ticket")
    if topic == "refund":
        order = f" (order {', '.join(f.orders)})" if f.orders else ""
        return decision(DRAFT, "Refunds", NORMAL, "refund", f"Refund question{order}; we have no refund data to answer from")
    if topic == "cancel":
        return decision(DRAFT, "Scheduling", NORMAL, "cancel", f"Asks to cancel {f.lookup.number or 'a visit'}", "ticket")
    if topic == "reschedule":
        return decision(DRAFT, "Scheduling", NORMAL, "reschedule", f"Asks to move {f.lookup.number or 'a visit'}", "ticket")
    if topic == "installation":
        return decision(DRAFT, "Support", NORMAL, "installation", "Wants to book an installation; we don't have the booking steps yet")
    if topic == "visit":
        return _visit_question(f, decision)
    return decision(HUMAN, "Support", NORMAL, "unclear", "The assistant couldn't tell what this email needs")


def _visit_question(f: Facts, decision) -> Decision:
    """'When is my technician coming?': the one question the ticket export can answer."""
    lookup = f.lookup
    if lookup.outcome == "none":
        return decision(DRAFT, "Support", NORMAL, "no_ticket", "Asks about a visit but gives no ticket number")
    if lookup.outcome == "incomplete":
        return decision(DRAFT, "Support", NORMAL, "incomplete_ticket", f"Ticket number {quote([lookup.written])} is incomplete; never guess")
    if lookup.outcome == "ambiguous":
        return decision(DRAFT, "Support", NORMAL, "several_tickets", f"Mentions more than one ticket ({lookup.written})")
    if lookup.outcome == "not_found":
        return decision(DRAFT, "Support", NORMAL, "ticket_not_found", f"{lookup.number} isn't in the ticket export")

    t = f.ticket
    assert t is not None
    if t.status == "closed":
        return decision(HUMAN, "Escalations", HIGH, "closed_ticket", f"Writing about {t.number}, which is marked closed", "ticket")
    if t.status == "unassigned":
        return decision(DRAFT, "Scheduling", HIGH, "unassigned", f"{t.number} has no technician assigned yet", "ticket")
    if t.status == "awaiting_part":
        return decision(DRAFT, "Support", NORMAL, "awaiting_part", f"{t.number} is waiting for a part, with no expected date", "ticket")
    if t.status == "awaiting_documents":
        return decision(DRAFT, "Warranty", NORMAL, "awaiting_documents", f"{t.number} is waiting for documents", "ticket")
    if t.status != "scheduled" or t.visit_date is None or not t.slot:
        return decision(DRAFT, "Support", NORMAL, "unknown_status", f"{t.number} has a status the assistant can't answer from: {t.status}", "ticket")

    timing = visit_timing(t.visit_date, t.slot, f.email.received)
    if timing in ("past", "after_window"):
        return decision(HUMAN, "Scheduling", URGENT, "missed_visit", f"The visit for {t.number} was due {visit_window_text(t, f.email.received.date())}", "ticket")
    if timing == "during_window":
        return decision(DRAFT, "Scheduling", HIGH, "visit_in_progress", f"Wrote during the visit window ({visit_window_text(t, f.email.received.date())})", "ticket")

    # A scheduled visit that is still ahead. Answer automatically only if nothing else is going on.
    blockers = auto_reply_blockers(f)
    if blockers:
        first_key, first_reason = blockers[0]
        chasing_a_visit_due_today = timing == "today" and f.contact_number >= 2
        team = "Scheduling" if chasing_a_visit_due_today else "Support"
        priority = HIGH if f.contact_number >= 2 else NORMAL
        return decision(DRAFT, team, priority, "visit_scheduled", first_reason, first_key)
    return decision(
        AUTO, "Support", NORMAL, "visit_scheduled",
        f"{t.number} is scheduled for {visit_window_text(t, f.email.received.date())}", "ticket",
    )


def auto_reply_blockers(f: Facts) -> list[tuple[str, str]]:
    """Reasons a correct, ticket-based answer should still be checked by a person first."""
    blockers = []
    if f.contact_number >= 2:
        blockers.append(("repeat_contact", f"{ordinal(f.contact_number)} email about {f.lookup.number}; a person should check the reply"))
    if f.reading.language != "en":
        blockers.append(("language", f"Written in {LANGUAGE_NAMES[f.reading.language]}; replies in it aren't approved yet"))
    if "frustration" in f.reading.signals:
        blockers.append(("frustration", f"Customer sounds upset: {quote(f.reading.signals['frustration'])}"))
    if f.personal_data:
        blockers.append(("personal_data", f"Contains {with_article(f.personal_data)} (now hidden)"))
    return blockers


def visit_timing(visit_date: date, slot: str, received: datetime) -> str:
    """Where the email falls relative to the visit: future | today | during_window | after_window | past."""
    today = received.date()
    if visit_date > today:
        return "future"
    if visit_date < today:
        return "past"
    start_text, end_text = slot.split("-")
    start = datetime.combine(today, time.fromisoformat(start_text.strip()), received.tzinfo)
    end = datetime.combine(today, time.fromisoformat(end_text.strip()), received.tzinfo)
    if received < start:
        return "today"
    return "during_window" if received < end else "after_window"


def _noticed(f: Facts) -> dict[str, str]:
    """Everything worth telling the reviewer; each decision leaves out what its own reason already says."""
    s = f.reading.signals
    noticed: dict[str, str] = {}
    labels = {
        "safety": "Possible safety hazard",
        "legal": "Legal threat",
        "misconduct": "Complaint about a technician",
        "repeat_failure": "Same fault again",
        "frustration": "Customer sounds upset",
    }
    for key, label in labels.items():
        if key in s:
            noticed[key] = f"{label}: {quote(s[key])}"
    if f.contact_number >= 2:
        earlier = ", ".join(e.received.strftime("%H:%M") for e in f.earlier)
        noticed["repeat_contact"] = f"{ordinal(f.contact_number)} email about {f.lookup.number or 'this'}" + (
            f" (earlier: {earlier})" if earlier else ""
        )
    if f.reading.language != "en":
        noticed["language"] = f"Written in {LANGUAGE_NAMES[f.reading.language]}"
    if f.personal_data:
        noticed["personal_data"] = f"Contained {with_article(f.personal_data)} (now hidden)"
    if f.ticket:
        noticed["ticket"] = describe_ticket(f.ticket)
    return noticed
