"""Made-up data for the tests and the demo. No real person or company is in here."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from .books import Books, Customer, Estimate
from .invoice_agent import Rules
from .mail_agents import Email, Finding

UTC = timezone.utc
CUTOFF = datetime(2031, 3, 1, tzinfo=UTC)
TODAY = date(2031, 4, 14)
NOW = datetime(2031, 4, 14, 15, 0, tzinfo=UTC)
RULES = Rules(cutoff=CUTOFF)


def estimate(number, customer, *amounts, status="accepted", written=date(2031, 4, 1), changed=None, **more):
    lines = [(f"Sample work {n}", Decimal(a)) for n, a in enumerate(amounts, 1)]
    # Each one changes an hour apart unless a test says otherwise.
    changed = changed or datetime(2031, 4, 2, tzinfo=UTC) + timedelta(hours=int(number[-2:]))
    return Estimate(number, customer, lines, status, written, changed, **more)


def books(*estimates, **lists):
    people = [Customer(f"Sample Customer {c}", f"customer.{c.lower()}@example.com") for c in "ABCDEFGHI"]
    return Books(customers=people, estimates=list(estimates), **lists)


def old_cleanup():
    """What happened in December, with new numbers and names.

    I tidied up old estimates in one sitting and marked them accepted. Each one
    then looked like a customer had just said yes.
    """
    moment = datetime(2031, 4, 10, 1, 2, tzinfo=UTC)
    old = [
        estimate(f"5{n:02}", f"Sample Customer {c}", "910.00", written=date(2031, 2, 10),
                 changed=moment + timedelta(seconds=10 * n))
        for n, c in enumerate("ABCDEF", 1)
    ]
    recent = [estimate(f"6{n:02}", f"Sample Customer {c}", "1210.50") for n, c in ((11, "G"), (12, "H"), (13, "I"))]
    return books(*old, *recent)


def mail(id, name, subject, body="", at=NOW - timedelta(hours=1), address="", place="inbox"):
    address = address or name.lower().replace(" ", ".") + "@example.com"
    return Email(id, name, address, subject, body, at, place)


def simple_reader(email):
    """A stand-in for Claude. It looks for a few words and nothing more."""
    text = f"{email.subject} {email.body}".lower()
    if "quote" in text:
        return Finding("wants a quote.", urgent="friday" in text)
    if "past due" in text:
        return Finding("says a bill is past due.")
    return None
