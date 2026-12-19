"""Read an email: what it's about, which language it's in, and any warning signs.

These are plain keyword rules, tuned on one day of email. They are the
baseline and the safety net, not the long-term reader: a language model would
take over the reading of messy emails (see README), but the warning signs below
would still be checked on every email, whatever the model says.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


def _any_of(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{p})" for p in patterns), re.IGNORECASE)


# --- Warning signs: any one of these means a person must handle the email. ---

SAFETY = _any_of(
    r"\bburn(?:t|ing|ed)?\b", r"\bsmok(?:e|ing|y)\b", r"\bspark(?:s|ing)?\b", r"\bfire\b",
    r"\bflames?\b", r"\bshock\b", r"\bgas (?:leak|smell)\b", r"\bsmell(?:s|ing)? of gas\b",
    r"\bexplo(?:de|ded|sion|ding)\b", r"\bshort[- ]?circuit\b", r"\boverheat(?:s|ed|ing)?\b",
    r"\b(?:melted|melting) (?:plastic|wires?|cables?|plugs?|sockets?)\b",
    r"\bis it safe\b", r"\bunsafe\b", r"\bdanger(?:ous)?\b",
)
LEGAL = _any_of(
    r"\bconsumer (?:forum|court|commission|helpline)\b", r"\blegal (?:action|notice)\b",
    r"\blawyers?\b", r"\badvocate\b", r"\bsue\b", r"\bcourt\b", r"\bpolice\b", r"\bFIR\b",
)
MISCONDUCT = _any_of(
    r"\brude\b", r"\bmisbehav\w*", r"\babusiv\w*", r"\bharass\w*", r"\bdrunk\b",
    r"\b(?:asked|demanded) (?:me )?(?:for )?(?:money|cash|(?:₹|rs\.? ?)\s?\d[\d,]*)",
    r"\b(?:extra|additional) (?:money|cash|payment|charges?)\b", r"\bextra in cash\b",
    r"\bbribe\w*", r"\bcheat\w*", r"\bfraud\w*", r"\bscam\w*",
)
REPEAT_FAILURE = _any_of(
    r"\b(?:second|third|fourth|2nd|3rd|4th) visit\b", r"\bnot (?:been )?fixed\b",
    r"\bstill not working\b", r"\b(?:leak\w*|broken|stopped working|not working) again\b",
    r"\bsame (?:problem|issue|fault|part|pipe|thing)\b",
)
FRUSTRATION = _any_of(
    r"\bdisappoint\w*", r"\bunacceptable\b", r"\bworst\b", r"\bpathetic\b", r"\bfed up\b",
    r"\bridiculous\b", r"\bangry\b", r"\bfrustrat\w*", r"\btook (?:the|a) day off\b",
    r"\btook leave\b", r"\bwast(?:ed|ing) my (?:day|time)\b", r"\bhow many times\b", r"!{2,}",
)
_SHOUTING = re.compile(r"\b[A-Z]{4,}\b")  # a word in capitals, like "AGAIN"
_NOT_SHOUTING = {"ASAP", "HDFC", "ICICI", "NEFT", "IMPS", "RTGS", "AADHAAR"}

# --- What the email is about. ---

SUPPLIER = _any_of(
    r"\bpayment reminder\b", r"\boverdue\b", r"\barrange (?:the )?payment\b",
    r"\boutstanding (?:amount|payment|invoice|balance)\b", r"\bremittance\b",
    r"\bpurchase order\b", r"\bpvt\.? ltd\b", r"\bprivate limited\b", r"\bLLP\b", r"\bproforma\b",
)
SALES = _any_of(
    r"\bpartnership\b", r"\bwould love (?:\d+|a few|some) minutes\b",
    r"\b(?:quick|short|15[- ]minute) (?:call|chat|demo)\b", r"\b(?:book|schedule) a (?:demo|call)\b",
    r"\bwe (?:run|offer|provide|help)\b", r"\bused by \d+\+? (?:brands|companies|businesses)\b",
    r"\bcut your [\w ]{1,30} by \d+ ?%", r"\bunsubscribe\b",
)
REFUND = _any_of(r"\brefund\w*", r"\bmoney back\b", r"\breimburs\w*")
CANCEL = _any_of(r"\bcancel\w*", r"\b(?:don't|do not|no longer) need (?:the|a) (?:visit|technician|service)\b")
RESCHEDULE = _any_of(
    r"\breschedul\w*", r"\bpostpone\w*", r"\bchange (?:the|my) (?:date|time|slot)\b",
    r"\b(?:another|different) (?:day|date|time|slot)\b",
)
DOCUMENTS = _any_of(r"\battach\w*", r"\bdocuments?\b", r"\bwarranty claim\b", r"\bproof of purchase\b")
INSTALLATION = _any_of(r"\binstall\w*")
VISIT_QUESTION = _any_of(
    r"\bstatus\b", r"\bwhen\b", r"\bupdate\b", r"\bschedul\w*", r"\bconfirm\w*", r"\bvisit\b",
    r"\btechnician\b", r"\bdate\b", r"\btoday\b", r"\btomorrow\b", r"\bcom(?:e|ing)\b",
    r"\bkab\b", r"\baa?y?e(?:ga|gi)\b", r"\bhoga\b",
)
FOLLOW_UP = _any_of(
    r"\bfollow(?:ing)?[- ]?up\b", r"\b(?:earlier|previous|last) (?:mail|email|message)\b",
    r"\b(?:second|third|fourth|fifth|2nd|3rd|4th|5th) (?:mail|email|message|reminder|time)\b",
    r"\bstill waiting\b", r"\b(?:asking|writing|mailing|emailing) again\b", r"\bSR\s*-?\s*\d+ again\b",
)
_CLAIMED_COUNT = re.compile(
    r"\b(second|2nd|third|3rd|fourth|4th|fifth|5th) (?:mail|email|message|reminder|time)\b", re.IGNORECASE
)
_ORDINALS = {"second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5}

TOMORROW = re.compile(r"\btomorrow\b", re.IGNORECASE)
_MODEL = re.compile(r"\bmodel\s*(?:no\.?|number)?\s*[:#]?\s*([A-Z]{2,}[-\s]?\d+[A-Z0-9-]*)", re.IGNORECASE)
_RETAILER = re.compile(r"\b(amazon|flipkart|croma|reliance digital|vijay sales|tata cliq)\b", re.IGNORECASE)
_PRODUCT = re.compile(
    r"\b(geyser|water heater|air conditioner|split ac|ac|refrigerator|fridge|washing machine|"
    r"microwave|chimney|dishwasher|water purifier|air fryer|mixer grinder)\b",
    re.IGNORECASE,
)

# Common Hindi words written in English letters ("Hinglish"). Two or more of them in an email is a reliable sign.
_HINGLISH_WORDS = {
    "kab", "hai", "hain", "hoga", "hogi", "aayega", "aayegi", "aaega", "ayega", "aaye", "mera", "meri",
    "mere", "bhaiya", "bhai", "batao", "bataiye", "bataye", "kya", "kyun", "kyu", "nahi", "nahin", "kal",
    "aaj", "abhi", "kar", "karo", "kariye", "rahe", "raha", "rahi", "ka", "ki", "ke", "ko", "se", "ji",
    "kripya", "jaldi", "wala", "wali", "wale",
}
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")

WARNING_SIGNS = ("safety", "legal", "misconduct", "repeat_failure", "frustration")


@dataclass(frozen=True)
class Reading:
    topic: str  # supplier | sales | documents | refund | cancel | reschedule | installation | visit | unclear
    language: str  # en | hinglish | hi
    signals: dict[str, tuple[str, ...]]  # each signal found -> the words that triggered it
    claimed_contact: int  # 1, or more when the customer says they have written before
    asks_about_tomorrow: bool
    product: str | None  # appliance named in the email, if any
    model: str | None
    retailer: str | None


def _evidence(pattern: re.Pattern[str], text: str, limit: int = 3) -> tuple[str, ...]:
    found: dict[str, str] = {}
    for match in pattern.finditer(text):
        words = match.group(0).strip()
        if len(words) > 1 and words[0].isupper() and words[1].islower():
            words = words[0].lower() + words[1:]  # "Burning" opening a sentence reads as "burning" in a quote
        found.setdefault(words.lower(), words)
    return tuple(found.values())[:limit]


def detect_language(text: str) -> str:
    if _DEVANAGARI.search(text):
        return "hi"
    words = set(re.findall(r"[a-z]+", text.lower()))
    return "hinglish" if len(words & _HINGLISH_WORDS) >= 2 else "en"


def read(text: str, *, mentions_ticket_or_order: bool) -> Reading:
    signals: dict[str, tuple[str, ...]] = {}
    for name, pattern in (
        ("safety", SAFETY), ("legal", LEGAL), ("misconduct", MISCONDUCT),
        ("repeat_failure", REPEAT_FAILURE), ("frustration", FRUSTRATION),
        ("supplier", SUPPLIER), ("sales", SALES), ("refund", REFUND), ("cancel", CANCEL),
        ("reschedule", RESCHEDULE), ("documents", DOCUMENTS), ("installation", INSTALLATION),
        ("visit_question", VISIT_QUESTION), ("follow_up", FOLLOW_UP),
    ):
        evidence = _evidence(pattern, text)
        if evidence:
            signals[name] = evidence

    shouting = tuple(w for w in dict.fromkeys(_SHOUTING.findall(text)) if w not in _NOT_SHOUTING)
    if shouting:
        signals["frustration"] = signals.get("frustration", ()) + shouting[:2]

    claimed = 1
    if "follow_up" in signals:
        counts = [_ORDINALS[m.lower()] for m in _CLAIMED_COUNT.findall(text)]
        claimed = max(counts, default=2)

    model = _MODEL.search(text)
    retailer = _RETAILER.search(text)
    product = _PRODUCT.search(text)

    return Reading(
        topic=_topic(signals, mentions_ticket_or_order),
        language=detect_language(text),
        signals=signals,
        claimed_contact=claimed,
        asks_about_tomorrow=bool(TOMORROW.search(text)),
        product=product.group(1).lower() if product else None,
        model=model.group(1).upper() if model else None,
        retailer=retailer.group(1).title() if retailer else None,
    )


def _topic(signals: dict[str, tuple[str, ...]], mentions_ticket_or_order: bool) -> str:
    # "Not a customer" needs two separate signs and no ticket or order number:
    # wrongly ignoring a real customer is worse than replying to a supplier.
    if not mentions_ticket_or_order:
        if len(signals.get("supplier", ())) >= 2:
            return "supplier"
        if len(signals.get("sales", ())) >= 2:
            return "sales"
    for topic in ("documents", "refund", "cancel", "reschedule"):
        if topic in signals:
            return topic
    if "installation" in signals and not mentions_ticket_or_order:
        return "installation"
    if mentions_ticket_or_order or "visit_question" in signals:
        return "visit"
    return "unclear"
