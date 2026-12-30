"""The invoice agent, with its limits in code.

It works in three steps, and each step needs the one before it.

1. make_plan looks and writes a numbered list. It changes nothing.
2. make_draft turns one item into a draft invoice. It needs my yes.
3. send emails one draft. It needs a second yes.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from .books import (DONE_HINT, Invoice, UnclearResult, email_for, invoices_for,
                    job_done, looks_paid)


class NeedsYes(Exception):
    """There is no unused yes for this exact step and item."""


@dataclass(frozen=True)
class Rules:
    cutoff: datetime  # older work was settled before the agent existed
    limit: int = 5  # more than this at once means something is off
    bulk_count: int = 3  # this many changes close together is a bulk edit
    bulk_window: timedelta = timedelta(minutes=2)


@dataclass(frozen=True)
class Item:
    kind: str  # deposit or final
    estimate: str
    customer: str
    amount: Decimal
    address: str


@dataclass
class Plan:
    status: str  # ready, held or nothing
    items: list = field(default_factory=list)
    ask: list = field(default_factory=list)  # things only I can answer
    reason: str = ""


class Approvals:
    """Every yes I gave. One yes covers one step on one item, one time.

    The amount and the address are part of the item. If either one changes,
    the old yes no longer matches and the agent has to ask again.
    """

    def __init__(self):
        self._open = []

    def give(self, step, item):
        self._open.append((step, item))

    def use(self, step, item):
        if (step, item) not in self._open:
            raise NeedsYes(f"no yes to {step} the {item.kind} for estimate {item.estimate}")
        self._open.remove((step, item))


def halves(amount):
    """Split an amount so that both halves always add up to it exactly."""
    deposit = (amount / 2).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return deposit, amount - deposit


def split_estimate(estimate):
    """Return the deposit and the final amount, halved line by line."""
    pairs = [halves(amount) for _, amount in estimate.lines]
    return sum(p[0] for p in pairs), sum(p[1] for p in pairs)


def bulk_edit(estimates, rules):
    """Find a group of estimates that all changed within a moment of each other."""
    ordered = sorted(estimates, key=lambda e: e.changed_at)
    for i, first in enumerate(ordered):
        group = [e for e in ordered[i:] if e.changed_at - first.changed_at <= rules.bulk_window]
        if len(group) >= rules.bulk_count:
            return group
    return []


def make_plan(books, rules):
    """Look for work and list it. This never writes anything."""
    estimates, invoices = books.read("estimates"), books.read("invoices")

    # Deposits. Duplicates come out first, so old work cannot use up the limit.
    new = [
        e for e in estimates
        if e.status == "accepted" and e.changed_at > rules.cutoff and not invoices_for(invoices, e)
    ]
    group = bulk_edit(new, rules)
    names = ", ".join(e.number for e in new)
    if len(new) > rules.limit:
        return Plan("held", reason=f"{len(new)} estimates qualify and the limit is {rules.limit}. "
                                   f"Nothing was made. Check {names}.")
    if group:
        return Plan("held", reason=f"{len(group)} estimates changed at almost the same time, which "
                                   f"looks like a bulk edit. Nothing was made. Check {names}.")

    items, ask = [], []
    for e in new:
        if looks_paid(invoices, e):
            ask.append(f"Estimate {e.number} may already be paid under an older invoice.")
        elif e.written_on < rules.cutoff.date():
            ask.append(f"Estimate {e.number} was written before the cutoff. Is it new work?")
        elif e.total <= 0:
            ask.append(f"Estimate {e.number} has no amount to bill.")
        else:
            items.append(Item("deposit", e.number, e.customer, split_estimate(e)[0],
                              email_for(books, e.customer)))

    # Final invoices, for jobs that the owner marked done.
    for e in estimates:
        billed = {i.kind: i for i in invoices_for(invoices, e)}
        deposit = billed.get("deposit")
        if not deposit or "final" in billed:
            continue
        state, left = job_done(deposit.note), e.total - deposit.amount
        if state == "unsure":
            ask.append(f"The note on invoice {deposit.number} is unclear. Is the job done?")
        elif state == "yes" and left <= 0:
            ask.append(f"Estimate {e.number} has nothing left to bill. Did its price change?")
        elif state == "yes":
            # Bill what is left, so the two invoices always match the estimate.
            items.append(Item("final", e.number, e.customer, left, email_for(books, e.customer)))
    return Plan("ready" if items or ask else "nothing", items, ask)


def next_number(invoices):
    """One more than the highest plain number. Odd numbers like SNOW-9 are ignored."""
    plain = [int(i.number) for i in invoices if i.number.isascii() and i.number.isdigit()]
    return str(max(plain, default=2000) + 1)


def make_draft(books, rules, item, approvals, today):
    """Write one draft invoice after a yes. It is not sent."""
    approvals.use("draft", item)
    # Look again right before writing, because the books may have changed since my yes.
    if item not in make_plan(books, rules).items:
        return "stopped", f"Estimate {item.estimate} changed since you said yes. Nothing was made."
    number = next_number(books.read("invoices"))
    note = f"Estimate #{item.estimate}."
    if item.kind == "deposit":
        note += " " + DONE_HINT
    invoice = Invoice(number, item.customer, item.amount, item.kind, item.estimate, note, today)
    try:
        books.add_invoice(invoice)
    except UnclearResult:
        # Never try again here. The next plan will see the invoice if it was made.
        return "unclear", f"Invoice {number} may or may not exist. Check before doing anything."
    return "drafted", number


def send(books, item, number, approvals, today):
    """Email one draft after its own yes, only to the address on file."""
    approvals.use("send", item)
    invoice = next((i for i in books.read("invoices") if i.number == number), None)
    if invoice is None or (invoice.estimate, invoice.amount) != (item.estimate, item.amount):
        return "stopped", f"Invoice {number} does not match what you said yes to."
    if invoice.emailed_on:
        return "stopped", f"Invoice {number} was already sent."
    address = email_for(books, item.customer)
    if not address:
        return "stopped", f"There is no email address on file for {item.customer}."
    if address != item.address:
        return "stopped", f"The address for {item.customer} changed since you said yes."
    try:
        books.send_invoice(number, address, today)
    except UnclearResult:
        return "unclear", f"Invoice {number} may have gone out. Check before doing anything."
    return "sent", f"Invoice {number} went to {address}."
