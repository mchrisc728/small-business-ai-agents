"""Keeps a record of every run and tells me when one is missing.

Each run writes one line when it starts and one line when it ends. A quiet run
still writes both lines. That is how a quiet run looks different from a dead one.
"""
import json
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

EVERY_DAY = (0, 1, 2, 3, 4, 5, 6)  # Monday is 0


@dataclass
class Run:
    agent: str
    started: datetime
    ended: datetime = None
    result: str = ""  # ok or failed
    note: str = ""


@dataclass(frozen=True)
class Schedule:
    agent: str
    times: tuple
    days: tuple = EVERY_DAY
    zone: str = "America/New_York"
    grace: timedelta = timedelta(minutes=45)

    def last_due(self, now):
        """The newest start time whose grace period is over.

        Times are kept on the local clock, so 9 AM stays 9 AM when clocks change.
        """
        local = now.astimezone(ZoneInfo(self.zone))
        due = []
        for back in range(8):
            day = local.date() - timedelta(days=back)
            if day.weekday() in self.days:
                due += [datetime.combine(day, t, ZoneInfo(self.zone)).astimezone(timezone.utc)
                        for t in self.times]
        return max((d for d in due if d + self.grace <= now), default=None)


class RunLog:
    def __init__(self, path):
        self.path = Path(path)

    def _write(self, **line):
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")

    def runs(self):
        found = {}
        if not self.path.exists():
            return []
        for text in self.path.read_text(encoding="utf-8").splitlines():
            try:
                line = json.loads(text)
                key, at = line["run"], datetime.fromisoformat(line["at"])
                if line["event"] == "start":
                    found[key] = Run(line["agent"], at)
                elif key in found:
                    found[key].ended, found[key].result = at, line["event"]
                    found[key].note = line.get("note", "")
            except (ValueError, KeyError, TypeError):
                continue  # a line cut short by a crash is not a finished run
        return sorted(found.values(), key=lambda r: r.started)

    def last_finished(self, agent):
        """When the newest good run started. The next run reads everything since then."""
        good = [r.started for r in self.runs() if r.agent == agent and r.result == "ok"]
        return max(good, default=None)

    @contextmanager
    def run(self, agent, clock):
        """Wrap one run. Any error is written down and then passed on."""
        start = clock()
        key = f"{agent} {start.isoformat()}"
        self._write(run=key, agent=agent, event="start", at=start.isoformat())
        try:
            yield start
        except Exception as error:
            self._write(run=key, event="failed", at=clock().isoformat(), note=str(error))
            raise
        self._write(run=key, event="ok", at=clock().isoformat())


def missed_runs(schedules, log, now, told=()):
    """Return one alert for each agent whose newest due run did not finish well.

    Only the newest due run counts. If a later run caught up, there is nothing to
    say. Pass in the alerts you already told me and they will not repeat.
    """
    runs, alerts = log.runs(), []
    for plan in schedules:
        due = plan.last_due(now)
        if due is None:
            continue
        # A run can start a few minutes early. A late one still counts.
        mine = [r for r in runs if r.agent == plan.agent and r.started >= due - timedelta(minutes=10)]
        when = due.astimezone(ZoneInfo(plan.zone)).strftime("%a %b %d at %I.%M %p").replace(" 0", " ")
        if any(r.result == "ok" for r in mine):
            continue
        if not mine:
            alert = f"{plan.agent} did not start. It was due {when}."
        elif mine[-1].result == "failed":
            alert = f"{plan.agent} failed. It was due {when}. The reason was that {mine[-1].note}."
        elif now - mine[-1].started >= plan.grace:
            alert = f"{plan.agent} started and never finished. It was due {when}."
        else:
            continue  # still working
        if alert not in told:
            alerts.append(alert)
    return alerts
