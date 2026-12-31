#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.180 - the Feed Status box scopes to the Sheet pull, and the Walmart ad
feed the Sheet reads stops being invisible.

Jason, 2026-12-31, over the Walmart Ad Center cards and the Feed Status table:
  *"which of these is for the walmart? i've asked before for a central window
   where i can see all reports that feed the spreadsheet - this big list is
   for everything. i need a chip or something that indicates what is needed
   for the spreadsheet pull"*

  * A  /!\ walmart_ad_item_daily IS REGISTERED. Named in SHEET_FEEDS since
       v12.173 and in NO freshness registry, so the row that would have said
       it was three weeks behind could never render.
  * B  /!\ AND THE GUARD THAT WOULD HAVE CAUGHT IT. Every SHEET_FEEDS key is
       reachable by a freshness surface, or is an EXPLICIT exception. This is
       the assertion whose absence let a dead entry sit for a release.
  * C  the fifth query's tab is named - Code.gs has fetched it since c01eb8e.
  * D  /!\ THE PER-GROUP COLLAPSE IS GONE and a row is named for its FEED.
  * E  /!\ feedStatusPaint DRIVEN in node over both scopes and every header
       state, against a stubbed document.
  * F  the CSV follows the scope, so the file is what was on screen.
  * G  the lit chip is NEUTRAL - orange means late and green means current in
       this box, and a SCOPE chip claims neither.
