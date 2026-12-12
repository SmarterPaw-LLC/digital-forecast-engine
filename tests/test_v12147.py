#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.147 - the Walmart break-even panel.

Jason, 2026-12-11: *"i know the roas are in retail figures. we need to address
this in the break-even modeling on the app. we need to build a similar
break-even panel like we did for amazon. we have the margin we make in the app
already."*

  * A  /!\ THE SALES TAB'S ROW BUILD IS LIFTED, NOT COPIED. It already joins
       both sides of the sum - the RETAIL avgPrice and the WHOLESALE perEach -
       so a second roll-up would be two answers to one question.
  * B  the break-even sum, driven: Chewy's own formula one channel over.
  * C  /!\ A MISSING INPUT IS NAMED, NEVER ZEROED, and a unit that loses money
       has NO break-even rather than a negative one.
  * D  four registries carry the tab, and a tab missing from any one of them
       is a dead control rather than an error.
  * E  the realised side reads the Campaign x Day feed, windowed.
  * F  the file says what the screen says (RULES.md #12).
"""
import io, os, re, sys, json, subprocess

SRC = r'C:\Users\Jason\digital-forecast-engine\index.html'
SP = os.path.dirname(os.path.abspath(__file__))
s = io.open(SRC, encoding='utf-8').read()
js = max(re.findall(r'<script\b[^>]*>(.*?)</script>', s, re.S), key=len)
body = s[:s.index('</body>')]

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


# ══════════════════════════════════════════════════════════════════════════
print('== A. one row build, two readers ==')
# ══════════════════════════════════════════════════════════════════════════
eq('A1  walmartPnlRows is declared once', js.count('function walmartPnlRows(opt)'), 1)
# /!\ THE AGGREGATION LOOP MUST EXIST EXACTLY ONCE. Two of them is the thing
# this lift deletes, and a copy would let the Sales tab and the Break-Even tab
# disagree about a product's units.
eq('A2  and the aggregation loop with it',
   js.count('const agg = {};\n  for (const r of walmartPnlData)'), 1)
RB = fn('walmartBe', js) if False else None
eq('A3  the Sales tab reads it', js.count('let rows = walmartPnlRows({'), 1)
BE_R = fn('renderWalmartBe')
ok('walmartPnlRows({ from, to, brand })' in BE_R,
   'A4  and so does the Break-Even tab')
# /!\ AND NOT WITH Category OR Search. Both controls live INSIDE the Sales
# panel, so a tab that cannot show them must not be scoped by them - the
# v11.26 defect, which is what passing the controls in makes impossible.
for bad in ('wmpnl-cat', 'wmpnl-search'):
    ok(bad not in BE_R,
       'A5  /!\\ the Break-Even tab does not read %s, which it cannot show' % bad)
PR = fn('walmartPnlRows')
for bad in ('getElementById', 'querySelector'):
    ok(bad not in PR,
       'A6  /!\\ and the row build reads no control itself (%s)' % bad)

# ══════════════════════════════════════════════════════════════════════════
print('\n== B. the break-even sum ==')
# ══════════════════════════════════════════════════════════════════════════
BO = fn('walmartBeOf')
# Chewy's own formula, one channel over (rule 3a): list price / contribution.
ok('retail / out.gmPerUnit' in BO, 'B1  BE ROAS is retail over GM per unit')
ok('(out.gmPerUnit / retail) * 100' in BO, 'B1b and BE ACOS is its reciprocal')
ok('whole - cogs' in BO, 'B2  GM per unit is wholesale less COGS')
# /!\ THE NUMERATOR IS RETAIL AND THE DENOMINATOR IS WHOLESALE, ON PURPOSE.
# /!\ THE COMMENT SITS ABOVE THE FUNCTION, so fn() does not slice it - the
# first run asserted it against the body and went red on correct code.
_decl = js[js.index('// \u2550\u2550 v12.147 WALMART BREAK-EVEN'):js.index('function walmartBeOf')]
ok('RETAIL' in _decl and 'wholesale' in _decl.lower(),
   'B3  /!\\ and the comment above it says both bases, because mixing them is the point')
ok('we receive the invoice' in _decl,
   'B3b naming why a retail numerator is the comparable one')

HARNESS = r'''
%s
%s
%s
%s
let walmartAdCampaignDailyCache = [];
const R = (o) => walmartBeOf(o);
const out = {};
// Jason's own shape: $12.00 retail, Walmart pays us $6.00, COGS $2.00.
out.full    = R({ avgPrice: 12, wholesalePer: 6, cogsPer: 2, units: 100, net_sales: 1200 });
out.noCogs  = R({ avgPrice: 12, wholesalePer: 6, cogsPer: null });
out.noWhole = R({ avgPrice: 12, wholesalePer: null, cogsPer: 2 });
out.noRetail= R({ avgPrice: 0,  wholesalePer: 6, cogsPer: 2 });
out.loss    = R({ avgPrice: 5,  wholesalePer: 1, cogsPer: 2 });
out.zeroGm  = R({ avgPrice: 5,  wholesalePer: 2, cogsPer: 2 });
// PostgREST sends a numeric as a STRING (the v12.108 trap).
out.quoted  = R({ avgPrice: '12.00', wholesalePer: '6.0000', cogsPer: '2.00' });
out.nothing = R(null);
// the portfolio bar, weighted by retail dollars
out.blend = walmartBeBlended([
  { avgPrice: 12, wholesalePer: 6, cogsPer: 2, units: 100, net_sales: 1200 },
  { avgPrice: 10, wholesalePer: 4, cogsPer: null, units: 50, net_sales: 500 },
  { avgPrice: 5,  wholesalePer: 1, cogsPer: 2, units: 20, net_sales: 100 },
]);
// /!\ AND THE WEIGHT HAS TO BE THE RETAIL DOLLARS, not an equal share. Two
// SKUs, one with 2 units and one with 2000, at very different margins.
out.weighted = walmartBeBlended([
  { avgPrice: 10, wholesalePer: 5, cogsPer: 1, units: 2000, net_sales: 20000 },
  { avgPrice: 10, wholesalePer: 5, cogsPer: 4.5, units: 2, net_sales: 20 },
]);
walmartAdCampaignDailyCache = [
  { date: '2026-11-20', spend: 600, sales: 1500, in_store_sales: 60, units: 120 },
  { date: '2026-12-02', spend: 400, sales: 1000, in_store_sales: 40, units: 80 },
  { date: '2026-09-01', spend: 999, sales: 9999, in_store_sales: 0, units: 1 },
];
out.real     = walmartBeRealised('2026-11-01', '2026-12-31');
out.realWide = walmartBeRealised('', '');
walmartAdCampaignDailyCache = [{ date: '2026-11-20', spend: 0, sales: 0, in_store_sales: 0 }];
out.noSpend  = walmartBeRealised('2026-11-01', '2026-12-31');
console.log(JSON.stringify(out));
''' % (
    re.search(r'const WALMART_BE_GAPS = \{.*?\n\};', js, re.S).group(0),
    fn('walmartBeOf'),
    fn('walmartBeBlended'),
    fn('walmartBeRealised'),
)

p = os.path.join(SP, '_v12147_drive.js')
io.open(p, 'w', encoding='utf-8').write(HARNESS)
r = subprocess.run([r'node', p], capture_output=True, text=True, encoding='utf-8')
if r.returncode != 0:
    print('  FAIL  B-drive crashed:\n' + (r.stderr or '')[:1400]); failed += 1
    D = {}
else:
    D = json.loads(r.stdout.strip().splitlines()[-1])
try:
    os.remove(p)
except OSError:
    pass

if D:
    eq('B4  GM $/u is 6.00 - 2.00', D['full']['gmPerUnit'], 4)
    eq('B4b BE ROAS is 12.00 / 4.00', D['full']['beRoas'], 3)
    eq('B4c BE ACOS is 4.00 / 12.00', round(D['full']['beAcos'], 2), 33.33)
    eq('B4d and a complete row names no gap', D['full']['gap'], None)
    # /!\ A QUOTED NUMERIC SUMS THE SAME (the v12.108 PostgREST trap).
    eq('B5  the quoted shape reads identically', D['quoted']['beRoas'], 3)
    eq('B5b and its GM too', D['quoted']['gmPerUnit'], 4)
    # the portfolio bar
    eq('B6  the blended bar is retail over GM dollars', D['blend']['beRoas'], 3)
    eq('B6b one product carries it', D['blend']['withBe'], 1)
    eq('B6c and two do not', D['blend']['noBe'], 2)
    # /!\ WEIGHTED, NOT AVERAGED. The 2000-unit SKU is at 4.00 GM on a 10.00
    # retail (BE 2.5x); the 2-unit one is at 0.50 (BE 20x). An equal weight
    # would read 11.25x; the dollars the ads actually bought read ~2.50x.
    ok(abs(D['weighted']['beRoas'] - 2.5) < 0.02,
       'B7  /!\\ the bar is weighted by retail dollars, not by product',
       D['weighted']['beRoas'])

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. /!\\ a gap is named, never zeroed (RULES.md #11) ==')
# ══════════════════════════════════════════════════════════════════════════
if D:
    eq('C1  no COGS on file', D['noCogs']['gap'], 'no COGS on file')
    eq('C1b and no break-even with it', D['noCogs']['beRoas'], None)
    eq('C2  not on the ledger', D['noWhole']['gap'], 'not on the Items Sold ledger')
    # /!\ AND NO GM EITHER, because the wholesale half is what GM is made of.
    eq('C2b nor a GM per unit', D['noWhole']['gmPerUnit'], None)
    eq('C3  no sell-through', D['noRetail']['gap'], 'no Walmart sell-through in the window')
    # ...but the GM per unit IS known without a retail price, and is reported.
    eq('C3b the GM is still known and reported', D['noRetail']['gmPerUnit'], 4)
    # /!\ A UNIT THAT LOSES MONEY HAS NO BREAK-EVEN AT ALL. Dividing by a
    # negative GM prints a NEGATIVE bar, which reads as the easiest target on
    # the page; by zero it prints an infinity.
    eq('C4  /!\\ a losing unit has no break-even', D['loss']['beRoas'], None)
    eq('C4b named as what it is', D['loss']['gap'], 'GM/u is zero or negative')
    eq('C4c and its GM is still shown, negative', D['loss']['gmPerUnit'], -1)
    eq('C5  /!\\ nor does a zero-margin one', D['zeroGm']['beRoas'], None)
    eq('C5b same reason', D['zeroGm']['gap'], 'GM/u is zero or negative')
    eq('C6  no row at all is not a crash', D['nothing']['beRoas'], None)

# every gap sentence is declared once and read by the resolver.
GAPS = re.search(r'const WALMART_BE_GAPS = \{(.*?)\n\};', js, re.S).group(1)
eq('C7  four gap sentences, declared once', len(re.findall(r"^\s+\w+:\s+'", GAPS, re.M)), 4)
ok('WALMART_BE_GAPS.wholesale' in BO and 'WALMART_BE_GAPS.cogs' in BO,
   'C7b and the resolver reads them rather than re-spelling them')
# RULES.md #11 read the other way: the panel never prints a bare 0 for a gap.
ok(': 0,' not in BO, 'C7c no input is defaulted to zero in the resolver')

# ══════════════════════════════════════════════════════════════════════════
print('\n== D. /!\\ FOUR REGISTRIES, and a tab missing from one is dead ==')
# ══════════════════════════════════════════════════════════════════════════
eq('D1  the sub-tab button', body.count('id="wmpnl-tab-breakeven"'), 1)
# /!\ ONE CONCEPT, ONE GLYPH (hard rule #2). Amazon and Chewy both label
# their Break-Even sub-tab with the target, so Walmart's is the same one.
# Counted on the BUTTONS, not on the file: the phrase also appears in prose,
# which is what made the first run read 5.
_bebtns = re.findall(r'<button[^>]*class="subtab[^"]*"[^>]*>([^<]*Break-Even)</button>', body)
eq('D1b three Break-Even sub-tabs', len(_bebtns), 3)
eq('D1b2 /!\\ every one on the same glyph',
   sorted(set(b.strip()[0] for b in _bebtns)), ['\U0001f3af'])
eq('D2  the panel host', body.count('id="wmpnl-view-breakeven"'), 1)
eq('D3  the TABS entry', js.count("{ key: 'breakeven', panel: 'wmpnl-view-breakeven'"), 1)
# /!\ AND WALMART_PERIOD_RENDERERS, or the page-level Period and Brand move
# every Walmart tab except this one.
PRD = re.search(r'const WALMART_PERIOD_RENDERERS = \{(.*?)\n\};', js, re.S).group(1)
eq('D4  /!\\ and the period registry, or Period and Brand skip it',
   len(re.findall(r'^\s+(\w+):', PRD, re.M)), 4)
ok('breakeven:' in PRD, 'D4b by name')
# RULES.md #12
eq('D5  the view is exportable', js.count("'pnl/walmart/breakeven':"), 1)
ok("run: () => downloadWalmartBeCSV()" in js,
   'D5b through its own writer, not another view\u2019s')
# the three siblings are untouched.
for k in ('sales', 'cost', 'ads/campaigns'):
    eq('D6  pnl/walmart/%s still registered' % k,
       js.count("'pnl/walmart/%s':" % k), 1)

# ══════════════════════════════════════════════════════════════════════════
print('\n== E. the realised side is the Campaign x Day feed, windowed ==')
# ══════════════════════════════════════════════════════════════════════════
if D:
    eq('E1  spend over the window', D['real']['spend'], 1000)
    eq('E1b and the out-of-window day is excluded', D['real']['rows'], 2)
    eq('E2  ad sales plus in-store, over spend', D['real']['roas'], 2.6)
    eq('E2b the window it actually covered, lo', D['real']['from'], '2026-11-20')
    eq('E2c and hi', D['real']['to'], '2026-12-02')
    eq('E3  no window takes every row', D['realWide']['rows'], 3)
    # /!\ NO SPEND IS A GAP, NOT A ROAS OF ZERO.
    eq('E4  /!\\ no spend is a gap', D['noSpend']['roas'], None)

BR = fn('walmartBeRealised')
ok('in_store_sales' in BR, 'E5  in-store attributed sales are in the numerator')
ok('14-day' in BE_R or '14 Day' in BE_R or '14-day' in js,
   'E6  and the card says the recent window is still accruing')

# ══════════════════════════════════════════════════════════════════════════
print('\n== F. the file says what the screen says (RULES.md #12) ==')
# ══════════════════════════════════════════════════════════════════════════
EX = fn('downloadWalmartBeCSV')
HEAD = re.search(r'const head = \[(.*?)\];', EX, re.S).group(1)
cols = re.findall(r"'([a-z_]+)'", HEAD)
# v12.149 - net_sales and low_volume joined the file when they joined the
# screen (RULES.md #12). The guarantee is unchanged: the file IS the screen's
# column list, in the screen's order.
eq('F1  fourteen columns, the screen\u2019s own', len(cols), 14)
eq('F1b and these are they', cols,
   ['brand', 'product', 'master_id', 'units', 'net_sales', 'retail_per_unit',
    'wholesale_per_each', 'cogs_per_unit', 'gm_per_unit', 'gm_pct',
    'break_even_roas', 'break_even_acos_pct', 'low_volume', 'data_gap'])
# /!\ AND THE MEASURES THAT DIFFER ARE NAMED APART. retail_per_unit is what
# the SHOPPER paid; wholesale_per_each is what Walmart pays US. One column
# called `price` would be the rule 3a defect in a file nobody can question.
ok('retail_per_unit' in cols and 'wholesale_per_each' in cols,
   'F2  /!\\ the two prices are named apart, because they are two measures')
# the context lines say the basis, which is the whole point of this release.
ok('RETAIL terms' in EX, 'F3  the header line states the basis')
ok('we are 1P' in EX, 'F3b and why break-even is not 1.0')
ok('allowances are NOT deducted' in EX,
   'F3c and what is still missing from the GM')
# /!\ THE SHARED WRITER, NOT AN ELEVENTH HAND-ROLLED ANCHOR (v12.141).
ok('exportWriteCsv(' in EX, 'F4  it goes through the one writer')
for bad in ('new Blob(', 'createObjectURL', 'csvEsc('):
    ok(bad not in EX, 'F4b and spells no part of it again (%s)' % bad)
# v12.138's rule - the export reads what was DRAWN.
# v12.149 added the brand roll-up and the threshold to the same cache, so the
# file cannot carry a grain the screen did not draw.
ok('walmartBeExport = { rows, from, to, brand, realised: real, blended, brands: brandRows, minUnits }' in BE_R,
   'F5  the export cache is set by the render, from the rows it drew')
ok('walmartBeExport = { rows: [], from, to, brand, realised: null, blended: null, brands: brandRows, minUnits }' in BE_R,
   'F5b and the SKU half is cleared when there is nothing on screen')

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
