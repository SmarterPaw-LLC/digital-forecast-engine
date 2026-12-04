-- v12.77 - the two terms of a landed cost that had nowhere to live.
--
-- The COGS page has defined products' Landed column as "FOB + freight + import
-- duty" since v4.x, and the app has never held a single one of those three
-- terms - only the answer, typed in by hand. These two columns are the per
-- product half of the quotation. The other half (the ocean rate per CBM and
-- the duty rate) is company-wide and lives in app_settings under
-- 'costing_freight', so it needs no migration.
--
-- /!\ UNITS PER MASTER CARTON IS NOT HERE, because products.case_qty already
-- means exactly that and Inventory Planning's Cases column already divides by
-- it. A second column would be one measure under two labels.
--
-- Safe to run more than once. Nothing is backfilled and no existing value
-- moves: both columns are null on every row until a quotation is entered on
-- Costing -> Channel Margins.

alter table public.products    add column if not exists carton_cbm numeric;
alter table public.product_cogs add column if not exists fob_cost   numeric;

comment on column public.products.carton_cbm is
  'Cubic metres per master carton, from the supplier quotation packing block '
  '(L x W x H cm / 1,000,000). Divided by products.case_qty to get CBM per '
  'unit, which is what inbound ocean freight is charged on for light bulky '
  'goods. Set on Costing -> Channel Margins.';

comment on column public.product_cogs.fob_cost is
  'Quoted unit price at the port of origin, before inbound freight and import '
  'duty. The first term of landed_cost, which is FOB + freight + duty. Set on '
  'Costing -> Channel Margins.';

-- Verify.
select table_name, column_name, data_type
  from information_schema.columns
 where table_schema = 'public'
   and (table_name = 'products'     and column_name = 'carton_cbm'
     or table_name = 'product_cogs' and column_name = 'fob_cost')
 order by table_name;

-- Rollback, if it is ever wanted:
--   alter table public.products     drop column if exists carton_cbm;
--   alter table public.product_cogs drop column if exists fob_cost;
