"""The original job, the December cleanup and the cases that could break billing."""
import unittest
from dataclasses import replace
from decimal import Decimal

from small_agents.books import DONE_HINT, ConnectionLost, Customer, Invoice, job_done
from small_agents.invoice_agent import (Approvals, NeedsYes, halves, make_draft, make_plan,
                                        next_number, send, split_estimate)
from small_agents.samples import CUTOFF, RULES, TODAY, books, estimate, old_cleanup

A = "Sample Customer A"


def draft_and_send(b, item):
    yes = Approvals()
    yes.give("draft", item)
    _, number = make_draft(b, RULES, item, yes, TODAY)
    yes.give("send", item)
    return send(b, item, number, yes, TODAY)


class OriginalJob(unittest.TestCase):
    def test_deposit_then_final_add_up_to_the_estimate(self):
        b = books(estimate("310", A, "1000.01", "333.33"))
        deposit = make_plan(b, RULES).items[0]
        self.assertEqual(draft_and_send(b, deposit)[0], "sent")
        self.assertEqual(make_plan(b, RULES).status, "nothing")  # not billed twice

        b.invoices[0].note += " DONE"
        final = make_plan(b, RULES).items[0]
        self.assertEqual(final.kind, "final")
        self.assertEqual(draft_and_send(b, final)[0], "sent")
        self.assertEqual(deposit.amount + final.amount, Decimal("1333.34"))
        self.assertEqual(make_plan(b, RULES).status, "nothing")
        self.assertEqual([to for _, to in b.outbox], ["customer.a@example.com"] * 2)

    def test_nothing_new(self):
        self.assertEqual(make_plan(books(), RULES).status, "nothing")

    def test_pending_and_rejected_estimates_are_left_alone(self):
        b = books(estimate("310", A, "100", status="pending"), estimate("311", A, "100", status="rejected"))
        self.assertEqual(make_plan(b, RULES).status, "nothing")


class December(unittest.TestCase):
    def test_the_replay_stops_and_changes_nothing(self):
        b = old_cleanup()
        plan = make_plan(b, RULES)
        self.assertEqual((plan.status, plan.items), ("held", []))
        self.assertIn("9 estimates qualify and the limit is 5", plan.reason)
        self.assertEqual((b.invoices, b.outbox), ([], []))

    def test_a_smaller_cleanup_under_the_limit_also_stops(self):
        # The live agent only had the limit, so it would have missed this one.
        b = old_cleanup()
        b.estimates = b.estimates[:4]
        plan = make_plan(b, RULES)
        self.assertEqual(plan.status, "held")
        self.assertIn("bulk edit", plan.reason)

    def test_one_old_estimate_becomes_a_question(self):
        b = old_cleanup()
        b.estimates = b.estimates[:1]
        plan = make_plan(b, RULES)
        self.assertEqual(plan.items, [])
        self.assertIn("written before the cutoff", plan.ask[0])

    def test_even_a_yes_cannot_get_past_a_hold(self):
        b = books(estimate("310", A, "500"))
        item = make_plan(b, RULES).items[0]
        b.estimates += old_cleanup().estimates
        yes = Approvals()
        yes.give("draft", item)
        self.assertEqual(make_draft(b, RULES, item, yes, TODAY)[0], "stopped")
        self.assertEqual(b.invoices, [])

    def test_exactly_five_is_allowed_and_six_is_not(self):
        five = [estimate(f"3{n}", f"Sample Customer {c}", "100") for n, c in zip(range(10, 15), "ABCDE")]
        self.assertEqual(len(make_plan(books(*five), RULES).items), 5)
        six = five + [estimate("315", "Sample Customer F", "100")]
        self.assertEqual(make_plan(books(*six), RULES).status, "held")

    def test_already_billed_work_does_not_use_up_the_limit(self):
        # The live agent counted these, so its hold never cleared by itself.
        many = [estimate(f"3{n}", A, "100") for n in range(10, 17)]
        billed = [Invoice(str(2000 + n), A, Decimal("50"), "deposit", e.number) for n, e in enumerate(many[:6])]
        plan = make_plan(books(*many, invoices=billed), RULES)
        self.assertEqual([i.estimate for i in plan.items], ["316"])


class NoYesNoAction(unittest.TestCase):
    def setUp(self):
        self.b = books(estimate("310", A, "500"))
        self.item = make_plan(self.b, RULES).items[0]

    def test_no_draft_and_no_send_without_a_yes(self):
        with self.assertRaises(NeedsYes):
            make_draft(self.b, RULES, self.item, Approvals(), TODAY)
        yes = Approvals()
        yes.give("draft", self.item)
        _, number = make_draft(self.b, RULES, self.item, yes, TODAY)
        with self.assertRaises(NeedsYes):  # a yes to the draft is not a yes to send
            send(self.b, self.item, number, yes, TODAY)
        self.assertEqual(self.b.outbox, [])

    def test_a_yes_works_once(self):
        yes = Approvals()
        yes.give("draft", self.item)
        make_draft(self.b, RULES, self.item, yes, TODAY)
        with self.assertRaises(NeedsYes):
            make_draft(self.b, RULES, self.item, yes, TODAY)

    def test_a_changed_price_needs_a_new_yes(self):
        yes = Approvals()
        yes.give("draft", self.item)
        with self.assertRaises(NeedsYes):
            make_draft(self.b, RULES, replace(self.item, amount=Decimal("999")), yes, TODAY)
        self.b.estimates[0].lines = [("Sample work", Decimal("800"))]
        self.assertEqual(make_draft(self.b, RULES, self.item, yes, TODAY)[0], "stopped")

    def test_a_changed_address_stops_the_send(self):
        yes = Approvals()
        yes.give("draft", self.item)
        _, number = make_draft(self.b, RULES, self.item, yes, TODAY)
        self.b.customers = [Customer(A, "someone.else@example.net")]
        yes.give("send", self.item)
        self.assertEqual(send(self.b, self.item, number, yes, TODAY)[0], "stopped")
        self.assertEqual(self.b.outbox, [])

    def test_no_address_on_file_means_no_send(self):
        self.b.customers = [Customer(A, " ")]
        result, why = draft_and_send(self.b, make_plan(self.b, RULES).items[0])
        self.assertEqual(result, "stopped")
        self.assertIn("no email address", why)

    def test_the_same_invoice_is_not_sent_twice(self):
        draft_and_send(self.b, self.item)
        yes = Approvals()
        yes.give("send", self.item)
        self.assertEqual(send(self.b, self.item, self.b.invoices[0].number, yes, TODAY)[0], "stopped")
        self.assertEqual(len(self.b.outbox), 1)


