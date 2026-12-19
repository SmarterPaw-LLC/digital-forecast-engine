#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.140 - three of the eleven gaps close, through ONE writer.

Jason, 2026-12-11: *"every page and subpage should have an exporter."*

v12.139 gave every view a registry entry and left eleven of them naming
themselves as a gap. This release closes three - SEO Keywords, FBA Shipments
and Upload History - and the thing worth pinning is HOW: the file already
carried ten hand-rolled Blob anchors, each spelling csvEsc + the BOM +
promptCsvName + an anchor, and three more would have been hard rule #1 in its
exact shape.

  * A  `exportSimpleCsv` is the ONE writer. None of the three new exporters
       builds a Blob, an anchor or a BOM of its own.
  * B  the SEO column list is declared ONCE and the table reads it, so the
       file and the screen cannot name different columns.
  * C  the three registry entries are no longer gaps and name these three.
  * D  each export reads what was DRAWN, from a cache set inside the renderer.
  * E  DRIVEN in node: the headers, the escaping, the gaps, the BOM, and the
       500-row display cap NOT reaching the file.
  * F  RULES.md #24 - every symbol the three new functions reach is declared.
"""
import io, os, re, sys, json, subprocess

SRC = r'C:\Users\Jason\digital-forecast-engine\index.html'
SP  = os.path.dirname(os.path.abspath(__file__))
s   = io.open(SRC, encoding='utf-8').read()
js  = max(re.findall(r'<script\b[^>]*>(.*?)</script>', s, re.S), key=len)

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
    """Slice a function declaration out by brace balance.

    /!\\ A REGEX LITERAL AFTER `return` READS AS DIVISION HERE, so a `"` in
    one opens a string and the slice runs past the closing brace - the trap
    this file has carried since v11.30 and the one that made v12.138's C6
    compare half the file. None of the functions sliced below carries one;
    E checks the slices are sane before anything is asserted on them.
    """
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


NEW = ['downloadSeoKeywordsCSV', 'downloadFbaShipmentsCSV', 'downloadUploadHistoryCSV']

# ══════════════════════════════════════════════════════════════════════════
print('== A. one writer, not an eleventh hand-rolled anchor ==')
# ══════════════════════════════════════════════════════════════════════════
eq('A1 exportSimpleCsv is declared once', js.count('function exportSimpleCsv('), 1)
# /!\ AND v12.140 SHIPPED IT AS AN ELEVENTH ANCHOR. `exportWriteCsv` had been
# spelling the same four things since v12.113, so the release that was meant
# to stop the copying added one. v12.141 folds it: `exportSimpleCsv` is a
# ONE-SECTION model and the four are spelled in the writer below it.
eq('A1a exportWriteCsv is declared once', js.count('function exportWriteCsv('), 1)
ok('exportWriteCsv({' in fn('exportSimpleCsv'),
   'A1a2 and the wrapper delegates to it rather than writing its own file')
for bad in ('new Blob(', "createElement('a')", 'promptCsvName('):
    ok(bad not in fn('exportSimpleCsv'),
       'A1a3 exportSimpleCsv spells no %s of its own' % bad)
W = fn('exportWriteCsv')
ok(len(W) < 2200, 'A1b and the slice is the function, not half the file', len(W))
for bit, what in [('csvEsc', 'the one escaper'),
                  ("'\\ufeff'", 'the BOM'),
                  ('promptCsvName(', 'the name prompt'),
                  ('createObjectURL', 'the blob'),
                  ('revokeObjectURL', 'and it releases it')]:
    ok(bit in W, 'A2 the writer carries %s' % what)
ok('if (fn === null) return;' in W,
   'A2b /!\\ A CANCELLED NAME WRITES NOTHING. promptCsvName returns null on '
   'cancel, and a falsy test would also swallow the empty string')

for f in NEW:
    body = fn(f)
    for bad, why in [('new Blob(', 'its own Blob'),
                     ("createElement('a')", 'its own anchor'),
                     ("'\\ufeff'", 'its own BOM'),
                     ('promptCsvName(', 'its own name prompt')]:
        ok(bad not in body, 'A3 %s does not spell %s' % (f, why))
    ok('exportSimpleCsv({' in body, 'A3b %s writes through the one writer' % f)
    ok(re.search(r"audit: '[a-z_.]+'", body) is not None,
       'A3c %s logs what it wrote' % f)
    ok('ctxLine:' in body,
       'A3d %s says what the file is OF, not only what is in it' % f)
    ok(re.search(r"alert\('No ", body) is not None,
       'A3e %s with nothing drawn REFUSES BY NAME rather than writing an '
       'empty file (RULES.md #10)' % f)

# v12.158 - /!\ RE-POINTED ONTO WHAT THIS GUARDS, which its own label
# already said: a fourth CALLER is fine and a fourth hand-rolled ANCHOR is
# not. v12.158's chart-table CSV is the fourth caller, and it deleted an
# anchor on the way in (`downloadSalesGridCSV` wrote its own Blob with no
# BOM). Counting callers would have gone red on the release that reduced the
# anchors.
# v12.173 - downloadFeedStatusCSV is the fifth caller of the one writer.
# A fifth caller is fine; a fifth hand-rolled anchor is not, which is
# what A4 and A4b below actually test.
_NAMED = sorted(NEW) + ['downloadChartGridCSV', 'downloadFeedStatusCSV']
eq('A4 /!\\ every caller of the one writer is a NAMED exporter - a fifth '
   'caller is fine, a fifth hand-rolled anchor is not',
   sorted(f for f in _NAMED if 'exportSimpleCsv({' in fn(f)), sorted(_NAMED))
eq('A4a ...and there is no caller the census has not got',
   js.count('exportSimpleCsv({'), len(_NAMED))
for _bad in ('new Blob(', "createElement('a')", "'\\ufeff'", 'promptCsvName('):
    ok(_bad not in fn('downloadChartGridCSV'),
       "A4b /!\\ the v12.158 chart table spells none of the writer's job "
       "either: %r" % _bad)
eq('A4c /!\\ ...and the writer itself is still one',
   js.count('function exportSimpleCsv('), 1)
eq('A4b exportStamp is one date', js.count('function exportStamp()'), 1)

# ══════════════════════════════════════════════════════════════════════════
print('\n== B. the SEO columns are declared once ==')
# ══════════════════════════════════════════════════════════════════════════
eq('B1 SEO_KW_COLUMNS is declared once', js.count('const SEO_KW_COLUMNS = ['), 1)
eq('B1b and the renderer READS it rather than carrying its own list',
   js.count('const COLS = SEO_KW_COLUMNS;'), 1)
RS = fn('renderSeoKeywords')
ok("{ k: 'query'," not in RS,
   'B1c /!\\ THE INLINE LIST IS GONE, not left beside the declaration. Two '
   'lists is how the file and the screen name different columns (hard rule #1)')
DECL = js[js.index('const SEO_KW_COLUMNS = ['):]
DECL = DECL[:DECL.index('\n];')]
CSVNAMES = re.findall(r"csv: '([a-z_]+)'", DECL)
eq('B2 every declared column carries its file name', len(CSVNAMES),
   len(re.findall(r"\{ k: '", DECL)))
SEOEXP = fn('downloadSeoKeywordsCSV')
ok('SEO_KW_COLUMNS.map(c => c.csv)' in SEOEXP,
   'B2b and the file header is built FROM the declaration')
ok("concat(['is_new'])" in SEOEXP,
   "B3 /!\\ `new` IS ITS OWN COLUMN. The screen prints it in the Pos change "
   "cell; a column holding both a number and the word `new` is not a numeric "
   "column, so the gap stays a gap and the fact rides beside it (RULES.md #11)")
ok('_dPos' in DECL and 'pos_change' in DECL,
   'B3b the change columns are in the one list too')
ok('seoVisibleRows()' in SEOEXP,
   'B4 /!\\ THE FILE IS THE WHOLE FILTERED SET. seoVisibleRows is what the '
   'table filters; the 500 is a DISPLAY cap applied after it')
ok('CAP' not in SEOEXP and 'slice(0' not in SEOEXP,
   'B4b and the exporter does not re-apply the display cap')
ok('500' in SEOEXP, 'B4c the header line says so, the way exportAdChangeLogCSV does')

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. the three registry entries are no longer gaps ==')
# ══════════════════════════════════════════════════════════════════════════
i0 = js.index('const EXPORT_VIEWS = {')
REG = js[i0:js.index('\n};', i0)]
for key, f in [('seo/keywords', 'downloadSeoKeywordsCSV'),
               ('forecast/fba-shipments', 'downloadFbaShipmentsCSV'),
               ('data/history', 'downloadUploadHistoryCSV')]:
    m = re.search(r"^\s*'%s':[^\n]*$" % re.escape(key), REG, re.M)
    ok(m is not None, 'C1 %s is in the registry' % key)
    line = m.group(0) if m else ''
    ok('gap: 1' not in line, 'C1b %s no longer names itself a gap' % key)
    ok('run: () => %s()' % f in line,
       'C1c %s runs %s - the key tied to its exporter on one line, so an '
       'entry cannot be pointed at another view\'s writer' % (key, f))

GAPS = sorted(re.findall(r"^\s*'([a-z0-9/-]+)':[^\n]*gap: 1", REG, re.M))
RUNS = re.findall(r"^\s*'([a-z0-9/-]+)':[^\n]*run:", REG, re.M)
# /!\ v12.139 REPORTED 36 run / 11 gap AND THE REGISTRY HELD 34 / 13 - the
# count was taken by hand instead of off the file. It is read here now, so
# the two cannot drift again, and the list is NAMED rather than counted: a
# gap closed quietly in the wrong place would otherwise keep the total right.
# v12.173 - AND IT FELL. data/uploads was the Feed Status section's own
# view; it now runs downloadFeedStatusCSV. 10 -> 9. Bumped, never
# loosened to a <=: the point is that closing one is a decision.
eq('C2 /!\\ NINE GAPS LEFT. This is the count that has to fall release '
   'by release', len(GAPS), 9)
# v12.147 - the Walmart Break-Even tab is a NEW view that shipped WITH its
# exporter, so it joins RUNS and the total without touching the gap list.
# 37 -> 38 and 47 -> 48, bumped rather than loosened: a >= here would stop
# catching a view that arrives with no exporter at all, which is the whole
# reason this registry exists.
eq('C2b and 39 views run a real exporter', len(RUNS), 39)
eq('C2c every one of the 48 views is one or the other', len(GAPS) + len(RUNS), 48)
# /!\ AND THE GAP LIST DID NOT MOVE. A new view that shipped exportable must
# not quietly change the number still owed one - C2d names them, and this is
# the count beside it.
eq('C2c2 the nine gaps are untouched by it', len(GAPS), 9)
eq('C2d /!\\ AND THESE ARE THE NINE STILL OWED AN EXPORTER, by name', GAPS,
   ['digital-sales/grid', 'digital-sales/reports',
    'pnl/amazon/ads/uploads', 'pnl/amazon/diagnostics',
    'pnl/amazon/opportunities', 'pnl/pricing/chewy', 'pnl/pricing/existing',
    'pnl/pricing/new', 'settings'])

# ══════════════════════════════════════════════════════════════════════════
print('\n== D. each export reads what was DRAWN ==')
# ══════════════════════════════════════════════════════════════════════════
eq('D1 fbaShipExportRows is declared once', js.count('let fbaShipExportRows'), 1)
eq('D1b uhExportSessions is declared once', js.count('let uhExportSessions'), 1)
FBAR = fn('renderFbaShipmentsTbl')
ok('fbaShipExportRows = arr;' in FBAR,
   'D2 the FBA cache is set INSIDE the renderer, from the rows it drew - not '
   'from a second filter pass free to disagree (the v12.38 rule)')
ok(FBAR.index('fbaShipExportRows = arr;') > FBAR.index('arr.sort('),
   'D2b and AFTER the sort, so the file is in the order on screen')
UHL = fn('loadUploadHistory')
ok('uhExportSessions = {' in UHL, 'D3 the Upload History cache is set in the loader')
ok('src: src' in UHL and 'cfg: cfg' in UHL,
   'D3b /!\\ WITH THE SOURCE IT IS OF. The view is one source at a time, so a '
   'file that did not name it would be unreadable a week later')
ok('scanned:' in UHL,
   'D3c and the 5000-row scan cap rides with it, so the header can say that '
   'older sessions may be missing')
ok(UHL.index('uhExportSessions = {') > UHL.index('const list = ['),
   'D3d and it is the grouped sessions, not the raw rows')

FBAE = fn('downloadFbaShipmentsCSV')
ok('shipGroupBrand(' in FBAE,
   'D4 /!\\ THE FILE\'S BRAND IS THE SHIPPED PREDICATE\'S ANSWER. Deriving it '
   'again here is how a file reads Meowijuana under a row the screen calls '
   'MIXED (hard rule #1)')
ok('x.summary ?' in FBAE,
   'D4b and a shipment with no list-CSV summary leaves units_expected / '
   'units_located EMPTY. A 0 there would say Amazon located nothing '
   '(RULES.md #11)')
ok('items' not in FBAE,
   'D4c the file is the SHIPMENT grain. Mixing the per-SKU detail in would be '
   'two tables under one header')

# ══════════════════════════════════════════════════════════════════════════
print('\n== E. driven in node ==')
# ══════════════════════════════════════════════════════════════════════════
HARNESS = r"""
'use strict';
%(csvEsc)s
%(picked)s
%(realwriter)s
%(writer)s
%(stamp)s
%(seocols)s
%(seo)s
%(fba)s
%(uh)s
%(brand)s

