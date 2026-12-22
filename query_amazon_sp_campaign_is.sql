-- Amazon Sponsored Products - campaign snapshot, budget vs bid
-- Source: amazon_sp_campaign_snapshot (Ad Center -> Campaigns -> export, one month per file)
-- Window: whatever months are loaded. Jan-Nov 2026 as of 2026-12-22, US + CA + MX + AU + JP.
--
-- WHAT THIS ANSWERS, AND WHAT IT CANNOT
--
-- impression_share_lost_to_budget_pct and impression_share_lost_to_rank_pct are
-- API-only for Sponsored Products. They are NOT in the Campaign Manager UI export,
-- so both columns are null on every row and no re-pull will change that. The
-- parser keeps them because Sponsored Brands uploads DO carry them.
--
-- top_of_search_impression_share_pct is the one share metric that lands, and
-- Amazon suppresses a low value into the string "<5%", which parses to null
-- rather than to 5. A null in that column means suppressed, not missing, and
-- "Top of Search IS State" says which of the two it is.
--
-- So budget-vs-bid is answered here from the BUDGET side instead:
--   Live Days          = days the campaign was live inside the month, off its
--                        own start and end dates
--   Budget Capacity $  = daily budget x Live Days
--   Budget Used pct    = spend / that capacity
-- A campaign running near its capacity is budget-constrained; one well under it
-- with a suppressed top-of-search share is bid- or relevance-constrained.
--
-- Money is USD on every row - the parser reads Amazon's "(converted)" columns.

with b as (
  select
    s.*,
    date_trunc('month', s.reporting_date)::date                      as m_start,
    (date_trunc('month', s.reporting_date) + interval '1 month - 1 day')::date
                                                                     as m_end,
    nullif(s.raw_extra->>'campaign start date', '')::date             as c_start,
    nullif(s.raw_extra->>'campaign end date', '')::date               as c_end,
    s.raw_extra->>'targeting'                                         as targeting
  from amazon_sp_campaign_snapshot s
  where s.ad_product = 'sponsored_products'
),
d as (
  select
    b.*,
    greatest(
      0,
      (least(coalesce(b.c_end, b.m_end), b.m_end)
       - greatest(coalesce(b.c_start, b.m_start), b.m_start))::int + 1
    ) as live_days
  from b
)
select
  d.reporting_month                                        as "Month",
  d.region                                                 as "Region",
  d.advertiser_account_name                                as "Advertiser",
  d.campaign_name                                          as "Campaign",
  d.status                                                 as "Status",
  d.targeting                                              as "Targeting",
  d.live_days                                              as "Live Days",
  round(d.daily_budget, 2)                                 as "Daily Budget $",
  round(d.daily_budget * d.live_days, 2)                   as "Budget Capacity $",
  round(d.spend, 2)                                        as "Spend $",
  round(d.spend / nullif(d.daily_budget * d.live_days, 0) * 100, 1)
                                                           as "Budget Used pct",
  d.impressions                                            as "Impressions",
  d.clicks                                                 as "Clicks",
  round(d.ctr_pct, 2)                                      as "CTR pct",
  round(d.cpc, 2)                                          as "CPC $",
  round(d.sales, 2)                                        as "Ad Sales $",
  round(d.acos_pct, 1)                                     as "ACOS pct",
  round(d.top_of_search_impression_share_pct, 2)           as "Top of Search IS pct",
  case
    when d.top_of_search_impression_share_pct is not null then 'reported'
    when d.spend > 0                                      then 'suppressed by Amazon (<5%)'
    else 'no spend'
  end                                                      as "Top of Search IS State",
  d.impression_share_lost_to_budget_pct                    as "IS Lost to Budget pct",
  d.impression_share_lost_to_rank_pct                      as "IS Lost to Rank pct"
from d
order by d.reporting_month, d.region, d.spend desc nulls last, d.campaign_name
