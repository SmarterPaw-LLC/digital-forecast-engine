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
| Ads Daily | `query_ads_daily.sql` |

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

## The Ads Daily tab

Ad results by item and day across all three channels on one tab, with a
Channel column. Per Blake, 2026-12-19: one row per item per day, last 90
days, only days that had spend or sales.

`Date` is a real date column, so 7 / 30 / 60 / 90 day views are the reader's
own filter rather than four tabs.

**Total sales is not on this tab.** Amazon's only per-ASIN sales feed is
weekly, so a total-sales column here was populated on 6.7% of rows and read
as broken data. It is the `Amazon Weekly` tab instead - see below.

- **It is not a `CHANNELS` entry.** That loop writes one tab per channel; this
  is one tab across all three.
- **It gets no History tab.** The three channel tabs are a snapshot of today,
  so history preserves each pull. This tab is already a time series, so
  appending each pull would duplicate every row once a week.
- **Account-level spend is not an item and stays out**, which is the Amazon
  break-even query's own rule. Amazon's `sponsored_brands` and `sponsored_tv`
  attribute to no ASIN; Walmart's item 1001 is the Sponsored Video and
  Sponsored Brands bucket. Measured over 90 days that is $8,385 on Amazon and
  $333 on Walmart, readable only in the app's per-brand and per-campaign
  roll-ups.
- **Amazon total sales is weekly**, from `sku_economics`, which is keyed on a
  Monday `week_start`. There is no daily Amazon sales feed, so the figure sits
  on the week-start row only, with its date beside it. Repeating it across
  seven days would sum to seven times the truth.

## History

The three channel tabs are **overwritten** every pull, so they always show the
current picture.

Every pull is also appended to a per-channel history tab - **Amazon History**,
**Chewy History**, **Walmart History** - each one that channel's full column
set plus a `Pull Date` column. Full width, not a shared subset: preserving a
pull means preserving the whole pull.

Re-running on the same day **replaces** that day's rows rather than adding a
second copy. A channel that fails to refresh appends nothing, so the log
cannot carry a week the tabs never showed.

Rows are mapped by column NAME, never by position, so a query that gains a
column later appends it to the header and leaves older rows blank in it
rather than shifting every stored value one cell across.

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
- **There is one break-even ACoS per tab**, on retail. The invoice-basis
  column was dropped in `3a8f76e`; `Wholesale per Each`, and Chewy's
  `Net Invoice per Unit`, are what state the dollar we collect.
- Amazon is 3P, so retail **is** our revenue and the two never diverge there.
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

## The Amazon Weekly tab

One row per ASIN per week, last 90 days, weeks that sold. Week Start / Week
End / ASIN / SKU / Product Title / Total Sales / Units Sold / Ad Spend / Ad
Sales retail / Ad Units / TACOS pct.

**This is the TACOS tab.** Ad spend beside total sales is what says whether
ads are moving the whole business rather than just attributing to themselves,
and it needs both numbers at the same grain. Amazon's sales feed is weekly, so
the week is the grain.

- **Every column is populated on every row**, which is the whole point of it
  being its own tab. The only blank is TACOS on a week whose net sales went
  negative from returns.
- **The week is Sunday-Saturday.** `Week Start` and `Week End` are real dates
  bracketing it, and the ad spend is summed over exactly those days. See
  `FEED_CALENDAR.md`.
- **No ACOS column.** It was null on 68% of rows, and it is Ad Spend over Ad
  Sales, both of which are on the tab.
- **No History tab**, for the same reason as Ads Daily: it is already a time
  series.
