#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.175 - the Walmart break-even is stated at the price the ad platform counts.

Jason, 2026-12-22: "I need a simple, straightforward way to measure break-even
ROAS. i need this same basis to exist across all reports, even if others also
exist."

ONE RULE, EVERY CHANNEL:

    break-even ROAS = the sales price the ad platform counts / gross profit per unit

A  the stale wholesale wording is gone and the retail wording is in
B  the census - one formula, no leftover restatement machinery
C  the four channels state the SAME rule  <- the whole point of the release
D  the shipped functions DRIVEN in node on his own SP-0200 numbers
E  a gap still names itself, and a losing unit still has no bar
F  the Sheet query is UNTOUCHED - he said not to change it
"""
import io, os, re, subprocess, sys, json, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
IDX = os.path.join(ROOT, 'index.html')
SRC = io.open(IDX, encoding='utf-8').read()

_p, _f = 0, 0


def ok(cond, label, extra=''):
    global _p, _f
    if cond:
        _p += 1
    else:
        _f += 1
        print('  FAIL %s %s' % (label, extra))


def eq(got, want, label):
    ok(got == want, label, '-> got %r want %r' % (got, want))


def near(got, want, label, tol=0.0001):
    ok(got is not None and abs(got - want) < tol, label, '-> got %r want %r' % (got, want))


# ════════════════════════════════════════════════════════════════════════
print('A  wording')
# ════════════════════════════════════════════════════════════════════════
# The v12.152 sentences that described the invoice basis are gone. Not
# loosened into vagueness - each is replaced by one naming the retail basis,
# so a reader still learns which price is on top.
for dead in [
    'WHOLESALE basis - we are 1P, so the invoice is what we collect',
    'GM $/u over Price/ea x 100. The reciprocal of BE ROAS',
    'both on the invoice basis the BE ROAS beside it uses',
    "invoice-dollar-weighted break-even ROAS",
    "weighted GM $ over its invoice $ x 100",
    'WEIGHTED BY WHOLESALE DOLLARS',
    'v12.152 - ad units x our invoice price, over spend',
]:
    eq(SRC.count(dead), 0, 'A1 gone: %r' % dead[:44])

for live in [
    'Retail $/u divided by GM $/u',
    'GM $/u over Retail $/u x 100',
    'WEIGHTED BY RETAIL SELL-THROUGH DOLLARS',
    'retail-dollar-weighted break-even ROAS',
    "weighted GM $ over its retail $ x 100",
    'THE NUMERATOR IS THE SHELF PRICE',
]:
    eq(SRC.count(live), 1, 'A2 present once: %r' % live[:44])

# /!\ AND THE v12.147 HEADER COMMENT IS TRUE AGAIN RATHER THAN DELETED. It
# described the retail design all through v12.152's life, which is how the
# basis drifted without anything in the file disagreeing out loud.
eq(SRC.count('//   BE ROAS   = Walmart RETAIL price / GM $/u'), 1, 'A3 header comment kept')
eq(SRC.count('//   BE ACOS % = GM $/u / Walmart RETAIL price x 100'), 1, 'A3b header comment kept')

# The scorecard src lines are derivations, not justifications (RULES.md #3).
eq(SRC.count("src: '\\u0192 Retail $ \\u00f7 GM $'"), 1, 'A4 BE ROAS card src')
eq(SRC.count("src: '\\u0192 GM $ \\u00f7 Retail $'"), 1, 'A4b BE ACOS card src')

# /!\ NOT PINNED TO THIS RELEASE'S OWN NUMBER. The chip bumps on every
# release, so a past suite asserting its own version goes red on correct
# code the next time anything ships. test_v1274 I8b is what holds the chip
# and CLAUDE.md to the SAME release; this only requires one well-formed chip.
ok(len(re.findall(r'>v12\.\d+ \u00b7 20\d\d-\d\d-\d\d<', SRC)) == 1, 'A5 one version chip')


# ════════════════════════════════════════════════════════════════════════
print('B  census - one formula, no restatement machinery left')
# ════════════════════════════════════════════════════════════════════════
# /!\ THE RESTATEMENT HELPERS LEAVE WITH THEIR LAST READER. A function left
# standing with no caller is the next copy somebody reaches for (the v12.168
# rule), and these three ARE the invoice basis.
for dead in ['wholePerUnit', 'wholeSales', 'roasRetail']:
    eq(SRC.count(dead), 0, 'B1 identifier gone: %s' % dead)

# One place the per-unit bar is computed, one place the portfolio bar is,
# one place a realised ROAS is (hard rule #1).
eq(len(re.findall(r'out\.beRoas = Number\(', SRC)), 1, 'B2 one per-unit bar')
eq(len(re.findall(r'function walmartBeOf\(', SRC)), 1, 'B2b one walmartBeOf')
eq(len(re.findall(r'function walmartBeBlended\(', SRC)), 1, 'B2c one walmartBeBlended')
eq(len(re.findall(r'function walmartBeAdRoas\(', SRC)), 1, 'B2d one walmartBeAdRoas')
eq(len(re.findall(r'function walmartBeRealised\(', SRC)), 1, 'B2e one walmartBeRealised')

# The arities moved, so a stale caller passing the dropped argument would be
# silently ignored rather than failing - pin the signatures.
ok(re.search(r'function walmartBeAdRoas\(ad\)\s*\{', SRC), 'B3 walmartBeAdRoas(ad)')
ok(re.search(r'function walmartBeRealised\(from, to, brand\)\s*\{', SRC), 'B3b walmartBeRealised(from, to, brand)')
ok(re.search(r'function _walmartBeAdCells\(ad, beRoas\)\s*\{', SRC), 'B3c _walmartBeAdCells(ad, beRoas)')

# Every call site matches the new arity.
# /!\ THE DECLARATION MATCHES THE CALL SHAPE, so count what is NOT it.
eq(len(re.findall(r'(?<!function )walmartBeAdRoas\(ad\)', SRC)), 2, 'B4 walmartBeAdRoas call sites')
eq(len(re.findall(r'walmartBeRealised\(from, to, b\)', SRC)), 1, 'B4b brand-table call')
eq(len(re.findall(r'walmartBeRealised\(from, to, brand\)', SRC)), 2, 'B4c scorecard call + decl')
eq(len(re.findall(r'_walmartBeAdCells\([^)]*w\.wholesalePer\)', SRC)), 0, 'B4d no stale CSV arg')

# /!\ GM % IS NOT TOUCHED. It is our margin on OUR revenue and is correctly
# taken over Price/ea. It is a different measure from BE ACOS %, which is why
# the two no longer print the same number on every row (rule 3a).
eq(SRC.count("['GM %', 'right', 'GM $/u over Price/ea, on the invoice (wholesale) value.']"), 1,
   'B5 GM % left alone')


# ════════════════════════════════════════════════════════════════════════
print('C  the four surfaces state ONE rule')
# ════════════════════════════════════════════════════════════════════════
# This is the whole release. Each surface divides the price its ad platform
# reports by the gross profit the unit earns. A guard that only checked this
# tab would pass on the day another one drifts.
AMZ = re.search(r'round\(price / nullif\(price - total_cost, 0\), 2\)', SRC)
ok(AMZ, 'C1 Amazon: price / (price - total_cost)')

CHEWY = re.search(r'break_even_roas = chewy_list_price / contribution_per_unit', SRC)
ok(CHEWY, 'C2 Chewy: list price / contribution per unit')

ok(re.search(r'out\.beRoas = Number\(\(retail / out\.gmPerUnit\)\.toFixed\(4\)\)', SRC),
   'C3 Walmart app: retail / GM per unit')

SHEET = os.path.join(ROOT, 'query_walmart_breakeven_acos.sql')
SQL = io.open(SHEET, encoding='utf-8').read()
ok(re.search(r'round\(retail_pu / nullif\(contrib_pu, 0\), 2\)\s+as "Break Even ROAS"', SQL),
   'C4 Sheet query: retail_pu / contrib_pu')

# /!\ AND THE RECIPROCALS AGREE TOO, because an ACOS stated on one price
# beside a ROAS stated on another is the same defect wearing a percent sign.
ok(re.search(r'out\.beAcos = Number\(\(\(out\.gmPerUnit / retail\) \* 100\)\.toFixed\(4\)\)', SRC),
   'C5 Walmart app BE ACOS over retail')
ok(re.search(r'round\(contrib_pu / nullif\(retail_pu, 0\) \* 100, 2\)\s+as "Break Even ACOS pct"', SQL),
   'C5b Sheet BE ACOS over retail')

# The realised side has to move with the bar or the comparison is meaningless.
ok(re.search(r'const adSales = Number\(\(sales \+ inStore\)\.toFixed\(2\)\);', SRC),
   'C6 realised = attributed + in-store')
ok(re.search(r'const roas = spend > 0 \? Number\(\(adSales / spend\)\.toFixed\(4\)\) : null;', SRC),
   'C6b realised ROAS over spend')


# ════════════════════════════════════════════════════════════════════════
print('D  DRIVEN - a hand-checkable unit')
# ════════════════════════════════════════════════════════════════════════
# /!\ THE SHIPPED FUNCTIONS ARE LIFTED, NEVER RE-SPELLED (RULES.md #24). A
# stand-in would pass every assertion below while the real one divided by the
# wrong price, which is exactly the bug this release fixes.
def slice_fn(name, src=SRC):
    i = src.index('function %s(' % name)
    depth, j, started = 0, i, False
    while j < len(src):
        if src[j] == '{':
            depth += 1
            started = True
        elif src[j] == '}':
            depth -= 1
            if started and depth == 0:
                return src[i:j + 1]
        j += 1
    raise AssertionError('unterminated %s' % name)


GAPS = re.search(r'const WALMART_BE_GAPS = \{.*?\};', SRC, re.S).group(0)
JS = '\n'.join([GAPS,
                slice_fn('walmartBeOf'),
                slice_fn('walmartBeBlended'),
                slice_fn('walmartBeAdRoas')])

PROBE = JS + r"""
// /!\ SYNTHETIC ROUND NUMBERS, NEVER A REAL SKU'S COSTS. A fixture carrying
// our actual invoice price and COGS would put them in a repo that is served
// publicly (RULES.md #16). These are chosen so every figure below divides out
// by hand: 10.00 retail, 4.00 invoice, 1.50 COGS -> 2.50 GM -> a 4.00x bar.
const a = { avgPrice: 10.00, wholesalePer: 4.00,  cogsPer: 1.50, units: 400, net_sales: 4000.00 };
const b = { avgPrice: 20.00, wholesalePer: 12.00, cogsPer: 3.00, units: 100, net_sales: 2000.00 };
const out = {
  unitA:   walmartBeOf(a),
  unitB:   walmartBeOf(b),
  blended: walmartBeBlended([a, b]),
  adRoas:  walmartBeAdRoas({ spend: 500.00, adSalesRetail: 2000.00, adUnits: 200 }),
  // the invoice price is on the row and must NOT be what the bar divides by
  wholeBar: 4.00 / 2.50,
  noCogs:   walmartBeOf({ avgPrice: 10, wholesalePer: 4.00, cogsPer: null }),
  noWhole:  walmartBeOf({ avgPrice: 10, wholesalePer: null, cogsPer: 1.50 }),
  noRetail: walmartBeOf({ avgPrice: 0,  wholesalePer: 4.00, cogsPer: 1.50 }),
  negGm:    walmartBeOf({ avgPrice: 10, wholesalePer: 1.00, cogsPer: 2.00 }),
  noSpend:  walmartBeAdRoas({ spend: 0, adSalesRetail: 100 }),
  noSales:  walmartBeAdRoas({ spend: 50, adSalesRetail: 0 }),
  empty:    walmartBeBlended([]),
};
console.log(JSON.stringify(out));
"""

fd, path = tempfile.mkstemp(suffix='.js')
os.close(fd)
io.open(path, 'w', encoding='utf-8').write(PROBE)
try:
    raw = subprocess.check_output(['node', path], stderr=subprocess.STDOUT).decode()
    R = json.loads(raw.strip().splitlines()[-1])
finally:
    os.unlink(path)

# --- hand-checked: 4.00 - 1.50 = 2.50 ; 10.00 / 2.50 = 4.00 ---
near(R['unitA']['gmPerUnit'], 2.50, 'D1 GM/u is the invoice less COGS')
near(R['unitA']['beRoas'], 4.0, 'D1b BE ROAS = retail / GM')
near(R['unitA']['beAcos'], 25.0, 'D1c BE ACOS = GM / retail')
eq(R['unitA']['gap'], None, 'D1d no gap on a complete row')

# /!\ AND IT IS NOT THE NUMBER THE TAB USED TO PRINT. The invoice-basis bar on
# the same unit is 4.00 / 2.50 = 1.60x; a regression lands back on it.
near(R['wholeBar'], 1.6, 'D2 the old wholesale bar, for contrast')
ok(abs(R['unitA']['beRoas'] - R['wholeBar']) > 2.3, 'D2b shipped bar is NOT the wholesale one')

near(R['unitB']['gmPerUnit'], 9.00, 'D3 second SKU GM/u')
near(R['unitB']['beRoas'], 2.2222, 'D3b second SKU BE ROAS')

# --- blended, weighted by retail dollars ---
# retail 4000 + 2000 = 6000 ; gm 400x2.50 + 100x9.00 = 1900
near(R['blended']['retail'], 6000.0, 'D4 retail dollars summed', 0.01)
near(R['blended']['beRoas'], 3.1579, 'D4b blended bar = retail / GM')
near(R['blended']['beAcos'], 31.6667, 'D4c blended BE ACOS')
eq(R['blended']['withBe'], 2, 'D4d both SKUs carry a bar')
eq(R['blended']['noBe'], 0, 'D4e none without')

# /!\ THE BLEND IS BETWEEN ITS TWO MEMBERS, which is what says it is a weight
# and not an average of ratios.
ok(R['unitB']['beRoas'] < R['blended']['beRoas'] < R['unitA']['beRoas'],
   'D4f blended sits between the two')

# --- the realised side reads the reported dollars ---
near(R['adRoas']['adSales'], 2000.0, 'D5 ad sales are the reported dollars')
near(R['adRoas']['roas'], 4.0, 'D5b realised ROAS')
near(R['adRoas']['acos'], 25.0, 'D5c actual ACOS')


# ════════════════════════════════════════════════════════════════════════
print('E  gaps still name themselves')
# ════════════════════════════════════════════════════════════════════════
# RULES.md #11 - a missing input is named, never zeroed. A zero COGS reads as
# a 100% margin and a break-even of 1.0, the one wrong answer on this page
# that looks like good news.
eq(R['noCogs']['gap'], 'no COGS on file', 'E1 no COGS')
eq(R['noCogs']['beRoas'], None, 'E1b and no bar')
eq(R['noWhole']['gap'], 'not on the Items Sold ledger', 'E2 not on the ledger')
eq(R['noWhole']['gmPerUnit'], None, 'E2b and no GM either')
eq(R['noRetail']['gap'], 'no Walmart sell-through in the window', 'E3 no sell-through')
# /!\ THE GM IS STILL KNOWN WITHOUT A RETAIL PRICE. Only the bar is missing,
# so the row keeps the figure it has rather than blanking the whole right half.
near(R['noRetail']['gmPerUnit'], 2.50, 'E3b GM survives a missing retail price')

# A losing unit has NO break-even. Dividing by a negative GM prints a negative
# bar, which reads as the easiest target on the page.
eq(R['negGm']['gap'], 'GM/u is zero or negative', 'E4 negative GM')
eq(R['negGm']['beRoas'], None, 'E4b no bar on a losing unit')
near(R['negGm']['gmPerUnit'], -1.0, 'E4c but the loss is still shown')

# No spend is a gap, not a ROAS of zero.
eq(R['noSpend']['roas'], None, 'E5 no spend -> null')
eq(R['noSales']['roas'], None, 'E5b spend with nothing attributed -> null')
# /!\ AND SPEND WITH NOTHING ATTRIBUTED IS A MEASURED ZERO, not a gap - the
# ads ran and nothing came back, which is a finding. Only the ROAS is null,
# because a bar is read against a return and there is none. Pre-existing
# (v12.152 did the same); pinned here so it cannot drift unnoticed.
eq(R['noSales']['adSales'], 0, 'E5c spend with nothing attributed is a real zero')
eq(R['empty']['beRoas'], None, 'E6 empty portfolio -> null bar')
eq(R['empty']['beAcos'], None, 'E6b and null ACOS')


# ════════════════════════════════════════════════════════════════════════
print('F  the Sheet query is untouched')
# ════════════════════════════════════════════════════════════════════════
# Jason, 2026-12-22: "dont' change the sheet - that is just a question for
# clarification". It was already on the retail basis; this release is the app
# converging on IT, not the other way round (hard rule #4).
ok('Feeds the Break-Even Sheet, Walmart tab.' in SQL, 'F1 header intact')
# Twice on purpose: the Break Even ROAS column, and the Headroom column that
# subtracts the same bar from the realised figure.
eq(SQL.count('retail_pu / nullif(contrib_pu, 0)'), 2, 'F2 its bar is unchanged')
# /!\ AND ITS COLUMN NAMES STILL MATCH THE OTHER TWO CHANNELS (rule 3a).
for col in ['"Break Even ROAS"', '"Break Even ACOS pct"', '"Realised ROAS"', '"Actual ACOS pct"']:
    ok(col in SQL, 'F3 column present: %s' % col)


print()
print('%d passed, %d failed' % (_p, _f))
sys.exit(1 if _f else 0)
