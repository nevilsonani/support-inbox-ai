"""The client's data: emails from the support inbox and the service-ticket export."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


@dataclass(frozen=True)
class Email:
    id: str
    received: datetime  # timezone-aware; the client's data is in IST (+05:30)
    subject: str
    body: str

    @property
    def text(self) -> str:
        """Subject and body together: customers often put the ticket number in the subject."""
        return f"{self.subject}\n{self.body}"


@dataclass(frozen=True)
class Ticket:
    number: str  # e.g. "SR-40112"
    product: str  # e.g. "Split AC"
    status: str  # scheduled | unassigned | awaiting_part | awaiting_documents | closed
    visit_date: date | None
    slot: str | None  # e.g. "10:00-13:00"


@dataclass(frozen=True)
class Inbox:
    emails: tuple[Email, ...]  # oldest first
    tickets: dict[str, Ticket]  # by ticket number
    tickets_exported_at: datetime


def load_inbox(path: str | Path) -> Inbox:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))

    emails = tuple(
        sorted(
            (
                Email(
                    id=message["id"],
                    received=datetime.fromisoformat(message["received"]),
                    subject=message.get("subject") or "",
                    body=message.get("body") or "",
                )
                for message in raw["inbox"]
            ),
            key=lambda email: email.received,
        )
    )

    export = raw["open_tickets_export"]
    tickets: dict[str, Ticket] = {}
    for row in export["tickets"]:
        number = row["ticket"].strip().upper()
        tickets[number] = Ticket(
            number=number,
            product=row["product"],
            status=row["status"],
            visit_date=date.fromisoformat(row["visit_date"]) if row.get("visit_date") else None,
            slot=row.get("slot"),
        )

    return Inbox(emails, tickets, datetime.fromisoformat(export["exported_at"]))
