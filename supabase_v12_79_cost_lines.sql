-- v12.79 — a cost stack is a list of NAMED LINES, and a product has a SIZE.
--
-- Jason: "i basically need to be able to add all the details from the cat
-- treat spreadsheet."
--
-- v12.77 gave the Costing tab three fixed boxes — FOB, inbound freight, import
-- duty — which is an IMPORT stack. Cat_Treat_Costing.xlsx is a DOMESTIC
-- TOLLING stack: tolling charged per ounce of fill, then catnip, packaging and
-- inbound delivery per bag. Two hardcoded cards would be the divergence hard
-- rule #1 forbids, so the card generalises to named lines over four bases
-- ($/unit, $/size, $/CBM, % of goods) and the import stack becomes one preset.
--
-- Run this in the Supabase SQL editor. Every statement is `if not exists`,
-- nothing is dropped, and the one backfill is idempotent.

-- 1 ─ the per-product cost lines ------------------------------------------
alter table public.product_cogs
  add column if not exists cost_lines jsonb;

comment on column public.product_cogs.cost_lines is
  'Costing tab: per-product rate for each named cost line, keyed by line key - {"tolling":0.28,"ingredient":0.02}. The line DEFINITIONS (key, label, basis, shared) and the shared rates live in app_settings.costing_lines. Alternate-supplier rates are keyed "<key>__alt".';

-- 2 ─ the product size the $/size lines are charged on ---------------------
alter table public.products
  add column if not exists unit_size numeric;
alter table public.products
  add column if not exists unit_size_uom text;

comment on column public.products.unit_size is
  'Costing tab: fill per selling unit, in unit_size_uom - the 2.25 in "2.25 oz bag". Drives every $/size cost line, the per-size view and the minimum-run conversion.';
comment on column public.products.unit_size_uom is
  'Costing tab: oz | lb | g | kg | ea. Nothing converts an ea to a weight, so a minimum run in lb against a size in ea reports a gap rather than a number.';

-- 3 ─ the minimum run the quoted rate is tied to ---------------------------
alter table public.products
  add column if not exists min_run_qty numeric;
alter table public.products
  add column if not exists min_run_uom text;

comment on column public.products.min_run_qty is
  'Costing tab: supplier MOQ for this formula, in min_run_uom. Divided by unit_size to say how many selling units one run makes.';
comment on column public.products.min_run_uom is
  'Costing tab: oz | lb | g | kg | ea, the same registry as unit_size_uom.';

-- 4 ─ carry v12.77's fob_cost into the line list ---------------------------
-- /!\ fob_cost IS NOT DROPPED. Jason ran supabase_v12_77_landed_cost.sql and
-- the column holds real figures; the app keeps writing it as a mirror of the
-- "fob" line so it stays queryable from SQL. This copies what is already
-- there INTO cost_lines so nothing typed against v12.77 is lost, and it is
-- safe to run twice: it only fills a key that is not already set.
update public.product_cogs
   set cost_lines = coalesce(cost_lines, '{}'::jsonb) || jsonb_build_object('fob', fob_cost)
 where fob_cost is not null
   and (cost_lines is null or not (cost_lines ? 'fob'));

-- 5 ─ verify ---------------------------------------------------------------
select table_name, column_name, data_type
  from information_schema.columns
 where (table_name = 'product_cogs' and column_name in ('cost_lines', 'fob_cost'))
    or (table_name = 'products'
        and column_name in ('unit_size', 'unit_size_uom', 'min_run_qty', 'min_run_uom', 'carton_cbm'))
 order by table_name, column_name;

select count(*) as rows_with_a_fob_line
  from public.product_cogs
 where cost_lines ? 'fob';

-- rollback (nothing here needs it; left so the change is reversible)
-- alter table public.product_cogs drop column if exists cost_lines;
-- alter table public.products drop column if exists unit_size;
-- alter table public.products drop column if exists unit_size_uom;
-- alter table public.products drop column if exists min_run_qty;
-- alter table public.products drop column if exists min_run_uom;