let CAP = [];
let ALERTS = [];
function promptCsvName(d) { return d; }
function alert(m) { ALERTS.push(m); }
function logAudit() {}
let allProducts = [{ master_id: 'SP-1', brand: 'Meowijuana' },
                   { master_id: 'SP-2', brand: 'Doggijuana' }];
const VALS = {};
global.document = {
  getElementById: (id) => (id in VALS) ? { value: VALS[id] } : null,
  createElement: () => ({ click() { CAP.push({ name: this && this.download }); },
                          set download(v) { this._d = v; }, get download() { return this._d; },
                          remove() {} }),
  body: { appendChild() {}, removeChild() {} },
};
global.URL = { createObjectURL: (b) => { CAP.push(b); return 'blob:x'; },
               revokeObjectURL() {} };
global.Blob = class { constructor(parts) { this.text = parts.join(''); } };
global.setTimeout = () => {};

function grab(f) { CAP = []; ALERTS = []; f();
  const b = CAP.find(x => x && typeof x.text === 'string');
  return { text: b ? b.text : null, alerts: ALERTS }; }

// ---- SEO -------------------------------------------------------------
let seoCompareMap = new Map([['catnip toys', { avg_position: 9.9, impressions: 10000 }]]);
let seoRows = [
  { query: 'catnip toys',             impressions: 12000, clicks: 300, ctr_pct: 2.5,  avg_position: 8.42 },
  { query: 'Unpriced "Comma, Query"', impressions: 900,   clicks: 4,   ctr_pct: 0.44, avg_position: 14.6 },
  { query: 'brand new query',         impressions: 50,    clicks: 0,   ctr_pct: 0,    avg_position: null },
];
function seoVisibleRows() {
  return seoRows.map(r => {
    const prev = seoCompareMap ? seoCompareMap.get(r.query) : null;
    const dPos = prev && prev.avg_position != null && r.avg_position != null
      ? (prev.avg_position - r.avg_position) : null;
    // /!\ THE SHIPPED EXPRESSION, NOT `!prev`. With NO comparison snapshot
    // loaded nothing is new - you cannot know - and a stand-in that said
    // otherwise would pass here while the page said something else.
    return Object.assign({}, r, { _dPos: dPos,
      _dImp: prev ? (r.impressions - prev.impressions) : null,
      _isNew: !!(seoCompareMap && !prev) });
  });
}
const seo = grab(downloadSeoKeywordsCSV);

