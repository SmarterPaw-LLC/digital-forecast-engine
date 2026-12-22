-- Amazon ad spend rolled to BRAND x MONTH x REGION, Jan 2025 .. Nov 2026.
--
-- /!\ THE BRAND IS A COLUMN ON THE FEED, NOT A JOIN. amazon_ad_spend carries
-- advertiser_brand and it is filled on every row - joining asin -> products
-- instead strands a measurable slice of spend on a NO BRAND MATCH bucket,
-- because Sponsored Brands and Sponsored TV attribute to no single ASIN.
--
-- /!\ ONE ROW PER BRAND PER MONTH PER REGION. The ad-product split rides as
-- COLUMNS so the grain does not change - a tab whose rows are two different
-- things is the defect this file group already has a rule about.
--
-- /!\ AND November 2026 IS THE LAST WHOLE MONTH. December is excluded on
-- purpose: the feed runs to 2026-12-19 and a part month beside 23 whole ones
-- reads as a collapse.
-- /!\ AND THE DATE BOUNDS ARE LITERALS, NOT A params CTE. Cross-joining a
-- one-row CTE hides the bound from the planner, which then seq-scans all
-- every row of the table and tips the statement past Supabase timeout -
-- measured: the CTE form times out, the literal form returns in ~1.4s.
select
  to_char(a.date, 'YYYY-MM')                                        as "Month",
  a.region                                                          as "Region",
  a.advertiser_brand                                                as "Brand",
  round(sum(a.spend)::numeric, 2)                                   as "Ad Spend",
  sum(a.impressions)                                                as "Impressions",
  sum(a.clicks)                                                     as "Clicks",
  sum(a.purchases)                                                  as "Ad Units",
  round(sum(a.attributed_sales)::numeric, 2)                        as "Ad Sales",
  round(sum(a.spend) filter (where a.ad_product = 'sponsored_products')::numeric, 2) as "Spend SP",
  round(sum(a.spend) filter (where a.ad_product = 'sponsored_brands')::numeric, 2)   as "Spend SB",
  round(sum(a.spend) filter (where a.ad_product = 'sponsored_display')::numeric, 2)  as "Spend SD",
  round(sum(a.spend) filter (where a.ad_product = 'sponsored_tv')::numeric, 2)       as "Spend STV",
  case when sum(a.clicks) > 0
       then round((sum(a.spend) / sum(a.clicks))::numeric, 4) end   as "CPC",
  case when sum(a.attributed_sales) > 0
       then round((sum(a.spend) / sum(a.attributed_sales) * 100)::numeric, 2) end as "ACOS pct",
  count(distinct a.asin)                                            as "ASINs"
from amazon_ad_spend a
where a.date >= date '2025-01-01'
  and a.date <  date '2026-12-01'   -- exclusive: Nov 2026 is the last whole month
group by to_char(a.date, 'YYYY-MM'), a.region, a.advertiser_brand
order by 1, 2, 3
