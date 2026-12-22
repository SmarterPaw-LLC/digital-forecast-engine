-- Amazon Search Query Performance, BRAND view, rolled to month.
-- Impressions and our share of them, per month.
--
-- /!\ WHAT IS LOADED IS NOT WHAT WAS ASKED FOR. Measured 2026-12-22:
--     brand view = Meowijuana / US only, 19,997 rows
--     months     = 2026-01 .. 2026-09 with 2026-07 MISSING
--     so Jul, Oct and Nov 2026 are not in the database at all.
-- The months this returns are the months that exist. A reader comparing
-- eight months against an eleven-month ask has to be able to see which
-- three are absent, so nothing is interpolated and no month is invented.
--
-- /!\ AND EACH MONTH IS CAPPED AT ~2,500 QUERIES. That is Amazon's own
-- export limit on the Brand view, not a loading gap - every month sits at
-- 2,499 or 2,500 rows. So these are the TOP queries by volume and the long
-- tail is absent, which makes "Our Share pct" a share of the measured top,
-- not of the whole category.
--
-- /!\ AND ONE ROW CAN BE MOST OF A MONTH. January 2026 carries a single
-- query, "help me decide" - Amazon's Rufus assistant catch-all rather than
-- a shopping term - whose category impressions are the large majority of
-- that whole month's denominator, against a negligible count of ours. It
-- appears in NO other month, and it drags the month's share far below the
-- neighbouring ones, so a reader sees a collapse and a recovery that never
-- happened. Nothing is filtered here - "Top Query pct of Category" says
-- when one row dominates, so the month states its own problem rather than
-- being quietly corrected (RULES.md #11).
--
-- /!\ THE SHARE IS SUMMED, NOT AVERAGED. impressions_asin_share_pct is a
-- per-query percentage, and the mean of 2,500 percentages weights a query
-- with 11 impressions the same as one with 400,000. Our impressions over
-- category impressions is the only figure that reconciles.
select
  to_char(q.reporting_date, 'YYYY-MM')                              as "Month",
  q.brand                                                           as "Brand",
  q.region                                                          as "Region",
  count(*)                                                          as "Queries",
  sum(q.search_query_volume)                                        as "Query Volume",
  sum(q.impressions_total_count)                                    as "Category Impressions",
  sum(q.impressions_asin_count)                                     as "Our Impressions",
  case when sum(q.impressions_total_count) > 0
       then round((sum(q.impressions_asin_count)::numeric
                   / sum(q.impressions_total_count) * 100), 2) end  as "Our Share pct",
  sum(q.clicks_total_count)                                         as "Category Clicks",
  sum(q.clicks_asin_count)                                          as "Our Clicks",
  case when sum(q.clicks_total_count) > 0
       then round((sum(q.clicks_asin_count)::numeric
                   / sum(q.clicks_total_count) * 100), 2) end       as "Our Click Share pct",
  sum(q.purchases_total_count)                                      as "Category Purchases",
  sum(q.purchases_asin_count)                                       as "Our Purchases",
  case when sum(q.purchases_total_count) > 0
       then round((sum(q.purchases_asin_count)::numeric
                   / sum(q.purchases_total_count) * 100), 2) end    as "Our Purchase Share pct",
  case when sum(q.impressions_total_count) > 0
       then round((max(q.impressions_total_count)::numeric
                   / sum(q.impressions_total_count) * 100), 1) end  as "Top Query pct of Category"
from amazon_query_performance_asin q
where q.view_type = 'brand'
  and q.reporting_date >= date '2026-01-01'
  and q.reporting_date <  date '2026-12-01'
group by to_char(q.reporting_date, 'YYYY-MM'), q.brand, q.region
order by 1, 2