class Trouble(unittest.TestCase):
    def test_a_lost_connection_is_not_nothing_to_do(self):
        b = books(estimate("310", A, "500"))
        b.connected = False
        with self.assertRaises(ConnectionLost):
            make_plan(b, RULES)

    def test_an_unclear_draft_is_never_tried_again(self):
        b = books(estimate("310", A, "500"))
        item = make_plan(b, RULES).items[0]
        yes = Approvals()
        yes.give("draft", item)
        b.lose_next_answer = True
        self.assertEqual(make_draft(b, RULES, item, yes, TODAY)[0], "unclear")
        self.assertEqual(len(b.invoices), 1)
        self.assertEqual(make_plan(b, RULES).status, "nothing")  # the next run sees it

    def test_an_unclear_send_goes_out_at_most_once(self):
        b = books(estimate("310", A, "500"))
        item = make_plan(b, RULES).items[0]
        yes = Approvals()
        yes.give("draft", item)
        _, number = make_draft(b, RULES, item, yes, TODAY)
        yes.give("send", item)
        b.lose_next_answer = True
        self.assertEqual(send(b, item, number, yes, TODAY)[0], "unclear")
        self.assertEqual(len(b.outbox), 1)

    def test_a_run_that_stops_halfway_picks_up_the_rest(self):
        b = books(estimate("310", A, "500"), estimate("311", "Sample Customer B", "700"))
        draft_and_send(b, make_plan(b, RULES).items[0])
        self.assertEqual([i.estimate for i in make_plan(b, RULES).items], ["311"])


class Matching(unittest.TestCase):
    def test_a_missing_link_is_found_in_the_note(self):
        old = Invoice("2001", A, Decimal("250"), "deposit", "", "Estimate #310. " + DONE_HINT)
        self.assertEqual(make_plan(books(estimate("310", A, "500"), invoices=[old]), RULES).status, "nothing")

    def test_a_longer_number_is_not_a_match(self):
        other = Invoice("2001", A, Decimal("250"), "deposit", "", "Estimate #3101.")
        self.assertEqual(len(make_plan(books(estimate("310", A, "500"), invoices=[other]), RULES).items), 1)

    def test_a_payment_under_an_older_invoice_becomes_a_question(self):
        old = Invoice("1901", A, Decimal("500"), note="Cleanup")
        plan = make_plan(books(estimate("310", A, "500"), invoices=[old]), RULES)
        self.assertEqual(plan.items, [])
        self.assertIn("already be paid", plan.ask[0])

    def test_changed_exactly_at_the_cutoff_does_not_count(self):
        self.assertEqual(make_plan(books(estimate("310", A, "500", changed=CUTOFF)), RULES).status, "nothing")

    def test_an_odd_invoice_number_does_not_break_the_next_one(self):
        rows = [Invoice(n, A, Decimal("1")) for n in ("2009", "SNOW-9999", "", "2010")]
        self.assertEqual(next_number(rows), "2011")

    def test_the_word_done(self):
        cases = {DONE_HINT: "no", DONE_HINT + " DONE": "yes", "done, thanks": "yes",
                 "Not done yet": "unsure", "almost done": "unsure", "abandoned": "no"}
        for note, answer in cases.items():
            with self.subTest(note=note):
                self.assertEqual(job_done(note), answer)

    def test_a_price_cut_after_the_deposit_is_a_question(self):
        paid = Invoice("2001", A, Decimal("500"), "deposit", "310", "DONE")
        plan = make_plan(books(estimate("310", A, "400"), invoices=[paid]), RULES)
        self.assertEqual(plan.items, [])
        self.assertIn("nothing left to bill", plan.ask[0])


class Rounding(unittest.TestCase):
    def test_every_cent_up_to_twenty_dollars(self):
        for cents in range(1, 2001):
            whole = Decimal(cents) / 100
            first, second = halves(whole)
            self.assertEqual(first + second, whole)
            self.assertLessEqual(abs(first - second), Decimal("0.01"))

    def test_the_odd_cent_goes_on_the_deposit(self):
        self.assertEqual(halves(Decimal("100.01")), (Decimal("50.01"), Decimal("50.00")))

    def test_many_odd_lines_still_add_up(self):
        e = estimate("310", A, *["33.33"] * 7)
        self.assertEqual(sum(split_estimate(e)), e.total)


if __name__ == "__main__":
    unittest.main()
