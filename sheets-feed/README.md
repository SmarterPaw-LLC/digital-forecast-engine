# Break-even feed to Google Sheets

Writes one tab per channel (Amazon, Chewy, Walmart), one row per item,
refreshed weekly. Built for the request: item ID, SKU, product name, price,
non-ad profit per unit, break-even ACoS, and the date range it is based on.

## What it is

`Code.gs` signs in to Supabase, runs the three saved queries, and writes the
results. The SQL is **fetched from the published repo at run time**, so there
is one copy of each query:

| tab | query |
|---|---|
| Amazon | `query_amazon_breakeven_acos.sql` |
| Chewy | `query_chewy_breakeven_acos.sql` |
| Walmart | `query_walmart_breakeven_acos.sql` |

Changing a query is a git push. The Sheet picks it up on the next refresh,
with no edit here and no second copy to drift.

## Setup

1. Create a Google Sheet.
2. **Extensions -> Apps Script**, delete the stub, paste `Code.gs`, save.
3. **Project Settings -> Script Properties**, add four:

   | property | value |
   |---|---|
   | `SUPABASE_URL` | `https://yjcnuyoaemlipvuinptp.supabase.co` |
   | `SUPABASE_ANON` | the anon key (same one `index.html` uses) |
   | `SUPABASE_EMAIL` | the reader account's email |
   | `SUPABASE_PASSWORD` | that account's password |

4. Run `installWeeklyTrigger` once from the editor and authorize it. Fires
   **Fridays 06:00** in the Sheet's timezone, ahead of the Friday evening read.
   Re-run it after any change to that function; it replaces the old trigger
   rather than stacking a second one.
5. Run `refreshAll` once to confirm it populates.
6. Share the Sheet **view-only** with whoever needs it.

A **Break-even -> Refresh now** menu appears on the Sheet for a manual pull.

## History

The three channel tabs are **overwritten** every pull, so they always show the
current picture and never a pile of dated copies.

Every pull is also appended to a **History** tab, one row per item, stamped
with the pull date, so break-even drift is readable over time. It carries only
the columns that exist on all three channels, so a row means the same thing
whatever channel it came from:

    Pull Date, Channel, SKU, Item ID, Brand, Product Title, Price,
    Non-Ad Profit, Break Even ACOS pct, Break Even ROAS,
    Window Start, Window End

Re-running on the same day **replaces** that day's rows rather than adding a
second copy, so hitting Refresh now three times on a Friday still leaves one
Friday in the log. A channel that fails to refresh appends nothing, so the log
cannot carry a week the tabs never showed.

At roughly 350 items a week the tab grows about 18,000 rows a year, which is
well inside what a Sheet handles.

## The credential

Use a **dedicated Supabase account**, not a personal login, so it can be
rotated or revoked on its own and the audit log shows where a read came from.

**It is not a read-only credential.** The RLS policies grant the
`authenticated` role full access, so an account that can read these tables can
also write them. The script only issues SELECTs (the `exec_sql` function is
SELECT/WITH only, enforced server-side), but a leaked password is not harmless.
Script Properties are not visible to people the Sheet is shared with, which is
why the credential goes there and never in a cell.

Hardening this properly means a separate database role behind a
`security definer` function. That is not built.

## What the numbers mean

Column names are identical across the three tabs on purpose, so a reader
moving between them does not meet two spellings of the same measure.

- **Non-Ad Profit** is price less the cost stack **excluding** ad spend: the
  headroom a campaign has to work inside. Amazon's query has carried this name
  since Blake asked for it.
- **Break Even ACOS pct** is stated on the **retail** shelf price for Chewy and
  Walmart, because that is the basis their ad dashboards report sales at.
- **Break Even ACOS pct invoice** is the same margin over the dollar we
  actually collect as a 1P vendor. The app's own Walmart Break-Even tab shows
  this basis. Both are here so the Sheet and the app never disagree.
- Amazon has no invoice column. We are 3P there, so retail **is** our revenue.
- **Window Start / Window End** are per row, from that item's own data.

## Known gaps, as of 2026-12-13

- **Walmart allowances are not deducted.** The agreement has never been
  loaded, so Walmart's Non-Ad Profit reads high and its break-even reads
  optimistic. Chewy nets a measured 26.5% standing allowance first.
- **Walmart covers 33 items.** Only items with ad spend have had their
  11-digit online item ID mapped. The rest need mapping through the
  Walmart Ads item upload dialog.
- **Coverage elsewhere:** 294 products carry an ASIN, 159 a Chewy SKU, out of
  670 total.
- **Nothing upstream is automatic.** These queries read what has been uploaded
  to Supabase by hand. A weekly Sheet is only as fresh as the weekly uploads;
  `walmart_sales_weekly` is currently five weeks behind.
