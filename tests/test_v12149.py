#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.149 - the Walmart break-even tab carries the ads block, at the grain
Walmart reports it.

Jason, 2026-12-12:
  *"the break even tab on walmart does not match the columns that exist on
   amazon. it is not matching the walmart ads spend over the period and doing
   analysis. i asked you to match."*

  * A  /!\ THE REALISED READ WAS ACCOUNT-WIDE WHILE THE TABLE WAS
       BRAND-SCOPED. One Headroom figure built from two populations.
  * B  driven: the brand roll-up, hand-checkable, and the Period honoured.
  * C  /!\ AND NO PER-SKU ALLOCATION IS INVENTED. Walmart reports spend at
       campaign grain and every campaign is a brand catch-all - the same rule
       the Amazon query already states about DSP and Sponsored TV.
  * D  the SKU columns Amazon has and Walmart can compute per row.
  * E  Amazon's min-units threshold, as a row dim rather than a column that is
       empty on most rows.
  * F  the file carries BOTH grains, in two sections, and says why.
  * G  the four registries that carry the tab are unmoved.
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


REND = fn('renderWalmartBe')
BYBRAND = fn('walmartBeByBrand')
REAL = fn('walmartBeRealised')
CSV = fn('downloadWalmartBeCSV')

# ══════════════════════════════════════════════════════════════════════════
print('== A. /!\\ THE REALISED READ IS SCOPED BY THE BRAND CONTROL ==')
# ══════════════════════════════════════════════════════════════════════════
ok('function walmartBeRealised(from, to, brand)' in js,
   'A1  walmartBeRealised takes the brand')
ok("if (brand && String(r.advertiser_brand || '').trim() !== brand) continue;" in REAL,
   'A1b and filters the ad feed on it')
# /!\ COUNTED BY THE FULL ANCHOR. The declaration contains the call text, so a
# bare count of the call reads 2 on correct code (the v12.141 trap).
eq('A2  the scorecard read passes it', REND.count('walmartBeRealised(from, to, brand)'), 1)
eq('A2b and no unscoped read is left on the tab', REND.count('walmartBeRealised(from, to)'), 0)
eq('A2c the brand table passes it too', BYBRAND.count('walmartBeRealised(from, to, b)'), 1)
# /!\ AND THE BRAND TABLE OBEYS THE CONTROL. Without this a filtered-out brand
# came back at 0 SKUs carrying its spend, and the note called it "spent with
# no sell-through" - a brand that HAS sell-through, hidden by a control.
ok('function walmartBeByBrand(rows, from, to, brand)' in js,
   'A3  walmartBeByBrand takes the brand')
ok('if (brand && b !== brand) continue;' in BYBRAND,
   'A3b and skips a filtered-out brand on the ad side')
eq('A3c the caller passes it', REND.count('walmartBeByBrand(rows, from, to, brand)'), 1)
eq('A3d and never the unscoped form', REND.count('= walmartBeByBrand(rows, from, to);'), 0)
# The bar is the SHIPPED weighting, not a second roll-up of the same rows.
eq('A4  the brand bar goes through walmartBeBlended', BYBRAND.count('walmartBeBlended(byBrand[b])'), 1)

