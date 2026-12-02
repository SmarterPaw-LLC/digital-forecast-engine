-- v12.73 — a parent ASIN is a listing container, not a product
--
-- Jason: "Some listings flow through from amazon that are parent ASINs. i need
--         a way to flag these on the product card so they don't appear anywhere
--         on the pages. I also need a way to access these parent ASINs from the
--         settings menu"
--
-- Measured on the live database, 2026-12-02, from amazon_sales_traffic (the
-- only feed that carries parent_asin):
--
--     28  true variation parents (parent of at least one child that is not itself)
--     15  of those exist as rows in `products`
--      0  of those 15 carry a single unit in sales_weekly, all time
--      9  of those 15 are sitting in the "needs review" backlog
--      6  of those 15 are active = true, so they appear on the pages today
--
-- And the flagging today is inconsistent: 9 of the 15 are active=false, 7 carry
-- "Parent" in the title, and the two sets only partly overlap. Neither is a
-- reliable marker, which is why this needs a field of its own.
--
-- /!\ IT IS NOT THE SAME AS active = false. A deprecated product is a real SKU
-- we stopped selling - its history is real and must keep counting in every
-- trailing window. A parent ASIN has no history of its own and never will; it
-- is a container Amazon emits so the variations have somewhere to hang. Folding
-- the two into one boolean would make "inactive" mean two things, which is the
-- one-label-one-measure rule this project keeps relearning.
--
-- /!\ NO BACKFILL. The detector below is good enough to build a worklist from,
-- and not good enough to write 15 rows on its own: a parent that has never
-- appeared in a Sales & Traffic report would be missed, and a legitimate SKU
-- that once had variations would be wrongly flagged. The app surfaces the
-- candidates and the operator confirms each one.

alter table public.products
  add column if not exists is_parent_asin boolean not null default false;

comment on column public.products.is_parent_asin is
  'v12.73 — this ASIN is an Amazon variation PARENT: a listing container with '
  'no sellable units of its own. Excluded from every product list, forecast, '
  'inventory plan and export. Distinct from active=false, which marks a real '
  'SKU that was discontinued and whose history still counts.';

-- Reading the catalogue is enough to find the candidates; the app runs this.
create index if not exists products_is_parent_asin_idx
  on public.products (is_parent_asin) where is_parent_asin;

-- No RLS change: `products` already carries its policy and grants.
--
-- Check:
--   select master_id, asin, title, active, is_parent_asin
--   from products where is_parent_asin order by master_id;
--
-- The candidate list the Settings view is built from:
--   with par as (
--     select distinct parent_asin as a from amazon_sales_traffic
--     where parent_asin is not null and parent_asin <> asin)
--   select p.master_id, p.asin, p.title, p.active, p.is_parent_asin
--   from products p join par on par.a = p.asin
--   order by p.is_parent_asin, p.master_id;
