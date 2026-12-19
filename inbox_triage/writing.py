"""What the assistant writes: replies to customers and notes for the team.

Every fact in a customer reply (ticket number, product, date, time window)
comes from the ticket export, slotted into fixed wording that the client signs
off. Nothing is made up. Where we don't know something (how to book an
installation, say), the draft has an [ADD: …] gap and can't be sent until a
person fills it in.
"""

from __future__ import annotations

from dataclasses import dataclass

from .phrasing import (
    LANGUAGE_NAMES, WEEKDAYS, MONTHS, capitalise, day_and_date, describe_ticket, ordinal,
    product_name, quote, relative_day, visit_window_text, window,
)
from .policy import AUTO, DRAFT, Decision, Facts, visit_timing
from .tickets import one_digit_away

SIGN_OFF = "Kelvin Home Appliances Customer Care"
AUTO_FOOTER = (
    "This reply was written automatically from your booking details. "
    "If anything looks wrong, just reply and our team will help."
)
GAP_MARK = "[ADD:"


@dataclass(frozen=True)
class Reply:
    language: str  # language of `text`
    text: str
    english: str | None = None  # the same reply in English, for the reviewer, when `text` isn't English
    has_gaps: bool = False  # contains an [ADD: …] gap a person must fill before sending


def customer_reply(decision: Decision, f: Facts) -> Reply | None:
    if decision.reply_mode not in (AUTO, DRAFT):
        return None
    automatic = decision.reply_mode == AUTO
    english = _letter("Hello,", _ENGLISH[decision.kind](decision, f), automatic)
    hinglish = _HINGLISH.get(decision.kind)
    if f.reading.language == "hinglish" and hinglish:
        text = _letter("Namaste,", hinglish(decision, f), automatic, sign_off=f"Dhanyavaad,\n{SIGN_OFF}")
        return Reply("hinglish", text, english, GAP_MARK in text)
    return Reply("en", english, None, GAP_MARK in english)


def _letter(greeting: str, paragraphs: list[str], automatic: bool, sign_off: str = SIGN_OFF) -> str:
    parts = [greeting, *paragraphs, sign_off]
    if automatic:
        parts.append(AUTO_FOOTER)
    return "\n\n".join(parts)


# --- Replies in English, one per situation (Decision.kind). ---

