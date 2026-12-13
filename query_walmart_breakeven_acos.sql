-- ============================================================================
-- Walmart all-in cost + break-even ACOS / ROAS  (per Walmart online item, 1P)
-- Feeds the Break-Even Sheet, Walmart tab.
--
-- COLUMN NAMES MATCH query_amazon_breakeven_acos.sql AND
-- query_chewy_breakeven_acos.sql DELIBERATELY (CLAUDE.md rule 3a).
--
-- /!\ WE ARE 1P ON WALMART. Walmart buys at wholesale and keeps the markup.
--     Walmart Connect reports attributed sales at the SHELF price, so
--     "Break Even ROAS" / "Break Even ACOS pct" are stated against retail to
--     be comparable with it. "Break Even ACOS pct invoice" is the same margin
--     over the dollar we actually collect. The app's Walmart Break-Even tab
--     shows the invoice basis (v12.152); both are here so the two agree.
--
-- /!\ TWO ITEM-ID NAMESPACES. products.walmart_item_id is the 9-digit SUPPLIER
--     number off Scintilla. products.walmart_online_item_id is the 11-digit
--     walmart.com id every ADVERTISING report is keyed on. Measured overlap:
--     zero. This query joins ad spend on the ONLINE id and sell-through on the
--     supplier id, which is why both are selected.
--
-- /!\ "Data Gap" IS EMPTY WHEN THERE IS NO GAP. The allowance caveat below is
--     true of every row, so it is stated here and on the Sheet's header rather
--     than repeated down a column, where it would say nothing (the v12.148
--     defect: a Data gap column that read the same on all 33 rows).
--
-- /!\ ALLOWANCES ARE NOT DEDUCTED. The Walmart agreement has never been
--     loaded, so Non-Ad Profit here is BEFORE allowances and every break-even
--     reads optimistic. Chewy's equivalent nets a measured standing stack
--     first. This is the known gap, named rather than silently assumed to be
--     zero.
--
-- TUNE: win_days, min_units_for_confidence.
-- ============================================================================
with params as (
  select 90            as win_days,
         25::int       as min_units_for_confidence
),

-- Retail sell-through over the window, from the Scintilla Ecom Sales export.
-- /!\ WINDOW-SCOPED ON PURPOSE. The app's Price/ea reads cumulatively off the
--     Items Sold ledger while its Retail $/u is period-scoped, so the two
--     describe different unit populations. Here the retail side is scoped and
--     the invoice side is the static contract cost, which is not a time series.
sell as (
  select w.master_id,
         sum(w.units)                                   as units,
         sum(w.net_sales)                               as net_sales,
         round(sum(w.net_sales) / nullif(sum(w.units), 0), 4) as retail_pu,
         min(w.week_start)                              as first_week,
         max(w.week_start)                              as last_week
  from walmart_sales_weekly w cross join params p
  where w.week_start >= current_date - p.win_days
    and w.master_id is not null
  group by w.master_id
),

-- Per-item ad spend, from the Walmart Connect Item x Day report.
ads as (
  select a.item_id,
         sum(a.spend)                                   as spend,
         sum(a.units_total)                             as ad_units,
         sum(coalesce(a.sales_total, 0)
           + coalesce(a.in_store_sales, 0))             as ad_sales_retail,
         min(a.date)                                    as first_day,
         max(a.date)                                    as last_day
  from walmart_ad_item_daily a cross join params p
  where a.date >= current_date - p.win_days
  group by a.item_id
),

