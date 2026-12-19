"""Hide personal data before an email is stored, shown or sent anywhere.

This runs first, and every later step works on the redacted text, so personal
data can't leak into drafts, reports or (later) a language model. The original
email stays where it already is: in the client's own mail system.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Order matters: email addresses can contain digits, and a 16-digit card number
# must be hidden whole before the 12-digit Aadhaar pattern could bite into it.
_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email address", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("card number", re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")),
    ("phone number", re.compile(r"(?<![\d+])(?:\+?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?!\d)")),
    ("Aadhaar number", re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
)


@dataclass(frozen=True)
class Redacted:
    text: str
    removed: tuple[str, ...]  # the kinds of personal data hidden, never the values


def redact(text: str) -> Redacted:
    removed: list[str] = []
    for kind, pattern in _PATTERNS:
        text, count = pattern.subn(f"[{kind} hidden]", text)
        if count:
            removed.append(kind)
    return Redacted(text, tuple(removed))
