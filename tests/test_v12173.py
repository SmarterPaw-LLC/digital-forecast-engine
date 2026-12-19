#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.173 - the feeds that need feeding are a table, and it names the ones
the Sheet reads.

Jason, 2026-12-19:
  *"i need a section in the forecast app where i can re pull the report and
   see what feeds need updated"*
  *"yes and i want it clear the feeds that need updating for the sheet pull"*

  * A  /!\ THE SECTION ALREADY EXISTED and is upgraded IN PLACE. One host,
       one renderer, no second Feed Status view beside the chip strip.
  * B  /!\ A CURRENT FEED IS DRAWN NOW. A section whose job is "what needs
       updating" has to be able to say "nothing does", and a box that hides
       itself cannot host the re-check button he asked for.
  * C  /!\ SHEET_FEEDS IS RE-DERIVED FROM THE FOUR .sql FILES, not trusted.
       A stale entry here is a stale COLUMN in a Sheet somebody outside the
       company reads.
  * D  /!\ upAttentionWorstPerRow HAS A CALLER AGAIN, and its late-vs-current
       defect is fixed. Driven, not read.
  * E  sales_weekly is in UH_SOURCES, at the offset Amazon's weeks need.
  * F  the CSV goes through the one writer, and data/uploads is no longer a
       gap in the export registry.
  * G  /!\ AND THE GLOBAL td { text-align: right } IS OVERRIDDEN. Line 290
       bit two surfaces before this one.
