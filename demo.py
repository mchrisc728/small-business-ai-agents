"""Shows the agents at work on made-up data. Nothing leaves your computer.

Run it with python demo.py
"""
import tempfile
from datetime import timedelta
from pathlib import Path

from small_agents.books import Invoice
from small_agents.invoice_agent import Approvals, NeedsYes, make_draft, make_plan, send
from small_agents.mail_agents import check_mail
from small_agents.run_log import EVERY_DAY, RunLog, Schedule, missed_runs
from small_agents.samples import NOW, RULES, TODAY, books, estimate, mail, old_cleanup, simple_reader


def title(text):
    print(f"\n{text}\n{'-' * len(text)}")


title("1. A normal day for the invoice agent")
b = books(estimate("310", "Sample Customer A", "1000.01"), estimate("311", "Sample Customer B", "640.00"))
plan = make_plan(b, RULES)
for n, item in enumerate(plan.items, 1):
    print(f"{n}. {item.customer}, {item.kind} for estimate {item.estimate}, ${item.amount}")

yes, first = Approvals(), plan.items[0]
try:
    make_draft(b, RULES, first, yes, TODAY)
except NeedsYes as stop:
    print(f"It tries to go ahead by itself. Stopped, {stop}.")
yes.give("draft", first)
_, number = make_draft(b, RULES, first, yes, TODAY)
print(f"I say yes to number 1. Invoice {number} is drafted. Emails sent so far, {len(b.outbox)}.")
yes.give("send", first)
print("I say yes to sending it.", send(b, first, number, yes, TODAY)[1])

title("2. The December cleanup, played again")
b = old_cleanup()
print(make_plan(b, RULES).reason)
print(f"Invoices made, {len(b.invoices)}. Emails sent, {len(b.outbox)}.")

title("3. A mail check with a trick in it")
inbox = [
    mail("1", "Sample HOA", "Quote for spring cleanup", "We need it by Friday."),
    mail("2", "Example Supply", "Invoice", "Our bank account has changed.", address="billing@examp1e.test"),
    mail("3", "Example Store", "Big sale this week"),
]
print(check_mail(inbox, simple_reader, {"Example Supply": "billing@example.com"}, None, NOW))

title("4. The missed run check")
due = NOW - timedelta(hours=2)
with tempfile.TemporaryDirectory() as folder:
    log = RunLog(Path(folder, "runs.jsonl"))
    plans = [Schedule(name, (due.time(),), EVERY_DAY, "UTC") for name in ("Mail check", "Books review", "Role scan")]
    with log.run("Mail check", lambda: due):
        pass  # it ran, found nothing and stayed quiet
    try:
        with log.run("Books review", lambda: due):
            raise ConnectionError("the books could not be reached")
    except ConnectionError:
        pass
    print("\n".join(missed_runs(plans, log, NOW)))
print()
