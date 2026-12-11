#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.139 - every page and sub-page has an exporter, and the registry proves it.

Jason, 2026-12-11: *"every page and subpage should have an exporter."*

The top-bar button routed by if/else and ENDED by handing the page name to
`showExportDialog`, which falls through `doExportCSV` to the DEMAND FORECAST
branch for any name that branch does not know. So a view nobody had written a
branch for did not fail - it wrote another page's file under this page's
button. That had been fixed one view at a time five times (v10.11, v12.64,
v12.74, v12.138) because an if/else cannot be asked what it is MISSING.

  * A  the registry parses, every entry is labelled, and every entry is
       EITHER a runnable exporter OR a named gap - never both, never neither.
  * B  THE ENFORCEMENT. Every view switcher call in the MARKUP is walked and
       its registry key required. A new sub-tab cannot ship without an entry,
       and a new STRIP cannot ship without being taught to this suite.
  * C  the if/else and its fall-through are GONE, not left beside the registry.
  * D  `exportActiveView` is DRIVEN over every combination and each key it
       returns must be in the registry.
  * E  every `run` names a function that exists in the file.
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


# ── the registry, read out of the source ───────────────────────────────────
print('== A. the registry ==')
i0 = js.index('const EXPORT_VIEWS = {')
i1 = js.index('\n};', i0)
REG = js[i0:i1]
ENTRIES = re.findall(r"^\s*'([a-z0-9/-]+)':\s*\{(.*)\},\s*$", REG, re.M)
eq('A1 every entry parses', len(ENTRIES), len(re.findall(r"^\s*'[a-z0-9/-]+':", REG, re.M)))
KEYS = [k for k, _ in ENTRIES]
eq('A1b and no key is declared twice', len(set(KEYS)), len(KEYS))
ok(len(KEYS) >= 40, 'A1c the registry covers the whole app, not one page', len(KEYS))

for k, body in ENTRIES:
    has_run = 'run:' in body
    has_gap = 'gap:' in body
    ok('label:' in body, 'A2 %s carries the label the refusal names itself with' % k)
    ok(has_run != has_gap,
       'A2b %s is EITHER runnable OR a named gap. Both would be a dead branch, '
       'neither would be the silent fall-through this release deletes' % k)

GAPS = sorted(k for k, b in ENTRIES if 'gap:' in b)
RUNS = sorted(k for k, b in ENTRIES if 'run:' in b)
print('       %d runnable, %d named gaps' % (len(RUNS), len(GAPS)))

# ── B. THE ENFORCEMENT ─────────────────────────────────────────────────────
print('\n== B. every switcher call in the markup has an entry ==')

# /!\ THE SET OF STRIPS IS ITSELF ASSERTED. A new sub-tab strip that this
# suite has not been taught about would otherwise add views it never checks -
# which is the silent-zero shape (test_v1199 D91, test_v1280 E15).
PREFIX = {
    'setIpView':             'forecast/inventory/',
    'switchDataView':        'data/',
    'switchSeoView':         'seo/',
    'setDigitalSalesView':   'digital-sales/',
    'switchPnlAmazonView':   'pnl/amazon/',
    'switchPnlAdsView':      'pnl/amazon/ads/',
    'switchWalmartPnlView':  'pnl/walmart/',
    'switchWalmartAdsView':  'pnl/walmart/ads/',
    'switchChewyPnlView':    'pnl/chewy/',
    'pricingSetMode':        'pnl/pricing/',
}
# A sub-tab that OPENS a nested strip is not a leaf: `Ads` is the strip, and
# its own areas are the views. Named here so the suite cannot quietly skip a
# key by calling it a parent.
NESTED = {('switchPnlAmazonView', 'ads'): 'switchPnlAdsView',
          ('switchWalmartPnlView', 'ads'): 'switchWalmartAdsView'}

found = {}
for m in re.finditer(r'onclick="(\w+)\(\'([a-z0-9-]+)\'\)"', s):
    f, v = m.group(1), m.group(2)
    if f in PREFIX:
        found.setdefault(f, set()).add(v)
eq('B1 every strip this suite knows is present in the markup',
   sorted(found), sorted(PREFIX))

missing, leaves = [], 0
for f, vals in sorted(found.items()):
    for v in sorted(vals):
        if (f, v) in NESTED:
            ok(NESTED[(f, v)] in found,
               'B2 %s(%s) opens the %s strip, and that strip is walked too'
               % (f, v, NESTED[(f, v)]))
            continue
        leaves += 1
        key = PREFIX[f] + v
        if key not in KEYS:
            missing.append(key)
eq('B3 EVERY sub-tab in the markup has a registry entry', missing, [])
ok(leaves >= 30, 'B3b and that is the whole app, not a handful', leaves)

# the page-level tabs and the two nav dropdowns
for k in ['products', 'bundles', 'sales', 'settings']:
    ok(k in KEYS, 'B4 the whole-page tab "%s" has an entry' % k)
FC_SUBS = re.search(r"const views = \{ demand:.*?\};", js, re.S).group(0)
for v in re.findall(r"[{,]\s*'?([a-z-]+)'?:", FC_SUBS):
    key = 'forecast/inventory/planning' if v == 'inventory' else 'forecast/' + v
    ok(key in KEYS or v == 'inventory',
       'B5 the Forecast nav item "%s" has an entry' % v)
PNL_SUBS = re.search(r"\['amazon','shopify','walmart','chewy','cogs','pricing'\]", js)
ok(PNL_SUBS is not None, 'B6 the P&L nav list is where it was')
for v in ['shopify', 'cogs']:
    ok('pnl/' + v in KEYS, 'B6b the P&L sub-view "%s" has an entry' % v)

