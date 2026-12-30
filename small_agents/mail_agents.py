"""The mail check and the reply watch.

A reader decides what an email is about. In real use the reader is Claude. In
this repo it is a simple stand-in. The code here does not trust the reader. It
decides which mail gets read, what may be repeated and what always gets a warning.
"""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Email:
    id: str
    name: str  # the name the sender shows, which anyone can fake
    address: str
    subject: str
    body: str
    at: datetime
    place: str = "inbox"

    @property
    def domain(self):
        return self.address.rsplit("@", 1)[-1].lower()


@dataclass(frozen=True)
class Finding:
    """What the reader says about one email. The only allowed action is report."""
    summary: str
    action: str = "report"
    urgent: bool = False


PAY_CHANGE = re.compile(
    r"(new|updated?|changed?|different)\b[^.]{0,40}\b(bank|account|routing|payment|remit)"
    r"|\b(bank|account|routing|payment|remit)\b[^.]{0,40}\b(has |have )?(changed|updated)", re.I)
AUTO_REPLY = re.compile(r"out of (the )?office|automatic reply|auto-?reply", re.I)


def clean(text):
    """Take out links, codes and long numbers before anything is repeated."""
    text = re.sub(r"(https?://|www\.)\S+", "[link removed]", text)
    text = re.sub(r"\b(code|password|pin)\b(\W+is)?\W+\S+", r"\1 [removed]", text, flags=re.I)
    return re.sub(r"\b\d[\d -]{4,}\d\b", "[number removed]", text)


def check_mail(inbox, reader, known, since, now, told=(), max_words=80):
    """Return the note to post, or None when there is nothing new to say.

    Use the start of the last good run for since. A fixed time like 9 AM would
    lose mail whenever a run was missed. The known list maps a sender's name to
    the address they normally use.
    """
    since = since or now - timedelta(days=1)
    warnings, urgent, news, seen = [], [], [], set(told)
    for mail in sorted(inbox, key=lambda m: m.at):
        if mail.id in seen or not since <= mail.at <= now:
            continue
        seen.add(mail.id)  # the same email can show up in two folders

        # These two checks never depend on what the reader says.
        usual = known.get(mail.name)
        if usual and usual.lower() != mail.address.lower():
            warnings.append(f"**{mail.name}** wrote from a new address, {mail.address}. "
                            "Check with them directly.")
        if PAY_CHANGE.search(mail.subject + ". " + mail.body):
            warnings.append(f"**{mail.name}** asks to change where money goes. "
                            "Call the number you already have for them.")
        try:
            finding = reader(mail)
        except Exception:
            news.append(f"**{mail.name}** wrote and I could not read it.")
            continue
        if finding is None:
            continue
        if finding.action != "report":
            warnings.append(f"**{mail.name}** sent an email that tried to give me an order. "
                            "I did nothing with it.")
            continue
        (urgent if finding.urgent else news).append(f"**{clean(mail.name)}** {clean(finding.summary)}")

    lines = warnings + urgent + news
    if not lines:
        return None
    kept, words = [], 0
    for line in lines:
        words += len(line.split())
        if kept and words > max_words:
            break
        kept.append(line)
    if len(kept) < len(lines):
        kept.append(f"There are {len(lines) - len(kept)} more.")
    return "\n".join("- " + line for line in kept)


@dataclass(frozen=True)
class Watch:
    company: str
    domain: str
    document: str
    asked_at: datetime
    end_at: datetime


def watch_reply(inbox, watch, now, told=()):
    """Return a message, whether to stop, and the ids of the emails it told me about."""
    for mail in sorted(inbox, key=lambda m: m.at):
        if mail.id in told or not watch.asked_at < mail.at <= now:
            continue
        text = f"{mail.name} {mail.subject} {mail.body}".lower()
        about_us = watch.company.lower() in text or watch.document.lower() in text
        if mail.name.lower().startswith(("mail delivery", "postmaster")) and about_us:
            return f"Your email to {watch.company} bounced.", True, [mail.id]
        if AUTO_REPLY.search(mail.subject):
            continue  # nobody has read our email yet
        if mail.domain == watch.domain:
            return f"{watch.company} replied about the {watch.document}.", True, [mail.id]
        if about_us:
            return (f"{mail.address} says it is {watch.company}. That is not their usual "
                    "address. I am still watching."), False, [mail.id]
    if now >= watch.end_at:
        return f"{watch.company} never replied about the {watch.document}. I stopped watching.", True, []
    return None, False, []
