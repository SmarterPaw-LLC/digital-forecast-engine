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
  * D  /!\ v12.180 INVERTED THIS. The one-row-per-GROUP collapse is GONE:
       it rendered the worst feed's lateness AND Sheet tabs under the
       group's name, so the Walmart row read 61d off the monthly Keywords
       export while the Item x Day feed beside it - three weeks behind and
       feeding two Sheet tabs - was never named. D now pins that the
       machinery left with its last reader. tests/test_v12180.py drives
       what replaced it.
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
PAINT = fn('feedStatusPaint')   # v12.180 - the renderer reads, this paints
# /!\ THE BOX IS BOTH HALVES NOW. v12.180 split the read from the paint, so
#     an assertion about what is ON SCREEN has to look at the pair - reading
#     only the renderer would pass on a paint that stopped drawing.
BOX = REN + '\n' + PAINT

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
ok('up-attn-ok' in BOX, 'B1  there is a resting state class')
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
ok('every feed current' in BOX,
   'B3  and it can say nothing needs updating')
ok('checked' in BOX, 'B3b naming how many it checked, so an empty check and a '
                     'clean check are not one picture')
# /!\ A BOX THAT HIDES ITSELF CANNOT HOST THE RE-CHECK BUTTON HE ASKED FOR.
ok(re.search(r"display\s*=\s*'none'", BOX) is None
   or 'unread' in BOX or '!all.length' in BOX,
   'B4  /!\\ the box is not hidden on the all-current path')
ok('onclick="renderUploadAttention()"' in BOX,
   'B5  /!\\ Re-check calls the renderer itself - one re-read, not a second')
ok('_feedStatusBusy' in REN,
   'B5b and it is re-entrancy guarded, so a double click is one read')

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. /!\\ SHEET_FEEDS RE-DERIVED FROM THE FOUR QUERIES ==')
# ══════════════════════════════════════════════════════════════════════════
# /!\ READ OFF THE .sql FILES Code.gs ACTUALLY FETCHES. CHANNELS + DAILY +
#     WEEKLY in sheets-feed/Code.gs is the list; a query added there and not
#     here would re-derive a map that is short by one tab.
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
    # v12.180 - /!\ THE FIFTH WAS WRITTEN AFTER SHEET_FEEDS AND NEVER
    #     REACHED IT. sheets-feed/Code.gs has fetched it since c01eb8e.
    'query_amazon_weekly.sql': 'Amazon Weekly',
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

ok(not missing_files, 'C2  all five queries are on disk', missing_files or None)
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
ok(re.search(r"join\('[^']*'\)|\.join\(", fn('sheetFeedTabs') + BOX) is not None,
   'C6  and the cell NAMES the tabs rather than ticking a box')

# ══════════════════════════════════════════════════════════════════════════
print('\n== D. /!\\ v12.180 - THE PER-GROUP COLLAPSE LEFT WITH ITS READER ==')
# ══════════════════════════════════════════════════════════════════════════
# /!\ IT TOOK THE WORST FEED IN A GROUP AND RENDERED THAT FEED'S LATENESS,
#     ITS FRESHNESS RULE AND ITS SHEET TABS UNDER THE GROUP'S NAME. The
#     Walmart Ad Center group holds three different reports; the monthly
#     Keywords export won the contest at 61d and carries no Sheet tab, so
#     the row read '-' in the Sheet column while the Item x Day feed under
#     the same title was 21 days behind and feeds TWO tabs of the Sheet.
#     Re-pulling what that row named would not have moved the Sheet a day.
# A name left in a tombstone COMMENT is the record of what went; a
# declaration or a CALL is the defect. Both are counted at zero.
eq('D1  /!\\ neither helper is declared any more',
   len(re.findall(r'function upAttention(?:WorstPerRow|Rank)\s*\(', js)), 0)
eq('D1b and nothing calls either one',
   len(re.findall(r'upAttention(?:WorstPerRow|Rank)\s*\(', js)), 0)
# /!\ AND NOTHING SPELLED THE COLLAPSE AGAIN INLINE. A dedupe by grpId in
#     the renderer would be the deleted decision copied back in, which is
#     the v12.161 defect from the other side.
ok(not re.search(r'by\.set\(\s*it\.grpId|new Map\(\)[^;]*grpId', REN),
   'D2  /!\\ and the renderer did not inline it')
ok('_feedStatusAll = items' in REN,
   'D3  the renderer hands the WHOLE list to the paint')
# The label is what made the collapse necessary: a per-table list drew two
# rows both reading 'Walmart Ads'. A row is named for its FEED now.
FEEDS = fn('upAttentionFeeds')
ok('UH_SOURCES[table]' in FEEDS and 'label' in FEEDS,
   'D4  /!\\ a row is named by its FEED, falling back to the group')
ok('grpId' in FEEDS,
   'D5  and the group is still what the row OPENS')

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
