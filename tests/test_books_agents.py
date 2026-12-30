"""The books review, the weekly job list and the waiting to send list."""
import unittest
from datetime import date, timedelta
from decimal import Decimal

from small_agents.books import DONE_HINT, ConnectionLost, Customer, Invoice, NotAllowed, Payment, ReadOnlyBooks
from small_agents.books_agents import Job, MailDraft, review_books, waiting_to_send, weekly_list
from small_agents.samples import NOW, TODAY, books, estimate, mail

A, B = "Sample Customer A", "Sample Customer B"
SINCE = NOW - timedelta(days=4)


def invoice(number, customer, amount, **more):
    return Invoice(number, customer, Decimal(amount), **more)


class ReadOnly(unittest.TestCase):
    def test_all_three_work_with_a_handle_that_cannot_write(self):
        b = books(estimate("310", A, "500"), invoices=[invoice("2001", B, "90")])
        look = ReadOnlyBooks(b)
        review_books(look, SINCE, TODAY)
        weekly_list(look, [], [], TODAY)
        waiting_to_send(look, [], TODAY, "example.org")
        for attempt in (look.add_invoice, look.send_invoice):
            with self.assertRaises(NotAllowed):
                attempt("anything")
        look.read("invoices")[0].amount = Decimal("0")  # changing the copy changes nothing
        self.assertEqual((b.invoices[0].amount, len(b.invoices), b.outbox), (Decimal("90"), 1, []))


class BooksReview(unittest.TestCase):
    def review(self, *estimates, since=SINCE, **lists):
        return review_books(ReadOnlyBooks(books(*estimates, **lists)), since, TODAY)

    def test_original_job(self):
        late = invoice("2041", A, "300", kind="deposit", due_on=TODAY - timedelta(days=7))
        extra = estimate("314", B, "900", status="pending")
        extra.lines.append(("Optional fence upgrade", Decimal("250")))
        report = self.review(estimate("310", B, "700"), extra, invoices=[late],
                             payments=[Payment(B, "1999", Decimal("50"), NOW)])
        self.assertIn("3 items need attention", report)
        self.assertIn("Overdue deposit invoice 2041", report)
        self.assertIn("310 was accepted and has no invoice", report)
        self.assertIn("314 may count an optional extra", report)
        self.assertIn("New payments since the last review, 1.", report)

    def test_a_clean_set_of_books(self):
        self.assertTrue(self.review().startswith("Nothing needs review."))

    def test_a_lost_connection_is_not_a_clean_report(self):
        b = books()
        b.connected = False
        with self.assertRaises(ConnectionLost):
            review_books(ReadOnlyBooks(b), SINCE, TODAY)

    def test_a_deposit_on_its_own_is_not_a_mismatch(self):
        half = invoice("2001", A, "350", kind="deposit", estimate="310")
        self.assertIn("Nothing needs review", self.review(estimate("310", A, "700"), invoices=[half]))
        wrong = invoice("2001", A, "900", estimate="310")
        self.assertIn("add up to $900.00", self.review(estimate("310", A, "700"), invoices=[wrong]))

    def test_cash_that_was_never_recorded(self):
        note = "Paid $1,200 cash on site."
        self.assertIn("never recorded", self.review(invoices=[invoice("2001", A, "2000", note=note)]))
        done = invoice("2001", A, "2000", note=note, paid=Decimal("1200"))
        self.assertIn("Nothing needs review", self.review(invoices=[done]))

    def test_due_today_is_not_late(self):
        self.assertIn("Total overdue is $0.00", self.review(invoices=[invoice("2001", A, "10", due_on=TODAY)]))

    def test_blank_numbers_and_the_same_customer_twice(self):
        report = self.review(invoices=[invoice("", A, "10")])
        self.assertIn("odd number, blank", report)
        b = books()
        b.customers = [Customer("Sam Sample", "s@example.com"), Customer("S. Sample", "S@example.com"),
                       Customer("No Email One"), Customer("No Email Two")]
        self.assertIn("1 item needs attention", review_books(b, SINCE, TODAY))

    def test_a_late_run_still_counts_every_payment(self):
        old = Payment(A, "1", Decimal("5"), NOW - timedelta(days=6))
        self.assertIn("review, 0.", self.review(payments=[old]))
        self.assertIn("review, 1.", self.review(payments=[old], since=NOW - timedelta(days=7)))

    def test_a_long_report_is_cut_to_25_lines_and_says_so(self):
        many = [invoice(f"X{n}", A, "10") for n in range(60)]
        report = self.review(invoices=many)
        self.assertLessEqual(len(report.splitlines()), 25)
        self.assertRegex(report, r"There are \d+ more")


