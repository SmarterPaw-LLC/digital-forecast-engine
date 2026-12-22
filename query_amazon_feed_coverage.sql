-- Coverage check for the three Amazon feeds the deck work reads.
-- Earliest and latest date, row count, and whether a region other than US
-- carries anything.
--
-- /!\ A REGION WITH ROWS IS NOT A REGION WITH DATA. CA and MX each carry a
-- couple of hundred rows and single-digit dollars of spend, which is a test
-- campaign rather than a market. The spend column is what says so, which is
-- why it is here and not just a row count.
select 'amazon_ad_spend' as "Feed", region as "Region",
       min(date)::text as "First", max(date)::text as "Last",
       count(*) as "Rows", round(sum(spend)::numeric, 2) as "Spend",
       count(distinct asin) as "ASINs"
from amazon_ad_spend
group by region
union all
select 'amazon_query_performance_asin (brand view)', coalesce(region, '(none)'),
       min(reporting_date)::text, max(reporting_date)::text,
       count(*), null, count(distinct to_char(reporting_date, 'YYYY-MM'))
from amazon_query_performance_asin
where view_type = 'brand'
group by 2
union all
select 'amazon_sp_campaign_snapshot', coalesce(region, '(none)'),
       min(reporting_date)::text, max(reporting_date)::text,
       count(*), null, count(impression_share_lost_to_budget_pct)
from amazon_sp_campaign_snapshot
group by 2
order by 1, 2
