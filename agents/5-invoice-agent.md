# Invoice agent (on hold, being replaced)

This is the only agent that could act without me. It turned accepted estimates into invoices and could email them to customers. It is on hold, and a [list I send from myself](6-waiting-to-send.md) is taking its place. I kept it here because it taught me the most.

| | |
|---|---|
| **Ran** | Every two hours on set workdays |
| **Read** | Estimates, invoices and customer records in QuickBooks Online |
| **Wrote** | Deposit invoices, final invoices, notes on its own invoices and a closed mark on estimates it had billed |
| **Could send** | Invoices, only to the email address already on file |
| **Could not** | Void or delete anything, or change the lines or total of an invoice that already existed |

## The job

Each job is billed in two halves. The deposit goes out when the customer accepts the estimate. The final invoice goes out when the owner marks the job done.

## Instructions

This is a shorter version that keeps the rules that mattered.

> You handle invoicing for [COMPANY]. Every job gets two invoices. The first is a 50% deposit when the estimate is accepted. The second is the other 50% when the owner marks the job done.
>
> **Part one, deposits**
> 1. Find accepted estimates that changed after [CUTOFF DATE]. Older estimates were settled before you existed, so never bill them.
> 2. If more than five qualify, create nothing and send nothing. List them for me.
> 3. Skip an estimate if it already has an invoice. Check the link, and also search the customer's invoices for the estimate number, because the link is not always kept.
> 4. Make the deposit from the estimate's own lines at half price, rounded to the cent.
> 5. Write a note on the invoice that names the estimate and tells the owner to type DONE there when the job is finished.
> 6. Send it to the email on file. If there is none, do not send it. Tell me.
>
> **Part two, final invoices**
> 1. Find deposit invoices where the owner added the word DONE. The word in your own note does not count.
> 2. Skip any job that already has a final invoice.
> 3. Bill the estimate minus the deposit, so the two halves always add up to the estimate exactly.
> 4. Mark the deposit invoice so the job is never billed twice.
>
> **Always**
> - If a step returns an unclear result, never try it again. Report it.
> - Never touch an estimate that is pending, rejected or expired.
> - Never void or delete anything.
> - Never send to an address other than the one on file.
>
> **Report.** List every action with the customer, the estimate, the invoice and where it was sent. If nothing happened, say so in one line.

## What went wrong

In December I cleaned up a batch of older estimates and marked them accepted, all within about a minute. The agent looked for accepted estimates that changed after the cutoff, so the old ones now looked new. The count also included a couple that were already paid under older invoices.

Without the limit in step two, the next run could have emailed deposit invoices that nobody had checked. Instead it found more than five, created nothing and gave me the list. It kept holding on the runs that followed, and it pointed out that the group looked like a bulk edit.

## Sample output

This sample is made up. It shows the kind of report it gave when it stopped.

> I made and sent nothing on this run.
>
> Nine estimates qualify and my limit is five. Six of them changed within the same minute, which looks like a bulk edit and not new work. One already looks paid under an older invoice.
>
> Which of these should get a deposit invoice?

## How the code version works

The [Python version](../small_agents/invoice_agent.py) has three steps, and each one needs the one before it.

1. **Plan.** It lists accepted estimates that have no invoice. It changes nothing. If more than five qualify, or if three or more changed within two minutes, it stops and says why.
2. **Draft.** It makes one invoice after I say yes to that item. It checks the books again first. If the answer from the system is unclear, it never tries twice.
3. **Send.** It emails one invoice after a second yes, and only to the address on file.

A yes is tied to the job, the amount and the address. If any of those change, the yes no longer works. The [tests](../tests/test_invoice_agent.py) play the December cleanup again with made-up numbers and check that nothing gets made or sent.

## What I would do differently

- **Use the right date.** The date a record last changed is not the date a customer said yes.
- **Check for duplicates before counting.** The limit counted estimates that were already billed, so the hold never cleared by itself. The code version takes those out first.
- **Do not rely on one limit.** A cleanup of four estimates would have slipped under it. The code version also looks for changes made close together.
- **Start without sending.** I would let an agent prove itself on a list before it can act.

## What is replacing it

I decided that nothing should go to a customer without my approval. The [waiting to send list](6-waiting-to-send.md) finds the same work and leaves the sending to me.
