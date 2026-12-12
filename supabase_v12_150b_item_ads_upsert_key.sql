-- v12.150b — make walmart_ad_item_daily's unique key upsertable
--
-- /!\ v12.150 SHIPPED AN EXPRESSION INDEX AND PostgREST CANNOT UPSERT ONTO ONE.
--
--   create unique index ... on walmart_ad_item_daily
--     (item_id, date, coalesce(account, ''), coalesce(region, 'US'));
--
-- `on_conflict` takes a list of COLUMN NAMES and needs a unique constraint on
-- exactly those columns; a coalesce() expression index does not satisfy it, so
-- every re-upload would have failed with "there is no unique or exclusion
-- constraint matching the ON CONFLICT specification" — or, worse, inserted a
-- second row for a day already loaded and doubled that day's spend.
--
-- walmart_ad_campaign_daily beside it already does this correctly, on plain
-- columns, and this converges on it (hard rule #4). The coalesce was there to
-- stop two NULL accounts counting as different rows; NOT NULL defaults do the
-- same job and are what the upsert can name.

update walmart_ad_item_daily set account = '' where account is null;
update walmart_ad_item_daily set region  = 'US' where region  is null;

alter table walmart_ad_item_daily alter column account set default '';
alter table walmart_ad_item_daily alter column account set not null;
alter table walmart_ad_item_daily alter column region  set default 'US';
alter table walmart_ad_item_daily alter column region  set not null;

drop index if exists walmart_ad_item_daily_key;

create unique index if not exists walmart_ad_item_daily_uniq
  on walmart_ad_item_daily (date, region, account, item_id);

-- Verify:
--   select indexname, indexdef from pg_indexes
--    where tablename = 'walmart_ad_item_daily';
--   select column_name, is_nullable, column_default
--     from information_schema.columns
--    where table_name = 'walmart_ad_item_daily'
--      and column_name in ('account', 'region');