# ══════════════════════════════════════════════════════════════════════════
print('\n== B. driven: the brand roll-up, hand-checkable ==')
# ══════════════════════════════════════════════════════════════════════════
HARNESS = r'''
let walmartAdCampaignDailyCache = [
  { date: '2026-11-03', advertiser_brand: 'Kitty Ka-Zoom', spend: 1000, sales: 9000, in_store_sales: 1000, units: 500 },
  { date: '2026-11-04', advertiser_brand: 'Doggijuana',    spend: 1000, sales: 1000, in_store_sales: 0,    units: 100 },
  { date: '2026-12-09', advertiser_brand: 'Kitty Ka-Zoom', spend: 777,  sales: 1554, in_store_sales: 0,    units: 70 },
];
%s
%s
%s
%s
const mk = (mid, brand, units, net, whole, cogs) => {
  const r = { master_id: mid, brand, units, net_sales: net,
              avgPrice: units ? net / units : 0, wholesalePer: whole, cogsPer: cogs };
  r.gmPct = (whole != null && cogs != null && whole > 0) ? ((whole - cogs) / whole) * 100 : null;
  return r;
};
// KK: 1000 units at $12 retail, $6 wholesale, $2 COGS  -> GM/u $4, BE 3.00x
//     10   units at $10 retail, $6 wholesale, $2 COGS  -> GM/u $4, BE 2.50x
// DJ:  200 units at $8  retail, $4 wholesale, $3 COGS  -> GM/u $1, BE 8.00x
const rows = [
  mk('SP-A', 'Kitty Ka-Zoom', 1000, 12000, 6, 2),
  mk('SP-B', 'Kitty Ka-Zoom',   10,   100, 6, 2),
  mk('SP-C', 'Doggijuana',     200,  1600, 4, 3),
];
const nov = walmartBeByBrand(rows, '2026-11-01', '2026-11-30');
const dec = walmartBeByBrand([], '2026-12-01', '2026-12-11');
const kkOnly = walmartBeByBrand(rows.filter(r => r.brand === 'Kitty Ka-Zoom'),
                                '2026-11-01', '2026-11-30', 'Kitty Ka-Zoom');
console.log(JSON.stringify({ nov, dec, kkOnly }));
'''
code = HARNESS % (fn('walmartBeOf'), fn('walmartBeBlended'), REAL, BYBRAND)
pth = os.path.join(SP, '_v12149_drive.js')
io.open(pth, 'w', encoding='utf-8').write(code)
try:
    out = subprocess.run([r'node', pth], capture_output=True, text=True, encoding='utf-8')
    if out.returncode != 0:
        raise SystemExit('FAIL node drive:\n' + (out.stderr or '')[:2000])
    D = json.loads(out.stdout.strip().splitlines()[-1])
finally:
    try: os.remove(pth)
    except OSError: pass

nov = {b['brand']: b for b in D['nov']}
eq('B1  both brands in the window', sorted(nov), ['Doggijuana', 'Kitty Ka-Zoom'])
kk, dj = nov['Kitty Ka-Zoom'], nov['Doggijuana']
# /!\ THE DECEMBER ROW IS OUT OF THE WINDOW. $777 of KK spend sits outside
# 2026-11-01..30 and must not be in it.
eq('B2  KK spend is the window only, not $1,777', kk['spend'], 1000)
eq('B2b KK ad sales include in-store', kk['adSales'], 10000)
eq('B2c KK realised ROAS', kk['realisedRoas'], 10)
# /!\ A ROAS IS A MULTIPLE AND AN ACOS IS A PERCENT (the v12.148 rule).
eq('B2d KK actual ACOS is a percent', kk['actualAcos'], 10)
# retail 12100 / gm (4*1000 + 4*10 = 4040) = 2.995
eq('B2e KK break-even bar, retail-weighted', kk['beRoas'], 2.995)
eq('B2f KK headroom = realised - bar', kk['headroom'], 7.005)
ok(kk['over'] is False, 'B2g KK is not spending past break-even')
eq('B3  DJ realised ROAS', dj['realisedRoas'], 1)
eq('B3b DJ break-even bar', dj['beRoas'], 8)
eq('B3c DJ headroom is negative', dj['headroom'], -7)
ok(dj['over'] is True, 'B3d /!\\ DJ IS spending past break-even')
eq('B3e DJ actual ACOS is above its BE ACOS', dj['actualAcos'] > dj['beAcos'], True)

# /!\ A BRAND THAT SPENT WITH NO SELL-THROUGH IS THE FINDING, NOT A ROW TO
# DROP. walmart_sales_weekly runs five weeks behind the ad feed.
eq('B4  a window with spend and no sell-through still lists the brand', len(D['dec']), 1)
eq('B4b and it carries the spend', D['dec'][0]['spend'], 777)
eq('B4c with no SKUs behind it', D['dec'][0]['skus'], 0)
ok(D['dec'][0]['beRoas'] is None, 'B4d /!\\ AND NO BAR - a gap, never a zero')
ok(D['dec'][0]['headroom'] is None, 'B4e so no headroom either - not a verdict')
ok(D['dec'][0]['over'] is False, 'B4f and it is not called over break-even')

