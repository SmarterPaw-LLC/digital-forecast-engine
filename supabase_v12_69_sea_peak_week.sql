-- v12.69 — where a seasonal product's peak actually falls
--
-- Jason: "on the seasonality page, how do i define the sesonality period for
--         seasonality limited new items? ... eg rudolf rollies are christmas
--         items"
--
-- You could not, and the shape on offer was timed for the wrong holiday.
-- Measured from the templates themselves on 2026-12-01:
--
--     seasonal_limited   peak W43 (~Oct 20) 6.00x   W50 0.80x  W51 0.40x  W52 0.20x
--     seasonal           peak W46 (~Nov 10) 3.50x   W50 2.00x  W51 2.50x  W52 1.50x
--
-- So `seasonal_limited` is a HALLOWEEN curve. SP-0560 Rudolph's Rollies — a
-- Christmas item — was carrying it, which forecast it to peak in late October
-- and run at 40% of baseline in Christmas week. It was moved to `seasonal` as
-- an immediate improvement, but that still peaks three weeks early.
--
-- This column is the real fix: ONE number per product saying which week its
-- demand peaks. The template's SHAPE is kept — how sharp the peak is, how long
-- the shoulders run — and only its POSITION moves, wrapping around the year.
-- The same control therefore covers Halloween (W43), Christmas (W50), Easter
-- and summer items without a new curve per holiday.
--
-- ⚠ IT IS INERT UNTIL SET. A null changes nothing: every product keeps the
-- curve it has today, byte for byte. There is no backfill and there must not
-- be one — guessing a peak for 668 products would silently move every forecast
-- in the catalogue.
--
-- ⚠ IT SHIFTS THE TEMPLATE, NEVER A MEASURED CURVE. A product on
-- sea_method='calculated' with enough weeks is using its OWN history, and
-- rotating that would be overwriting measurement with an assumption. The shift
-- applies to the seasonal / seasonal_limited / category-default templates, and
-- to the fallback HALF of a 'mix' — not to the calculated half.

alter table public.products
  add column if not exists sea_peak_week smallint;

-- 1..52, or null for "use the template as it comes".
do $$
begin
  if not exists (
    select 1 from pg_constraint where conname = 'products_sea_peak_week_range'
  ) then
    alter table public.products
      add constraint products_sea_peak_week_range
      check (sea_peak_week is null or (sea_peak_week between 1 and 52));
  end if;
end $$;

comment on column public.products.sea_peak_week is
  'v12.69 — ISO week (1-52) this product''s demand peaks. Rotates the FALLBACK '
  'seasonal template so its own peak lands on this week, preserving the '
  'template''s shape. Null = no rotation. Never applied to a calculated or '
  'manual curve, which are the product''s own measured history.';

-- No RLS change: `products` already carries its policy and grants.
--
-- Check:
--   select master_id, title, seasonal_type, sea_method, sea_peak_week
--   from products where sea_peak_week is not null order by master_id;
--
-- Suggested first row (Christmas, the week containing Dec 25 in most years):
--   update products set sea_peak_week = 50 where master_id = 'SP-0560';