// the 500-row DISPLAY cap must not reach the file
seoRows = Array.from({ length: 505 }, (_, i) => ({ query: 'q' + i, impressions: 1000 - i,
  clicks: 1, ctr_pct: 1, avg_position: 5 }));
seoCompareMap = null;
const seoBig = grab(downloadSeoKeywordsCSV);

seoRows = [];
const seoEmpty = grab(downloadSeoKeywordsCSV);

// ---- FBA -------------------------------------------------------------
const base = { shipment_name: '', created_date: '2026-11-02', region: 'US', ship_to: 'ONT8',
               sku_count: 1, units: 10, has_detail: true, summary: null };
let fbaShipExportRows = [
  Object.assign({}, base, { shipment_id: 'A', shipment_name: 'Meowi, Q4 "restock"',
    items: [{ master_id: 'SP-1' }] }),
  Object.assign({}, base, { shipment_id: 'B', items: [{ master_id: 'SP-1' }, { master_id: 'SP-2' }] }),
  Object.assign({}, base, { shipment_id: 'C', items: [], has_detail: false,
    summary: { brand: 'Kitty Ka-Zoom', units_expected: 240, units_located: 0, status: 'In transit' } }),
  Object.assign({}, base, { shipment_id: 'D', items: [], has_detail: false, summary: {} }),
];
VALS['fba-ship-region'] = 'US';
VALS['fba-ship-window'] = '90';
VALS['fba-ship-srch'] = 'restock';
const fba = grab(downloadFbaShipmentsCSV);
const screenBrand = fbaShipExportRows.map(g => shipGroupBrand(g));
fbaShipExportRows = [];
const fbaEmpty = grab(downloadFbaShipmentsCSV);

