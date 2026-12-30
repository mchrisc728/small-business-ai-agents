"""The books review, the weekly job list and the waiting to send list.

All three only read. They get a handle to the books that cannot write.
"""
import re
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from .books import ConnectionLost, count, email_for, invoices_for, job_done, looks_paid
from .invoice_agent import split_estimate

OPTIONAL = re.compile(r"\b(optional|option|upgrade|instead of)\b", re.I)
SAID_PAID = re.compile(r"\b(?:paid|received)\s+\$?([\d,]+(?:\.\d\d)?)\s+(?:in\s+)?(?:cash|by app)", re.I)


def money(amount):
    return f"${amount:,.2f}"


def review_books(books, since, today, max_lines=25):
    """List what needs fixing. Since is the start of the last review that finished."""
    estimates, invoices = books.read("estimates"), books.read("invoices")
    payments, customers = books.read("payments"), books.read("customers")
    problems = []

    late = [i for i in invoices if i.due_on and i.due_on < today and i.owed > 0]
    for i in late:
        if i.due_on >= today - timedelta(days=7):
            word = "deposit " if i.kind == "deposit" else ""
            problems.append(f"Overdue {word}invoice {i.number} for {i.customer}, {money(i.owed)}.")
    for e in estimates:
        billed = invoices_for(invoices, e)
        if e.status == "accepted" and not billed:
            maybe = " It may be paid under an older invoice." if looks_paid(invoices, e) else ""
            problems.append(f"Estimate {e.number} was accepted and has no invoice.{maybe}")
        kinds = {i.kind for i in billed}
        total = sum(i.amount for i in billed)
        # A deposit alone is half the price on purpose, so it is not a mismatch.
        if billed and total != e.total and not (kinds == {"deposit"} and total < e.total):
            problems.append(f"Estimate {e.number} is {money(e.total)} and its invoices add up "
                            f"to {money(total)}.")
        if e.status == "pending" and any(OPTIONAL.search(t) and a > 0 for t, a in e.lines):
            problems.append(f"Estimate {e.number} may count an optional extra in its total.")
    for i in invoices:
        said = SAID_PAID.search(i.note)
        if said and Decimal(said.group(1).replace(",", "")) > i.paid:
            problems.append(f"The note on invoice {i.number} mentions a payment that was never recorded.")
        if not (i.number.isascii() and i.number.isdigit()):
            problems.append(f"An invoice for {i.customer} has an odd number, {i.number or 'blank'}.")
    seen = {}
    for c in customers:
        key = c.email.strip().lower()
        if key and key in seen:
            problems.append(f"{seen[key]} and {c.name} share one email address.")
        seen.setdefault(key, c.name)

    new = [p for p in payments if p.recorded_at >= since]
    lines = [count(len(problems), "item needs", "items need") + " attention." if problems else "Nothing needs review."]
    lines += ["- " + p for p in problems]
    if len(lines) > max_lines - 3:
        left = len(lines) - (max_lines - 3)
        lines = lines[:max_lines - 3] + [f"- There are {left} more."]
    lines.append(f"Total overdue is {money(sum((i.owed for i in late), Decimal('0')))}.")
    lines.append(f"New payments since the last review, {len(new)}.")
    return "\n".join(lines)


@dataclass(frozen=True)
class Job:
    name: str
    next_step: str
    ours: bool  # False when we are waiting on someone else


def weekly_list(books, jobs, inbox, today, last_page=""):
    """Return the new page. If a source fails, keep last week's page and say so."""
    try:
        estimates = [e for e in books.read("estimates") if e.status == "pending"]
        addresses = {c.name: c.email.lower() for c in books.read("customers") if c.email}
    except ConnectionLost as error:
        return f"This page was not refreshed because {error}.\n\n{last_page}"
    rows = [f"- {j.name}. {j.next_step if j.ours else 'Nothing for us.'}" for j in jobs]
    for e in estimates:
        replied = e.emailed_on and any(
            m.address.lower() == addresses.get(e.customer) and m.at.date() >= e.emailed_on
            for m in inbox)
        if not e.emailed_on:
            step = "It was never sent."
        elif replied:
            step = "The customer wrote back. Read the reply."
        elif today - e.emailed_on >= timedelta(days=7):
            step = "Follow up."
        else:
            step = "Wait."
        rows.append(f"- Estimate {e.number} for {e.customer}. {step}")
    ours = sum(1 for r in rows if not r.endswith(("Nothing for us.", "Wait.")))
    return "\n".join([count(ours, "thing needs", "things need") + " us this week."] + rows)


@dataclass(frozen=True)
class MailDraft:
    to: str
    subject: str
    saved_on: object  # a date


def waiting_to_send(books, drafts, today, own_domain, leave_out=()):
    """List what I could send today. It has no way to send any of it."""
    estimates, invoices = books.read("estimates"), books.read("invoices")
    ready, needs = [], []

    def add(customer, what, amount, problem=""):
        problem = problem or ("" if email_for(books, customer) else "no email address on file")
        line = f"{customer}, {what}, {money(amount)}"
        needs.append(f"{line}, {problem}") if problem else ready.append(line)

    for i in invoices:
        if not i.emailed_on and i.owed > 0 and i.estimate not in leave_out:
            late = " with the due date set to today" if i.due_on and i.due_on < today else ""
            add(i.customer, f"invoice {i.number}{late}", i.amount)
    for e in estimates:
        if e.number in leave_out:
            continue
        billed = {i.kind: i for i in invoices_for(invoices, e)}
        if e.status == "accepted" and not billed:
            doubt = "may already be paid under an older invoice" if looks_paid(invoices, e) else ""
            add(e.customer, f"deposit for estimate {e.number}", split_estimate(e)[0], doubt)
        elif e.status == "pending" and not e.emailed_on:
            add(e.customer, f"estimate {e.number}", e.total)
        if "deposit" in billed and "final" not in billed:
            state = job_done(billed["deposit"].note)
            if state != "no":
                doubt = "the note does not say clearly that the job is done" if state == "unsure" else ""
                add(e.customer, f"final invoice for estimate {e.number}",
                    e.total - billed["deposit"].amount, doubt)
    for d in drafts:
        outside = not d.to.lower().endswith("@" + own_domain)
        if outside and today - d.saved_on <= timedelta(days=14):
            ready.append(f"{d.to or 'nobody yet'}, email draft, {d.subject}")

    total = len(ready) + len(needs)
    if not total:
        return "Nothing is waiting to send."
    out = [count(total, "thing is", "things are") + " waiting to send."]
    if ready:
        out += ["Ready to send"] + [f"{n}. {t}" for n, t in enumerate(ready, 1)]
    if needs:
        out += ["Needs something first"] + [f"{n}. {t}" for n, t in enumerate(needs, len(ready) + 1)]
    return "\n".join(out)