"""
import io, os, re, sys, json, subprocess

SRC = r'C:\Users\Jason\digital-forecast-engine\index.html'
REPO = os.path.dirname(os.path.dirname(os.path.abspath(SRC)))
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
s = io.open(SRC, encoding='utf-8').read()
js = max(re.findall(r'<script\b[^>]*>(.*?)</script>', s, re.S), key=len)

passed = failed = 0


def ok(cond, name, got=None):
    global passed, failed
    if cond:
        passed += 1; print('  ok    ' + name)
    else:
        failed += 1
        print('  FAIL  ' + name + ('' if got is None else '   got=' + ascii(got)))


def eq(name, got, want):
    ok(got == want, name, None if got == want else '%s want %s' % (ascii(got), ascii(want)))


def fn(name, src=js):
    m = None
    for pat in (r'\nfunction %s\s*\(' % re.escape(name),
                r'\nasync function %s\s*\(' % re.escape(name)):
        m = re.search(pat, src)
        if m:
            break
    if not m:
        raise SystemExit('FAIL: could not find function %s' % name)
    i = src.index('{', m.end() - 1)
    depth, j = 0, i
    while j < len(src):
        c = src[j]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                break
        j += 1
    return src[m.start() + 1:j + 1]


REN = fn('renderUploadAttention')
CSV = fn('downloadFeedStatusCSV')
WORST = fn('upAttentionWorstPerRow')

# ══════════════════════════════════════════════════════════════════════════
print('== A. /!\\ UPGRADED IN PLACE. ONE HOST, ONE RENDERER. ==')
# ══════════════════════════════════════════════════════════════════════════
eq('A1  one #up-attention host in the markup',
   len(re.findall(r'id="up-attention"', s)), 1)
eq('A2  and one renderer for it',
   len(re.findall(r'\n(?:async )?function renderUploadAttention\s*\(', js)), 1)
# /!\ A Feed Status TAB beside the chip strip would be the design-pattern
#     rule broken by the release that quotes it. There is no second view.
for bad in ('data-view-feedstatus', 'dst-feedstatus', "'data/feedstatus'",
            'renderFeedStatus', 'switchFeedStatus'):
    ok(bad not in s, 'A3  no second Feed Status surface: %r' % bad)
ok('upAttentionFeeds(' in REN,
   'A4  the renderer still discovers feeds through the shipped walker')
# /!\ AND NO SECOND OPINION ABOUT LATE. The same three functions decide, so a
#     row and the group chip it points at cannot disagree (the v11.81 rule).
for name in ('uploadDataThru', 'uploadAgeDays', 'upAttentionVerdict'):
    ok(name in REN, 'A5  late is still decided by %s' % name)
ok('freshDays' in REN and 'uploadFreshDays' not in CSV,
   'A5b the CSV reads the tolerance off the row, never re-derives it')

# ══════════════════════════════════════════════════════════════════════════
print('\n== B. /!\\ A CURRENT FEED IS DRAWN, AND THE BOX DOES NOT HIDE ==')
# ══════════════════════════════════════════════════════════════════════════
ok('up-attn-ok' in REN, 'B1  there is a resting state class')
ok('.up-attn-ok' in s, 'B1b and CSS behind it')
# /!\ ORANGE STAYS THE LATE COLOUR (rule #2). The resting look is green; a
#     green "late" or an orange "current" would be one glyph, two concepts.
m = re.search(r'\.up-attn-ok\s*\{([^}]*)\}', s)
# --sp-green resolves to rgb(58,125,44); the rule spells the channels so it
# can carry its own alpha, which is why the var name is not in the text.
ok(m is not None and ('58,125,44' in m.group(1).replace(' ', '')
                      or '--sp-green' in m.group(1)),
   'B2  /!\\ the resting state is the app GREEN, never the late orange',
   None if m is None else m.group(1).strip()[:70])
ok(m is not None and '214,63,42' not in m.group(1).replace(' ', ''),
   'B2b and never the loss red either')
ok('every feed current' in REN,
   'B3  and it can say nothing needs updating')
ok('checked' in REN, 'B3b naming how many it checked, so an empty check and a '
                     'clean check are not one picture')
# /!\ A BOX THAT HIDES ITSELF CANNOT HOST THE RE-CHECK BUTTON HE ASKED FOR.
ok(re.search(r"display\s*=\s*'none'", REN) is None
   or 'unread' in REN,
   'B4  /!\\ the box is not hidden on the all-current path')
ok("renderUploadAttention()" in REN,
   'B5  /!\\ Re-check calls the renderer itself - one re-read, not a second')
ok('_feedStatusBusy' in REN,
   'B5b and it is re-entrancy guarded, so a double click is one read')

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. /!\\ SHEET_FEEDS RE-DERIVED FROM THE FOUR QUERIES ==')
# ══════════════════════════════════════════════════════════════════════════
# /!\ THIS IS THE ASSERTION THE CODE COMMENT PROMISES. A feed named here that
#     no query reads is a column nobody outside the company can see go stale;
#     a feed a query reads that is NOT named here goes stale silently.
decl = re.search(r'const SHEET_FEEDS = \{(.*?)\n\};', js, re.S)
ok(decl is not None, 'C1  SHEET_FEEDS is declared')
listed = {}
if decl:
    for tbl, tabs in re.findall(r"(\w+):\s*\[([^\]]*)\]", decl.group(1)):
        listed[tbl] = [t.strip().strip("'\"") for t in tabs.split(',') if t.strip()]

QUERIES = {
    'query_amazon_breakeven_acos.sql': 'Amazon',
    'query_chewy_breakeven_acos.sql': 'Chewy',
    'query_walmart_breakeven_acos.sql': 'Walmart',
    'query_ads_daily.sql': 'Ads Daily',
}
# /!\ A TABLE WITH NO uploaded_at CAN NEVER BE BEHIND, so naming it would put
#     a permanent dash on the list. products / product_cogs / app_settings are
#     app-managed, and walmart_cost_per_each is the 33-row manual ledger - all
#     four are read by a query and NONE of them is a feed anybody re-pulls.
#     chewy_catalog IS a feed (it carries uploaded_at) and IS named.
NOT_A_FEED = {'products', 'product_cogs', 'app_settings',
              'walmart_cost_per_each'}

derived = {}
missing_files = []
for f, tab in QUERIES.items():
    p = os.path.join(ROOT, f)
    if not os.path.exists(p):
        missing_files.append(f)
        continue
    q = io.open(p, encoding='utf-8').read()
    # /!\ STRIP THE COMMENTS FIRST. English prose carries the words "from the"
    #     and the first run read `the`, `amazon` and `v1` as tables.
    q = re.sub(r'--[^\n]*', '', q)
    q = re.sub(r'/\*.*?\*/', '', q, flags=re.S)
    # CTE names are not tables; drop them before reading the FROM/JOIN list.
    # The `\)` branch is what catches a CTE opening after the previous one
    # closes - without it `wmt as (` in query_ads_daily.sql read as a table.
    ctes = set(x.lower() for x in
               re.findall(r'(?:^|\bwith\b|,|\))\s*(\w+)\s+as\s*\(', q, re.I | re.M))
    for t in re.findall(r'(?:from|join)\s+([a-z_][a-z0-9_]*)', q, re.I):
        t = t.lower()
        if t in ctes or t in NOT_A_FEED or t in ('select', 'params'):
            continue
        derived.setdefault(t, set()).add(tab)

ok(not missing_files, 'C2  all four queries are on disk', missing_files or None)
if not missing_files:
    # Every feed a query reads is named, with the right tabs.
    for tbl, tabs in sorted(derived.items()):
        got = set(listed.get(tbl, []))
        eq('C3  %-24s names its tabs' % tbl, sorted(got), sorted(tabs))
    # /!\ AND NOTHING IS NAMED THAT NO QUERY READS. A stale entry here puts a
    #     Sheet column on a row that does not feed it.
    extra = sorted(set(listed) - set(derived))
    eq('C4  /!\\ no feed is named that no query reads', extra, [])

ok('sheetFeedTabs' in REN,
   'C5  the row reads the tabs through the one resolver')
# /!\ "feeds the Sheet" and "feeds the Amazon tab and Ads Daily" are different
#     facts, and the second is the one that says what goes stale.
ok(re.search(r"join\('[^']*'\)|\.join\(", fn('sheetFeedTabs') + REN) is not None,
   'C6  and the cell NAMES the tabs rather than ticking a box')

# ══════════════════════════════════════════════════════════════════════════
print('\n== D. /!\\ ONE WORST PER ROW, WITH A CALLER, DRIVEN ==')
# ══════════════════════════════════════════════════════════════════════════
eq('D1  /!\\ upAttentionWorstPerRow has exactly one declaration',
   len(re.findall(r'\nfunction upAttentionWorstPerRow\s*\(', js)), 1)
# /!\ THE FIRST CUT INLINED THE DEDUPE AND LEFT THIS WITH NO CALLER - a second
#     copy of a decision that already had a function (the v12.161 rule).
eq('D1b and at least one caller',
   len(re.findall(r'upAttentionWorstPerRow\(', js)) - 1 >= 1, True)
ok('upAttentionWorstPerRow(' in REN,
   'D1c and the renderer is one of them')

# /!\ THE SHIPPED ONE HAD A REAL DEFECT: its test was
#     `cur.state === it.state && age >` plus a never-beats-all clause, so
#     'late' against 'current' matched NEITHER branch and arrival order
#     decided. Driven here rather than read.
drive = os.path.join(HERE, '_v12173_worst.js')
io.open(drive, 'w', encoding='utf-8', newline='\n').write(
    fn('upAttentionRank') + '\n' + WORST + '\n' + r"""
