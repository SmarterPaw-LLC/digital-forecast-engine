-- ============================================================================
-- Ad results by item and day, all three channels  (Amazon, Chewy, Walmart)
-- Feeds the Break-Even Sheet, "Ads Daily" tab.
--
-- Per Blake, 2026-12-19: "one row per item per day, last 90 days, only days
-- with spend or sales: Date, Channel, Item ID, Ad spend, Ad sales (retail),
-- Ad units, Total sales (Amazon only)".
--
-- Date is a real date column so the reader filters it to 7 / 30 / 60 / 90
-- days themselves. Four windows are four filters, not four queries.
--
-- COLUMN NAMES REUSE THE THREE BREAK-EVEN QUERIES' VOCABULARY (CLAUDE.md
-- rule 3a). "Ad Sales retail" is the windowed tabs' "Ad Sales window retail"
-- at day grain; "Ad Units" is their "Ad Units window".
--
-- /!\ MEASURED 2026-12-19, AND THE FEEDS LAG. amazon_ad_spend ends
--     2026-11-30, chewy_ad_spend 2026-12-06, walmart_ad_item_daily
--     2026-12-10. A 7-day filter therefore reads empty to thin. That is the
--     upload cadence, not this query; feed_freshness.py is the check.
--
-- /!\ ONE DAY PER ITEM IS A SUM, NOT A ROW. Measured over 90 days: 2,894
--     (date, asin) pairs on Amazon carry more than one row, worst case 27,
--     because the feed is per campaign and per ad product; Chewy has 611,
--     worst case 6. Walmart has none - v12.150 sums it on ingest. Grouping
--     is what makes "one row per item per day" true.
--
-- /!\ ACCOUNT-LEVEL SPEND IS NOT AN ITEM AND STAYS OUT. This is the Amazon
--     break-even query's own rule, in its own words: audience-level spend
--     "stays out of this table by design rather than being spread across
--     SKUs on an invented rule".
--       Amazon: sponsored_brands and sponsored_tv attribute to no ASIN -
--         measured, 539 + 72 US rows, $6,979.77 + $1,405.32 over 90 days.
--       Walmart: item 1001 is the Sponsored Video player-click / Sponsored
--         Brands logo bucket, $332.93 over 90 days, mapping to no product.
--     Both are real cash, so the per-brand and per-campaign roll-ups in the
--     app remain the only place that whole dollar is readable.
--
-- /!\ SPONSORED PRODUCTS IS INCLUDED HERE AND EXCLUDED THERE. The Amazon
--     break-even query takes SP spend from sku_economics and so filters
--     ad_product <> 'sponsored_products' out of amazon_ad_spend to avoid
--     counting it twice. This tab reads no weekly spend at all, so taking
--     the filter off double-counts nothing and is the only daily SP source.
--
-- /!\ AMAZON TOTAL SALES IS WEEKLY, AND SITS ON THE WEEK-START ROW ONLY.
--     sku_economics is keyed on week_start, measured as a Monday on every
--     one of its rows, and there is no daily Amazon sales feed. Repeating
--     the week's figure on all seven days would read as a daily number and
--     sum to seven times the truth, so it is written once, on the Monday,
--     with its week-start date beside it. A filtered range then sums
--     correctly over whole weeks. Blank on Chewy and Walmart, which is what
--     "Amazon only" means.
--
-- TUNE: win_days.
-- ============================================================================
with params as (
  select 90 as win_days
),

-- One row per ASIN per day. Every ad product, US only: the MX and CA
-- sponsored_tv rows are $2.70 across 90 days and carry no ASIN anyway.
amz as (
  select a.date,
         a.asin                                       as item_id,
         max(a.master_id)                             as master_id,
         round(sum(a.spend), 2)                       as ad_spend,
         round(sum(a.attributed_sales), 2)            as ad_sales,
         sum(a.purchases)                             as ad_units
  from amazon_ad_spend a cross join params p
  where a.date >= current_date - p.win_days
    and a.region = 'US'
    and a.asin is not null
  group by a.date, a.asin
),

