#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Which uploaded feeds are behind. Read-only.

Jason, 2026-12-19: "i don't know that i updated all the reports for the most
recent pull. how can i tell?"

For every table carrying uploaded_at, reports the newest DATA date and the
newest UPLOAD time. Those are two different questions: a feed can be
uploaded today and still end three weeks ago.
"""
import os, io, json, urllib.request, urllib.error

HERE = r'C:\Users\Jason\digital-forecast-engine'
URL = 'https://yjcnuyoaemlipvuinptp.supabase.co'
ANON = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.'
        'eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InlqY251eW9hZW1saXB2dWlucHRwIiwicm9sZSI6ImFub24i'
        'LCJpYXQiOjE3NzgyNTY4NjcsImV4cCI6MjA5MzgzMjg2N30.'
        'CACwOGjnC370ZPjKlXG4dDpU9bVwCP4JDBD451WvwaM')


def load_env():
    for line in io.open(os.path.join(HERE, '.env'), encoding='utf-8-sig'):
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def sign_in(email, pw):
    req = urllib.request.Request('%s/auth/v1/token?grant_type=password' % URL,
                                 data=json.dumps({'email': email, 'password': pw}).encode(),
                                 method='POST')
    req.add_header('apikey', ANON); req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())['access_token']


def q(token, sql):
    req = urllib.request.Request('%s/rest/v1/rpc/exec_sql' % URL,
                                 data=json.dumps({'query': sql.strip()}).encode(), method='POST')
    req.add_header('apikey', ANON); req.add_header('Authorization', 'Bearer %s' % token)
    req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return [{'ERROR': e.read().decode()[:400]}]


load_env()
tok = sign_in(os.environ['SUPABASE_EMAIL'], os.environ['SUPABASE_PASSWORD'])

# Which tables have uploaded_at, and which date-ish column is their data grain.
cols = q(tok, """
select json_agg(x) from (
  select c.table_name,
         bool_or(c.column_name='uploaded_at')                      as has_upl,
         max(case when c.column_name in ('date','week_start','week_ending','day')
                  then c.column_name end)                          as datecol
  from information_schema.columns c
  join information_schema.tables t
    on t.table_name=c.table_name and t.table_schema='public' and t.table_type='BASE TABLE'
  where c.table_schema='public'
  group by c.table_name
  having bool_or(c.column_name='uploaded_at')
  order by c.table_name
) x
""")
tabs = (cols[0] or {}).get('json_agg') or []

parts = []
for t in tabs:
    name, dc = t['table_name'], t.get('datecol')
    if dc:
        parts.append(
            "select '%s' as feed, max(%s)::text as last_data, "
            "max(uploaded_at)::date::text as last_upload, count(*) as rows from %s"
            % (name, dc, name))
    else:
        parts.append(
            "select '%s', null, max(uploaded_at)::date::text, count(*) from %s"
            % (name, name))

rows = q(tok, "select json_agg(x) from (\n" + "\nunion all\n".join(parts)
         + "\norder by 2 nulls last\n) x")
data = (rows[0] or {}).get('json_agg') if (rows and isinstance(rows[0], dict)) else None
if not data or not isinstance(data, list) or not isinstance(data[0], dict) or 'feed' not in data[0]:
    print('RAW:', json.dumps(rows, indent=1, default=str)[:2000]); raise SystemExit(1)

print('today: 2026-12-19\n')
print('%-32s %-12s %-12s %10s %7s' % ('FEED', 'LAST DATA', 'UPLOADED', 'ROWS', 'LAG'))
print('-' * 78)
for r in sorted(data, key=lambda z: (z.get('last_data') or '9999')):
    ld = r.get('last_data') or '(no date col)'
    lag = ''
    if r.get('last_data'):
        import datetime as dt
        try:
            d = dt.date.fromisoformat(r['last_data'][:10])
            lag = '%dd' % (dt.date(2026, 12, 19) - d).days
        except Exception:
            lag = ''
    print('%-32s %-12s %-12s %10s %7s'
          % (r['feed'][:32], ld[:12], (r.get('last_upload') or '')[:12],
             r.get('rows'), lag))