class WeeklyJobList(unittest.TestCase):
    def page(self, b, inbox=(), jobs=(), last=""):
        return weekly_list(ReadOnlyBooks(b), jobs, inbox, TODAY, last)

    def test_original_job(self):
        sent = lambda n, c, days: estimate(n, c, "10", status="pending", emailed_on=TODAY - timedelta(days=days))
        b = books(sent("318", A, 10), sent("319", B, 2), sent("320", "Sample Customer C", 9),
                  estimate("321", A, "10", status="pending"))
        reply = mail("1", "Anyone", "Re. your estimate", address="Customer.C@example.com")
        page = self.page(b, [reply], [Job("Patio", "Set a start date.", True), Job("Wall", "Order stone.", False)])
        for line in ("4 things need us", "Patio. Set a start date.", "Wall. Nothing for us.", "318 for Sample Customer A. Follow up.",
                     "319 for Sample Customer B. Wait.", "320 for Sample Customer C. The customer wrote back", "321 for Sample Customer A. It was never sent."):
            self.assertIn(line, page)

    def test_an_empty_week(self):
        self.assertEqual(self.page(books()), "0 things need us this week.")

    def test_a_failed_refresh_keeps_last_week(self):
        b = books()
        b.connected = False
        page = self.page(b, last="2 things need us this week.")
        self.assertIn("was not refreshed", page)
        self.assertIn("2 things need us this week.", page)

    def test_an_old_email_is_not_a_reply(self):
        b = books(estimate("318", A, "10", status="pending", emailed_on=TODAY - timedelta(days=1)))
        old = mail("1", "Anyone", "Hi", address="customer.a@example.com", at=NOW - timedelta(days=30))
        self.assertIn("Wait.", self.page(b, [old]))


class WaitingToSend(unittest.TestCase):
    def listing(self, b, drafts=(), **more):
        return waiting_to_send(ReadOnlyBooks(b), drafts, TODAY, "example.org", **more)

    def test_original_job(self):
        b = books(estimate("319", A, "501"), estimate("325", "Nobody", "80", status="pending"),
                  invoices=[invoice("2050", B, "90", due_on=TODAY - timedelta(days=1))])
        text = self.listing(b, [MailDraft("lead@example.net", "Patio quote", TODAY),
                                MailDraft("me@example.org", "Note to self", TODAY),
                                MailDraft("old@example.net", "Old", TODAY - timedelta(days=15))])
        self.assertIn("4 things are waiting", text)
        self.assertIn("invoice 2050 with the due date set to today, $90.00", text)
        self.assertIn("deposit for estimate 319, $250.50", text)
        self.assertIn("lead@example.net, email draft", text)
        self.assertIn("4. Nobody, estimate 325, $80.00, no email address on file", text)

    def test_nothing_waiting(self):
        self.assertEqual(self.listing(books()), "Nothing is waiting to send.")

    def test_exceptions_stay_off_the_list(self):
        b = books(estimate("319", A, "500"), invoices=[invoice("2050", B, "90", estimate="400")])
        self.assertEqual(self.listing(b, leave_out={"319", "400"}), "Nothing is waiting to send.")

    def test_a_finished_job_is_listed_once(self):
        first = invoice("2050", A, "250", kind="deposit", estimate="319", note=DONE_HINT + " DONE", emailed_on=TODAY)
        b = books(estimate("319", A, "500"), invoices=[first])
        self.assertIn("final invoice for estimate 319, $250.00", self.listing(b))
        b.invoices.append(invoice("2051", A, "250", kind="final", estimate="319", emailed_on=TODAY))
        self.assertEqual(self.listing(b), "Nothing is waiting to send.")

    def test_work_that_looks_paid_needs_a_check_first(self):
        paid = invoice("1900", A, "500", emailed_on=date(2031, 1, 1), paid=Decimal("500"))
        text = self.listing(books(estimate("319", A, "500"), invoices=[paid]))
        self.assertIn("Needs something first", text)
        self.assertIn("may already be paid", text)


if __name__ == "__main__":
    unittest.main()
