-- v12.73b — set is_parent_asin on the variation parents Amazon already named
--
-- Jason: "can you also give me a query to update these items with the parent
--         asin flag?"
--
-- Run supabase_v12_73_parent_asin.sql FIRST — this needs the column.
--
-- /!\ RUN STEP 1 AND LOOK AT IT BEFORE RUNNING STEP 2. Every row it returns is
-- about to be hidden from every page in the app.
--
-- The detector is `amazon_sales_traffic.parent_asin`, the only feed that
-- carries it. A product qualifies when its ASIN is the parent of at least one
-- OTHER ASIN, and it has never sold a unit. Measured 2026-12-02: 15 rows, each
-- with 2 to 17 children and 0 units all time, so nothing is borderline.
--
-- /!\ THE ZERO-UNITS TEST IS THE SAFETY RAIL, not decoration. A real SKU that
-- once had variations would be caught by the parent test alone; it cannot be
-- caught by both. Keep it on any re-run.


-- ─────────────────────────────────────────────────────────────────────
-- STEP 1 — preview. Read this list before you change anything.
-- ─────────────────────────────────────────────────────────────────────
with par as (
  select distinct parent_asin as a
  from amazon_sales_traffic
  where parent_asin is not null and parent_asin <> asin
)
select p.master_id,
       p.asin,
       p.active,
       p.title,
       (select count(distinct t.asin) from amazon_sales_traffic t
        where t.parent_asin = p.asin and t.asin <> p.asin) as children,
       coalesce((select sum(sw.units_ordered) from sales_weekly sw
                 where sw.master_id = p.master_id), 0) as units_all_time
from products p
join par on par.a = p.asin
where coalesce((select sum(sw.units_ordered) from sales_weekly sw
                where sw.master_id = p.master_id), 0) = 0
  and p.is_parent_asin is not true
order by children desc, p.master_id;


-- ─────────────────────────────────────────────────────────────────────
-- STEP 2 — set the flag. `returning` prints exactly what changed.
-- Idempotent: the `is not true` test means a re-run touches nothing.
-- ─────────────────────────────────────────────────────────────────────
with par as (
  select distinct parent_asin as a
  from amazon_sales_traffic
  where parent_asin is not null and parent_asin <> asin
)
update products p
set is_parent_asin = true
where p.asin in (select a from par)
  and coalesce((select sum(sw.units_ordered) from sales_weekly sw
                where sw.master_id = p.master_id), 0) = 0
  and p.is_parent_asin is not true
returning p.master_id, p.asin, p.active, p.title;


-- ─────────────────────────────────────────────────────────────────────
-- ROLLBACK — clears every flag this set, and nothing a human set by hand
-- afterwards would survive either, so re-run STEP 2 if you undo by mistake.
-- ─────────────────────────────────────────────────────────────────────
-- update products set is_parent_asin = false where is_parent_asin;


-- ─────────────────────────────────────────────────────────────────────
-- AFTERWARDS — what it did, and what it did not reach.
-- ─────────────────────────────────────────────────────────────────────
-- select count(*) as flagged from products where is_parent_asin;
--
-- Detected parents that are NOT rows in `products` (nothing to flag; they
-- have never been imported as products):
--   with par as (
--     select distinct parent_asin as a from amazon_sales_traffic
--     where parent_asin is not null and parent_asin <> asin)
--   select par.a as parent_asin from par
--   where not exists (select 1 from products p where p.asin = par.a);
