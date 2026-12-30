# Books review

Looks through the books twice a week and lists what needs fixing.

| | |
|---|---|
| **Runs** | Monday and Thursday at noon |
| **Reads** | Invoices, estimates and payments in QuickBooks Online |
| **Writes** | One report of 25 lines or less |
| **May not** | Create, change, send, void or delete anything |
| **My part** | I decide what to fix |

The rules are also written as [code](../small_agents/books_agents.py) with [tests](../tests/test_books_agents.py).

## Instructions

> Review the books for [COMPANY]. This is read only. Never create, change, send, void or delete anything, and never email anyone.
>
> Start by getting today's date from the accounting system. On Monday, cover everything since Thursday. On Thursday, cover everything since Monday.
>
> **Check these five things**
> 1. Payments that came in since the last review, and which invoice each one paid.
> 2. Invoices that became overdue in the last seven days, plus one total for everything overdue. Point out unpaid deposits.
> 3. Accepted estimates with no invoice. Check for a linked invoice and also search the customer's other invoices for the estimate number, because the link is not always kept.
> 4. Billing that does not match. Look for an invoice total that differs from its estimate, a cash payment mentioned in a note but never recorded, a missing invoice number and the same customer entered twice.
> 5. New estimates where an optional upgrade looks like it was added into the total.
>
> **How to write it.** Start with how many items need attention. Then use short sections, and only for checks that found something. Use plain words with invoice and estimate numbers. Stay under 25 lines. If nothing needs review, say so in one line.

## Sample output

This sample is made up.

> Three items need attention. Nothing was changed.
>
> - **Overdue deposit.** Invoice 2041 for Sample Customer A is seven days late.
> - **Never billed.** Estimate 310 for Sample Customer B was accepted and has no invoice.
> - **Check the total.** Estimate 314 adds an optional fence upgrade into the price. Ask before it goes out.
>
> No payments came in since Monday.

## What I learned

- It started as a daily job. I cut it to twice a week.
- Check five came from a real estimate that looked like it was adding optional upgrades into its total.
- Three runs in December stopped partway and wrote no report. A run needs a way to show that it finished.