// ---- Upload history --------------------------------------------------
let uhExportSessions = { src: 'sku_economics',
  cfg: { label: 'Amazon SKU Economics', dateLabel: 'Week' }, scanned: 5000,
  list: [
    { uploadedAt: '2026-12-08T15:04:11.123Z', rowCount: 102, dateMin: '2026-11-29',
      dateMax: '2026-12-05', regions: new Set(['US', 'CA']),
      brands: new Set(['Meowijuana', 'Doggijuana']) },
    { uploadedAt: '2026-12-01T14:02:00.000Z', rowCount: 98, dateMin: null, dateMax: null,
      regions: new Set(), brands: new Set() },
  ] };
const uh = grab(downloadUploadHistoryCSV);
uhExportSessions = null;
const uhEmpty = grab(downloadUploadHistoryCSV);

console.log(JSON.stringify({ seo, seoBig: { lines: seoBig.text.split('\n').length,
  first: seoBig.text.split('\n')[2], last: seoBig.text.split('\n').pop(), head: seoBig.text.split('\n')[0] },
  seoEmpty, fba, screenBrand, fbaEmpty, uh, uhEmpty }));
""" % dict(csvEsc=fn('csvEsc'), writer=fn('exportSimpleCsv'), stamp=fn('exportStamp'),
           picked=fn('exportPickedSecs'), realwriter=fn('exportWriteCsv'),
           seocols='const SEO_KW_COLUMNS = [' + DECL.split('[', 1)[1] + '\n];',
           seo=fn('downloadSeoKeywordsCSV'), fba=fn('downloadFbaShipmentsCSV'),
           uh=fn('downloadUploadHistoryCSV'), brand=fn('shipGroupBrand'))

p = os.path.join(SP, '_v12140.js')
io.open(p, 'w', encoding='utf-8', newline='').write(HARNESS)
r = subprocess.run(['node', p], capture_output=True, text=True, encoding='utf-8')
if r.returncode:
    print('  FAIL  E0 the harness ran'); print(r.stderr[-2500:]); print('\n%d passed, %d failed' % (passed, failed + 1)); sys.exit(1)
D = json.loads(r.stdout)
ok(True, 'E0 the harness ran')

SEOL = D['seo']['text'].split('\n')
eq('E1 the BOM leads the file', SEOL[0][0], '\ufeff')
eq('E1b eight headers - the seven on screen plus is_new', SEOL[1],
   'keyword,impressions,clicks,ctr_pct,avg_position,pos_change,impr_change,is_new')
eq('E2 a query that moved UP the page reads POSITIVE - 9.9 - 8.42',
   SEOL[2], 'catnip toys,12000,300,2.50,8.4,1.5,2000,')
eq('E2b and its impression change is signed off the same compare',
   SEOL[2].split(',')[6], '2000')
eq('E3 /!\\ A COMMA AND EMBEDDED QUOTES SURVIVE - this is the one assertion '
   'that fails if anybody hand-rolls the escaping again',
   SEOL[3], '"Unpriced ""Comma, Query""",900,4,0.44,14.6,,,new')