base as (
  select p.master_id,
         p.sp_sku,
         p.brand,
         p.title,
         p.walmart_item_id,
         p.walmart_online_item_id,
         s.units, s.net_sales, s.retail_pu, s.first_week, s.last_week,
         wc.cost_per_each                               as wholesale_pu,
         -- v12.143: landed + Walmart fulfilment + production labour, which is
         -- WALMART_COGS_INPUTS in index.html. The labour rides on the LANDED
         -- path only, or the fallback totals would charge it twice.
         case
           when pc.landed_cost is not null
             then coalesce(pc.landed_cost, 0)
                + coalesce(pc.fulfillment_walmart, 0)
                + coalesce(pc.production_labor, 0)
           else coalesce(pc.dtc_cogs, pc.amazon_cogs)
                + coalesce(pc.fulfillment_walmart, 0)
           end                                          as cogs_pu,
         case when pc.landed_cost is not null then 'landed + Fulfill WM + Prod Labor'
              when pc.dtc_cogs    is not null then 'dtc_cogs fallback + Fulfill WM'
              when pc.amazon_cogs is not null then 'amazon_cogs fallback + Fulfill WM'
              end                                       as cogs_source,
         ad.spend, ad.ad_units, ad.ad_sales_retail, ad.first_day, ad.last_day,
         pp.min_units_for_confidence
  from products p
  cross join params pp
  left join sell                  s  on s.master_id  = p.master_id
  left join walmart_cost_per_each wc on wc.master_id = p.master_id
  left join product_cogs          pc on pc.master_id = p.master_id
  left join ads                   ad on ad.item_id   = p.walmart_online_item_id
  where coalesce(p.active, true) = true
    and (p.walmart_online_item_id is not null or s.master_id is not null)
),

final as (
  select b.*,
         round(b.wholesale_pu - b.cogs_pu, 4)                       as contrib_pu,
         -- the INVOICE value of the ad-attributed units, which is what we
         -- collect on them (v12.152)
         round(b.ad_units * b.wholesale_pu, 2)                      as ad_sales_invoice
  from base b
)

select
  sp_sku                 as "SKU",
  walmart_online_item_id as "Walmart Item ID",
  walmart_item_id        as "Walmart Supplier Item",
  brand                  as "Brand",
  title                  as "Product Title",
  retail_pu              as "Price",
  'measured sell-through over window' as "Price Basis",
  wholesale_pu           as "Wholesale per Each",
  cogs_pu                as "COGS per Unit",
  cogs_source            as "COGS Source",
  contrib_pu             as "Non-Ad Profit",
  -- /!\ RETAIL BASIS, to compare against what Walmart Connect reports.
  round(retail_pu / nullif(contrib_pu, 0), 2)                       as "Break Even ROAS",
  round(contrib_pu / nullif(retail_pu, 0) * 100, 2)                 as "Break Even ACOS pct",
  -- and the same margin over the dollar we actually collect (the app's basis)
  round(contrib_pu / nullif(wholesale_pu, 0) * 100, 2)              as "Break Even ACOS pct invoice",
  round(contrib_pu / nullif(wholesale_pu, 0) * 100, 2)              as "GM pct",
  units                  as "Net Units window",
  round(net_sales, 2)    as "Net Sales window",
  spend                  as "Actual Ad Spend window",
  ad_units               as "Ad Units window",
  ad_sales_retail        as "Ad Sales window retail",
  ad_sales_invoice       as "Ad Sales window invoice",
  round(ad_sales_retail / nullif(spend, 0), 2)                      as "Realised ROAS",
  round(spend / nullif(ad_sales_retail, 0) * 100, 2)                as "Actual ACOS pct",
  round(ad_sales_retail / nullif(spend, 0)
        - retail_pu / nullif(contrib_pu, 0), 2)                     as "Headroom ROAS x",
  case when coalesce(units, 0) < min_units_for_confidence
       then 'LOW VOLUME - under ' || min_units_for_confidence || ' sell-through units'
       else '' end                                                  as "Confidence Flag",
  coalesce(
    case when walmart_online_item_id is null
         then 'no Walmart online item id mapped - no ad spend can join' end,
    case when retail_pu is null then 'no Walmart sell-through in the window' end,
    case when wholesale_pu is null then 'not on the Items Sold ledger' end,
    case when cogs_pu is null then 'no COGS on file' end,
    case when contrib_pu <= 0 then 'contribution is zero or negative - no break-even' end,
    ''
  )                                                                 as "Data Gap",
  coalesce(first_week, first_day, current_date - 90)                as "Window Start",
  -- /!\ TWO GRAINS. last_week is a walmart_sales_weekly week START (always a
  -- Saturday), so the last day covered is +6; last_day is already a real day
  -- off the item ad feed and is not shifted.
  least(coalesce(last_week + 6, last_day, current_date), current_date)
                                                                    as "Window End"
from final
order by brand, coalesce(spend, 0) desc, sp_sku