def _visit_scheduled(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    today = f.email.received.date()
    start, end = window(t.slot)
    days = (t.visit_date - today).days
    visit = f"the technician visit for your {product_name(t.product)} ({t.number})"
    if days == 0:
        answer = f"{visit} is today, {day_and_date(t.visit_date)}, between {start} and {end}."
    else:
        answer = f"{visit} is scheduled for {relative_day(t.visit_date, today)}, between {start} and {end}"
        if f.reading.asks_about_tomorrow:
            answer = f"yes, {answer}." if days == 1 else f"{answer}, not tomorrow."
        else:
            answer += "."
    opening = capitalise(answer)
    if f.contact_number >= 2:
        opening = f"Sorry you've had to write again. {opening}"
    if d.route_to == "Scheduling":
        opening += " We've let our scheduling team know you're waiting."
    if days == 0:
        follow_up = f"If the technician hasn't arrived by {end}, reply to this email and we'll chase it straight away."
    else:
        follow_up = "If that time no longer works for you, reply to this email and we'll help you rearrange it."
    return [opening, follow_up]


def _visit_in_progress(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    start, end = window(t.slot)
    return [
        f"The technician visit for your {product_name(t.product)} ({t.number}) is today, between {start} and {end}, "
        "so the technician should be with you within that window. We've asked our scheduling team to check on it, "
        "and we'll update you."
    ]


def _unassigned(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    return [
        f"Your {product_name(t.product)} service request ({t.number}) is registered, but a technician hasn't been "
        "assigned yet, so we can't give you a visit time just now. We've asked our scheduling team to assign one, "
        "and we'll confirm the date and time as soon as that's done.",
        "Sorry for the wait.",
    ]


def _awaiting_part(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    return [
        f"Your {product_name(t.product)} service ({t.number}) is waiting for a spare part. As soon as it arrives, "
        "we'll book the technician visit and confirm the date and time with you.",
        "Sorry for the wait, and thank you for your patience.",
    ]


def _awaiting_documents(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    return [
        f"Your {product_name(t.product)} service request ({t.number}) is waiting for some documents before we can "
        "book the visit: [ADD: which documents are needed]. Once we have them, we'll confirm the visit date with you."
    ]


def _incomplete_ticket(d: Decision, f: Facts) -> list[str]:
    return [
        f"Thanks for your email. The service request number you mentioned, {f.lookup.written}, looks incomplete: "
        "our numbers have five digits after “SR-”. Could you reply with the full number? "
        "We'll then check your visit straight away."
    ]


def _ticket_not_found(d: Decision, f: Facts) -> list[str]:
    return [
        f"Thanks for your email. We're checking the details of {f.lookup.number} with our scheduling team, "
        "and we'll come back to you with your visit date shortly."
    ]


def _no_ticket(d: Decision, f: Facts) -> list[str]:
    return [
        "Thanks for your email. Could you reply with your service request number? It starts with “SR-”. "
        "We'll then check your visit straight away."
    ]


def _several_tickets(d: Decision, f: Facts) -> list[str]:
    return [
        f"Thanks for your email. You mentioned more than one service request ({f.lookup.written}). "
        "Could you tell us which one you're asking about, so we can check it for you?"
    ]


def _unknown_status(d: Decision, f: Facts) -> list[str]:
    return [f"Thanks for your email. We're checking the latest on {f.lookup.number} and will come back to you shortly."]


def _refund(d: Decision, f: Facts) -> list[str]:
    if f.orders:
        return [
            f"Thanks for your email about the refund for order {', '.join(f.orders)}. We've passed it to our refunds "
            "team, who will check where it is and reply to you directly."
        ]
    return [
        "Thanks for your email about your refund. We've passed it to our refunds team, who will check where it is "
        "and reply to you directly.",
        "If you have your order number (it starts with “KH-”), please reply with it so we can find it faster.",
    ]


def _documents(d: Decision, f: Facts) -> list[str]:
    what = f"your documents for {f.lookup.number}" if f.lookup.number else "your documents"
    return [
        f"Thank you for sending {what}. We've passed them to our warranty team, "
        "who will check them and update you on your claim."
    ]


def _cancel(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    if t and t.status == "scheduled" and t.visit_date and t.slot:
        start, end = window(t.slot)
        return [
            f"Thanks for letting us know. We'll cancel the technician visit for your {product_name(t.product)} "
            f"({t.number}) on {day_and_date(t.visit_date)}, {start}–{end}, and confirm by email once it's done."
        ]
    if f.lookup.number:
        return [f"Thanks for letting us know. We'll cancel service request {f.lookup.number} and confirm by email once it's done."]
    return ["Thanks for letting us know. Could you reply with the service request number you'd like to cancel? It starts with “SR-”."]


def _reschedule(d: Decision, f: Facts) -> list[str]:
    what = f.lookup.number or "your visit"
    return [
        f"Thanks for letting us know. We've asked our scheduling team to find a new time for {what}, "
        "and we'll confirm it with you by email."
    ]


def _installation(d: Decision, f: Facts) -> list[str]:
    product = f.reading.product or "appliance"
    return [
        f"Thanks for your email. To book installation for your new {product}, "
        "[ADD: how to book: link, phone number or form].",
        "When you book, please keep the model number and your invoice handy.",
    ]


_ENGLISH = {
    "visit_scheduled": _visit_scheduled,
    "visit_in_progress": _visit_in_progress,
    "unassigned": _unassigned,
    "awaiting_part": _awaiting_part,
    "awaiting_documents": _awaiting_documents,
    "incomplete_ticket": _incomplete_ticket,
    "ticket_not_found": _ticket_not_found,
    "no_ticket": _no_ticket,
    "several_tickets": _several_tickets,
    "unknown_status": _unknown_status,
    "refund": _refund,
    "documents": _documents,
    "cancel": _cancel,
    "reschedule": _reschedule,
    "installation": _installation,
}


# --- Replies in Hinglish, for the situations where customers wrote that way. ---

def _hinglish_date(d) -> str:
    return f"{WEEKDAYS[d.weekday()]}, {d.day} {MONTHS[d.month - 1]}"


def _visit_scheduled_hinglish(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    today = f.email.received.date()
    start, end = window(t.slot)
    days = (t.visit_date - today).days
    when = {0: f"aaj ({_hinglish_date(t.visit_date)})", 1: f"kal ({_hinglish_date(t.visit_date)})"}.get(
        days, f"{_hinglish_date(t.visit_date)} ko"
    )
    opening = f"Service request {t.number} ({product_name(t.product)}) ke liye technician visit {when} {start} se {end} ke beech scheduled hai."
    if f.contact_number >= 2:
        opening = f"Aapko dobara likhna pada, iske liye maafi chahte hain. {opening}"
    if d.route_to == "Scheduling":
        opening += " Humne scheduling team ko bata diya hai ki aap intezaar kar rahe hain."
    if days == 0:
        follow_up = f"Agar {end} tak technician nahi pahunche, toh is email ka reply karein; hum turant follow up karenge."
    else:
        follow_up = "Agar yeh time aapke liye theek nahi hai, toh is email ka reply karein; hum naya time fix karne mein madad karenge."
    return [opening, follow_up]


def _unassigned_hinglish(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    return [
        f"Aapki service request {t.number} ({product_name(t.product)}) register ho chuki hai, lekin abhi tak technician "
        "assign nahi hua hai, isliye hum abhi visit ka time nahi bata sakte. Humne scheduling team ko technician assign "
        "karne ke liye bol diya hai; assign hote hi hum aapko date aur time confirm kar denge.",
        "Intezaar ke liye maafi chahte hain.",
    ]


def _awaiting_part_hinglish(d: Decision, f: Facts) -> list[str]:
    t = f.ticket
    return [
        f"Aapki service request {t.number} ({product_name(t.product)}) ke liye ek spare part ka intezaar hai. "
        "Part aate hi hum technician visit book karke aapko date aur time confirm kar denge.",
        "Intezaar ke liye maafi chahte hain.",
    ]


_HINGLISH = {
    "visit_scheduled": _visit_scheduled_hinglish,
    "unassigned": _unassigned_hinglish,
    "awaiting_part": _awaiting_part_hinglish,
}


# --- Notes for the team: what a person should do, and what to watch out for. ---

def team_note(decision: Decision, f: Facts) -> str | None:
    s = f.reading.signals
    t = f.ticket
    kind = decision.kind
    received_at = f.email.received.strftime("%H:%M")
    today = f.email.received.date()
    note: list[str] = []

    if kind == "safety":
        note.append(
            f"Possible safety hazard: the customer mentions {quote(s['safety'])}. Reply personally today. "
            "Don't say the product is safe to use: ask them to keep it unplugged and not to use it until it's "
            "been inspected, and book an inspection. Log it as a product-safety incident."
        )
        if f.reading.model:
            note.append(f"Model mentioned: {f.reading.model}.")
        note += _ticket_context(f)
    elif kind == "legal":
        note.append(f"The customer mentions {quote(s['legal'])}.")
        note += _ticket_context(f)
        if "repeat_failure" in s:
            note.append(
                f"They say the fault is back ({quote(s['repeat_failure'])}): reopen the job and consider sending a "
                "senior technician."
            )
        note.append("Call them today and agree a fix, and keep a note of what you promise.")
    elif kind == "misconduct":
        note.append(f"Allegation about a technician: {quote(s['misconduct'])}.")
        note += _ticket_context(f)
        note.append(
            "Call the customer today, check what was billed on the job card, and follow your conduct process. "
            "Don't send a status update."
        )
    elif kind == "repeat_failure":
        note.append(f"Same fault again: {quote(s['repeat_failure'])}.")
        note += _ticket_context(f)
        note.append("Call the customer, reopen the job and consider sending a senior technician.")
    elif kind == "closed_ticket":
        note += _ticket_context(f)
        note.append("Find out what's still wrong before replying, and don't tell them the ticket is closed.")
    elif kind == "chaser":
        times = ", ".join(e.received.strftime("%H:%M") for e in f.earlier)
        about = f.lookup.number or "the same thing"
        note.append(
            f"This is the customer's {ordinal(f.contact_number).lower()} email about {about}"
            + (f" (earlier: {times})." if times else ".")
        )
        if t and t.status == "scheduled" and t.visit_date and t.slot:
            window_text = visit_window_text(t, today)
            timing = visit_timing(t.visit_date, t.slot, f.email.received)
            if timing == "during_window":
                note.append(f"Their visit window is {window_text}, and this arrived at {received_at}, inside it.")
            elif timing in ("after_window", "past"):
                note.append(f"Their visit was due {window_text}; this arrived at {received_at}, after it.")
            else:
                note.append(f"Their visit is {window_text}.")
        if "frustration" in s:
            note.append(f"They say: {quote(s['frustration'])}.")
        note.append("Call the technician and the customer now." if t else "Call the customer now.")
    elif kind == "missed_visit":
        note.append(
            f"The visit for {t.number} was due {visit_window_text(t, today)}, and the customer is still waiting. "
            "Check with the technician and call the customer."
        )
    elif kind == "visit_in_progress":
        note.append(
            f"The customer wrote at {received_at}, during their visit window ({visit_window_text(t, today)}). "
            "Check with the technician before replying."
        )
    elif kind == "supplier":
        note.append(
            f"From a supplier, not a customer ({quote(s['supplier'])}). Forward it to accounts payable, "
            "and don't reply from the support inbox."
        )
    elif kind == "sales":
        note.append(f"Sales pitch ({quote(s['sales'])}). Archive it; no reply needed.")
    elif kind == "documents":
        if t:
            note.append(f"{capitalise(describe_ticket(t))}.")
        note.append("Attachments weren't included in the export, so check them in the original email.")
    elif kind == "refund":
        orders = ", ".join(f.orders) or "an order with no number given"
        note.append(
            f"Refund question for {orders}. We weren't given any refund or order data, so the assistant can only "
            "acknowledge it. Check the order in the refunds system and reply with where the refund is."
        )
    elif kind == "cancel":
        if t and t.status == "scheduled" and t.visit_date and t.slot:
            start, end = window(t.slot)
            note.append(
                f"Cancel {t.number} in the field-service system first, then send the reply. That frees the "
                f"{day_and_date(t.visit_date)}, {start}–{end} slot for another customer."
            )
        else:
            note.append(f"Cancel {f.lookup.number or 'the visit'} in the field-service system first, then send the reply.")
    elif kind == "reschedule":
        note.append(f"Move {f.lookup.number or 'the visit'} in the field-service system, then confirm the new time.")
    elif kind == "installation":
        note.append("Installation request with no ticket. Fill in how to book before sending.")
        if f.reading.retailer:
            note.append(f"They bought it from {f.reading.retailer}, so check installation is covered for products bought there.")
        note.append("If these questions are common, give us the booking steps once and this becomes a ready-made reply.")
    elif kind == "incomplete_ticket":
        close = one_digit_away(f.lookup.written, list(f.all_ticket_numbers))
        risk = (
            f"{len(close)} real tickets are one digit away from it ({', '.join(close)}), so a guess could send this "
            "customer someone else's appointment."
            if close
            else "a guess could send this customer someone else's appointment."
        )
        note.append(
            f"“{f.lookup.written}” is missing a digit. Don't guess: {risk} "
            "Ask for the full number, or look the customer up by their email address."
        )
    elif kind == "ticket_not_found":
        exported = f.tickets_exported_at
        note.append(
            f"{f.lookup.number} isn't in the ticket export (taken at {exported:%H:%M} on {day_and_date(exported.date())}). "
            "It may have been booked after that, so check the live system before replying, and don't tell the "
            "customer it doesn't exist."
        )
    elif kind == "no_ticket":
        note.append("No ticket number in the email. If you can find the customer by their email address, look them up instead of asking.")
    elif kind == "several_tickets":
        note.append(f"The customer mentions several tickets ({f.lookup.written}). Answer each one, or ask which they mean.")
    elif kind == "unassigned":
        note.append(
            f"{t.number} has no technician assigned. Assign one if you can and put the date and time in the reply; "
            "otherwise send it as it is."
        )
    elif kind == "awaiting_part":
        note.append(f"{t.number} is waiting for a part, and the export has no expected date. If you know when it's due, add it to the reply.")
    elif kind == "awaiting_documents":
        note.append(f"{t.number} is waiting for documents. Fill in which ones before sending.")
    elif kind == "unknown_status":
        note.append(f"{f.lookup.number} has a status the assistant can't answer from. Check it before replying.")
    elif kind == "unclear":
        note.append("The assistant couldn't tell what this email needs. Please read it and reply.")
    elif kind == "visit_scheduled" and decision.reply_mode == DRAFT:
        if f.contact_number >= 2 and f.earlier:
            times = ", ".join(e.received.strftime("%H:%M") for e in f.earlier)
            note.append(f"The customer already wrote about {t.number} at {times}.")
            if t.visit_date == today:
                start, _ = window(t.slot)
                note.append(f"The visit is due today from {start}: ask the technician to call them before arriving.")
            else:
                note.append("If that email wasn't answered, this reply covers both.")
        if "frustration" in s:
            note.append(f"They sound upset ({quote(s['frustration'])}), so check the tone before sending.")

    note += _language_note(decision, f)
    note += _personal_data_note(f)
    if kind == "visit_scheduled" and decision.reply_mode == DRAFT and f.reading.language != "en":
        note.append("Once you've approved this wording, replies like this can go out automatically.")
    return " ".join(note) or None


def _ticket_context(f: Facts) -> list[str]:
    t = f.ticket
    if t is None:
        return []
    if t.status == "closed":
        last_visit = f" after a visit on {day_and_date(t.visit_date)}" if t.visit_date else ""
        return [f"{t.number} ({product_name(t.product)}) is marked closed{last_visit}, but they're still writing about it."]
    return [f"Ticket: {describe_ticket(t)}."]


def _language_note(decision: Decision, f: Facts) -> list[str]:
    if f.reading.language == "en" or decision.reply_mode not in (AUTO, DRAFT):
        return []
    language = LANGUAGE_NAMES[f.reading.language]
    if f.reading.language == "hinglish" and decision.kind in _HINGLISH:
        return [f"They wrote in {language}, so the draft is in {language}; the English version is shown for checking."]
    return [f"They wrote in {language}; the draft is in English, so consider replying in their language."]


def _personal_data_note(f: Facts) -> list[str]:
    notes = []
    if "phone number" in f.personal_data:
        notes.append("They left a phone number in the email (hidden here; use the original email to call them).")
    sensitive = [kind for kind in f.personal_data if kind != "phone number"]
    if sensitive:
        notes.append(
            f"The email contained {_with_article(sensitive)} (hidden here). Don't copy it into other systems "
            "or send it to outside tools."
        )
    return notes


def _with_article(kinds: list[str]) -> str:
    def one(kind: str) -> str:
        return f"{'an' if kind[0].lower() in 'aeiou' else 'a'} {kind}"

    return " and ".join(one(kind) for kind in kinds)
