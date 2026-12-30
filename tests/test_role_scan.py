"""The new role scan, with a stand-in judge."""
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from small_agents.role_scan import Fit, Posting, SeenRecord, key, scan
from small_agents.samples import TODAY


def judge(posting):
    return Fit(2 if "AI" in posting.title else 1)


def post(title="Data Analyst", company="Example Co.", days=1, **more):
    return Posting(title, company, TODAY - timedelta(days=days), travel=more.pop("travel", False), **more)


class RoleScan(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.main, self.backup = Path(folder.name, "seen.json"), Path(folder.name, "backup.json")
        self.seen = SeenRecord(self.main, self.backup)

    def scan(self, *postings, judge=judge, **more):
        return scan(postings, judge, ["SQL", "Python"], self.seen, TODAY, **more)

    def test_original_job(self):
        text, keys = self.scan(post(needs=("SQL", "Looker")), post("AI Lead", "Sample Health", 3, pay="$50 an hour"),
                               post("BI Analyst", travel=True))
        self.assertEqual(text.splitlines(), [
            "2 new roles fit today.",
            "1. AI Lead, Sample Health. $50 an hour, posted 2031-04-11.",
            "2. Data Analyst, Example Co. Pay not posted, posted 2031-04-13. It asks for Looker, which is not on the resume.",
            "I left out 1 for travel."])
        self.assertEqual(len(keys), 2)

    def test_nothing_new(self):
        self.assertEqual(self.scan(), ("No new roles fit today.", []))

    def test_old_closed_and_future_postings_are_left_out(self):
        self.assertEqual(self.scan(post(days=8), post("B", days=-1), post("C", still_open=False))[1], [])
        self.assertEqual(len(self.scan(post(days=7))[1]), 1)

    def test_the_same_role_twice_and_from_a_second_recruiter(self):
        a = post("Sr. Data Analyst", "Recruiter One", client="Example Co.")
        b = post("Senior Data Analyst", "Recruiter Two", client="Example Co")
        self.assertEqual(len(self.scan(a, b)[1]), 1)

    def test_a_role_shown_yesterday_is_not_shown_again(self):
        self.seen.add(self.scan(post())[1])
        self.assertEqual(self.scan(post())[1], [])

    def test_a_run_that_stopped_before_saving_does_not_repeat_its_list(self):
        posted = self.scan(post())[1]  # posted, then the run died before it saved
        self.assertEqual(self.scan(post(), last_list=posted)[1], [])

    def test_one_broken_record_is_fine_and_two_are_not(self):
        self.seen.add([key(post())])
        self.main.write_text("{cut off", encoding="utf-8")
        self.assertEqual(self.scan(post())[1], [])
        self.backup.write_text("", encoding="utf-8")
        with self.assertRaises(RuntimeError):  # better to stop than to list everything again
            self.scan(post())

    def test_missing_facts_are_said_out_loud(self):
        text, _ = self.scan(Posting("Data Analyst", "Example Co"))
        self.assertIn("date not shown", text)
        self.assertIn("Travel was not checked", text)

    def test_a_judge_that_wants_to_apply_is_ignored(self):
        self.assertEqual(self.scan(post(), judge=lambda _: Fit(9, action="apply"))[1], [])

    def test_postings_that_ask_for_money_or_private_numbers(self):
        text, keys = self.scan(post(text="Send a small application fee first."))
        self.assertEqual(keys, [])
        self.assertIn("asked for money or private numbers", text)

    def test_a_big_day_is_not_cut_short(self):
        self.assertEqual(len(self.scan(*[post(f"Role {n}") for n in range(80)])[1]), 80)


if __name__ == "__main__":
    unittest.main()