const out = [];
// late must beat current WHICHEVER ORDER THEY ARRIVE IN - this is the defect.
out.push(upAttentionWorstPerRow([
  {grpId:'g', state:'current', age:0}, {grpId:'g', state:'late', age:9}])[0].state);
out.push(upAttentionWorstPerRow([
  {grpId:'g', state:'late', age:9}, {grpId:'g', state:'current', age:0}])[0].state);
// never beats late, both ways
out.push(upAttentionWorstPerRow([
  {grpId:'g', state:'late', age:99}, {grpId:'g', state:'never', age:0}])[0].state);
out.push(upAttentionWorstPerRow([
  {grpId:'g', state:'never', age:0}, {grpId:'g', state:'late', age:99}])[0].state);
// same state -> the older one wins
out.push(upAttentionWorstPerRow([
  {grpId:'g', state:'late', age:3}, {grpId:'g', state:'late', age:40}])[0].age);
// and two groups stay two rows
out.push(upAttentionWorstPerRow([
  {grpId:'a', state:'late', age:1}, {grpId:'b', state:'late', age:2}]).length);
console.log(JSON.stringify(out));
""")
try:
    r = subprocess.run(['node', drive], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else r.stderr[:200]
except Exception as e:                                    # pragma: no cover
    got = 'node failed: %s' % e
eq('D2  /!\\ late beats current in BOTH arrival orders, never beats late '
   'both ways, the older of two late wins, and two groups stay two rows',
   got, ['late', 'late', 'never', 'never', 40, 2])
try:
    os.remove(drive)
except OSError:
    pass

# ══════════════════════════════════════════════════════════════════════════
print('\n== E. sales_weekly is registered, at the offset Amazon needs ==')
# ══════════════════════════════════════════════════════════════════════════
UH = re.search(r'const UH_SOURCES = \{(.*?)\n\};', js, re.S)
ok(UH is not None, 'E1  UH_SOURCES is declared')
blk = UH.group(1) if UH else ''
m = re.search(r'\n\s*sales_weekly:\s*\{([^}]*)\}', blk)
ok(m is not None, 'E2  /!\\ sales_weekly IS REGISTERED - 12,508 rows that had '
                  'no Upload History row and no coverage rail')
if m:
    body = m.group(1)
    ok("dateField:'week_start'" in body.replace(' ', ''),
       'E3  on week_start, which is the column it actually keeps')
    # /!\ AMAZON SHIPS Sun-Sat WEEKS ONTO A MONDAY week_start, so the period
    #     ends 5 days later, not the default 6.
    ok('weekEndOffset:5' in body.replace(' ', ''),
       'E4  /!\\ at offset 5, not the default 6')
# /!\ AND IT IS NOT IN DZ_RECENT_SOURCES, because that map is dz-to-ONE-table
#     and parseSkuEconomics writes sales_weekly beside sku_economics. The
#     group row already covers it; a second entry would be a second answer.
DZ = re.search(r'const DZ_RECENT_SOURCES = \{(.*?)\n\};', js, re.S)
ok(DZ is not None and "'sales_weekly'" not in DZ.group(1),
   'E5  /!\\ and NOT in DZ_RECENT_SOURCES - its uploader writes it beside '
   'sku_economics, so the group row already carries it')

# ══════════════════════════════════════════════════════════════════════════
print('\n== F. the CSV goes through the one writer ==')
# ══════════════════════════════════════════════════════════════════════════
ok('exportSimpleCsv({' in CSV,
   'F1  /!\\ the one writer, never a hand-rolled Blob (the v12.87 rule)')
for bad in ('new Blob(', "createElement('a')", "'\\ufeff'"):
    ok(bad not in CSV, 'F1b it spells none of the writer\'s job: %r' % bad)
head = re.search(r"head:\s*\[(.*?)\]", CSV, re.S)
ok(head is not None, 'F2  it declares a head')
if head:
    cols = re.findall(r"'([^']+)'", head.group(1))
    eq('F2b seven columns', len(cols), 7)
    for want in ('Feed', 'Table', 'Data thru', 'Days late', 'Sheet tabs'):
        ok(want in cols, 'F2c the file carries %r' % want)
    # /!\ THE TABLE IS A SCREEN AND THE FILE IS A RECORD. The machine name is
    #     in the file and not on screen: it is what somebody greps a week on.
    ok('Table' in cols and '>Table<' not in REN,
       'F2d /!\\ the raw table name rides in the FILE, not in the UI')
# /!\ AND data/uploads IS NO LONGER A GAP. RULES #12: every data-bearing view
#     is CSV-exportable, and this one was the section's own view.
EXV = re.search(r'const EXPORT_VIEWS = \{(.*?)\n\};', js, re.S)
ok(EXV is not None, 'F3  EXPORT_VIEWS is declared')
if EXV:
    # /!\ `[^}]*` STOPS INSIDE THE EMOJI ESCAPE `\u{1f4e5}`. Match to the
    #     end of the entry instead.
    du = re.search(r"'data/uploads':\s*\{(.*?)\},?\n", EXV.group(1), re.S)
    ok(du is not None, 'F3b data/uploads is registered')
    if du:
        ok('run:' in du.group(1) and 'gap' not in du.group(1),
           'F3c /!\\ it RUNS an exporter now and is no longer a gap',
           du.group(1).strip()[:70])
        ok('downloadFeedStatusCSV' in du.group(1),
           'F3d and it is this release\'s exporter')

# ══════════════════════════════════════════════════════════════════════════
print('\n== G. /!\\ AND THE GLOBAL td { text-align: right } IS OVERRIDDEN ==')
# ══════════════════════════════════════════════════════════════════════════
# Line 290 pushes every feed name to the right edge under a left-aligned
# header. The file already carried two comments about this trap; this was the
# third surface to meet it, and it was found by LOOKING at it.
g = re.search(r'\.up-attn-tbl td\s*\{([^}]*)\}', s)
ok(g is not None, 'G1  the table body has a rule')
if g:
    ok('text-align: left' in g.group(1) or 'text-align:left' in g.group(1),
       'G2  /!\\ and it overrides the global right-align', g.group(1)[:80])
# /!\ THE NUMBERS STAY RIGHT. One override, scoped to the cells that are text.
gn = re.search(r'\.up-attn-tbl td\.num\s*\{([^}]*)\}', s)
ok(gn is not None and 'right' in gn.group(1),
   'G3  /!\\ while the numeric cells stay right-aligned')
ok(re.search(r'\.up-attn-tbl th\s*\{[^}]*text-align:\s*left', s) is not None,
   'G4  and the header is left, which is what the body now matches')

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