eq('E4 a query with no position gaps its two change cells and SAYS it is new',
   SEOL[4], 'brand new query,50,0,0.00,,,,new')

eq('E5 /!\\ ALL 505 ROWS ARE IN THE FILE while the table draws 500',
   D['seoBig']['lines'], 507)
eq('E5b in the table\'s own order', D['seoBig']['first'], 'q0,1000,1,1.00,5.0,,,')
eq('E5c down to the last one past the cap', D['seoBig']['last'], 'q504,496,1,1.00,5.0,,,')
ok('whole filtered set' in D['seoBig']['head'],
   'E5d and the header says the file is not the 500')
eq('E6 nothing drawn writes nothing', D['seoEmpty']['text'], None)
ok(D['seoEmpty']['alerts'] and 'Keywords' in D['seoEmpty']['alerts'][0],
   'E6b and it refuses BY NAME', D['seoEmpty']['alerts'])

FL = D['fba']['text'].split('\n')
eq('E7 the BOM leads the FBA file', FL[0][0], '\ufeff')
eq('E7b twelve headers', FL[1], 'created_date,shipment_id,shipment_name,region,'
   'brand,ship_to,sku_count,units_shipped,units_expected,units_located,status,has_detail')
eq('E8 a shipment name carrying a comma AND quotes survives',
   FL[2].split(',')[2] + ',' + FL[2].split(',')[3], '"Meowi, Q4 ""restock"""')