"""
import io
import json
import os
import re
import subprocess
import sys

SRC = r'C:\Users\Jason\digital-forecast-engine\index.html'
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
s = io.open(SRC, encoding='utf-8').read()
js = max(re.findall(r'<script\b[^>]*>(.*?)</script>', s, re.S), key=len)

passed = failed = 0


def ok(cond, name, got=None):
    global passed, failed
    if cond:
        passed += 1
        print('  ok    ' + name)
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
    depth, j, seen = 0, m.start(), False
    while j < len(src):
        if src[j] == '{':
            depth += 1
            seen = True
        elif src[j] == '}':
            depth -= 1
            if seen and depth == 0:
                break
        j += 1
    return src[m.start() + 1:j + 1]


def const_obj(name):
    m = re.search(r'const %s = \{(.*?)\n\};' % re.escape(name), js, re.S)
    if not m:
        raise SystemExit('FAIL: could not find %s' % name)
    return m.group(1)


REN = fn('renderUploadAttention')
PAINT = fn('feedStatusPaint')
FEEDS = fn('upAttentionFeeds')
CSV = fn('downloadFeedStatusCSV')
BOX = REN + '\n' + PAINT

# ══════════════════════════════════════════════════════════════════════════
print('== A. /!\\ walmart_ad_item_daily IS IN THE FRESHNESS REGISTRIES ==')
# ══════════════════════════════════════════════════════════════════════════
# /!\ IT HAS BEEN IN SHEET_FEEDS SINCE v12.173 AND IN NEITHER OF THESE, and
#     every freshness surface skips a table that is not in them - so the one
#     Walmart ad feed the break-even Sheet reads had no Feed Status row, no
#     Upload History row and no rail on its own card. The v12.173 sales_weekly
#     defect, on a feed somebody outside the company reads a column of.
DZ = const_obj('DZ_RECENT_SOURCES')
UH = const_obj('UH_SOURCES')
DS = const_obj('DATA_SOURCES')
SF = const_obj('SHEET_FEEDS')

ok("'dz-walmart-ad-item-daily': 'walmart_ad_item_daily'" in DZ,
   'A1  /!\\ it is in DZ_RECENT_SOURCES, keyed on its own dropzone')
ok('id="dz-walmart-ad-item-daily"' in s,
   'A1b and that dropzone is in the markup')
m = re.search(r'\n\s*walmart_ad_item_daily:\s*\{([^}]*)\}', UH)
ok(m is not None, 'A2  /!\\ and in UH_SOURCES, which is what gives it a date')
if m:
    body = m.group(1).replace(' ', '')
    ok("dateField:'date'" in body, 'A2b on `date`, the column it keeps')
    # /!\ NEITHER COLUMN IS ON THIS TABLE. It is keyed on Walmart's 11-digit
    #     ONLINE item id (v12.150); declaring either would make the coverage
    #     rail ask for a column that is not there.
    ok('masterIdField:null' in body, 'A2c /!\\ masterIdField null - the join is '
                                     'products.walmart_online_item_id')
    ok('brandField:null' in body, 'A2d and brandField null - no advertiser_brand '
                                  'column on this feed')
ok('walmart_ad_item_daily:' in DS,
   'A3  and in DATA_SOURCES, so a chip renders a name and not the raw table')
# /!\ ONE GLYPH, ONE CONCEPT (rule #7). The three Walmart Ad Center exports
#     each carry their own, and none of them is borrowed.
icons = dict(re.findall(r"(\w+):\s*\{\s*icon:\s*'([^']*)'", DS))
wmt = {k: v for k, v in icons.items() if k.startswith('walmart_ad')}
eq('A4  the three Walmart ad feeds carry three different glyphs',
   len(set(wmt.values())), len(wmt))
ok(icons.get('walmart_ad_item_daily') not in (None, ''),
   'A4b and this one has its own')
# /!\ A DAY-GRAIN FEED IS LATE AFTER 10, NOT AFTER 31. Under the old group row
#     it inherited the monthly Keywords tolerance, which is three weeks of
#     cover it never had.
ok('freshDays' not in (m.group(1) if m else ''),
   'A5  no freshDays override - uploadFreshDays resolves it off the grain')

# ══════════════════════════════════════════════════════════════════════════
print('\n== B. /!\\ EVERY SHEET FEED CAN ACTUALLY RENDER A ROW ==')
# ══════════════════════════════════════════════════════════════════════════
# /!\ THIS IS THE GUARD WHOSE ABSENCE LET THE DEFECT SIT. test_v12173 C proves
#     SHEET_FEEDS matches the queries; nothing proved an entry could REACH a
#     freshness surface. A table that is in neither DZ_RECENT_SOURCES nor
#     UP_ATTENTION_SCRIPTS is skipped by upAttentionFeeds, so its Sheet tabs
#     are declared and unreachable at once.
listed = set(re.findall(r'(\w+):\s*\[', SF))
ok(len(listed) >= 10, 'B1  SHEET_FEEDS names feeds', sorted(listed))
dz_tables = set(re.findall(r":\s*'(\w+)'", DZ))
scripts = const_obj('UP_ATTENTION_SCRIPTS')
script_tables = set(re.findall(r"table:\s*'(\w+)'", scripts))
reachable = dz_tables | script_tables

# /!\ ONE EXCEPTION, BY NAME AND WITH ITS REASON. sales_weekly is written by
#     parseSkuEconomics BESIDE sku_economics, off the same dropzone, so its
#     dates are that feed's dates and a second entry would be a second answer
#     (test_v12173 E5 pins it OUT of DZ_RECENT_SOURCES deliberately).
# /!\ v12.181 - AND TWO CHEWY COST FEEDS. chewy_rebates and chewy_catalog
#     are uploaded from the Chewy P&L page, not from Uploads, and
#     upAttentionFeeds is SCOPED to #data-view-uploads (v10.19: a row that
#     scrolls to a tab the operator is not on has told them nothing). They
#     are MEASURED as missing here rather than silently excluded, so the
#     day either gains a dropzone on this page the exemption comes off.
UNREACHABLE_BY_DESIGN = {'sales_weekly', 'chewy_rebates', 'chewy_catalog'}
dead = sorted(listed - reachable - UNREACHABLE_BY_DESIGN)
eq('B2  /!\\ no SHEET_FEEDS entry is unreachable by every freshness surface',
   dead, [])
for t in sorted(UNREACHABLE_BY_DESIGN):
    ok(t in listed, 'B3  the exception %s is still NAMED, not quietly '
                    'dropped from SHEET_FEEDS' % t)
# /!\ AND THE EXEMPTIONS ARE A CEILING. Three today; a fourth means the
#     Sheet pull scope is showing less of the Sheet than it did.
eq('B3b /!\\ exactly three feeds the scope cannot reach',
   len(UNREACHABLE_BY_DESIGN), 3)
# And the reverse: a table with a Sheet tab must not be missing from UH_SOURCES
# either, because that is where the dateField lives.
uh_tables = set(re.findall(r'\n\s*(\w+):\s*\{', UH))
nodate = sorted(t for t in (listed & dz_tables) if t not in uh_tables)
eq('B4  /!\\ and every reachable Sheet feed declares a dateField', nodate, [])

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. the fifth query is named ==')
# ══════════════════════════════════════════════════════════════════════════
# /!\ sheets-feed/Code.gs HAS FETCHED query_amazon_weekly.sql SINCE c01eb8e.
#     SHEET_FEEDS was written against four queries, so no row has ever said a
#     feed reaches the Amazon Weekly tab - the TACOS tab, ad spend beside
#     total sales at one grain.
gs = os.path.join(ROOT, 'sheets-feed', 'Code.gs')
ok(os.path.exists(gs), 'C1  Code.gs is on disk')
code = io.open(gs, encoding='utf-8').read() if os.path.exists(gs) else ''
fetched = set(re.findall(r"sql:\s*'([\w.]+\.sql)'", code))
ok('query_amazon_weekly.sql' in fetched,
   'C2  and it fetches the weekly query', sorted(fetched))
ok("'Amazon Weekly'" in SF,
   'C3  /!\\ which SHEET_FEEDS names now')
# The two tables that query reads, besides the app-managed products table.
for t in ('amazon_ad_spend', 'sku_economics'):
    mm = re.search(r"%s:\s*\[([^\]]*)\]" % t, SF)
    ok(mm is not None and 'Amazon Weekly' in mm.group(1),
       'C3b %s reaches it' % t)
ok(re.search(r"FIVE QUERIES", js) is not None,
   'C4  and the comment counts five, not four')

# ══════════════════════════════════════════════════════════════════════════
print('\n== D. /!\\ ONE ROW PER FEED, NAMED FOR THE FEED ==')
# ══════════════════════════════════════════════════════════════════════════
# /!\ THE COLLAPSE RENDERED THE WORST FEED'S LATENESS, ITS FRESHNESS RULE AND
#     ITS SHEET TABS UNDER THE GROUP'S NAME. Walmart Ad Center holds three
#     exports; the monthly Keywords one won at 61d and feeds no Sheet tab, so
#     the row read '-' in the Sheet column while the Item x Day feed under the
#     same title was 21 days behind and feeds two of them.
eq('D1  /!\\ upAttentionWorstPerRow is not declared',
   len(re.findall(r'function upAttentionWorstPerRow\s*\(', js)), 0)
eq('D1b /!\\ and nothing calls it or upAttentionRank',
   len(re.findall(r'upAttention(?:WorstPerRow|Rank)\s*\(', js)), 0)
ok(not re.search(r'by\.set\(\s*it\.grpId', REN),
   'D2  and the renderer did not spell the dedupe again inline')
ok('UH_SOURCES[table]' in FEEDS,
   'D3  /!\\ a row is named for its FEED')
ok('grpId' in FEEDS and 'upAttentionOpen' in BOX,
   'D4  and the GROUP is still what the row opens')
# /!\ THE FALLBACK MATTERS: GA4 is declared in UP_ATTENTION_SCRIPTS and is in
#     no UH_SOURCES entry, so a feed with no label of its own must still get
#     the group's rather than rendering the raw table name.
ok(re.search(r'own\s*\|\|\s*grpName', FEEDS) is not None,
   'D5  /!\\ falling back to the group title, never to the raw table name')

# ══════════════════════════════════════════════════════════════════════════
print('\n== E. /!\\ feedStatusPaint DRIVEN, BOTH SCOPES, EVERY HEADER STATE ==')
# ══════════════════════════════════════════════════════════════════════════
drive = os.path.join(HERE, '_v12180_paint.js')
io.open(drive, 'w', encoding='utf-8', newline='\n').write(
    fn('esc2') + '\n' + PAINT + '\n' + r"""
