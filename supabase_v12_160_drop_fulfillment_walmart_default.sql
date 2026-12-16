-- v12.160 - product_cogs.fulfillment_walmart stops defaulting to 0.10
--
-- Jason, 2026-12-16: "whenever i create a new product, Fulfill WM is being
-- set. this is driving me nuts"
--
-- v12.142 added the column with DEFAULT 0.10 so the backfill would reach every
-- existing row in one statement. The default stayed on the column, so Postgres
-- has been writing 0.10 into every product_cogs row created since - a figure
-- nobody typed, on a product that is usually not sold through Walmart at all.
--
-- Measured on the live table before writing this, read-only:
--
--   fulfillment_walmart = 0.10        650 rows
--   fulfillment_walmart IS NULL         5 rows
--   of those 650, actually on Walmart   33 rows
--   rows whose ONLY cost is this one    18 rows
--
-- Dropping the default moves NO money: the 33 Walmart products keep the 0.10
-- they already carry, so the Cost to Walmart tab is unchanged to the cent.

ALTER TABLE product_cogs ALTER COLUMN fulfillment_walmart DROP DEFAULT;

-- Verify (expect column_default to come back NULL):
--
-- SELECT column_name, column_default
-- FROM information_schema.columns
-- WHERE table_name = 'product_cogs' AND column_name = 'fulfillment_walmart';


-- ---------------------------------------------------------------------------
-- OPTIONAL, AND NOT PART OF THE FIX ABOVE. Run this only if you also want the
-- 617 non-Walmart rows cleared of the 0.10 they were given by the default.
-- It changes no figure on the Walmart tabs, because those products are not on
-- them - but it does change product_cogs rows, so it is deliberately separate.
--
-- UPDATE product_cogs c
--    SET fulfillment_walmart = NULL
--  WHERE c.fulfillment_walmart = 0.10
--    AND NOT EXISTS (SELECT 1 FROM walmart_cost_per_each w
--                     WHERE w.master_id = c.master_id);