eq('B5  a brand filter leaves one row', [b['brand'] for b in D['kkOnly']], ['Kitty Ka-Zoom'])
eq('B5b and the other brand is not listed as spending with no sell-through',
   [b for b in D['kkOnly'] if b['skus'] == 0], [])

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. /!\\ NO PER-SKU AD SPEND IS INVENTED ==')
# ══════════════════════════════════════════════════════════════════════════
# Amazon's own query states the rule for audience-level spend; this is it one
# channel over, so the two cannot drift into different answers.
ok('spread across SKUs on an invented rule' in js,
   'C1  the Amazon query still states the rule it is borrowed from')
# /!\ SLICED FROM THE BANNER, NOT FROM THE `function` KEYWORD. The reasoning
# sits in the comment ABOVE the declaration, so fn() never includes it - the
# same miss as v12.147's B3.
_BB = js[js.index('// v12.149 - the ads block'):js.index('function walmartBeByBrand') + len(BYBRAND)]
ok('AN INVENTED NUMBER' in _BB, 'C1b and the Walmart roll-up names it')
ok('CATCH ALL' in _BB, 'C1c naming the catch-all campaigns it was read off')
# The SKU rows carry no spend, ROAS or ACOS cell - that is the whole point.
for lbl in ("'Ad Spend'", "'Realised ROAS'", "'Actual ACOS %'", "'Headroom'"):
    body = REND[REND.index('const COLS = ['):REND.index('head.innerHTML')]
    eq('C2  %s is NOT a per-SKU column' % lbl.strip("'"), body.count(lbl), 0)
# ...and every one of them IS a brand column.
bcols = REND[REND.index('const BCOLS = ['):REND.index('if (bHead)')]
for lbl in ("'Brand'", "'Ad Spend'", "'Ad Sales $'", "'Realised ROAS'",
            "'Actual ACOS %'", "'BE ROAS'", "'BE ACOS %'", "'Headroom'"):
    eq('C3  %s is a brand column' % lbl.strip("'"), bcols.count(lbl), 1)
# /!\ AMAZON'S OWN ROW TREATMENT: red behind a row spending past break-even,
# and the actual ratio red against its own bar.
ok('background:rgba(214,63,42,.07)' in REND,
   "C4  a brand past break-even carries Amazon's row tint")
ok("b.actualAcos > b.beAcos ? 'var(--sp-red)' : 'var(--sp-green)'" in REND,
   'C4b and Actual ACOS is coloured against its own BE ACOS')

# ══════════════════════════════════════════════════════════════════════════
print('\n== D. the SKU columns ==')
# ══════════════════════════════════════════════════════════════════════════
cols = re.findall(r"\['([^']+)', '(?:left|right)'", REND[REND.index('const COLS = ['):REND.index('head.innerHTML')])
eq('D1  eleven SKU columns, in order', cols,
   ['Product', 'Master ID', 'Units', 'Net Sales', 'Retail $/u', 'Price/ea',
    'COGS/u', 'GM $/u', 'GM %', 'BE ROAS', 'BE ACOS %'])
# Net Sales is Amazon's "Net Sales window", same measure, and the tip says so.
ok('Same measure as Net Sales window on Amazon Break-Even.' in REND,
   'D2  Net Sales names the Amazon column it matches')
ok('Same measure as Net Units window on Amazon Break-Even.' in REND,
   'D2b and so does Units')
eq('D3  the Net Sales cell is drawn once', REND.count('td(money(r.net_sales, 2)'), 1)
# /!\ AND A ZERO IS A GAP, NOT A DOLLAR (RULES.md #11).
ok('r.net_sales > 0 ?' in REND, 'D3b and a row with no sell-through gaps it')
# the head and the body must stay the same width.
tdcalls = REND[REND.index('body.innerHTML = rows.map'):]
eq('D4  the row builds eleven cells', tdcalls.count('+ td(') + tdcalls.count('+ (r.') + tdcalls.count('+ (b.'), 11)

