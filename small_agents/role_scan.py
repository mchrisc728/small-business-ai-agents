"""The new role scan.

A judge decides how well a role fits. In real use the judge is Claude. The code
enforces the hard rules, which are dates, travel, repeats and never applying.
"""
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .books import count

ASKS_TOO_MUCH = re.compile(r"\b(application fee|pay (a|the) fee|wire|gift card|social security|bank account)\b", re.I)


@dataclass(frozen=True)
class Posting:
    title: str
    company: str
    posted_on: date = None
    still_open: bool = True
    travel: bool = None  # None means the page could not be read
    pay: str = ""
    needs: tuple = ()
    text: str = ""
    client: str = ""  # the real employer, when a recruiter posted it


def key(posting):
    """The same role from a second recruiter gets the same key."""
    words = re.findall(r"[a-z0-9]+", f"{posting.title} {posting.client or posting.company}".lower())
    return " ".join("senior" if w == "sr" else w for w in words)


class SeenRecord:
    """Roles already shown. It lives in two files, because one failed to open once."""

    def __init__(self, main, backup):
        self.paths = [Path(main), Path(backup)]

    def read(self):
        """Return every role in either file. Fail if a file exists and none can be read."""
        found, good, broken = set(), 0, 0
        for path in self.paths:
            try:
                found |= set(json.loads(path.read_text(encoding="utf-8")))
                good += 1
            except FileNotFoundError:
                continue  # nothing was saved here yet
            except (OSError, ValueError):
                broken += 1
        if broken and not good:
            raise RuntimeError("the record of roles already shown could not be read")
        return found

    def add(self, keys):
        """Save to every file that works. Fail only if none does."""
        text, saved = json.dumps(sorted(self.read() | set(keys)), indent=1), 0
        for path in self.paths:
            try:
                path.write_text(text, encoding="utf-8")
                saved += 1
            except OSError:
                continue
        if not saved:
            raise RuntimeError("the record of roles already shown could not be saved")


@dataclass(frozen=True)
class Fit:
    """What the judge says about one posting. The only allowed action is list."""
    score: int  # higher goes first
    action: str = "list"


def scan(postings, judge, skills, seen, today, last_list=()):
    """Return the list to post and the keys to save after it is posted.

    Pass in the keys from the last list too. If a run posted its list and then
    stopped before saving, that list is the only record of what was shown.
    """
    shown = set(seen.read()) | set(last_list)
    have = {s.lower() for s in skills}
    picked, travel, unsafe = [], 0, 0
    for p in postings:
        if key(p) in shown or not p.still_open:
            continue
        if p.posted_on and not timedelta(0) <= today - p.posted_on <= timedelta(days=7):
            continue
        shown.add(key(p))
        if ASKS_TOO_MUCH.search(p.text):
            unsafe += 1
            continue
        if p.travel:
            travel += 1
            continue
        fit = judge(p)
        if fit is None or fit.action != "list":
            continue  # a judge that wants to apply or email gets ignored
        catches = [f"It asks for {n}, which is not on the resume." for n in p.needs if n.lower() not in have]
        if p.travel is None:
            catches.append("Travel was not checked.")
        picked.append((-fit.score, -(p.posted_on or date.min).toordinal(), p, catches))
    picked.sort(key=lambda row: row[:2])

    if not picked:
        lines = ["No new roles fit today."]
    else:
        lines = [count(len(picked), "new role fits", "new roles fit") + " today."]
    for n, (_, _, p, catches) in enumerate(picked, 1):
        posted = f"posted {p.posted_on.isoformat()}" if p.posted_on else "date not shown"
        lines.append(" ".join([f"{n}. {p.title}, {p.company.rstrip('.')}. {p.pay or 'Pay not posted'}, {posted}."] + catches))
    if travel:
        lines.append(f"I left out {travel} for travel.")
    if unsafe:
        lines.append(f"I left out {unsafe} that asked for money or private numbers.")
    return "\n".join(lines), [key(p) for _, _, p, _ in picked]
