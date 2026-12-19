#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""What period does each feed's date column actually cover?

Jason, 2026-12-19: "can you please create some kind of system to remember what
dates the reports pull using? you keep running into this over and over"

THE REGISTRY BELOW IS THE ANSWER. Read it before writing any query, column
label or freshness rule that touches a feed's dates. Do not re-derive it from
the data and do not ask again - if something here is wrong, fix it HERE and
re-run, so the answer moves for everybody at once.

Run it:   python feed_calendar.py            (check the registry against the DB)
          python feed_calendar.py --md       (emit FEED_CALENDAR.md)

/!\ THE TWO FACTS THAT KEEP BITING

1. A STORED DATE IS A LABEL, NOT NECESSARILY THE FIRST DAY OF THE PERIOD.
   A row reading week_start = 2026-12-07 covers 2026-12-06 .. 2026-12-12, so
   calling it "week of Dec 7" names a day the week did not start on.

   /!\ AND THAT IS OUR CHOICE, NOT AMAZON'S. Amazon's SKU Economics report
   is Sunday-Saturday and parseSkuEconomics REFUSES a file whose range is
   not - but the dashboard keys every weekly feed on a Monday, Chewy and
   Walmart included, so the importer maps Amazon's Sunday start forward one
   day. Its own comment records why: ISO 8601 treats Sunday as the LAST day
   of its week, which filed a Sun-May-3 upload under week_start = Apr 27,
   a different month from the one the uploader looked in. One consistent
   Monday key across every feed, at the cost of the key sitting one day
   INSIDE the Amazon period.

2. "VERIFIED" AND "ASSUMED" ARE DIFFERENT THINGS and the difference is the
   whole point of this file. Chewy ships its own week_end, so its span is a
   measurement. No Amazon weekly feed ships one, so Amazon's span had to be
   proved against daily ad spend - and until it was, three releases carried it
   as an assumption nobody had checked.

