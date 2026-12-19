#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Which uploaded feeds are behind. Read-only; writes nothing.

Jason, 2026-12-19: "i don't know that i updated all the reports for the most
recent pull. how can i tell?"

Two different questions, two columns:
  LAST DATA  - how far the report itself reaches
  UPLOADED   - whether you ran the pull
A feed can be uploaded today and still stop three weeks back.

The app's own Data -> Uploads page answers the same question for the feeds it
has dropzones for. This covers every table carrying uploaded_at, including
the ones with no card.

/!\\ ONE QUERY PER TABLE, NOT ONE UNION. A single union of max() over every
    table seq-scans ~300k rows on amazon_ad_spend alone and tipped the whole
    statement past Supabase's timeout - so ONE slow table returned nothing
    for ALL of them. Per table, a timeout costs that row and no other, and
    `order by ... desc limit 1` uses an index where one exists.
"""
import os, io, json, datetime, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__)) or '.'
URL = 'https://yjcnuyoaemlipvuinptp.supabase.co'
ANON = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.'
        'eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InlqY251eW9hZW1saXB2dWlucHRwIiwicm9sZSI6ImFub24i'
        'LCJpYXQiOjE3NzgyNTY4NjcsImV4cCI6MjA5MzgzMjg2N30.'
        'CACwOGjnC370ZPjKlXG4dDpU9bVwCP4JDBD451WvwaM')

TODAY = datetime.date.today()


def load_env():
    p = os.path.join(HERE, '.env')
    for line in io.open(p, encoding='utf-8-sig'):
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def sign_in(email, pw):
    req = urllib.request.Request('%s/auth/v1/token?grant_type=password' % URL,
                                 data=json.dumps({'email': email, 'password': pw}).encode(),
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
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.loads(r.read().decode()), None
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:200]
        return None, ('timeout' if '57014' in body else 'error')
    except Exception:
        return None, 'error'


def newest(token, table, col):
    """The newest non-null value of one column, as text."""
    rows, err = q(token, "select %s::text as v from %s where %s is not null"
                         " order by %s desc limit 1" % (col, table, col, col))
    if err:
        return None, err
    return ((rows[0]['v'] if rows else None), None)


def main():
    load_env()
    token = sign_in(os.environ['SUPABASE_EMAIL'], os.environ['SUPABASE_PASSWORD'])

    # Every table carrying uploaded_at, with whichever date column it keeps.
    cols, err = q(token, """select json_agg(x) from (
      select c.table_name,
             max(case when c.column_name in
                   ('date','week_start','week_ending','day','month',
                    'snapshot_date','created_date','invoice_date','upload_date')
                 then c.column_name end) as datecol
      from information_schema.columns c
      join information_schema.tables t
        on t.table_name = c.table_name and t.table_schema = 'public'
       and t.table_type = 'BASE TABLE'
      where c.table_schema = 'public'
      group by c.table_name
      having bool_or(c.column_name = 'uploaded_at')
      order by c.table_name
    ) x""")
    if err or not cols:
        print('could not list the feeds (%s)' % (err or 'no rows'))
        return 1
    feeds = cols[0].get('json_agg') or []

    out = []
    for f in feeds:
        t, dc = f['table_name'], f.get('datecol')
        last_data, e1 = (newest(token, t, dc) if dc else (None, None))
        last_upl, e2 = newest(token, t, 'uploaded_at')
        out.append({'feed': t, 'last_data': last_data, 'dc': dc,
                    'last_upload': (last_upl or '')[:10],
                    'err': e1 or e2})

    def lag_of(r):
        if not r['last_data']:
            return None
        try:
            return (TODAY - datetime.date.fromisoformat(r['last_data'][:10])).days
        except Exception:
            return None

    out.sort(key=lambda r: (r['last_data'] or '9999'))

    print('today: %s\n' % TODAY)
    print('%-32s %-12s %-12s %7s' % ('FEED', 'LAST DATA', 'UPLOADED', 'LAG'))
    print('-' * 68)
    behind = []
    for r in out:
        lag = lag_of(r)
        # /!\\ A TABLE THAT COULD NOT BE READ IS NOT A TABLE WITH NO DATA.
        #     It says so, rather than printing a dash that reads as empty.
        if r['err']:
            shown = '(' + r['err'] + ')'
        elif not r['dc']:
            shown = '(no date col)'
        else:
            shown = r['last_data'] or '(never)'
        print('%-32s %-12s %-12s %7s'
              % (r['feed'][:32], shown[:12], r['last_upload'][:12],
                 ('%dd' % lag) if lag is not None else ''))
        if lag is not None and lag > 10:
            behind.append((r['feed'], lag))

    if behind:
        print('\n%d feed(s) more than 10 days behind:' % len(behind))
        for name, lag in sorted(behind, key=lambda x: -x[1]):
            print('  %-30s %dd' % (name, lag))
    else:
        print('\nNo feed is more than 10 days behind.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
