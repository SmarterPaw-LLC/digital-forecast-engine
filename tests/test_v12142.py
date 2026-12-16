#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.142 - the Walmart unit cost carries its fulfilment.

Jason, 2026-12-11: *"walmart cogs/u on the walmart costing is only pulling in
the landed cost, there is no fulfullment cost, this doesn't existing on the
COGS page. i need a Fulfill WM column. default all to .10/unit. The cost to
walmart should have this total cost in its cogs/u"*

This is v10.44's Chewy defect one channel over. `walmartPnlCogs` resolved
landed_cost (falling back to dtc_cogs, then amazon_cogs) and nothing else, so
a 1P unit on a pallet to a Walmart DC was costed as though it got there free.

  * A  `fulfillment_walmart` is a BLOCK in the one registry, and is flat per
       bundle the way the other two 1P fulfilment charges are.
  * B  /!\ IT IS NOT IN COGS_DERIVED_INPUTS, and that is the whole point:
       `costingCogsEdit` re-derives every total in that registry and WRITES
       it, so a key with no column behind it would refuse every COGS save.
       v12.143 gives the list its own name and `cogsDerived` an overload, so
       there is still ONE summer and ONE gate.
  * C  the grid's BODY reads COGS_FIELD_META, which its HEADER already did -
       two lists in one table is how a new column shifts every cell.
  * D  every write path carries the field, or a save drops it silently.
  * E  DRIVEN in node: the resolver over eight shapes, the hand-checked row
       off Jason's own screenshot, fulfilment alone refusing to be a cost,
       and /!\ THE LABOUR CHARGED ONCE - the fallbacks already bake it in.
  * F  the migration exists, backfills, and matches the column the app reads.
  * G  no surface still calls the basis 'landed'.
