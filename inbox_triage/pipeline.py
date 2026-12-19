"""Run every email through the steps, oldest first, as if each had just arrived.

    hide personal data -> find ticket and order numbers -> read the email
    -> look the ticket up -> count earlier emails about it -> decide -> write

Each email is judged only on what was known when it arrived (the ticket export
and the emails before it), which is how it would run live on the inbox.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .classify import read
from .models import Email, Inbox
from .policy import Decision, Facts, decide
from .privacy import redact
from .tickets import find_order_numbers, find_ticket_refs, look_up
from .writing import Reply, customer_reply, team_note


@dataclass(frozen=True)
class Result:
    facts: Facts
    decision: Decision
    reply: Reply | None
    team_note: str | None


def triage(inbox: Inbox) -> list[Result]:
    # The export has no sender addresses, so "the same customer" means "the same ticket number".
    earlier_by_ticket: dict[str, list[Email]] = {}
    all_numbers = tuple(sorted(inbox.tickets))
    results = []

    for original in inbox.emails:
        subject, body = redact(original.subject), redact(original.body)
        email = replace(original, subject=subject.text, body=body.text)

        refs = find_ticket_refs(email.text)
        orders = tuple(find_order_numbers(email.text))
        lookup = look_up(refs, inbox.tickets)
        reading = read(email.text, mentions_ticket_or_order=bool(refs or orders))

        thread = lookup.number
        earlier = tuple(earlier_by_ticket.get(thread, ())) if thread else ()
        facts = Facts(
            email=email,
            reading=reading,
            lookup=lookup,
            orders=orders,
            personal_data=tuple(dict.fromkeys(subject.removed + body.removed)),
            contact_number=max(len(earlier) + 1, reading.claimed_contact),
            earlier=earlier,
            tickets_exported_at=inbox.tickets_exported_at,
            all_ticket_numbers=all_numbers,
        )
        decision = decide(facts)
        results.append(Result(facts, decision, customer_reply(decision, facts), team_note(decision, facts)))

        if thread:
            earlier_by_ticket.setdefault(thread, []).append(email)

    return results
