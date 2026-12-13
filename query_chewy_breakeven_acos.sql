-- ============================================================================
-- Chewy all-in cost + break-even ACOS / ROAS  (per Chewy item, 1P wholesale)
-- Feeds the Break-Even Sheet, Chewy tab.
--
-- COLUMN NAMES MATCH query_amazon_breakeven_acos.sql DELIBERATELY. One label,
-- one measure (CLAUDE.md rule 3a) - a reader moving between the Sheet's tabs
-- must not meet two spellings of "Non-Ad Profit".
--
-- /!\ WE ARE 1P ON CHEWY. Chewy buys at wholesale and sells at its own shelf
--     price. The invoice is what we collect; the shelf dollar is Chewy's.
--     Chewy Ads reports attributed sales at the SHELF price, so the break-even
--     is stated against the list price to be comparable with it - which is why
--     it lands well above 1.0. "Break Even ACOS pct invoice" carries the other
--     basis beside it; both are the same GM over a different denominator.
--
-- /!\ THE STANDING ALLOWANCE IS DEDUCTED BEFORE COGS. That is the measured
--     agreement stack, not an assumption - see the standing CTE.
--
-- TUNE: win_days (trailing window), min_units_for_confidence.
-- ============================================================================
with params as (
  select 90            as win_days,
         25::int       as min_units_for_confidence
),

-- The standing allowance stack, by category, newest rate per rebate name.
-- Mirrors CHEWY_STANDING_CATS in index.html.
rebate_latest as (
  select distinct on (r.rebate_name)
         r.rebate_name, r.category, r.rebate_pct_rate
  from chewy_rebates r
  order by r.rebate_name, r.invoice_date desc
),
standing as (
  select coalesce(sum(rebate_pct_rate), 0)::numeric as pct,
         count(*) filter (where rebate_pct_rate is null) as rateless_lines
  from rebate_latest
  where category in ('trade_allowance','autoship','damages','freight',
                     'coop_marketing','ad_spend','satisfaction_guarantee')
),

ads as (
  select a.chewy_sku,
         sum(a.spend)                                as spend,
         sum(a.direct_units)                         as direct_units,
         sum(a.direct_sales)                         as direct_sales,
         case when sum(a.impressions) > 0
              then sum(a.chewy_list_price * a.impressions)
                   / nullif(sum(a.impressions), 0)
              else max(a.chewy_list_price) end       as list_price,
         min(a.date)                                 as first_day,
         max(a.date)                                 as last_day
  from chewy_ad_spend a cross join params p
  where a.date >= current_date - p.win_days
  group by a.chewy_sku
),

base as (
  select p.master_id,
         p.sp_sku,
         p.chewy_sku,
         p.brand,
         p.title,
         p.case_qty,
         cc.item_name,
         cc.msrp,
         cc.map_price,
         cc.cost          as catalog_cost,
         cc.purchase_uom,
         -- v10.69 COGS preference, in the app's own order.
         coalesce(pc.chewy_cogs, pc.landed_cost, pc.dtc_cogs, pc.amazon_cogs) as cogs_pu,
         case when pc.chewy_cogs  is not null then 'chewy_cogs'
              when pc.landed_cost is not null then 'landed_cost'
              when pc.dtc_cogs    is not null then 'dtc_cogs'
              when pc.amazon_cogs is not null then 'amazon_cogs'
              end as cogs_source,
         ad.spend, ad.direct_units, ad.direct_sales, ad.list_price,
         ad.first_day, ad.last_day
  from products p
  left join chewy_catalog cc on cc.chewy_sku = p.chewy_sku
  left join product_cogs  pc on pc.master_id = p.master_id
  left join ads           ad on ad.chewy_sku = p.chewy_sku
  where p.chewy_sku is not null and p.chewy_sku <> ''
    and coalesce(p.active, true) = true
),