`start_off` / `end_off` are DAYS RELATIVE TO THE STORED DATE. A period of
(-1, +5) means the period runs from the stored date minus one day through the
stored date plus five. (0, 0) is a single day. None means the row is a point
in time rather than a span, so no period can be stated.
"""
import os, io, sys, json, datetime, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__)) or '.'
URL = 'https://yjcnuyoaemlipvuinptp.supabase.co'
ANON = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.'
        'eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InlqY251eW9hZW1saXB2dWlucHRwIiwicm9sZSI6ImFub24i'
        'LCJpYXQiOjE3NzgyNTY4NjcsImV4cCI6MjA5MzgzMjg2N30.'
        'CACwOGjnC370ZPjKlXG4dDpU9bVwCP4JDBD451WvwaM')

DOW = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

# ══════════════════════════════════════════════════════════════════════════
# THE REGISTRY. One entry per feed that carries uploaded_at.
#
#   col        the date column the app reads
#   grain      day | week | month | year | snapshot | event
#   dow        day-of-week the stored date must land on, or None
#   start_off  period start, in days from the stored date
#   end_off    period end, in days from the stored date
#   means      what the stored date IS, in words
#   proof      how we know. Begins "VERIFIED" or "ASSUMED".
# ══════════════════════════════════════════════════════════════════════════
CALENDAR = {
    # ---- Amazon weekly: a Sun-Sat week filed under the Monday inside it ---
    'sku_economics': dict(
        col='week_start', grain='week', dow=1, start_off=-1, end_off=5,
        means='the Monday INSIDE a Sunday-Saturday Amazon week - OUR key, '
              'mapped forward one day from Amazon\'s Sunday start',
        proof='VERIFIED 2026-12-19. Jason: "the sku economics has always been '
              'sun-sat". Proved against amazon_ad_spend daily sponsored_products '
              'over the 6 most recent weeks: the Sun-before..Sat window matches '
              'the weekly sponsored_products_total to ~0.1-0.3% (residual is ad '
              'attribution backfill), where Mon..Sun and the following Sun..Sat '
              'are off by 2-8%.'),
    'sku_economics_eu': dict(
        col='week_start', grain='week', dow=1, start_off=-1, end_off=5,
        means='the Monday INSIDE a Sunday-Saturday Amazon week',
        proof='ASSUMED - same report, same importer, EU marketplaces. Not '
              'separately proved: it carries no ad-spend column to test against.'),
    'sales_weekly': dict(
        col='week_start', grain='week', dow=1, start_off=-1, end_off=5,
        means='the Monday INSIDE a Sunday-Saturday Amazon week',
        proof='ASSUMED - written by parseSkuEconomics alongside sku_economics, '
              'so it inherits that feed\'s week by construction.'),
    'amazon_sales_traffic': dict(
        col='week_start', grain='week', dow=1, start_off=-1, end_off=5,
        means='the Monday INSIDE a Sunday-Saturday Amazon week',
        proof='ASSUMED - Amazon Business Reports, same weekly calendar as SKU '
              'Economics.'),
    'amazon_sales_traffic_snapshot': dict(
        col='period_start', grain='span', dow=None, start_off=0, end_off=None,
        means='the first day of whatever range was exported',
        proof='VERIFIED by construction - the table carries period_end, so the '
              'span is stated rather than inferred. A one-day export lands here '
              'with period_start = period_end, which is the only path to DAILY '
              'Amazon per-ASIN sales.'),

    # ---- Chewy: a real Monday-Sunday week, with its own end column --------
    'chewy_sales_weekly': dict(
        col='week_start', grain='week', dow=1, start_off=0, end_off=6,
        means='the FIRST day of a Monday-Sunday week',
        proof='VERIFIED - the feed ships week_end, and week_end - week_start = 6 '
              'on all 9,776 rows. Measured, not assumed.'),

    # ---- Walmart ----------------------------------------------------------
    'walmart_sales_weekly': dict(
        col='week_start', grain='week', dow=None, start_off=0, end_off=6,
        means='the first day of a Walmart fiscal week (see walmart_calendar_week)',
        proof='ASSUMED. /!\\ walmart_calendar_week is an opaque YYYYWW fiscal '
              'code and week_start is computed from it by convention when the '
              'export carries no date column (v6.57). Not proved against a daily '
              'source.'),

    # ---- daily feeds: the date IS the day ---------------------------------
    'amazon_ad_spend': dict(
        col='date', grain='day', dow=None, start_off=0, end_off=0,
        means='the day the spend occurred',
        proof='VERIFIED by construction - a daily export, one row per day. /!\\ '
              'Ad SALES backfill for ~6 days, so the last few days of any window '
              'read low (see smarterpaw_amazon_attribution_curve).'),
    'chewy_ad_spend': dict(
        col='date', grain='day', dow=None, start_off=0, end_off=0,
        means='the day the spend occurred',
        proof='VERIFIED by construction - daily export.'),
    'walmart_ad_item_daily': dict(
        col='date', grain='day', dow=None, start_off=0, end_off=0,
        means='the day the spend occurred',
        proof='VERIFIED by construction - daily export. /!\\ A wide date range '
              'comes back TRUNCATED from Ad Center and drops the middle (v12.150); '
              'pull one month at a time.'),
    'walmart_ad_campaign_daily': dict(
        col='date', grain='day', dow=None, start_off=0, end_off=0,
        means='the day the spend occurred',
        proof='VERIFIED by construction - daily export.'),
    'walmart_ad_daily': dict(
        col='date', grain='day', dow=None, start_off=0, end_off=0,
        means='the day the spend occurred',
        proof='ASSUMED - 10 rows, last uploaded 2026-11-11. Likely superseded by '
              'walmart_ad_campaign_daily; not confirmed with Jason.'),
    'shopify_sales_daily': dict(
        col='day', grain='day', dow=None, start_off=0, end_off=0,
        means='the day of the order',
        proof='VERIFIED by construction - daily export.'),

    # ---- point-in-time snapshots: NOT a period ----------------------------
    'fba_fee_preview': dict(
        col='snapshot_date', grain='snapshot', dow=None, start_off=None, end_off=None,
        means='the day the fee schedule was read, NOT a period it covers',
        proof='VERIFIED by construction - a point-in-time fee table. /!\\ Summing '
              'or windowing it is meaningless; take the latest snapshot.'),
    'fba_inventory_snapshots': dict(
        col='snapshot_date', grain='snapshot', dow=None, start_off=None, end_off=None,
        means='the day stock on hand was read, NOT a period',
        proof='VERIFIED by construction - point-in-time stock.'),
    'amazon_ads_bulk_upload': dict(
        col='snapshot_date', grain='snapshot', dow=None, start_off=None, end_off=None,
        means='the day the bulk sheet was pulled',
        proof='VERIFIED by construction - a campaign-state dump, not a measurement '
              'of a period.'),
    'walmart_catalog': dict(
        col='period_start', grain='span', dow=None, start_off=0, end_off=None,
        means='the first day of the exported range',
        proof='VERIFIED by construction - the table carries period_end.'),

    # ---- event dates: the date of a thing that happened -------------------
    'fba_shipments': dict(
        col='created_date', grain='event', dow=None, start_off=0, end_off=0,
        means='the day the shipment was created',
        proof='VERIFIED by construction - an event date, not a period.'),
    'fba_shipment_summaries': dict(
        col='created_date', grain='event', dow=None, start_off=0, end_off=0,
        means='the day the shipment was created',
        proof='VERIFIED by construction - an event date.'),
    'chewy_rebates': dict(
        col='invoice_date', grain='event', dow=None, start_off=0, end_off=0,
        means='the date on the invoice',
        proof='VERIFIED by construction - an event date.'),
    'chewy_forecasts': dict(
        col='upload_date', grain='event', dow=None, start_off=None, end_off=None,
        means='/!\\ WHEN WE UPLOADED IT, not any period the forecast covers',
        proof='VERIFIED by construction. /!\\ This is the one feed whose date '
              'column says nothing about the data. Freshness reads it; no analysis '
              'should.'),

    # ---- month-grain reports whose date is the period END ------------------
    # /!\ A THIRD PATTERN, AND THE OPPOSITE OF THE WEEKLY ONE. These eight
    #     store the LAST day of the reporting month, so the stored date IS the
    #     data-thru date and needs no offset - where a weekly row's stored date
    #     is a label sitting one day INSIDE its period. Measured 2026-12-19:
    #     every reporting_date is the final day of its own reporting_month.
    'amazon_sp_search_term': dict(
        col='reporting_date', grain='month', dow=None, start_off=None, end_off=0,
        means='the LAST day of the reporting month, beside a text reporting_month',
        proof='VERIFIED 2026-12-19 - reporting_date is 2026-11-30 for '
              'reporting_month 2026-11, and the same on every month present.'),
    'amazon_sp_campaign_snapshot': dict(
        col='reporting_date', grain='month', dow=None, start_off=None, end_off=0,
        means='the LAST day of the reporting month',
        proof='VERIFIED 2026-12-19 - month end on every row.'),
    'amazon_query_performance_asin': dict(
        col='reporting_date', grain='month', dow=None, start_off=None, end_off=0,
        means='the LAST day of the reporting month',
        proof='VERIFIED 2026-12-19 - month end on every row.'),
    'walmart_ad_campaign': dict(
        col='reporting_date', grain='month', dow=None, start_off=None, end_off=0,
        means='the LAST day of the reporting month. /!\\ start_date and end_date '
              'beside it are the CAMPAIGN FLIGHT, not the report period',
        proof='VERIFIED 2026-12-19 - month end on every row.'),
    'walmart_ad_keyword': dict(
        col='reporting_date', grain='month', dow=None, start_off=None, end_off=0,
        means='the LAST day of the reporting month',
        proof='VERIFIED 2026-12-19 - month end on every row.'),
    'amazon_storage_fees': dict(
        col='charge_date', grain='month', dow=None, start_off=None, end_off=0,
        means='the LAST day of the month charged, beside a text month_of_charge',
        proof='VERIFIED 2026-12-19 - charge_date is 2026-11-30 for month_of_charge '
              '2026-11, and the same on every month present.'),

    # ---- carries uploaded_at and NO data date at all ------------------------
    # /!\ "NO DATE" IS A FACT TO RECORD, NOT A GAP TO LEAVE BLANK. Without an
    #     entry these read as feeds somebody forgot; with one, the next reader
    #     knows the upload date is the only date there is.
    'chewy_catalog': dict(
        col=None, grain='none', dow=None, start_off=None, end_off=None,
        means='/!\\ NO DATA DATE. discontinued_date is a product attribute, not a '
              'report period - the upload date is all there is',
        proof='VERIFIED 2026-12-19 - the only date column is discontinued_date.'),
    'walmart_cost_per_each': dict(
        col=None, grain='none', dow=None, start_off=None, end_off=None,
        means='/!\\ NO DATE COLUMN AT ALL - a 33-row manual cost ledger',
        proof='VERIFIED 2026-12-19 - uploaded_at is its only timestamp. This is '
              'why it is read by the Walmart break-even query but is NOT on '
              'SHEET_FEEDS: a feed that cannot be behind must not sit on a '
              'freshness list showing a permanent dash.'),

    # ---- coarse grains -----------------------------------------------------
    'digital_sales_tracker': dict(
        col='month', grain='month', dow=None, start_off=0, end_off=None,
        means='the month the figures belong to',
        proof='VERIFIED by construction - a month column beside a year column. '
              '/!\\ The period END is the last day of that month, which for the '
              'CURRENT month is in the FUTURE - so it must not be read as a '
              'freshness date (v11.47).'),
}


def load_env():
    for line in io.open(os.path.join(HERE, '.env'), encoding='utf-8-sig'):
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def sign_in():
    req = urllib.request.Request('%s/auth/v1/token?grant_type=password' % URL,
                                 data=json.dumps({'email': os.environ['SUPABASE_EMAIL'],
                                                  'password': os.environ['SUPABASE_PASSWORD']}).encode(),
                                 method='POST')
    req.add_header('apikey', ANON)
    req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())['access_token']


def q(token, sql):
    req = urllib.request.Request('%s/rest/v1/rpc/exec_sql' % URL,
                                 data=json.dumps({'query': sql.strip()}).encode(),
                                 method='POST')
    req.add_header('apikey', ANON)
    req.add_header('Authorization', 'Bearer %s' % token)
    req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode()), None
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:200]
        return None, ('timeout' if '57014' in body else body[:90])
    except Exception as e:
        return None, str(e)[:90]


def period_of(stored, ent):
    """The real span a stored date stands for, per the registry."""
    if ent['start_off'] is None and ent['end_off'] is None:
        return None
    try:
        d = datetime.date.fromisoformat(str(stored)[:10])
    except Exception:
        return None
    lo = d + datetime.timedelta(days=ent['start_off']) if ent['start_off'] is not None else None
    hi = d + datetime.timedelta(days=ent['end_off']) if ent['end_off'] is not None else None
    return (lo, hi)


def check(token):
    """Re-measure what the DB can actually confirm, and flag drift."""
    problems, notes = [], []

    # 1. every registered feed still exists, with the column we claim
    got, err = q(token, """select json_agg(x) from (
      select c.table_name, c.column_name from information_schema.columns c
      where c.table_schema='public') x""")
    if err:
        print('could not read the schema (%s)' % err)
        return 1
    have = {}
    for row in (got[0].get('json_agg') or []):
        have.setdefault(row['table_name'], set()).add(row['column_name'])

    for t, ent in sorted(CALENDAR.items()):
        if t not in have:
            problems.append('%s: registered but NOT IN THE DATABASE' % t)
        elif ent['col'] is None:
            pass          # declared dateless on purpose; nothing to check
        elif ent['col'] not in have[t]:
            problems.append('%s: registry says column %r, which does not exist'
                            % (t, ent['col']))

    # 2. a feed carrying uploaded_at that the registry does not know about
    for t, cols in sorted(have.items()):
        if 'uploaded_at' in cols and t not in CALENDAR:
            problems.append('%s: an uploaded feed with NO REGISTRY ENTRY' % t)

    # 3. the day-of-week claims, re-measured
    wk = [(t, e) for t, e in sorted(CALENDAR.items())
          if e['dow'] is not None and t in have and e['col'] in have[t]]
    for t, ent in wk:
        got, err = q(token, """select json_agg(x) from (
          select extract(dow from %s)::int d, count(*) n
          from %s where %s is not null group by 1 order by 2 desc) x"""
                     % (ent['col'], t, ent['col']))
        if err:
            notes.append('%s: could not measure day-of-week (%s)' % (t, err))
            continue
        rows = got[0].get('json_agg') or []
        bad = [r for r in rows if r['d'] != ent['dow']]
        if bad:
            problems.append('%s: %s must land on %s, but %d row(s) land on %s'
                            % (t, ent['col'], DOW[ent['dow']],
                               sum(r['n'] for r in bad),
                               ', '.join(DOW[r['d']] for r in bad)))

    # 4. where a feed ships its own end column, the span is a measurement
    for t, ent in sorted(CALENDAR.items()):
        if t not in have:
            continue
        endcol = next((c for c in ('week_end', 'week_ending', 'period_end')
                       if c in have[t]), None)
        if not endcol or ent['end_off'] is None or ent['col'] is None:
            continue
        got, err = q(token, """select json_agg(x) from (
          select (%s - %s) gap, count(*) n from %s
          where %s is not null and %s is not null group by 1 order by 2 desc) x"""
                     % (endcol, ent['col'], t, endcol, ent['col']))
        if err:
            notes.append('%s: could not measure the span (%s)' % (t, err))
            continue
        rows = got[0].get('json_agg') or []
        bad = [r for r in rows if r['gap'] != ent['end_off']]
        if bad:
            problems.append('%s: registry says the period ends +%d, but %s - %s '
                            'is %s on %d row(s)'
                            % (t, ent['end_off'], endcol, ent['col'],
                               ', '.join(str(r['gap']) for r in bad),
                               sum(r['n'] for r in bad)))
        else:
            notes.append('%s: span +%d CONFIRMED against its own %s column'
                         % (t, ent['end_off'], endcol))

    print('today: %s\n' % datetime.date.today())
    print('%d feeds registered, %d checkable day-of-week claims\n'
          % (len(CALENDAR), len(wk)))
    for n in notes:
        print('  note  ' + n)
    if problems:
        print('\n%d PROBLEM(S):' % len(problems))
        for p in problems:
            print('  /!\\  ' + p)
        print('\nFix the registry in feed_calendar.py, not the caller.')
        return 1
    print('\nNo drift. Every registry claim the database can check, it confirms.')
    return 0


def emit_md():
    out = []
    out.append('# Feed calendar - what period each date column covers\n')
    out.append('> Generated by `feed_calendar.py`. **Do not hand-edit** - change')
    out.append('> the registry in that file and re-run `python feed_calendar.py --md`.\n')
    out.append('Jason, 2026-12-19: *"can you please create some kind of system to')
    out.append('remember what dates the reports pull using? you keep running into')
    out.append('this over and over"*\n')
    out.append('## /!\\ A STORED DATE IS A LABEL, NOT ALWAYS THE FIRST DAY\n')
    out.append('A row reading `week_start = 2026-12-07` covers **2026-12-06 ..')
    out.append('2026-12-12**, so "week of Dec 7" names a day the week did not start')
    out.append('on. Chewy is different: its `week_start` really is the first day.\n')
    out.append('**That Monday is our convention, not Amazon\'s.** Amazon ships a')
    out.append('Sunday-Saturday week and `parseSkuEconomics` refuses a file whose')
    out.append('range is not - but the dashboard keys every weekly feed on a Monday,')
    out.append('so the importer maps the Sunday start forward one day. ISO 8601 would')
    out.append('map it six days BACK, which filed a Sun-May-3 upload under Apr 27.\n')
    out.append('`Period` below is relative to the stored date: `-1 .. +5` means the')
    out.append('period runs from one day before through five days after.\n')
    out.append('| Feed | Column | Grain | Lands on | Period | What the date means |')
    out.append('|---|---|---|---|---|---|')
    for t, e in sorted(CALENDAR.items()):
        if e['start_off'] is None and e['end_off'] is None:
            per = 'point in time'
        elif e['start_off'] is None:
            per = 'ends ON that date'
        elif e['end_off'] is None:
            per = '%+d .. (open)' % e['start_off']
        elif e['start_off'] == e['end_off'] == 0:
            per = 'that day'
        else:
            per = '%+d .. %+d' % (e['start_off'], e['end_off'])
        out.append('| `%s` | %s | %s | %s | %s | %s |'
                   % (t, ('`%s`' % e['col']) if e['col'] else '**none**',
                      e['grain'],
                      DOW[e['dow']] if e['dow'] is not None else '-',
                      per, e['means']))
    out.append('\n## How we know\n')
    for t, e in sorted(CALENDAR.items()):
        out.append('**`%s`** - %s\n' % (t, e['proof']))
    p = os.path.join(HERE, 'FEED_CALENDAR.md')
    io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print('wrote %s (%d feeds)' % (p, len(CALENDAR)))
    return 0


def main():
    if '--md' in sys.argv:
        return emit_md()
    load_env()
    return check(sign_in())


if __name__ == '__main__':
    raise SystemExit(main())
