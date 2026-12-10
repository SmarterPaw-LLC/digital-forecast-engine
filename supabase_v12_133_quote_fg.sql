-- v12.133 — the Costing tab's FG cost is its own field, not the COGS table's.
--
-- Jason, 2026-12-10: "i don't want the costing tab to write to the COGS table,
-- please break this link - it is not 1:1."
--
-- Since v12.97 the Costing tab wrote its quoted FG cost into
-- product_cogs.landed_cost and then RE-DERIVED amazon_cogs / dtc_cogs /
-- chewy_cogs from it. That made a quote for a product being costed overwrite
-- the established cost stack every other margin surface in the app reads.
-- They are two different numbers:
--
--   quote_fg     what this supplier quoted, for this run, on this tab
--   landed_cost  the established landed cost the COGS table carries
--
-- The Costing tab writes the first and only ever READS the second. Changing
-- the COGS table from that tab is now an explicit edit in its own section.
--
-- Run this in the Supabase SQL editor. Both statements are idempotent and
-- nothing is dropped.

-- 1 ─ the quoted FG cost ---------------------------------------------------
alter table public.product_cogs
  add column if not exists quote_fg numeric;

comment on column public.product_cogs.quote_fg is
  'Costing tab: the quoted finished-goods cost per selling unit for this product, as costed on the Costing tab. Normally the sum of cost_lines; a figure typed over that total is kept here. NOT landed_cost - the COGS table''s landed cost is the established figure every margin surface reads, and this tab never writes it.';

-- 2 ─ carry the quotes already made into the new field ---------------------
-- /!\ landed_cost IS NOT CLEARED. Until today a quote WAS written there, so
-- every product carrying cost_lines has its quote in that column. This copies
-- it across so nothing costed before v12.133 is lost, and it is safe to run
-- twice: it only fills a quote_fg that is not already set.
--
-- /!\ AND IT IS SCOPED TO ROWS THAT WERE COSTED ON THAT TAB. A product with
-- a landed_cost and no cost_lines was never quoted here, so copying its
-- established cost in would invent a quote nobody made.
update public.product_cogs
   set quote_fg = landed_cost
 where quote_fg is null
   and landed_cost is not null
   and cost_lines is not null;

-- 3 ─ the grant, in case the table's grants were made per column -----------
grant select, insert, update (quote_fg) on public.product_cogs to authenticated;

-- 4 ─ verify ---------------------------------------------------------------
select column_name, data_type
  from information_schema.columns
 where table_name = 'product_cogs'
   and column_name in ('quote_fg', 'landed_cost', 'cost_lines')
 order by column_name;

select count(*) filter (where cost_lines is not null)            as costed_products,
       count(*) filter (where quote_fg is not null)              as with_a_quote,
       count(*) filter (where quote_fg is not null
                          and landed_cost is not null
                          and quote_fg <> landed_cost)           as quote_differs_from_landed
  from public.product_cogs;

-- rollback
-- alter table public.product_cogs drop column if exists quote_fg;