-- Port of chewyCatalogPricePerEach(): a case cost is divided by the case qty.
priced as (
  select b.*,
         case
           when b.catalog_cost is null or b.catalog_cost <= 0 then null
           when upper(trim(coalesce(b.purchase_uom,''))) in ('EA','EACH','UN','UNIT','E')
             then b.catalog_cost
           when upper(trim(coalesce(b.purchase_uom,''))) in ('CS','CASE','CA','CTN','CT')
             then case when coalesce(b.case_qty,0) > 0
                       then b.catalog_cost / b.case_qty end
           end as wholesale_pu,
         case
           when b.catalog_cost is null or b.catalog_cost <= 0 then 'no catalog cost'
           when upper(trim(coalesce(b.purchase_uom,''))) in ('EA','EACH','UN','UNIT','E') then null
           when upper(trim(coalesce(b.purchase_uom,''))) in ('CS','CASE','CA','CTN','CT')
             then case when coalesce(b.case_qty,0) > 0 then null else 'no case qty' end
           else 'unknown purchase UOM'
           end as price_gap
  from base b
),

final as (
  select pr.*,
         s.pct as standing_pct,
         -- net invoice after the standing allowance, then COGS out
         round(pr.wholesale_pu * (1 - s.pct / 100.0), 4)            as net_invoice_pu,
         round(pr.wholesale_pu * (1 - s.pct / 100.0) - pr.cogs_pu, 4) as contrib_pu,
         coalesce(pr.list_price, pr.map_price, pr.msrp)             as shelf_price,
         case when pr.list_price is not null then 'Chewy Ads list price'
              when pr.map_price  is not null then 'MAP'
              when pr.msrp       is not null then 'MSRP'
              end                                                   as shelf_price_source,
         p.min_units_for_confidence
  from priced pr cross join standing s cross join params p
)

select
  sp_sku                as "SKU",
  chewy_sku             as "Chewy Item",
  brand                 as "Brand",
  coalesce(title, item_name) as "Product Title",
  shelf_price           as "Price",
  shelf_price_source    as "Price Basis",
  msrp                  as "MSRP list",
  wholesale_pu          as "Wholesale per Each",
  standing_pct          as "Standing Allowance pct",
  net_invoice_pu        as "Net Invoice per Unit",
  cogs_pu               as "COGS per Unit",
  cogs_source           as "COGS Source",
  contrib_pu            as "Non-Ad Profit",
  -- /!\ RETAIL BASIS, to compare against what Chewy Ads reports.
  round(shelf_price / nullif(contrib_pu, 0), 2)                      as "Break Even ROAS",
  round(contrib_pu / nullif(shelf_price, 0) * 100, 2)                as "Break Even ACOS pct",
  -- and the same margin over the dollar we actually collect
  round(contrib_pu / nullif(net_invoice_pu, 0) * 100, 2)             as "Break Even ACOS pct invoice",
  round(contrib_pu / nullif(net_invoice_pu, 0) * 100, 2)             as "GM pct",
  spend                 as "Actual Ad Spend window",
  direct_units          as "Ad Units window",
  direct_sales          as "Ad Sales window retail",
  round(direct_sales / nullif(spend, 0), 2)                          as "Realised ROAS",
  round(spend / nullif(direct_sales, 0) * 100, 2)                    as "Actual ACOS pct",
  round(direct_sales / nullif(spend, 0)
        - shelf_price / nullif(contrib_pu, 0), 2)                    as "Headroom ROAS x",
  case when coalesce(direct_units, 0) < min_units_for_confidence
       then 'LOW VOLUME - under ' || min_units_for_confidence || ' ad units'
       else '' end                                                   as "Confidence Flag",
  coalesce(
    price_gap,
    case when cogs_pu is null then 'no COGS on file' end,
    case when contrib_pu <= 0 then 'contribution is zero or negative - no break-even' end,
    case when shelf_price is null then 'no list, MAP or MSRP price on file' end
  )                                                                  as "Data Gap",
  coalesce(first_day, current_date - 90)                             as "Window Start",
  coalesce(last_day, current_date)                                   as "Window End"
from final
order by brand, coalesce(spend, 0) desc, sp_sku
