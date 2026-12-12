-- v12.150 — per-item Walmart ad spend, and the field that joins it to a product
--
-- Jason, 2026-12-12: "we need it to the product level, let's build the report
-- in walmart connect" ... "i should have the item id stored on the app for
-- walmart" ... "create a new field and i can match on upload"
--
-- ⚠ WALMART HAS TWO ITEM IDENTIFIER NAMESPACES AND WE ONLY STORED ONE.
--
--   products.walmart_item_id        9 digits   678994669, 681690742
--                                   the SUPPLIER item number, off the
--                                   Scintilla / Luminate Ecom Sales export.
--                                   Filled on 32 products today.
--
--   the Ad Center "Item Id"        11 digits   16951421014, 18959200792
--                                   the walmart.com ONLINE item id, which is
--                                   what every advertising report is keyed on.
--
-- Measured 2026-12-12 against the 33 item ids in Jason's first item-level
-- export: the overlap between the two sets is ZERO. They are not the same
-- number in a different format, so one column cannot carry both — which is why
-- this adds a second field rather than widening the first (hard rule 3a: a
-- different identifier is a different measure and gets its own name).
--
-- ⚠ AND IT IS NOT BACKFILLED BY A NAME MATCH. Driven on the real export, a
-- token match of the ad report's Item Name against our titles collapsed 33 ad
-- item ids onto 23 products: four different toys (Shark Kicker, Lizard,
-- Jellyfish, Spider Wand) all landed on SP-0207 because they share the words
-- "Refillable Catnip Plush". A mapping that silently attributes one product's
-- ad spend to another is worse than no mapping, so the column starts NULL and
-- is filled by the operator at upload time against a searchable picker.

-- ── 1 ─ the join field ────────────────────────────────────────────────────
alter table products
  add column if not exists walmart_online_item_id text;

comment on column products.walmart_online_item_id is
  'Walmart.com ONLINE item id (11 digits), as Walmart Connect Ad Center reports it in the "Item Id" dimension. NOT products.walmart_item_id, which is the 9-digit supplier item number from the Scintilla Ecom Sales export. Set at upload time on the Walmart Ads - Item x Day card.';

-- One online item id names exactly one product. Partial, so the 500+ products
-- that carry no Walmart listing are not forced to collide on null.
create unique index if not exists products_walmart_online_item_id_key
  on products (walmart_online_item_id)
  where walmart_online_item_id is not null;

-- ── 2 ─ the per-item ad feed ──────────────────────────────────────────────
-- One row per (item id x date). The export splits on Item Name as well, and
-- Walmart emits whatever the listing title was at the time — 33 of 34 item ids
-- came back carrying more than one name, one carried five (including the
-- literal string "null"), and 50 (item, date) pairs arrived split across up to
-- three rows. The parser SUMS those before it gets here, so this table is one
-- row per item per day and item_name is the longest non-null variant seen.
create table if not exists walmart_ad_item_daily (
  id                bigserial primary key,
  date              date        not null,
  item_id           text        not null,
  item_name         text,
  account           text,
  region            text        default 'US',
  attribution_days  smallint    default 14,

  impressions       bigint      default 0,
  clicks            bigint      default 0,
  spend             numeric(14,4) default 0,

  -- ⚠ ADVERTISED vs OTHER IS THE WHOLE POINT OF THE SPLIT. Walmart credits
  -- attributed sales to the item the shopper BOUGHT, which is often not the
  -- item that ran the ad. Only the advertised half belongs to this item's own
  -- break-even; the other half is halo and is carried beside it, never summed
  -- into the per-SKU ROAS.
  units_total       bigint,
  units_advertised  bigint,
  units_other       bigint,
  sales_total       numeric(14,4),
  sales_advertised  numeric(14,4),
  sales_other       numeric(14,4),

  in_store_sales       numeric(14,4),
  in_store_advertised  numeric(14,4),
  in_store_other       numeric(14,4),
  in_store_units       bigint,
  in_store_orders      bigint,

  ntb_orders        bigint,
  ntb_sales         numeric(14,4),
  ntb_units         bigint,

  uploaded_at       timestamptz default now()
);

-- Re-uploading an overlapping window replaces rather than doubles.
create unique index if not exists walmart_ad_item_daily_key
  on walmart_ad_item_daily (item_id, date, coalesce(account, ''), coalesce(region, 'US'));

create index if not exists walmart_ad_item_daily_date_idx
  on walmart_ad_item_daily (date);
create index if not exists walmart_ad_item_daily_item_idx
  on walmart_ad_item_daily (item_id);

comment on table walmart_ad_item_daily is
  'Walmart Connect Ad Center custom report, split Item Id x Item Name x Date (Day), 14-day attribution. Joins to products via products.walmart_online_item_id = item_id. Item id 1001 is NOT a product: it is the Sponsored Video player-click / Sponsored Brands logo bucket and is stored as-is, unmapped, on purpose.';

alter table walmart_ad_item_daily enable row level security;

drop policy if exists walmart_ad_item_daily_authenticated_all on walmart_ad_item_daily;
create policy walmart_ad_item_daily_authenticated_all
  on walmart_ad_item_daily for all to authenticated
  using (true) with check (true);

grant select, insert, update, delete on walmart_ad_item_daily to authenticated;
grant usage, select on sequence walmart_ad_item_daily_id_seq to authenticated;

-- Verify:
--   select column_name, data_type from information_schema.columns
--    where table_name = 'walmart_ad_item_daily' order by ordinal_position;
--   select count(*) from products where walmart_online_item_id is not null;
--   select policyname, cmd from pg_policies where tablename = 'walmart_ad_item_daily';