-- One row per Chewy SKU per day. direct_sales is already a retail figure:
-- Chewy reports attributed sales at the shelf price.
chw as (
  select c.date,
         c.chewy_sku                                  as item_id,
         max(c.master_id)                             as master_id,
         round(sum(c.spend), 2)                       as ad_spend,
         round(sum(c.direct_sales), 2)                as ad_sales,
         sum(c.direct_units)                          as ad_units
  from chewy_ad_spend c cross join params p
  where c.date >= current_date - p.win_days
  group by c.date, c.chewy_sku
),

-- One row per Walmart online item per day. The ADVERTISED half only:
-- Walmart credits an attributed sale to the item the shopper bought, which
-- is routinely not the item whose ad they clicked (v12.150).
wmt as (
  select w.date,
         w.item_id,
         max(pr.master_id)                            as master_id,
         round(sum(w.spend), 2)                       as ad_spend,
         round(sum(w.sales_advertised), 2)            as ad_sales,
         sum(w.units_advertised)                      as ad_units
  from walmart_ad_item_daily w
  cross join params p
  left join products pr on pr.walmart_online_item_id = w.item_id
  where w.date >= current_date - p.win_days
    and w.item_id <> '1001'
  group by w.date, w.item_id
),

stacked as (
  select 'Amazon'  as channel, * from amz
  union all
  select 'Chewy',             * from chw
  union all
  select 'Walmart',           * from wmt
),

-- Amazon net sales for the week each ad day falls in. date_trunc('week')
-- is Monday in Postgres, which is what week_start measures as on every row.
amz_week as (
  select se.asin,
         se.week_start,
         round(sum(se.net_sales), 2) as total_sales_week
  from sku_economics se cross join params p
  where se.region = 'US'
    and se.week_start >= date_trunc('week', (current_date - p.win_days))::date
  group by se.asin, se.week_start
)

select
  s.date                                              as "Date",
  s.channel                                           as "Channel",
  s.item_id                                            as "Item ID",
  pr.master_id                                        as "SKU",
  pr.title                                            as "Product Title",
  s.ad_spend                                          as "Ad Spend",
  s.ad_sales                                          as "Ad Sales retail",
  s.ad_units                                          as "Ad Units",
  -- /!\ THE MONDAY KEY IS OURS, NOT AMAZON'S. Amazon ships a Sunday-Saturday
  -- week; parseSkuEconomics maps its Sunday start forward one day because the
  -- dashboard keys every weekly feed on a Monday.
  -- sku_economics.week_start is always a Monday (43,406 rows), and the week
  -- it stands for runs week_start-1 .. week_start+5. Proved 2026-12-19 against
  -- amazon_ad_spend daily sponsored_products over six weeks; see
  -- FEED_CALENDAR.md. So the figure lands on the Monday row and the two
  -- columns beside it state the REAL period rather than restating the Date.
  case when s.channel = 'Amazon'
            and s.date = date_trunc('week', s.date)::date
       then aw.total_sales_week end                   as "Total Sales (Amazon week)",
  case when s.channel = 'Amazon'
            and s.date = date_trunc('week', s.date)::date
            and aw.total_sales_week is not null
       then s.date - 1 end                            as "Sales Week Start",
  case when s.channel = 'Amazon'
            and s.date = date_trunc('week', s.date)::date
            and aw.total_sales_week is not null
       then s.date + 5 end                            as "Sales Week End"
from stacked s
left join products pr on pr.master_id = s.master_id
left join amz_week aw
       on s.channel = 'Amazon'
      and aw.asin = s.item_id
      and aw.week_start = date_trunc('week', s.date)::date
-- Only days that had something. A zero-everything row is a day the feed
-- carried and nothing happened on, which is not a result.
where coalesce(s.ad_spend, 0) <> 0
   or coalesce(s.ad_sales, 0) <> 0
   or coalesce(s.ad_units, 0) <> 0
order by s.date desc, s.channel, s.item_id