filebrand = [l.split(',') for l in FL[2:]]
eq('E9 /!\\ THE FILE\'S BRAND IS THE SCREEN\'S, on all four shapes - one '
   'brand, MIXED, a manual tag, and untagged',
   [r[-8] for r in filebrand], D['screenBrand'])
eq('E9b including MIXED, which is not a brand anybody typed',
   D['screenBrand'][1], 'Mixed')
eq('E9c and an untagged shipment is a GAP, not a guess', D['screenBrand'][3], '')
eq('E10 /!\\ A SHIPMENT WITH NO LIST-CSV SUMMARY LEAVES BOTH COUNTS EMPTY. A '
   '0 would say Amazon located nothing', FL[2].split(',')[-4:], ['', '', '', 'yes'])
eq('E10b and one WITH a summary carries its figures and its status',
   FL[4].split(',')[-4:], ['240', '0', 'In transit', 'no'])
ok('region US' in FL[0] and 'last 90 days' in FL[0] and 'restock' in FL[0],
   'E11 the header names every filter the rows were taken under', FL[0])
eq('E11b nothing drawn writes nothing', D['fbaEmpty']['text'], None)

UL = D['uh']['text'].split('\n')
eq('E12 the BOM leads the Upload History file', UL[0][0], '\ufeff')
eq('E12b six headers', UL[1], 'uploaded_at,row_count,date_from,date_to,regions,brands')
eq('E13 a session carries its row count, its date range and its sets',
   UL[2], '2026-12-08T15:04:11.123Z,102,2026-11-29,2026-12-05,CA; US,Doggijuana; Meowijuana')
eq('E13b and a session whose rows carry no date gaps the range rather than '
   'inventing one', UL[3], '2026-12-01T14:02:00.000Z,98,,,,')
ok('Amazon SKU Economics (sku_economics)' in UL[0],
   'E14 /!\\ THE HEADER NAMES THE SOURCE. The view is one source at a time, '
   'so a file that did not say which is unreadable a week later', UL[0])
ok('Week range' in UL[0],
   'E14b and it names what the date range is OF, which differs per source')
ok('capped at 5000' in UL[0],
   'E14c and a scan that hit the cap says older sessions may be missing')
eq('E14d nothing drawn writes nothing', D['uhEmpty']['text'], None)

# ══════════════════════════════════════════════════════════════════════════
print('\n== F. RULES.md #24 - every symbol reached is declared ==')
# ══════════════════════════════════════════════════════════════════════════
DECLARED = set(re.findall(r'\n(?:async )?function ([A-Za-z_$][\w$]*)\s*\(', js))
DECLARED |= set(re.findall(r'\n(?:const|let|var) ([A-Za-z_$][\w$]*)\s*=', js))
BUILTIN = {'Number', 'String', 'Object', 'Array', 'Set', 'Map', 'Math', 'JSON',
           'Date', 'Blob', 'URL', 'document', 'window', 'alert', 'console',
           'setTimeout', 'parseInt', 'parseFloat', 'isNaN'}
for f in NEW + ['exportSimpleCsv']:
    body = fn(f)
    for sym in sorted(set(re.findall(r'\b([A-Za-z_$][\w$]{2,})\s*\(', body))):
        if sym in BUILTIN or sym in ('if', 'for', 'while', 'return', 'catch',
                                     'switch', 'function', 'typeof', 'map',
                                     'filter', 'join', 'push', 'forEach', 'slice',
                                     'sort', 'toFixed', 'getElementById', 'text',
                                     'createElement', 'appendChild', 'remove',
                                     'click', 'concat', 'createObjectURL',
                                     'revokeObjectURL', 'toISOString',
                                     'replace', 'test', 'indexOf'):
            continue
        ok(sym in DECLARED,
           'F1 %s reaches %s, which is declared - a name that is not throws at '
           'RUNTIME and node --check is clean on it' % (f, sym))

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
