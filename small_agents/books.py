"""A made-up accounting system that lives in memory.

It stands in for QuickBooks so the agents can run with no account. Tests can
also tell it to lose its connection or give an unclear answer.
"""
import copy
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

DONE_HINT = "Type DONE here when the job is finished."


class ConnectionLost(Exception):
    """The system could not be reached, so nothing is known."""


class UnclearResult(Exception):
    """The request went out but no answer came back. It may have worked."""


class NotAllowed(Exception):
    """An agent tried to do something it has no right to do."""


@dataclass(frozen=True)
class Customer:
    name: str
    email: str = ""


@dataclass
class Estimate:
    number: str
    customer: str
    lines: list  # pairs of description and amount
    status: str = "pending"  # pending, accepted or rejected
    written_on: date = None
    changed_at: datetime = None
    emailed_on: date = None

    @property
    def total(self):
        return sum((amount for _, amount in self.lines), Decimal("0"))


@dataclass
class Invoice:
    number: str
    customer: str
    amount: Decimal
    kind: str = "other"  # deposit, final or other
    estimate: str = ""  # the link to an estimate, which is not always kept
    note: str = ""
    due_on: date = None
    emailed_on: date = None
    paid: Decimal = Decimal("0")

    @property
    def owed(self):
        return self.amount - self.paid


@dataclass(frozen=True)
class Payment:
    customer: str
    invoice: str
    amount: Decimal
    recorded_at: datetime


@dataclass
class Books:
    customers: list = field(default_factory=list)
    estimates: list = field(default_factory=list)
    invoices: list = field(default_factory=list)
    payments: list = field(default_factory=list)
    outbox: list = field(default_factory=list)  # pairs of invoice number and address
    connected: bool = True
    lose_next_answer: bool = False  # the next write works but its answer is lost

    def read(self, what):
        """Return a copy of one list. Fail loudly when the connection is gone.

        It is a full copy, so changing what was read never changes the books.
        """
        if not self.connected:
            raise ConnectionLost("the books could not be reached")
        return copy.deepcopy(getattr(self, what))

    def add_invoice(self, invoice):
        if not self.connected:
            raise ConnectionLost("the books could not be reached")
        self.invoices.append(invoice)
        self._answer()

    def send_invoice(self, number, address, today):
        if not self.connected:
            raise ConnectionLost("the books could not be reached")
        next(i for i in self.invoices if i.number == number).emailed_on = today
        self.outbox.append((number, address))
        self._answer()

    def _answer(self):
        if self.lose_next_answer:
            self.lose_next_answer = False
            raise UnclearResult("the request went out but no answer came back")


class ReadOnlyBooks:
    """The only handle that the reporting agents get. It can look and nothing else."""

    def __init__(self, books):
        self._read = books.read

    def read(self, what):
        return self._read(what)

    def add_invoice(self, *_):
        raise NotAllowed("this agent can only read")

    def send_invoice(self, *_):
        raise NotAllowed("this agent can only read")


def count(n, one, many):
    """Write 1 item or 2 items."""
    return f"{n} {one if n == 1 else many}"


def email_for(books, customer):
    for person in books.read("customers"):
        if person.name == customer:
            return person.email.strip()
    return ""


def names_estimate(note, number):
    """True when a note names this estimate. Estimate 31 is not estimate 310."""
    return bool(re.search(rf"\bestimate\s*#?\s*{re.escape(number)}(?![\w-])", note, re.I))


def invoices_for(invoices, estimate):
    """Find invoices for an estimate by link, and also by the note.

    The link alone is not enough, because the real system does not always keep it.
    """
    return [
        i for i in invoices
        if i.estimate == estimate.number
        or (i.customer == estimate.customer and names_estimate(i.note, estimate.number))
    ]


def looks_paid(invoices, estimate):
    """An older invoice for the same customer and amount that never names the estimate."""
    return [
        i for i in invoices
        if i.customer == estimate.customer and i.kind == "other" and not i.estimate
        and i.amount == estimate.total
    ]


def job_done(note):
    """Read the owner's note. Return yes, no or unsure.

    The hint that asks for the word DONE does not count as the word itself.
    """
    words = note.replace(DONE_HINT, " ")
    if not re.search(r"\bdone\b", words, re.I):
        return "no"
    if re.search(r"\b(not|isn't|never|almost|nearly|half|until|when)\b[^.]*\bdone\b", words, re.I):
        return "unsure"
    return "yes"
