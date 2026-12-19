-- Amazon weekly sales and ads, one row per ASIN per week, last 90 days.
--
-- Jason, 2026-12-19, looking at three mostly-empty columns on the daily tab:
-- "most of this is still empty!"
--
-- /!\ ONE GRAIN PER TAB. Amazon's only per-ASIN sales feed (sku_economics) is
-- WEEKLY, so a total-sales column on a per-day tab can only ever be populated
-- on one row in seven - 486 of 7,299, which is 6.7% and reads as broken data.
-- It lives here instead, where every row carries every column, and the ad
-- spend is aggregated to the SAME week so TACOS is readable in the row rather
-- than assembled across two tabs.
--
-- /!\ THE WEEK IS SUNDAY-SATURDAY. sku_economics.week_start is a MONDAY, and
-- it is the Monday INSIDE Amazon's Sun-Sat week - our importer maps Amazon's
-- Sunday start forward one day so every weekly feed in the app shares a Monday
-- key. So the real period is week_start-1 .. week_start+5, and that is the
-- window the ad spend below is summed over. See FEED_CALENDAR.md.

with params as (
  select 90 as win_days
),

-- Sales: one row per ASIN per week, straight off the weekly feed.
sales as (
  select se.asin,
         se.week_start,
         round(sum(se.net_sales), 2)      as total_sales,
         sum(se.net_units_sold)           as units_sold
  from sku_economics se cross join params p
  where se.region = 'US'
    and se.week_start >= date_trunc('week', (current_date - p.win_days))::date
  group by se.asin, se.week_start
),

-- Ads: the same ASIN's spend over that week's REAL Sun-Sat days.
-- /!\ EVERY AD PRODUCT, not just sponsored_products. This tab reads no
-- weekly spend column, so there is nothing to double-count against.
ads as (
  select a.asin,
         (date_trunc('week', a.date + 1))::date      as week_start,
         round(sum(a.spend), 2)                      as ad_spend,
         round(sum(a.attributed_sales), 2)           as ad_sales,
         sum(a.purchases)                            as ad_units
  from amazon_ad_spend a cross join params p
  where a.region = 'US'
    and a.asin is not null
    and a.date >= (current_date - p.win_days)
  group by a.asin, (date_trunc('week', a.date + 1))::date
)

select
  (s.week_start - 1)                                  as "Week Start",
  (s.week_start + 5)                                  as "Week End",
  s.asin                                              as "ASIN",
  pr.master_id                                        as "SKU",
  pr.title                                            as "Product Title",
  s.total_sales                                       as "Total Sales",
  s.units_sold                                        as "Units Sold",
  coalesce(d.ad_spend, 0)                             as "Ad Spend",
  coalesce(d.ad_sales, 0)                             as "Ad Sales retail",
  coalesce(d.ad_units, 0)                             as "Ad Units",
  -- TACOS: ad spend as a share of ALL sales. The reason this tab exists.
  case when s.total_sales > 0
       then round(coalesce(d.ad_spend, 0) / s.total_sales * 100, 2) end
                                                      as "TACOS pct"
from sales s
left join products pr on pr.asin = s.asin
left join ads d on d.asin = s.asin and d.week_start = s.week_start
-- /!\ ONLY WEEKS THAT ACTUALLY SOLD. Every column on this tab is populated on
-- every row and that is the point of it: without this filter 1,937 of 3,245
-- rows were zero-sales weeks carrying a blank TACOS. An ACOS column went the
-- same way and was dropped - it was null on 68% of rows, and it is Ad Spend
-- over Ad Sales, both of which are here as real numbers.
where coalesce(s.total_sales, 0) <> 0
order by s.week_start desc, s.total_sales desc