# ══════════════════════════════════════════════════════════════════════════
print('\n== E. the min-units threshold ==')
# ══════════════════════════════════════════════════════════════════════════
eq('E1  the control exists once', s.count('id="wmpnl-be-minunits"'), 1)
ok('value="25"' in s[s.index('id="wmpnl-be-minunits"') - 120:s.index('id="wmpnl-be-minunits"') + 200],
   "E1b at Amazon's and Chewy's own default of 25")
ok('oninput="renderWalmartBe()"' in s, 'E1c and repaints on input')
eq('E2  the renderer reads it', REND.count("getElementById('wmpnl-be-minunits')"), 1)
ok('const lowVol = minUnits > 0 && r.units < minUnits;' in REND,
   'E2b and a row under it is low-volume')
# /!\ DIMMED, NEVER HIDDEN, and never a column that is empty on most rows -
# which is exactly what v12.148 deleted.
ok("lowVol ? ' style=\"opacity:.72\"' : ''" in REND, 'E3  dimmed, never hidden')
eq('E3b and no Confidence column was added', REND.count("'Confidence'"), 0)
ok('under ${minUnits} units (dimmed, per-unit figures unreliable)' in REND,
   'E4  the note says how many and why')
ok('${overBrands} of ${brandRows.length} brand(s) spending past break-even' in REND,
   "E4b and carries Amazon's own count line")

# ══════════════════════════════════════════════════════════════════════════
print('\n== F. the file carries both grains ==')
# ══════════════════════════════════════════════════════════════════════════
eq('F1  two sections', CSV.count("key: '"), 2)
ok("key: 'breakeven'" in CSV and "key: 'brand_ads'" in CSV, 'F1b named apart')
for col in ('net_sales', 'low_volume'):
    ok("'%s'" % col in CSV, 'F2  the SKU head carries %s' % col)
ok("'data_gap'" in CSV, 'F2b and the reason still ships (v12.148)')
for col in ('ad_spend', 'ad_sales_retail', 'in_store_sales', 'ad_units',
            'realised_roas', 'actual_acos_pct', 'headroom_roas_x'):
    ok("'%s'" % col in CSV, 'F3  the brand head carries %s' % col)
# /!\ A ROAS COLUMN IS NAMED AS A MULTIPLE AND AN ACOS AS A PERCENT - the
# v12.148 convention, which this release must not undo.
ok("'realised_roas'" in CSV and "'realised_roas_pct'" not in CSV,
   'F3b realised_roas is a multiple')
ok("'actual_acos_pct'" in CSV, 'F3c actual_acos_pct is a percent')
ok('there is no per-SKU ad spend' in CSV,
   'F4  the file says why the ads half is its own section')
ok('low_volume marks rows under ${x.minUnits || 0}' in CSV,
   'F4b and what low_volume means')
# the export still reads what was DRAWN (the v12.138 rule).
ok('brands: brandRows, minUnits }' in REND, 'F5  the export reads what was drawn')
eq('F5b and both exit paths set it', REND.count('walmartBeExport = {'), 2)

# ══════════════════════════════════════════════════════════════════════════
print('\n== G. the registries are unmoved ==')
# ══════════════════════════════════════════════════════════════════════════
eq('G1  the export registry still routes the tab', s.count("'pnl/walmart/breakeven'"), 1)
ok("'pnl/walmart/breakeven':" in s and 'downloadWalmartBeCSV()' in s,
   'G1b to its own writer')
eq('G2  the sub-tab button is still there', s.count('id="wmpnl-tab-breakeven"'), 1)
eq('G3  and the panel', s.count('id="wmpnl-view-breakeven"'), 1)
eq('G4  the brand table has one head and one body',
   (s.count('id="wmpnl-be-brand-thead"'), s.count('id="wmpnl-be-brand-tbody"')), (1, 1))

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
