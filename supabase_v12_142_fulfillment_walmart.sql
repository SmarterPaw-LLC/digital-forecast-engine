-- v12.142 — product_cogs.fulfillment_walmart
--
-- Jason, 2026-12-11: "walmart cogs/u on the walmart costing is only pulling in
-- the landed cost, there is no fulfullment cost, this doesn't existing on the
-- COGS page. i need a Fulfill WM column. default all to .10/unit. The cost to
-- walmart should have this total cost in its cogs/u"
--
-- This is v10.44's Chewy defect one channel over. walmartPnlCogs() resolved
-- landed_cost (falling back to dtc_cogs, then amazon_cogs) and nothing else, so
-- a 1P unit on a pallet to a Walmart DC was costed as though it got there free
-- — and every Walmart margin, GM % and contribution figure in the app read
-- better than reality.
--
-- ⚠ DEFAULT 0.10 BACKFILLS EXISTING ROWS. Postgres 11+ fills a non-volatile
-- default on ADD COLUMN, which is the intent here — $0.10 is the fleet-wide
-- starting point, overridable per product on the COGS page. The explicit UPDATE
-- below covers a column that already exists carrying nulls, so re-running this
-- file is safe.
--
-- ⚠ AND THERE IS DELIBERATELY NO walmart_cogs TOTAL COLUMN. The other three
-- channels store a derived total that can be overridden; Walmart does not, so
-- the Walmart P&L adds this block to landed at read time. Adding a key to the
-- app's COGS_DERIVED_INPUTS registry without a column behind it would make the
-- Costing tab's COGS editor upsert a column that does not exist and refuse
-- every save.

alter table product_cogs
  add column if not exists fulfillment_walmart numeric(12,4) default 0.10;

update product_cogs
   set fulfillment_walmart = 0.10
 where fulfillment_walmart is null;

comment on column product_cogs.fulfillment_walmart is
  'Per-unit cost to get the unit to Walmart (1P ship-to-DC). Building block: the Walmart P&L reads landed_cost + fulfillment_walmart as COGS/u. No stored total column. Defaults to 0.10.';

-- No RLS / grant work needed: a new column on an existing table inherits both.

-- Verify:
--   select count(*) total,
--          count(fulfillment_walmart) set_rows,
--          min(fulfillment_walmart) min, max(fulfillment_walmart) max
--     from product_cogs;
