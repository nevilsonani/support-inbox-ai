from datetime import datetime
from pathlib import Path

import pytest

from inbox_triage.models import Email, Inbox, load_inbox
from inbox_triage.pipeline import triage

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def inbox() -> Inbox:
    return load_inbox(ROOT / "data" / "client-inbox.json")


@pytest.fixture(scope="session")
def results(inbox):
    return triage(inbox)


@pytest.fixture(scope="session")
def by_id(results):
    return {result.facts.email.id: result for result in results}


@pytest.fixture(scope="session")
def tickets(inbox):
    return inbox.tickets


@pytest.fixture
def triage_one(inbox):
    """Triage one made-up email against the client's real ticket export.

    By default it arrives on Friday 11 December at 09:00, the same day as the sample inbox.
    """

    def run(body: str, subject: str = "", received: str = "2026-12-11T09:00:00+05:30"):
        email = Email("test", datetime.fromisoformat(received), subject, body)
        return triage(Inbox((email,), inbox.tickets, inbox.tickets_exported_at))[0]

    return run