// A box, not a browser. feedStatusPaint reads one element and writes to it.
const box = { innerHTML: '', style: {}, _cls: new Set(),
  classList: { toggle(c, on) { on ? box._cls.add(c) : box._cls.delete(c); },
               contains(c) { return box._cls.has(c); } } };
globalThis.document = { getElementById: () => box };

let _feedStatusAll = [], _feedStatusRows = [], _feedStatusScope = 'all';
const feed = (n, state, age, sheet, thru) => ({
  grpId: 'grp-walmart-ads', table: 't' + n, label: 'Feed ' + n,
  thru: thru || '2026-12-10', freshDays: 10, age: age, state: state, sheet: sheet });

const WALMART = [
  feed(1, 'late', 61, null, '2026-10-31'),
  feed(2, 'late', 21, ['Walmart', 'Ads Daily']),
  feed(3, 'late', 21, null),
  feed(4, 'current', 3, ['Amazon', 'Ads Daily', 'Amazon Weekly'], '2026-12-28'),
];

const hdr = () => (box.innerHTML.match(/class="up-attn-hdr"[^>]*>([^<]*)</) || [])[1];
const rows = () => (box.innerHTML.match(/<tr class="(?:cur|late)">/g) || []).length;
const chips = () => [...box.innerHTML.matchAll(
  /<button class="(on|)" onclick="setFeedStatusScope\('(\w+)'\)[^>]*>([^<]*)</g)]
  .map(m => [m[3], m[1] === 'on']);
const sheetCells = () => (box.innerHTML.match(/class="sheet">([^<]*)</g) || [])
  .map(x => x.replace(/^class="sheet">/, '').replace(/<$/, ''));

const out = {};
_feedStatusAll = WALMART;

_feedStatusScope = 'all';   feedStatusPaint();
out.allHdr = hdr(); out.allRows = rows(); out.allChips = chips();
out.allSheetCells = sheetCells(); out.allExported = _feedStatusRows.length;

_feedStatusScope = 'sheet'; feedStatusPaint();
out.shHdr = hdr(); out.shRows = rows(); out.shChips = chips();
out.shExported = _feedStatusRows.length;

// /!\ EVERY HEADER STATE. The singular agreement was wrong in the shipped
//     v12.173 string ("1 of them feed the Sheet").
const H = (list, scope) => { _feedStatusAll = list; _feedStatusScope = scope;
                             feedStatusPaint(); return hdr(); };
out.oneSheet = H([feed(1, 'late', 21, ['Walmart']), feed(2, 'late', 21, null)], 'all');
out.twoSheet = H([feed(1, 'late', 21, ['Walmart']), feed(2, 'late', 21, ['Amazon'])], 'all');
out.noSheet = H([feed(1, 'late', 21, null)], 'all');
out.clean = H([feed(1, 'current', 1, ['Amazon'])], 'all');
out.cleanSheet = H([feed(1, 'current', 1, ['Amazon'])], 'sheet');
out.okClass = box.classList.contains('up-attn-ok');
out.lateClass = (H(WALMART, 'all'), box.classList.contains('up-attn-ok'));
console.log(JSON.stringify(out));
""")
try:
    r = subprocess.run([r'node', drive], capture_output=True, timeout=60)
    txt = r.stdout.decode('utf-8', 'replace').strip()
    got = json.loads(txt.splitlines()[-1]) if r.returncode == 0 else \
        {'err': r.stderr.decode('utf-8', 'replace')[:300]}
except Exception as e:                                        # pragma: no cover
    got = {'err': 'node failed: %s' % e}

ok('err' not in got, 'E0  the shipped paint runs', got.get('err'))
if 'err' not in got:
    # /!\ THREE ROWS WHERE THE COLLAPSE DREW ONE, and the Sheet cell belongs to
    #     the feed on its own row rather than to whichever was furthest behind.
    eq('E1  /!\\ all scope draws one row per feed', got['allRows'], 4)
    eq('E1b and the Sheet cells sit on their own rows',
       got['allSheetCells'],
       ['Walmart, Ads Daily', 'Amazon, Ads Daily, Amazon Weekly'])
    eq('E2  /!\\ the scope chips are the first two, lit by scope',
       got['allChips'], [['All feeds 4', True], ['Sheet pull 2', False]])
    eq('E3  sheet scope narrows to the feeds the Sheet reads', got['shRows'], 2)
    eq('E3b and the chip moves with it',
       got['shChips'], [['All feeds 4', False], ['Sheet pull 2', True]])
    # /!\ THE COUNTS ARE INSIDE THE SCOPE. A count over every feed, printed
    #     above a table showing two of them, is a figure nobody can reconcile.
    eq('E4  /!\\ the header counts inside the scope',
       [got['allHdr'], got['shHdr']],
       ['\u26a0 3 feeds need feeding \u00b7 1 of them feeds the Sheet',
        '\u26a0 1 of 2 Sheet feeds needs feeding'])
    # /!\ THE CSV IS WHAT IS ON SCREEN (RULES.md #12), so the scope has to
    #     reach _feedStatusRows and not only the markup.
    eq('E5  /!\\ and the exported rows follow the scope',
       [got['allExported'], got['shExported']], [4, 2])
    eq('E6  singular agreement on one Sheet feed behind', got['oneSheet'],
       '\u26a0 2 feeds need feeding \u00b7 1 of them feeds the Sheet')
    eq('E6b plural on two', got['twoSheet'],
       '\u26a0 2 feeds need feeding \u00b7 2 of them feed the Sheet')
    eq('E6c and none is its own sentence', got['noSheet'],
       '\u26a0 1 feed needs feeding \u00b7 none of them feed the Sheet')
    eq('E7  the resting state still says nothing needs updating',
       got['clean'], '\u2713 every feed current \u00b7 1 checked')
    eq('E7b and the Sheet scope has its own resting sentence',
       got['cleanSheet'], '\u2713 every Sheet feed current \u00b7 1 checked')
    ok(got['okClass'] is True, 'E8  the green class is on when nothing is behind')
    ok(got['lateClass'] is False, 'E8b and off when something is')
try:
    os.remove(drive)
except OSError:
    pass

# ══════════════════════════════════════════════════════════════════════════
print('\n== F. the CSV follows the scope ==')
# ══════════════════════════════════════════════════════════════════════════
ok('_feedStatusRows' in CSV,
   'F1  it exports the scoped rows, never _feedStatusAll')
ok('_feedStatusAll' not in CSV,
   'F1b /!\\ and cannot reach past the scope to the whole list')
ok('_feedStatusScope' in CSV,
   'F2  the context line says which scope the file is')
ok("'_sheet'" in CSV,
   'F2b and the filename says it too, so two files do not collide')
ok('exportSimpleCsv' in CSV and 'new Blob(' not in CSV,
   'F3  through the one writer (the v12.87 rule)')

# ══════════════════════════════════════════════════════════════════════════
print('\n== G. /!\\ THE LIT CHIP IS NEUTRAL ==')
# ══════════════════════════════════════════════════════════════════════════
# /!\ IN THIS BOX ORANGE MEANS LATE AND GREEN MEANS CURRENT. Either hue on a
#     SCOPE chip would claim something about the feeds rather than about which
#     set is on screen (rule #7).
mm = re.search(r'\.up-attn-act button\.on\s*\{([^}]*)\}', s)
ok(mm is not None, 'G1  the lit chip has a rule')
if mm:
    body = mm.group(1).replace(' ', '')
    ok('sp-orange' not in body and '232,96,26' not in body,
       'G2  /!\\ and it is not the late orange', mm.group(1).strip()[:70])
    ok('sp-green' not in body and '58,125,44' not in body,
       'G2b nor the current green')
    ok('var(--text)' in body or 'surface2' in body,
       'G3  it takes the neutral emphasis .subtab.on uses')
ok('setFeedStatusScope' in PAINT,
   'G4  and both chips are live - a scope chip that did nothing would be '
   'worse than none (RULES.md #10)')
# /!\ FLIPPING THE SCOPE MUST NOT RE-QUERY SUPABASE. The read is the
#     renderer's job; the paint is this one's.
ok('getSB' not in PAINT and 'await' not in PAINT,
   'G5  /!\\ the paint reads no database - the chip is instant')
ok('getSB' in REN, 'G5b while Re-check still means re-read')

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
