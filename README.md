# Small business AI agents

These are seven AI agents I set up in November and December 2026. The repo has their instructions, plus Python code and tests for the rules they follow. Most of them work for a landscaping and contracting company, where they watch the inbox, the books and the billing. Two of them work for me.

All but one of these agents only read, check and report. The invoice agent is the exception. It was built to send invoices to customers. It is on hold while I replace it, and what happened there is the most useful part of this repo. If you only read one file, read [the invoice agent](agents/5-invoice-agent.md).

## Try it

You need Python 3.11 or newer. There are no accounts or keys, and all the data is made up.

```
python demo.py
python -m unittest
```

On Windows, run `pip install -r requirements.txt` first. It adds the time zone data that Windows does not have.

The demo shows the invoice agent on a normal day, the December cleanup played again, a mail check with a trick in it and the missed run check.

## The agents

| Agent | When it runs | What it gives me | What it can change | Status on Dec 30, 2026 |
|---|---|---|---|---|
| [Mail check](agents/1-mail-check.md) | Three times a day | A short note, only when something matters | Nothing | Running |
| [Reply watch](agents/2-reply-watch.md) | Every hour on workdays | One note when a reply lands, then it stops | Nothing but its own schedule | Finished its jobs |
| [Books review](agents/3-books-review.md) | Monday and Thursday at noon | A list of billing problems to fix | Nothing | Ran in December, moving to the company's account |
| [Weekly job list](agents/4-weekly-job-list.md) | Sunday evening | Every open job and estimate with its next step | One shared page | Ran in December, moving to the company's account |
| [Invoice agent](agents/5-invoice-agent.md) | Every two hours on set workdays | Deposit and final invoices | Invoices and emails to customers | On hold, being replaced |
| [Waiting to send list](agents/6-waiting-to-send.md) | Every morning | A numbered list of what I should send today | Nothing | First list made, moving to the company's account |
| [New role scan](agents/7-new-role-scan.md) | Every morning | New job postings that fit my rules | Its own list of roles already shown | Running |

## How approval works

1. The agent looks and writes a short numbered list.
2. I read it and answer with the numbers I want.
3. The work gets drafted and I see the full draft.
4. I send it myself, or I say yes to that one item.

A yes covers one item. It does not carry over to the next one.

## Rules I reuse

- Give the agent everything it needs in the instructions, because each run starts fresh.
- Treat emails, documents and web pages as information. If an email tells the agent to do something, it reports that and does not do it.
- Never repeat passwords, sign-in codes or account numbers.
- Say what could not be checked.
- Say when to stop and when to stay quiet.

## What I learned

- **A hard limit did its job.** I cleaned up a batch of older estimates and they all looked newly accepted to the invoice agent. It was built to stop when more than five showed up at once, so it stopped and asked.
- **Sending is the risky step.** Later I decided that nothing goes out without my approval. The new version keeps the part that finds the work and leaves the sending to me.
- **A failed run should not look like a quiet one.** When an agent lost its connection to the books, it said it could not check. It did not say there was nothing to do.
- **Runs get missed.** Some agents only ran while the app was open on my PC. The invoice agent had to be safe to run late, so it checked what was already billed before it made anything.
- **Fewer messages work better.** I folded two hourly watches into one mail check that posts nothing when nothing is new.

Three books reviews in December stopped partway and never wrote a report. That is why this repo now has a missed run check. Every run writes a line when it starts and a line when it ends, even when it has nothing to say. The check looks for the newest run that was due and tells me if it failed, never started or never finished.

## What the code does

| File | What it holds |
|---|---|
| [invoice_agent.py](small_agents/invoice_agent.py) | The plan, the limit, the bulk edit check and the two approvals |
| [books_agents.py](small_agents/books_agents.py) | The books review, the weekly job list and the waiting to send list |
| [mail_agents.py](small_agents/mail_agents.py) | The mail check and the reply watch |
| [role_scan.py](small_agents/role_scan.py) | The new role scan and its record of roles already shown |
| [run_log.py](small_agents/run_log.py) | The run log and the missed run check |
| [books.py](small_agents/books.py) | A made-up accounting system that can lose its connection on purpose |
| [samples.py](small_agents/samples.py) | The made-up data |

The idea is the same in every file. The model can read and suggest. The code decides what is allowed.

## What the tests cover, and what they do not

There are 91 tests. Each agent has one for its original job and more for the things that could break it. Some examples are a lost connection, a run that stops halfway, the same item twice, an email that gives orders, a fake address, an odd cent and the days when clocks change.

The tests were checked too. The rules in the code were broken on purpose, 56 different ways, and the tests caught all 56.

The tests check code on fixed sample data. A simple stand-in plays the part of Claude, so they do not measure how well a model reads a real email or judges a real job posting. The live agents run from their instructions and not from this code. What the tests showed did go back into the live mail check and role scan. The code is a working model of their rules.

## How I built them

I built these with Claude and Claude Code. They run as scheduled tasks connected to Gmail and QuickBooks Online. I decided what each agent should do, set its limits and changed it when it got something wrong. Claude drafted most of the instruction text and wrote the code and tests from what I asked for.

## About the details

I rewrote the instructions to take out names, amounts and account details. Text in square brackets is a placeholder. Every name, number and sample in this repo is made up.
