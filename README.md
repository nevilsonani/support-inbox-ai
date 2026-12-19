# Kelvin Home Appliances: support inbox assistant

Kelvin's head of customer operations asked for AI that replies automatically to every support email, live by Monday. This is the first thing I'd put in front of their team instead. It reads each email, decides how it should be handled and drafts the reply, but nothing goes out automatically until the team has checked it and trusts it.

- **Note to the client:** [NOTE_TO_CLIENT.md](NOTE_TO_CLIENT.md)
- **Review page:** [support-inbox-ai.vercel.app](https://support-inbox-ai.vercel.app/), or open `output/review.html` after running it
- **All 24 emails, with decisions and replies:** [output/summary.md](output/summary.md)

![The review page](docs/review-page.png)

## Run it

Python 3.11 or newer (tested on 3.11, 3.12, 3.13 and 3.14). Standard library only: nothing to install and no API keys.

```
python -m inbox_triage
```

It reads `data/client-inbox.json` and writes three files to `output/` in under a second:

| File | What it is |
|---|---|
| `review.html` | The review page. Open it in a browser; it works offline. |
| `summary.md` | Every email with its decision, reason, reply and note for the team. |
| `decisions.json` | The same, for other tools. |

Tests, and a check against the hand labels:

```
pip install -r requirements-dev.txt
python -m pytest
python -m inbox_triage eval
```

## What it does

Each email goes through the same steps, oldest first, using only what was known when it arrived:

1. **Hide personal data** (phone numbers, Aadhaar, card numbers, email addresses, PAN) before anything else reads the email.
2. **Find ticket and order numbers**, exact matches only. A number with a digit missing is reported as incomplete, never matched to the nearest ticket.
3. **Read the email**: what it's about, its language (English, Hinglish or Hindi) and any warning signs (safety, a legal threat, a complaint about a technician, a repeat fault, frustration), keeping the words that triggered each.
4. **Count contacts**: whether this is the customer's second or third email about the same ticket.
5. **Decide** a reply mode, a team, a priority and a one-line reason. The rules in [policy.py](inbox_triage/policy.py) run in order, and the first that applies wins.
6. **Write** the reply from fixed wording, taking facts only from the ticket export, plus a note for the team.

| Reply mode | What happens | Sample |
|---|---|---:|
| Auto-reply | Answered from the ticket data; can be sent automatically once the team trusts it | 6 |
| Draft to check | Reply drafted; a person checks it before it goes | 12 |
| Person handles | A person must handle it; the assistant writes nothing to the customer | 4 |
| No reply | Not a customer: a supplier's invoice and a sales pitch | 2 |

Automatic replies are an allowlist, not a blocklist. An email qualifies only if all of these are true:

- it's about a visit and gives one complete ticket number that is in the export;
- the ticket is scheduled, and the visit window hasn't started;
- it's the customer's first email about it, in English, with no sign of frustration and no personal data;
- none of the warning signs appear.

Everything else goes to a person.

It uses plain rules rather than a model for now, so every decision can be explained and tested, and no customer data leaves the client's systems. A model is the next step: see [One thing I'd change](#one-thing-id-change).

## What's in the data

- The client calls it last Thursday's inbox, but the timestamps are **Friday 11 December 2026**. Replies work out "today" and "tomorrow" from each email's own timestamp.
- The "open tickets" export includes **closed** tickets (SR-39877, SR-40093). Emails about them go to a person.
- The export was taken at **07:00**, so SR-40160 (asked about at 15:01) isn't in it. The draft doesn't tell the customer it doesn't exist.
- One customer wrote **"SR-4011"**, a digit short. Three real tickets are one digit away (SR-40112, SR-40118, SR-40141), so the assistant asks for the full number.
- There's **no refund or order data**, so refund emails get a holding reply and go to the refunds team.
- There are **no sender addresses**, so repeat emails are linked by ticket number: m01, m07 and m15 are one customer chasing SR-40112.
- m08 contains an **Aadhaar number** and m03 a **phone number**. Both are hidden in every output.

## How I checked it

- **Hand labels first.** Before writing any rules, I wrote down how each of the 24 emails should be handled ([data/hand-labels.json](data/hand-labels.json)). `eval` matches all 24, with 0 unsafe auto-replies and 0 missed escalations. I wrote both, so this shows the rules do what I meant, not that I'm right. The client team's review log is the real test.
- **Tests on the part I'd least want to get wrong: what goes out automatically.** [test_guardrails.py](tests/test_guardrails.py) and [test_tickets.py](tests/test_tickets.py) run made-up emails against the real ticket export: sparks, a consumer court threat, a cash demand, a closed ticket, a visit already under way, a number a digit short, two ticket numbers, Hinglish, an Aadhaar number, a follow-up. None may be answered automatically. Other tests check that no personal data reaches any output, that each automatic reply states exactly what its ticket says, and that the committed output is up to date. 57 tests in all.
- **Broke it on purpose.** I made six deliberate mistakes (let a safety email through, matched the nearest ticket, auto-replied to a follow-up, skipped hiding personal data, answered a closed ticket, auto-replied in Hinglish) and checked that a test failed each time.
- **Read every reply** in [output/summary.md](output/summary.md) as the customer would.

## How the team reviews, corrects and trusts it

On the **review page**, each email shows its decision and reason, the email itself (personal data hidden), the ticket, the reply and the note for the team.

- Approve, edit or reject each reply, or agree or disagree when no reply is written. Correct the reply mode, team or priority, and add a note.
- A draft with a gap such as `[ADD: how to book]` can't be approved until the gap is filled.
- Progress is saved in the browser. **Export review log** downloads it.

`python -m inbox_triage eval review-log.json` then scores the assistant against the team. It counts matches, edits and rejections, plus the two numbers that must stay at zero: unsafe auto-replies (the assistant would have answered by itself, but a person said it shouldn't) and missed escalations (a person said a person must handle it, and the assistant didn't). If either is above zero, it exits with an error, so it can block a release.

Trust is earned one kind of email at a time:

1. **Week one:** nothing is sent automatically. The team reviews everything, including the replies that would have gone out on their own.
2. **Switch on** automatic replies for visit-time questions only once the team has approved a week of them unchanged, and the live ticket data and second reader (below) are in place.
3. **Keep checking:** a person reviews a sample of automatic replies every day. One wrong reply sends that kind of email back to drafts until it's fixed and has a test.

## Running it at 1,800 emails a week

That's about 260 emails a day. The rules handle the sample in well under a second, so volume isn't the hard part. It needs:

- **Live ticket data** from the field-service system instead of a 07:00 export. Required before anything is sent automatically.
- **A mailbox or helpdesk connection** that reads new email with its sender and thread, files drafts where the team works, and sends only approved replies.
- **A small scheduled job and a database** for decisions and review logs. A small cloud server is enough.
- **Reviewers' time.** If the sample's mix holds, a week brings about 450 automatic replies, 900 drafts, 300 emails for a person and 150 that need no reply. Week one measures how long a draft takes to check.

**Cost:** the rules cost nothing per email. Adding a model to read each email (below), at about 2,000 tokens in and 300 out per email, comes to about 15.6 million tokens in and 2.3 million out a month. At December 2026 list prices, that's about **$3 a month** with a small model ($0.10 per million tokens in, $0.50 out) and about **$110** with a large one ($4 in, $20 out). The real costs are the integration work and reviewers' time.

## One thing I'd change

**Have a language model read every email alongside the keyword rules.** Keywords only catch what they list. Sent on the sample day, each of these made-up emails gets an automatic reply:

- "When is the technician coming for SR-40087? Last time your technician stole my watch."
- "SR-40087 status? The plug of the AC got very hot and turned black."
- "When is SR-40087 scheduled? My son felt a tingle when he touched the AC."
- "SR-40087 when? Water is dripping onto the socket below the AC."

Adding those words to the lists would only move the gap. With a model as a second reader, an email would be answered automatically only if the rules and the model both find nothing wrong. The decision rules stay plain code with tests, and personal data is still hidden before the model sees anything. I'd score it against the hand labels and the team's review logs before turning it on. Until then nothing should go out automatically, which is the plan in the client note.

## Layout

```
inbox_triage/
  __main__.py          command line: run (the default) and eval
  models.py            loads the inbox and the ticket export
  privacy.py           hides personal data
  tickets.py           finds ticket and order numbers; exact matches only
  classify.py          keyword rules: topic, language, warning signs
  policy.py            the decision rules, in order
  writing.py           replies (English and Hinglish) and notes for the team
  phrasing.py          dates, time windows and product names in plain English
  pipeline.py          runs each email through the steps, oldest first
  evaluate.py          compares decisions with hand labels or a review log
  report.py            writes the three output files
  review_template.html the review page, before the data is filled in
data/
  client-inbox.json    the client's sample (all invented)
  hand-labels.json     how each email should be handled, written before the rules
output/                written by python -m inbox_triage; committed so it can be read without running anything
tests/                 57 tests
vercel.json            hosting: serves output/review.html as the site, with no build step
```

No model API is used, so there are no keys to manage.
