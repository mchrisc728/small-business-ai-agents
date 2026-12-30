"""The missed run check."""
import tempfile
import unittest
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

from small_agents.books import ConnectionLost
from small_agents.run_log import RunLog, Schedule, missed_runs

UTC = timezone.utc
MAIL = Schedule("Mail check", (time(9), time(14), time(18)))
BOOKS = Schedule("Books review", (time(12),), days=(0, 3))


def local(day, hour, minute=0):
    """A time in April 2031, when New York is four hours behind UTC. The 14th is a Monday."""
    return datetime(2031, 4, day, hour, minute, tzinfo=UTC) + timedelta(hours=4)


class MissedRuns(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = RunLog(Path(folder.name, "runs.jsonl"))

    def good_run(self, agent, at):
        with self.log.run(agent, lambda: at):
            pass

    def check(self, now, *plans, **more):
        return missed_runs(plans or (MAIL,), self.log, now, **more)

    def test_a_quiet_healthy_run_says_nothing(self):
        self.good_run("Mail check", local(14, 9, 5))
        self.assertEqual(self.check(local(14, 10)), [])

    def test_a_run_that_never_started(self):
        self.assertEqual(self.check(local(14, 10)), ["Mail check did not start. It was due Mon Apr 14 at 9.00 AM."])

    def test_a_run_that_failed_says_why(self):
        with self.assertRaises(ConnectionLost):
            with self.log.run("Mail check", lambda: local(14, 9)):
                raise ConnectionLost("the inbox could not be reached")
        self.assertIn("failed", self.check(local(14, 10))[0])
        self.assertIn("the inbox could not be reached", self.check(local(14, 10))[0])

    def test_a_run_that_never_finished(self):
        self.log._write(run="x", agent="Mail check", event="start", at=local(14, 9).isoformat())
        self.assertEqual(self.check(local(14, 9, 40)), [])  # still inside its grace period
        self.assertIn("never finished", self.check(local(14, 10))[0])

    def test_a_line_cut_off_by_a_crash_is_not_a_finish(self):
        self.good_run("Mail check", local(14, 9))
        text = self.log.path.read_text()
        self.log.path.write_text(text[:-20])
        self.assertIn("never finished", self.check(local(14, 10))[0])

    def test_a_late_run_that_caught_up_clears_the_alert(self):
        self.assertEqual(len(self.check(local(14, 10))), 1)
        self.good_run("Mail check", local(14, 11))
        self.assertEqual(self.check(local(14, 12)), [])

    def test_a_failure_followed_by_a_good_retry(self):
        with self.assertRaises(ValueError):
            with self.log.run("Mail check", lambda: local(14, 9)):
                raise ValueError("slow start")
        self.good_run("Mail check", local(14, 9, 20))
        self.assertEqual(self.check(local(14, 10)), [])

    def test_yesterdays_run_does_not_cover_today(self):
        self.good_run("Mail check", local(13, 18))
        self.assertEqual(len(self.check(local(14, 10))), 1)

    def test_a_week_off_gives_one_alert_for_each_agent(self):
        self.assertEqual(len(self.check(local(21, 13), MAIL, BOOKS)), 2)

    def test_the_same_alert_is_not_repeated(self):
        first = self.check(local(14, 10))
        self.assertEqual(self.check(local(14, 11), told=first), [])

    def test_days_off_do_not_count(self):
        self.good_run("Books review", local(14, 12))
        self.assertEqual(self.check(local(16, 23), BOOKS), [])  # Wednesday
        self.assertEqual(len(self.check(local(17, 13), BOOKS)), 1)  # Thursday

    def test_nine_stays_nine_when_the_clocks_change(self):
        # Clocks go forward on March 9, 2031 and back on November 2, 2031.
        for day, hour in ((datetime(2031, 3, 8), 14), (datetime(2031, 3, 9), 13),
                          (datetime(2031, 11, 1), 13), (datetime(2031, 11, 2), 14)):
            nine = day.replace(hour=hour, tzinfo=UTC)
            with self.subTest(day=day):
                self.assertEqual(Schedule("x", (time(9),)).last_due(nine + timedelta(hours=1)), nine)

    def test_the_next_run_reads_from_the_last_good_one(self):
        self.good_run("Mail check", local(13, 18))
        with self.assertRaises(ValueError):
            with self.log.run("Mail check", lambda: local(14, 9)):
                raise ValueError("no")
        self.assertEqual(self.log.last_finished("Mail check"), local(13, 18))
        self.assertIsNone(self.log.last_finished("Books review"))


if __name__ == "__main__":
    unittest.main()