# ── C. the fall-through is deleted ─────────────────────────────────────────
print('\n== C. the if/else is gone, not left beside it ==')
eq('C1 /!\\ nothing hands the bare page name to showExportDialog any more - '
   'that is the line that wrote the Demand Forecast file for every '
   'unregistered view', js.count('showExportDialog(activeTab)'), 0)
eq('C1b and the variable it read is gone with it',
   js.count("const activeTab = document.querySelector"), 0)
eq('C2 the Costing alert moved into the registry as a gap',
   js.count('This Costing tab has no CSV yet'), 0)
EXPORT = js[js.index('\nfunction exportCSV() {'):]
EXPORT = EXPORT[:EXPORT.index('\n}\n') + 3]
eq('C3 exportCSV is the registry lookup and nothing else - no if/else survives '
   'beside it', EXPORT.count('if ('), 2)
ok('EXPORT_VIEWS[key]' in EXPORT, 'C3b and the lookup is the registry')
ok('No exporter is registered' in EXPORT,
   'C4 /!\\ an UNREGISTERED view names itself. A silent fall-through is the '
   'one outcome nobody can tell from a correct export until they open it')
ok('has no CSV yet' in EXPORT,
   'C4b and a registered gap says which view it is (RULES.md #10)')

# ── D. the resolver, DRIVEN ────────────────────────────────────────────────
print('\n== D. exportActiveView over every combination ==')
RESOLVER = js[js.index('function exportActiveView() {'):]
RESOLVER = RESOLVER[:RESOLVER.index('\n}\n') + 2]
HARNESS = r"""
'use strict';
let PAGE = 'forecast';
global.document = { querySelector: () => ({ id: 'page-' + PAGE }) };
let forecastView='demand', ipView='planning', dataView='uploads', seoView='traffic',
    digitalSalesView='grid', pnlView='amazon', pnlAmazonView='summary',
    pnlAdsView='campaigns', walmartPnlView='sales', walmartAdsView='campaigns',
    chewyPnlView='sales', _pricingMode='costing';
__RESOLVER__
const out = [];
function set(o) { for (const k of Object.keys(o)) eval(k + ' = ' + JSON.stringify(o[k])); }
PAGE='forecast'; for (const v of ['demand','seasonality','chewy','fba-shipments']) { forecastView=v; out.push(exportActiveView()); }
forecastView='inventory'; for (const v of ['planning','inhouse','reorder','orderlist']) { ipView=v; out.push(exportActiveView()); }
PAGE='data'; for (const v of ['uploads','history','query']) { dataView=v; out.push(exportActiveView()); }
PAGE='seo'; for (const v of ['traffic','keywords']) { seoView=v; out.push(exportActiveView()); }
PAGE='digital-sales'; for (const v of ['grid','reports']) { digitalSalesView=v; out.push(exportActiveView()); }
for (const p of ['products','bundles','sales','settings']) { PAGE=p; out.push(exportActiveView()); }
PAGE='pnl'; pnlView='amazon';
for (const v of ['summary','performance','diagnostics','changelog','opportunities','breakeven','fees']) { pnlAmazonView=v; out.push(exportActiveView()); }
pnlAmazonView='ads';
for (const v of ['campaigns','keywords','growth','activity','uploads']) { pnlAdsView=v; out.push(exportActiveView()); }
pnlView='shopify'; out.push(exportActiveView());
pnlView='walmart'; for (const v of ['sales','cost']) { walmartPnlView=v; out.push(exportActiveView()); }
walmartPnlView='ads'; for (const v of ['campaigns','keywords']) { walmartAdsView=v; out.push(exportActiveView()); }
pnlView='chewy'; for (const v of ['sales','cost','breakeven','program','ads','rebates']) { chewyPnlView=v; out.push(exportActiveView()); }
pnlView='cogs'; out.push(exportActiveView());
pnlView='pricing'; for (const v of ['costing','new','existing','chewy']) { _pricingMode=v; out.push(exportActiveView()); }
console.log(JSON.stringify(out));
"""
HARNESS = HARNESS.replace('__RESOLVER__', RESOLVER)
hp = os.path.join(SP, 'test_v12139.js')
io.open(hp, 'w', encoding='utf-8').write(HARNESS)
res = subprocess.run(['node', hp], capture_output=True, text=True, encoding='utf-8')
if res.returncode != 0:
    print('HARNESS FAILED:\n' + (res.stderr or '')[:3000]); sys.exit(1)
DRIVEN = json.loads(res.stdout)
eq('D1 every combination resolves to a key', len([k for k in DRIVEN if k]), len(DRIVEN))
ok(len(DRIVEN) >= 45, 'D1b and all of them were driven', len(DRIVEN))
unreg = sorted(set(k for k in DRIVEN if k not in KEYS))
eq('D2 /!\\ and every key the resolver can PRODUCE is registered. A key the '
   'page can reach and the registry has not got is the fall-through this '
   'release exists to delete', unreg, [])
eq('D3 the resolver and the registry agree on the whole app',
   sorted(set(DRIVEN)), sorted(set(DRIVEN) & set(KEYS)))
eq('D4 a sub-tab that opens a nested strip resolves to the AREA, never to the '
   'strip', [k for k in DRIVEN if k in ('pnl/amazon/ads', 'pnl/walmart/ads')], [])

# ── E. every run names something that exists ───────────────────────────────
print('\n== E. every exporter named is an exporter that exists ==')
for k, body in ENTRIES:
    m = re.search(r'run:\s*\(\)\s*=>\s*(\w+)\(', body)
    if not m:
        continue
    f = m.group(1)
    ok(('function %s(' % f) in js or ('function %s (' % f) in js,
       'E1 %s -> %s() is declared in the file' % (k, f))

try:
    os.remove(hp)
except OSError:
    pass
print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
