#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.148 - one ROAS format, and the Walmart row is Chewy's row.

Jason, 2026-12-11:
  *"BE ROAS shows as .x on walmart but a % on chewy. stick with one or the
   other"*
  *"other columns don't match either. the card link is in different places etc
   - why build these differently when you have existing patterns?"*

  * A  /!\ A ROAS IS A MULTIPLE AND AN ACOS IS A PERCENT. The Chewy panel was
       the one surface in the app multiplying a ROAS by 100, so Chewy Ads read
       4.56x while Chewy Break-Even read 456% one click apart.
  * B  driven: the derivation on the new basis, hand-checkable.
  * C  the two formatters, and no cell on the wrong one.
  * D  /!\ THE CARD BUTTON IS IN THE TITLE CELL, which is where Chewy's has
       always been - moved, not copied.
  * E  a gap is an orange mark in the cell that has no value, with its reason
       on hover. v12.147's always-on Data gap column is gone.
  * F  the file still carries the reason, and the column names say the basis.
"""
import io, os, re, sys, json, subprocess

SRC = r'C:\Users\Jason\digital-forecast-engine\index.html'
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
print('== A. /!\\ ONE ROAS FORMAT. A ROAS IS A MULTIPLE. ==')
# ══════════════════════════════════════════════════════════════════════════
ECON = fn('chewyBreakevenEcon')
# /!\ THE MULTIPLICATION IS GONE FROM ALL FOUR, named one by one so a single
# one creeping back cannot hide behind a total.
for expr, what in [
    ('(lp / contribution) * 100', 'BE ROAS'),
    ('((Number(directSales) || 0) / sp) * 100', 'Direct ROAS'),
    ('(realisedSales / sp) * 100', 'Realised ROAS'),
    ('(lp / ltvContribution) * 100', 'BE ROAS (LTV)'),
]:
    eq('A1  %s is not a percent' % what, ECON.count(expr), 0)
# ...and the arithmetic itself is still there, so this is a basis change and
# not a deletion.
for expr, what in [
    ('(lp / contribution)', 'BE ROAS'),
    ('(realisedSales / sp)', 'Realised ROAS'),
    ('(lp / ltvContribution)', 'BE ROAS (LTV)'),
]:
    ok(expr in ECON, 'A1b %s still divides' % what)
# /!\ AND AN ACOS IS STILL A PERCENT, because it is one. The release that
# changes a basis is the release that can take the wrong thing with it.
for expr, what in [
    ('(contribution / lp) * 100', 'BE ACOS'),
    ('(sp / realisedSales) * 100', 'Actual ACOS'),
    ('(contribution / wholesale) * 100', 'GM %'),
]:
    ok(expr in ECON, 'A2  /!\\ %s is untouched - it IS a percent' % what)

# /!\ AND NOTHING IN THE APP SAYS `pts` ANY MORE. A difference of two
# multiples is not a difference of percentage points.
eq('A3  no surface reports ROAS headroom in points', js.count("' pts'"), 0)
# /!\ SCOPED, NOT FILE-WIDE. Two other surfaces report a change in
# PERCENTAGE POINTS and are right to - a conversion rate that moved 1.4 pts
# is points. Counting '} pts' across the file went red on correct code, which
# is the same bare-substring trap as v12.141 / v12.142 / v12.144.
_chewyBe = js[js.index('function chewyBreakevenEcon'):js.index('const CHEWY_BE_COLS_ADDED_V1080')] \
    if 'const CHEWY_BE_COLS_ADDED_V1080' in js[js.index('function chewyBreakevenEcon'):] \
    else js[js.index('function chewyBreakevenEcon'):]
eq('A3b nor anywhere on the break-even panel', fn('renderChewyBreakeven').count('} pts'), 0)
eq('A3c nor in the row audit modal', fn('openChewyBeAudit').count('pts'), 0)

# ══════════════════════════════════════════════════════════════════════════
print('\n== B. driven: the derivation on the new basis ==')
# ══════════════════════════════════════════════════════════════════════════
HARNESS = r'''
%s
// $20 Chewy list, $10 wholesale, no allowance, $5 COGS -> GM/u $5, BE 4.00x.
const a = chewyBreakevenEcon({ listPrice: 20, wholesale: 10, cogs: 5, standingPct: 0,
  spend: 1000, directSales: 3000, direct_units: 100 });
// the same unit at an $8 COGS -> GM/u $2, BE 10.00x against a realised 3.00x.
const b = chewyBreakevenEcon({ listPrice: 20, wholesale: 10, cogs: 8, standingPct: 0,
  spend: 1000, directSales: 3000, direct_units: 100 });
// and with no spend at all, a ROAS is a gap, never a zero.
const c = chewyBreakevenEcon({ listPrice: 20, wholesale: 10, cogs: 5, standingPct: 0,
  spend: 0, directSales: 0, direct_units: 0 });
console.log(JSON.stringify({
  a: { beRoas: a.beRoas, beAcos: a.beAcos, directRoas: a.directRoas,
       realisedRoas: a.realisedRoas, headroom: a.headroom, contribution: a.contribution,
       gmPct: a.gmPct },
  b: { beRoas: b.beRoas, headroom: b.headroom },
  c: { beRoas: c.beRoas, directRoas: c.directRoas, realisedRoas: c.realisedRoas,
       headroom: c.headroom },
}));
''' % (fn('chewyBreakevenEcon'),)

p = os.path.join(SP, '_v12148_drive.js')
io.open(p, 'w', encoding='utf-8').write(HARNESS)
r = subprocess.run(['node', p], capture_output=True, text=True, encoding='utf-8')
D = {}
if r.returncode != 0:
    print('  FAIL  B-drive crashed:\n' + (r.stderr or '')[:1200]); failed += 1
else:
    D = json.loads(r.stdout.strip().splitlines()[-1])
try:
    os.remove(p)
except OSError:
    pass

if D:
    eq('B1  $20 list over a $5 GM/u is 4.00x', D['a']['beRoas'], 4)
    # /!\ AND NOT 400. That is the whole release.
    ok(D['a']['beRoas'] < 100, 'B1b /!\\ and not 400', D['a']['beRoas'])
    eq('B2  BE ACOS is still 25 percent', D['a']['beAcos'], 25)
    eq('B2b and GM % with it', D['a']['gmPct'], 50)
    eq('B3  $3,000 over $1,000 spend is 3.00x', D['a']['directRoas'], 3)
    eq('B3b realised reads the same', D['a']['realisedRoas'], 3)
    eq('B4  headroom is 3.00 - 4.00', D['a']['headroom'], -1)
    eq('B5  an $8 COGS doubles the bar', D['b']['beRoas'], 10)
    eq('B5b and headroom with it', D['b']['headroom'], -7)
    # RULES.md #11 - no spend is a gap, not a ROAS of zero.
    eq('B6  /!\\ no spend is a gap', D['c']['directRoas'], None)
    eq('B6b and so is realised', D['c']['realisedRoas'], None)
    eq('B6c so headroom has nothing to be', D['c']['headroom'], None)
    # ...but the BAR is known without any spend at all.
    eq('B6d the bar needs no spend', D['c']['beRoas'], 4)

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. two formatters, and no cell on the wrong one ==')
# ══════════════════════════════════════════════════════════════════════════
BE = fn('renderChewyBreakeven')
ok("const roasX = (n) =>" in BE, 'C1  roasX is declared')
ok("const roasDelta = (n) =>" in BE, 'C1b and roasDelta beside it')
ok("const pct = (n) =>" in BE, 'C1c and pct is still there for the percents')
# /!\ EVERY ROAS CELL IS ON roasX AND EVERY ACOS CELL IS ON pct.
for key in ('directRoas', 'realisedRoas', 'beRoas', 'beRoasLtv'):
    ok('roasX(r.%s)' % key in BE, 'C2  the %s cell is a multiple' % key)
    ok('pct(r.%s)' % key not in BE, 'C2b and not a percent' % () if False else
       'C2b %s is not also on pct' % key)
for key in ('beAcos', 'actualAcos'):
    ok('pct(r.%s)' % key in BE, 'C3  /!\\ the %s cell is still a percent' % key)
    ok('roasX(r.%s)' % key not in BE, 'C3b and not a multiple' % () if False else
       'C3b %s is not on roasX' % key)
ok('roasDelta(r.headroom)' in BE, 'C4  headroom is a signed multiple')
ok('roasDelta(r.headroomLtv)' in BE, 'C4b and so is the LTV one')
# the tooltips show the same arithmetic the cell does (RULES.md #3).
ok("const _x = (v) =>" in BE, 'C5  the tooltips have an _x too')
for frag in ('_x(r.directRoas)', '_x(r.realisedRoas)', '_x(r.beRoas)', '_x(r.beRoasLtv)'):
    ok(frag in BE, 'C5b %s reads as a multiple in its tip' % frag)
ok('_p(r.beAcos)' in BE, 'C5c and BE ACOS stays on _p')

# ══════════════════════════════════════════════════════════════════════════
print('\n== D. /!\\ THE CARD BUTTON IS IN THE TITLE CELL (hard rule #1) ==')
# ══════════════════════════════════════════════════════════════════════════
WM = fn('renderWalmartBe')
CH = fn('renderChewyBreakeven')
# Chewy's own title cell is the pattern: an inline-flex span, the title
# ellipsised and carrying its own tooltip, pnlCardBtn LAST.
eq('D1  the Walmart card button appears once', WM.count('pnlCardBtn(r.master_id)'), 1)
_title = WM[WM.index('const b = r.be;'):WM.index("td(esc2(r.master_id)")]
ok('pnlCardBtn(r.master_id)' in _title,
   'D1b /!\\ inside the TITLE cell, not hanging off Master ID')
eq('D2  and the Master ID cell is bare', WM.count("td(esc2(r.master_id), 'left'"), 1)
# the shape itself, matched against the Chewy panel's own
for frag, what in [
    ('display:inline-flex;align-items:center;gap:6px', 'the inline-flex wrapper'),
    ('text-overflow:ellipsis;white-space:nowrap;max-width:200px', 'the ellipsised title'),
]:
    ok(frag in WM, 'D3  %s is Chewy\'s own' % what)
    ok(frag in CH, 'D3b and Chewy still has it' % () if False else
       'D3b and Chewy still carries %s' % what)

# ══════════════════════════════════════════════════════════════════════════
print('\n== E. /!\\ A GAP IS A MARK IN THE CELL THAT HAS NO VALUE ==')
# ══════════════════════════════════════════════════════════════════════════
# v12.147 shipped an always-on text column. On the live ledger all 33 Walmart
# products are costed, so it was EMPTY ON EVERY ROW - a column that said
# nothing, which is the UI-bloat rule in a table.
eq('E1  the Data gap column is gone', js.count("['Data gap', 'left'"), 0)
ok('const gapTd = (a, why)' in WM, 'E2  gapTd replaces it')
ok('var(--sp-orange)' in WM, 'E2b on the orange Chewy marks a gap with')
ok('cursor:help' in WM, 'E2c and it says it is hoverable')
# every derived cell can gap, and the reason rides with it
# v12.149 /!\ SCOPED TO THE SKU ROW BUILDER, NOT THE WHOLE RENDERER. The
# brand ads table added beside it uses the same helper, so a file-wide count
# of `gapTd(` goes red on correct code - the bare-substring trap again.
_WMROW = WM[WM.index('body.innerHTML = rows.map'):]
eq('E3  eight cells can gap on a SKU row', _WMROW.count('gapTd('), 8)
eq('E3a2 Net Sales is the eighth (v12.149)', _WMROW.count('r.net_sales > 0 ?'), 1)
for g, what in [
    ('WALMART_BE_GAPS.retail', 'no sell-through'),
    ('WALMART_BE_GAPS.wholesale', 'not on the ledger'),
    ('WALMART_BE_GAPS.cogs', 'no COGS'),
]:
    ok(g in WM, 'E3b %s names its own reason' % what)
ok('gapTd(\'right\', b.gap)' in WM,
   'E4  and the four derived ones carry the row\'s resolved reason')
# /!\ AND THE DEAD HELPER LEFT WITH ITS LAST CALLER.
eq('E5  the em-dash helper is gone', WM.count('const miss ='), 0)
eq('E5b with no caller left behind', WM.count('miss,'), 0)

# ══════════════════════════════════════════════════════════════════════════
print('\n== F. the file says the basis (RULES.md #12) ==')
# ══════════════════════════════════════════════════════════════════════════
REG = re.search(r'const CHEWY_BE_COLUMNS = \[(.*?)\n\];', js, re.S).group(1)
names = re.findall(r"csv: \{ name: '([a-z_0-9]+)'", REG)
# /!\ NO ROAS COLUMN IS NAMED A PERCENT, and no ACOS column stops being one.
for n in ('direct_roas', 'realised_roas', 'break_even_roas', 'break_even_roas_ltv'):
    ok(n in names, 'F1  %s says what it is' % n)
for n in ('direct_roas_pct', 'realised_roas_pct', 'break_even_roas_pct',
          'break_even_roas_ltv_pct', 'headroom_pts', 'headroom_ltv_pts'):
    ok(n not in names, 'F1b %s is gone' % n)
for n in ('break_even_acos_pct', 'actual_acos_pct'):
    ok(n in names, 'F2  /!\\ %s is still a percent' % n)
for n in ('headroom_roas_x', 'headroom_ltv_roas_x'):
    ok(n in names, 'F3  %s names the basis' % n)
# the column tips moved with the names (rule 3a).
ok('in points' not in REG, 'F4  no column tip still says points')
ok('as a multiple' in REG, 'F4b they say multiple')
# /!\ AND THE WALMART FILE STILL CARRIES THE REASON the screen column used
# to show. Dropping a column from the TABLE is not dropping it from the FILE.
EX = fn('downloadWalmartBeCSV')
ok("'data_gap'" in EX, 'F5  /!\\ data_gap survives in the export')
head = re.search(r'const head = \[(.*?)\];', EX, re.S).group(1)
# v12.149 - net_sales and low_volume joined it when they joined the screen.
eq('F5b fourteen columns', len(re.findall(r"'[a-z_]+'", head)), 14)
ok("'low_volume'" in head, 'F5c and the threshold rides in the file too')

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