"""
import io, os, re, sys, json, subprocess

SRC = r'C:\Users\Jason\digital-forecast-engine\index.html'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(SRC)))
SP = os.path.dirname(os.path.abspath(__file__))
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


F = 'fulfillment_walmart'

# ══════════════════════════════════════════════════════════════════════════
print('== A. one new BLOCK, in the one registry ==')
# ══════════════════════════════════════════════════════════════════════════
META = re.search(r'const COGS_FIELD_META = \[(.*?)\n\];', js, re.S).group(1)
labels = re.findall(r"label: '([^']+)'", META)
keys = re.findall(r"k: '([^']+)'", META)
eq('A1  twelve columns are declared', len(keys), 12)
eq('A1b and twelve labels beside them', len(labels), 12)
eq('A2  Fulfill WM is one of them', labels.count('Fulfill WM'), 1)
eq('A2b under fulfillment_walmart', keys.count(F), 1)
# /!\ IT SITS WITH THE OTHER 1P FULFILMENT. Walmart 1P and Chewy 1P are the
# same cost shape - a pallet to a retailer's DC - and the column order is what
# a reader scans. Amz, Chwy, WM, DTC.
eq('A3  and it follows Fulfill Chwy', keys[keys.index(F) - 1], 'fulfillment_chewy')
# v12.160 - /!\ AND IT MUST NOT CLAIM A DEFAULT ANY MORE. The 0.10 was a
# COLUMN default on product_cogs, which wrote itself into every new row -
# Jason, 2026-12-16: "whenever i create a new product, Fulfill WM is being
# set. this is driving me nuts". The migration drops it, so a tip saying the
# field defaults is a tip describing a state nobody can reach (RULES.md #3).
ok('Defaults to $0.10.' not in META,
   'A3b the tip no longer claims a default the column has dropped')
_mig = io.open(os.path.join(os.path.dirname(SRC),
               'supabase_v12_160_drop_fulfillment_walmart_default.sql'),
               encoding='utf-8').read()
ok('ALTER COLUMN fulfillment_walmart DROP DEFAULT' in _mig,
   'A3b2 and the migration that drops it is in the repo')
# /!\ AND IT DOES NOT CLEAR THE 617 ROWS WITHOUT BEING ASKED. The UPDATE is
# in the file and commented out - it writes to product_cogs and moves no
# figure on any tab, so it is a decision rather than a cleanup.
ok(_mig.count('-- UPDATE product_cogs') == 1 and '\nUPDATE product_cogs' not in _mig,
   'A3b3 the row-clearing UPDATE is offered, not run')
tip = re.search(r"k: 'fulfillment_walmart'.*?tip: '([^']+)'", META, re.S).group(1)
# RULES.md #3 - a tooltip says how a value is DERIVED, never why it exists.
for bad in ('rather than', 'instead of', 'because', 'so that'):
    ok(bad not in tip, 'A3c the tip is derivation, not justification (%r)' % bad)

eq('A4  eight blocks feed the three totals', len([k for k in keys
    if not re.search(r"k: '%s'[^}]*total: true" % k, META)]), 8)
BB = re.search(r'const COGS_BUILDING_BLOCKS = \[(.*?)\];', js, re.S).group(1)
ok("'fulfillment_walmart'" in BB, 'A4b COGS_BUILDING_BLOCKS carries it')
eq('A4c and it is NOT declared a total in the registry',
   len(re.findall(r"k: 'fulfillment_walmart'[^}]*total: true", META)), 0)

# /!\ A BUNDLE SHIPS TO A WALMART DC AS ONE UNIT, exactly as it does to
# Chewy's. Summing this off the BOM charges the freight once per component
# (the v10.48 rule).
FLAT = re.search(r'const COGS_FLAT_PER_BUNDLE = new Set\(\[(.*?)\]\)', js, re.S).group(1)
ok("'fulfillment_walmart'" in FLAT, 'A5  it is FLAT per bundle')
for sib in ("'fulfillment_amazon'", "'fulfillment_chewy'"):
    ok(sib in FLAT, 'A5b beside %s, which is the same shape' % sib)

# ══════════════════════════════════════════════════════════════════════════
print('\n== B. /!\\ AND IT IS DELIBERATELY NOT A DERIVED TOTAL ==')
# ══════════════════════════════════════════════════════════════════════════
DI = re.search(r'const COGS_DERIVED_INPUTS = \{(.*?)\n\};', js, re.S).group(1)
eq('B1  COGS_DERIVED_INPUTS still holds three totals',
   sorted(re.findall(r'^\s*(\w+):', DI, re.M)),
   ['amazon_cogs', 'chewy_cogs', 'dtc_cogs'])
eq('B2  /!\\ THERE IS NO walmart_cogs ANYWHERE', js.count('walmart_cogs'), 0)
# This is the live breakage it avoids: costingCogsEdit walks the registry on
# every BLOCK edit, re-derives each total that reads that block, and upserts
# the result. A walmart_cogs key with no column behind it would make editing
# landed_cost write a column product_cogs has not got - and refuse the save.
CE = fn('costingCogsEdit')
ok('Object.keys(COGS_DERIVED_INPUTS)' in CE,
   'B3  because costingCogsEdit WRITES every total in that registry')
ok('.upsert(' in CE, 'B3b straight into product_cogs')
ok(F not in DI, 'B4  so the block is summed at read time instead')
# v12.143 - /!\ AND THE READ-TIME LIST HAS A NAME. It was spelled inside the
# resolver; it is `WALMART_COGS_INPUTS` beside the stored registry now, so
# the two can be read together and neither is a second summer.
WI = re.search(r'const WALMART_COGS_INPUTS = \[(.*?)\];', js, re.S)
ok(WI is not None, 'B5  WALMART_COGS_INPUTS is declared')
eq('B5b  landed + Walmart fulfilment + labour, in that order',
   re.findall(r"'(\w+)'", WI.group(1)) if WI else None,
   ['landed_cost', 'fulfillment_walmart', 'production_labor'])
# /!\ IT IS chewy_cogs' OWN SHAPE. Both are a 1P pallet to a retailer's DC,
# so a Walmart sum that differed from the Chewy one would need a reason.
CH = re.search(r"chewy_cogs:\s*\[(.*?)\]", DI, re.S).group(1)
eq('B5c  which is chewy_cogs shape, one channel over',
   [k.replace('_walmart', '_X') for k in (re.findall(r"'(\w+)'", WI.group(1)) if WI else [])],
   [k.replace('_chewy', '_X') for k in re.findall(r"'(\w+)'", CH)])
D_ = fn('cogsDerived')
ok('Array.isArray(field)' in D_,
   'B6  /!\ ONE SUMMER. cogsDerived takes the list as well as a stored '
   'total name, so the read-time sum does not re-spell the gate or the '
   'rounding')
ok('c.landed_cost == null' in D_,
   'B6b and that gate is still the landed cost, for the list too')

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. the grid body reads the registry its header already read ==')
# ══════════════════════════════════════════════════════════════════════════
# v12.133 made the HEADER `cogsHeadCells(...)` off COGS_FIELD_META and left
# the BODY hand-listing all seven blocks. Adding a column to one and not the
# other shifts every cell in the row (hard rule #1).
GRID = fn('renderCogsTbl')
ok('COGS_FIELD_META.filter(f => !f.total).map(f => blockCell(c[f.k], f.k))' in GRID,
   'C1  the body maps the registry')
eq('C1b and no block is hand-listed beside it',
   len(re.findall(r'blockCell\(c\.\w+', GRID)), 0)
HEAD = fn('cogsHeadCells')
ok('COGS_FIELD_META.map' in HEAD, 'C2  the header maps the same registry')
# The Costing tab's COGS-on-file section has read it since v12.133, which is
# why that surface needed no edit at all this release.
ok('COGS_FIELD_META.map(cell)' in fn('costingCogsRender'),
   'C3  and so does the Costing tab section, which needed no edit')

# ══════════════════════════════════════════════════════════════════════════
print('\n== D. every path that moves a COGS row carries it ==')
# ══════════════════════════════════════════════════════════════════════════
eq('D1  the six upsert payloads',
   js.count('fulfillment_walmart: existing.fulfillment_walmart ?? null,'), 6)
eq('D1b and they match the Chewy block they sit beside, one for one',
   js.count('fulfillment_chewy:  existing.fulfillment_chewy  ?? null,'), 6)
eq('D2  the picked payload', js.count("fulfillment_walmart: pick('fulfillment_walmart'),"), 1)
eq('D3  the CSV upload reads a column for it',
   js.count("fulfillment_walmart: idx('fulfillment_walmart'),"), 1)
eq('D3b and merges it', js.count("fulfillment_walmart: valueFor('fulfillment_walmart'),"), 1)
CSV = fn('downloadCogsCSV')
ok("'fulfillment_walmart'" in CSV, 'D4  the CSV export names it')
ok('num(c.fulfillment_walmart),' in CSV, 'D4b and writes it')
# /!\ THE HEADER AND THE ROW MUST STAY THE SAME LENGTH. A column added to one
# shifts every value after it in the file.
hdr = re.search(r'const hdr = \[(.*?)\]\.join', CSV, re.S).group(1)
body = re.search(r'return \[(.*?)\]\.join', CSV, re.S).group(1)
eq('D4c header and row are the same width',
   len(re.findall(r"'[a-z_]+'", hdr)), len([x for x in body.split(',\n') if x.strip()]))
ok("label:'Fulfillment \u2014 Walmart (building block)'" in js,
   'D5  the bulk editor offers it')

# ══════════════════════════════════════════════════════════════════════════
print('\n== E. DRIVEN: the resolver, on five shapes ==')
# ══════════════════════════════════════════════════════════════════════════
W = fn('walmartPnlCogs')
ok(len(W) < 1600, 'E0  the slice is the function', len(W))
harness = """
let cogsByMaster = {};
// v12.143 - /!\\ THE SHIPPED SUMMER AND THE SHIPPED LIST, not stand-ins.
// walmartPnlCogs reaches both now (RULES.md #24), and a stand-in that
// rounded or gated differently would pass while the page disagreed.
%s
%s
%s
%s
const shapes = {
  'landed + wm':      { landed_cost: 1.21, fulfillment_walmart: 0.10 },
  'landed, wm unset': { landed_cost: 1.21 },
  'dtc fallback + wm':{ dtc_cogs: 4.11,    fulfillment_walmart: 0.10 },
  'amz fallback':     { amazon_cogs: 1.36, fulfillment_walmart: 0.10 },
  'wm alone':         { fulfillment_walmart: 0.10 },
  'all three':        { landed_cost: 1.21, fulfillment_walmart: 0.10, production_labor: 0.25 },
  'labour, no wm':    { landed_cost: 1.21, production_labor: 0.25 },
  'dtc + labour':     { dtc_cogs: 4.11, fulfillment_walmart: 0.10, production_labor: 0.25 },
  'amz + labour':     { amazon_cogs: 1.36, fulfillment_walmart: 0.10, production_labor: 0.25 },
  'quoted numerics':  { landed_cost: '1.21', fulfillment_walmart: '0.1000', production_labor: '0.2500' },
};
const out = {};
for (const k of Object.keys(shapes)) { cogsByMaster.X = shapes[k]; out[k] = walmartPnlCogs('X'); }
cogsByMaster = {};
out['no row at all'] = walmartPnlCogs('X');
// Jason's own screenshot row: SP-0353, 4,368 cases / 79,128 eaches,
// $244,966.68 invoiced, landed $1.21.
cogsByMaster.R = { landed_cost: 1.21, fulfillment_walmart: 0.10 };
const per = walmartPnlCogs('R'), eaches = 79128, amount = 244966.68;
const cogs = per * eaches, gm = amount - cogs;
out.row = { per, cogs: +cogs.toFixed(2), gm: +gm.toFixed(2), gmPct: +((gm / amount) * 100).toFixed(1) };
console.log(JSON.stringify(out));
""" % (
    re.search(r'const WALMART_COGS_INPUTS = \[.*?\];', js, re.S).group(0),
    re.search(r'const COGS_DERIVED_INPUTS = \{.*?\n\};', js, re.S).group(0),
    fn('cogsDerived'), W)
p = os.path.join(SP, '_v12142_drive.js')
io.open(p, 'w', encoding='utf-8').write(harness)
r = subprocess.run([sys.executable and 'node', p], capture_output=True,
                   text=True, encoding='utf-8')
try:
    os.remove(p)
except OSError:
    pass
if r.returncode != 0:
    print('  FAIL  E   node drive: ' + (r.stderr or '')[:400]); failed += 1
    D = {}
else:
    D = json.loads(r.stdout.strip().split('\n')[-1])

eq('E1  landed + the block', D.get('landed + wm'), 1.31)
eq('E1b an unset block leaves the goods alone', D.get('landed, wm unset'), 1.21)
# The fallback is wrong about the GOODS (dtc_cogs carries DTC shipping and
# overhead a pallet never incurs). It is not wrong about the freight to the
# DC, which is charged on the unit whatever the goods were costed at.
eq('E2  the DTC fallback still carries the freight', D.get('dtc fallback + wm'), 4.21)
eq('E2b and so does the Amazon one', D.get('amz fallback'), 1.46)
# /!\ FULFILMENT ALONE IS NOT A COST BASIS (RULES.md #11). A product with no
# goods cost reads the gap, never $0.10 - which would render as a ~99% margin,
# the one wrong answer on this page that looks like good news.
eq('E3  /!\\ the block ALONE is a gap, not a cost', D.get('wm alone'), None)
eq('E3b and no row at all is a gap', D.get('no row at all'), None)

# ── v12.143: Jason, 2026-12-11 - "production labor should always be a part
# of the cogs cost if it exists for that item" ─────────────────────────────
eq('E5  landed + fulfilment + labour', D.get('all three'), 1.56)
eq('E5b labour is charged with no Walmart fulfilment set', D.get('labour, no wm'), 1.46)
# /!\ AND THE FALLBACKS ALREADY CARRY IT. dtc_cogs and amazon_cogs are each
# landed + their own fulfilment + production_labor, so adding it again would
# charge the SAME labour twice on any product costed without a landed figure.
# 4.21, not 4.46; 1.46, not 1.71.
eq('E6  /!\\ the DTC fallback does NOT charge the labour twice',
   D.get('dtc + labour'), 4.21)
eq('E6b and neither does the Amazon one', D.get('amz + labour'), 1.46)
# PostgREST sends a numeric column as a STRING (the v12.108 trap), and all
# three terms come off one.
eq('E7  quoted numerics sum the same as bare ones', D.get('quoted numerics'), 1.56)

R = D.get('row', {})
eq('E4  Jason\'s own row: COGS/u', R.get('per'), 1.31)
eq('E4b 1.31 x 79,128', R.get('cogs'), 103657.68)
eq('E4c 244,966.68 - 103,657.68', R.get('gm'), 141309.00)
eq('E4d which is 57.7%, where landed alone read 60.9%', R.get('gmPct'), 57.7)

# ══════════════════════════════════════════════════════════════════════════
print('\n== F. the migration says what the app reads ==')
# ══════════════════════════════════════════════════════════════════════════
MIG = os.path.join(ROOT, 'digital-forecast-engine',
                   'supabase_v12_142_fulfillment_walmart.sql')
if not os.path.exists(MIG):
    MIG = os.path.join(os.path.dirname(SRC), 'supabase_v12_142_fulfillment_walmart.sql')
ok(os.path.exists(MIG), 'F1  the migration file exists')
if os.path.exists(MIG):
    m = io.open(MIG, encoding='utf-8').read()
    ok('add column if not exists fulfillment_walmart' in m, 'F2  it adds the column')
    ok('default 0.10' in m, 'F2b at the default Jason named')
    # /!\ AND THE BACKFILL IS EXPLICIT, so re-running the file over a column
    # that already exists carrying nulls still sets them.
    ok('set fulfillment_walmart = 0.10' in m, 'F3  and backfills nulls explicitly')
    ok('comment on column product_cogs.fulfillment_walmart' in m,
       'F4  the column documents itself')
    for bad in ('drop column', 'drop table', 'delete from'):
        ok(bad not in m.lower(), 'F5  it destroys nothing (%r)' % bad)

# ══════════════════════════════════════════════════════════════════════════
print('\n== G. no surface still calls the basis landed-only ==')
# ══════════════════════════════════════════════════════════════════════════
eq('G1  the old basis line is gone from both scorecards',
   js.count("'landed-cost basis'"), 0)
# v12.143 - /!\ AND THE BASIS LINE IS THE COGS PAGE'S OWN COLUMN HEADINGS.
# `Landed`, `Fulfill WM` and `Prod Labor` are what the grid calls them, so
# the sentence under the scorecard and the columns it is derived from cannot
# drift into two vocabularies (rule 3a).
eq('G1b replaced on both', js.count("'Landed + Fulfill WM + Prod Labor'"), 2)
eq('G1c and the two-term version is gone',
   js.count("'landed + Walmart fulfilment'"), 0)
eq('G2  Total COGS is no longer labelled (landed)', js.count("'Total COGS (landed)'"), 0)
ok('Landed + Fulfill WM + Prod Labor per each' in js,
   'G3  the COGS/u column tip names all three')
ok('which already carry the labor' in js,
   'G3b and says why the fallback does not add it again')
# /!\ THE Prod Labor TOOLTIP NAMED TWO OF THE FOUR READERS. It had said
# "Feeds BOTH Amazon COGS and DTC COGS" since before chewy_cogs existed.
ok('Feeds Amazon COGS, DTC COGS, Chewy COGS and the Walmart COGS/u.' in js,
   'G3c and Prod Labor names every total that reads it')
eq('G3d the stale two-channel wording is gone',
   js.count('Feeds BOTH Amazon COGS and DTC COGS'), 0)
eq('G4  and the unpriced tip says fulfilment alone is not a basis',
   js.count('Fulfill WM alone is not a cost basis.'), 2)

# One resolver, three readers - the Sales table, the weekly chart and the
# Cost tab. A second spelling is how two Walmart tabs disagree about COGS/u.
eq('G5  walmartPnlCogs is declared once', js.count('function walmartPnlCogs('), 1)
eq('G5b and read in three places', js.count('walmartPnlCogs(') - 1, 3)

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
