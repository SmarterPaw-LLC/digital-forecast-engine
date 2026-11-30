#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.62 - the page's own filter bar, on the Break-Even tab.

- **Jason:** *"i can't filter by brand on the break-even analysis page. other
  page filters should be here too. also, i should have scorecards showing the
  BE ACOS average based on the filtered products."*

v10.19 hid #pnl-amzn-controls here because Region and Period cannot apply to a
US-only query with its own trailing window - and took Brand, Category and
Seasonal with them, which CAN.

/!\ THE SCORECARD IS SALES-WEIGHTED, NOT A MEAN OF THE COLUMN. Measured on
the live database 2026-11-30, 90d window, min units 25:

    rows                               163
    under the min-units threshold      103  (63%)
    BE ACOS blended                  36.9%
    BE ACOS straight mean            39.4%
    Kitty Ka-Zoom blended            21.2%
    Kitty Ka-Zoom straight mean      32.2%   <- eleven points apart

The table already dims every low-volume row as unreliable; a straight mean
lets each of those carry the same weight as a SKU selling thousands, and on
Kitty Ka-Zoom bidding to the higher figure spends past break-even. B6 drives
the real function over a fixture whose mean and blend differ by 16 points, so
a future switch to a mean fails here.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

passed = failed = 0


def ok(cond, label, extra=None):
    global passed, failed
    if cond:
        passed += 1; print("  ok    %s" % label)
    else:
        failed += 1
        print("  FAIL  %s%s" % (label, ("  got: %s" % extra) if extra is not None else ""))


def eq(label, got, want):
    ok(got == want, label, None if got == want else "%s want %s" % (ascii(got), ascii(want)))


def near(label, got, want, tol=0.01):
    good = got is not None and abs(got - want) <= tol
    ok(good, label, None if good else "%s want %s" % (got, want))


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index("\n}", i) + 2]


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-2500:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


print("\n" + "=" * 70)
print("  v12.62  the page's filters reach Break-Even, and the strip follows them")
print("=" * 70)

# ===========================================================================
print("\nA. the bar STAYS, and what cannot answer is disabled with the reason")
# ===========================================================================
SW = fn_flat("switchPnlAmazonView")
ok("ctrls.style.display = view === 'breakeven' ? 'none' : 'flex'" not in js,
   "A1  /!\\ v10.19's blanket hide is GONE - it silenced Brand, Category and "
   "Seasonal to silence Region, Period and Quick")
ok("if (ctrls) ctrls.style.display = 'flex';" in SW,
   "A2  the shared bar is shown on every Amazon sub-view, Break-Even included")
ok("breakevenScopeControls(view === 'breakeven')" in SW,
   "A3  ...and the tab declares which of its controls cannot answer")

SCOPE = fn_flat("breakevenScopeControls")
INERT = js[js.index("const BE_INERT_CONTROLS"):js.index("const BE_INERT_TIP")]
for _id in ["pnl-reg-us", "pnl-reg-ca", "pnl-reg-eu", "pnl-eu-market",
            "pnl-cur-usd", "pnl-cur-cad", "pnl-period", "pnl-from",
            "pnl-to", "pnl-quick"]:
    ok(("'%s'" % _id) in INERT, "A4  %s goes inert" % _id)
for _id in ["pnl-brand", "pnl-cat", "pnl-season", "pnl-search"]:
    ok(("'%s'" % _id) not in INERT,
       "A5  /!\\ %s does NOT - it is the whole point of the release" % _id)
ok("el.disabled = !!on;" in SCOPE,
   "A6  inert means DISABLED, not merely dimmed - a dimmed control that still "
   "fires is the v10.19 defect wearing a hat")
ok("el.dataset.beTitle" in SCOPE and "el.removeAttribute('title')" in SCOPE,
   "A7  /!\\ the control's OWN tooltip is stashed and put back - pnl-reg-eu "
   "carries a real one and blanking it would lose it for good")
ok("el.dataset.beCursor" in SCOPE,
   "A8  ...and so is its inline cursor, which the region buttons set to "
   "pointer in the markup")
ok('id="pnl-be-scope-note"' in s,
   "A9  the reason is ON THE BAR, not only inside a disabled control's tooltip")
note = s[s.index('id="pnl-be-scope-note"'):]
note = note[:note.index("</span>")]
vis = re.search(r">([^<>]*)$", note)
ok(vis is not None and len(vis.group(1)) <= 40,
   "A10 ...in %d characters (RULES.md #1)" % (len(vis.group(1)) if vis else -1),
   vis.group(1) if vis else None)

# ===========================================================================
print("\nB. the real predicate and the real totals, driven")
# ===========================================================================
HARNESS = ("\n".join([
    fn_flat("beNum"),
    fn_flat("pnlSeasonalMatches"),
    fn_flat("pnlProdAttrPass"),
    fn_flat("breakevenProdIndex"),
    fn_flat("breakevenProductFor"),
    fn_flat("breakevenPageFilters"),
    fn_flat("breakevenVisibleRows"),
    fn_flat("breakevenFilterNote"),
    fn_flat("breakevenTotals"),
])) + r"""
let allCategories = [{ id: 1, category: 'Sprays' }, { id: 2, category: 'Treats' }];
let allProducts = [
  { master_id: 'SP-1', asin: 'B1', sp_sku: 'SKU1', category_id: 1, brand: 'Meowijuana',
    seasonal: false, seasonal_type: null },
  { master_id: 'SP-2', asin: 'B2', sp_sku: 'SKU2', category_id: 2, brand: 'Doggijuana',
    seasonal: true,  seasonal_type: 'seasonal' },
  { master_id: 'SP-3', asin: 'B3', sp_sku: 'SKU3', category_id: 1, brand: 'Kitty Ka-Zoom',
    seasonal: false, seasonal_type: null },
];
let CATVIS_HIDE = null;
function catVisPass(page, p) {
  if (!CATVIS_HIDE) return true;
  const c = (allCategories.find(x => x.id === p.category_id) || {}).category || '';
  return c !== CATVIS_HIDE;
}
let topProductFilterId = null;

// /!\ PostgREST hands numeric() back as STRINGS (v10.21), so half of these
// are strings on purpose - a parser that only handles numbers would pass a
// fixture of numbers and fail on the live table.
let breakevenRows = [
  { 'SKU': 'SKU1', 'ASIN': 'B1', 'Brand': 'Meowijuana',    'Product Title': 'Catnip Spray',
    'Non-Ad Profit': '4.0000', 'Net Units window': 1000, 'Net Sales window': '10000.00',
    'Actual Ad Spend window': '1000.00', 'Break Even ACOS pct': '40.00',
    'Actual TACoS pct': '10.00', 'Confidence Flag': '' },
  { 'SKU': 'SKU2', 'ASIN': 'B2', 'Brand': 'Doggijuana',    'Product Title': 'Juananip Bites',
    'Non-Ad Profit': 1, 'Net Units window': '100', 'Net Sales window': 1000,
    'Actual Ad Spend window': 300, 'Break Even ACOS pct': 10,
    'Actual TACoS pct': 30, 'Confidence Flag': 'LOW VOLUME - cost per unit unreliable' },
  { 'SKU': 'SKU3', 'ASIN': 'B3', 'Brand': 'Kitty Ka-Zoom', 'Product Title': 'Zoom Sticks',
    'Non-Ad Profit': '2.0000', 'Net Units window': '50', 'Net Sales window': '500.00',
    'Actual Ad Spend window': '50.00', 'Break Even ACOS pct': '20.00',
    'Actual TACoS pct': '10.00', 'Confidence Flag': '' },
  // No product row for B9 at all: brand came off its own row, nothing else can.
  { 'SKU': 'SKU9', 'ASIN': 'B9', 'Brand': 'Meowijuana',    'Product Title': 'Orphan',
    'Non-Ad Profit': '1.0000', 'Net Units window': '10', 'Net Sales window': '100.00',
    'Actual Ad Spend window': '10.00', 'Break Even ACOS pct': '10.00',
    'Actual TACoS pct': '10.00', 'Confidence Flag': '' },
];

const EL = {};
const document = { getElementById: id => EL[id] || null };
const setFilters = (o) => {
  EL['pnl-brand']    = { value: o.brand  || '' };
  EL['pnl-cat']      = { value: o.cat    || '' };
  EL['pnl-season']   = { value: o.season || '' };
  EL['be-search']    = { value: o.search || '' };
  EL['be-only-under'] = { checked: !!o.onlyUnder };
  topProductFilterId = o.chip || null;
  CATVIS_HIDE = o.hide || null;
};

const out = {};
const look = (o) => {
  setFilters(o);
  const sel = breakevenVisibleRows();
  const tot = breakevenTotals(sel.rows);
  return { skus: sel.rows.map(r => r.SKU), unresolved: sel.unresolved,
           note: breakevenFilterNote(sel),
           n: tot.n, spend: tot.spend, netSales: tot.netSales, units: tot.units,
           rated: tot.rated, beAcos: tot.beAcos, acAcos: tot.acAcos,
           headroomPts: tot.headroomPts, past: tot.past, pastSpend: tot.pastSpend };
};

out.all      = look({});
out.brand    = look({ brand: 'Doggijuana' });
out.cat      = look({ cat: 'Sprays' });
out.season   = look({ season: 'seasonal_product' });
out.chip     = look({ chip: 'SP-3' });
out.search   = look({ search: 'zoom' });
out.under    = look({ onlyUnder: true });
out.catvis   = look({ hide: 'Sprays' });
out.combo    = look({ brand: 'Meowijuana', cat: 'Sprays' });
out.none     = look({ brand: 'Meowijuana', cat: 'Treats' });
// The straight mean of the Break Even ACOS pct column, for B6.
setFilters({});
out.columnMean = breakevenRows.reduce((t, r) => t + beNum(r['Break Even ACOS pct']), 0)
               / breakevenRows.length;
console.log(JSON.stringify(out));
"""
B = run_node(os.path.join(SP, "_v1262_b.js"), HARNESS)

eq("B1  unfiltered, every row is in view", B["all"]["skus"],
   ["SKU1", "SKU2", "SKU3", "SKU9"])
eq("B2  /!\\ BRAND IS THE ROW'S OWN COLUMN - the one the table prints and the "
   "one the query joined off products, so the cell and the filter cannot "
   "disagree", B["brand"]["skus"], ["SKU2"])
eq("B3  Category resolves through the product, so the orphan is withheld...",
   B["cat"]["skus"], ["SKU1", "SKU3"])
eq("B3b ...and COUNTED, never silently dropped (v11.16)", B["cat"]["unresolved"], 1)
eq("B4  Seasonal reads the product's own flags", B["season"]["skus"], ["SKU2"])
eq("B4b a Top Products chip narrows to its one product", B["chip"]["skus"], ["SKU3"])
eq("B4c the tab's own search still applies", B["search"]["skus"], ["SKU3"])
eq("B4d ...and so does its past-break-even toggle", B["under"]["skus"], ["SKU2"])
eq("B4e category VISIBILITY applies with no filter set - it is a setting, "
   "not a pick. The orphan survives it because it has no category to hide, "
   "which is exactly what the other three sites do with a placeholder row",
   B["catvis"]["skus"], ["SKU2", "SKU9"])
eq("B4f the filters compose", B["combo"]["skus"], ["SKU1"])
eq("B5  /!\\ AN ORPHAN STILL SHOWS WHEN NOTHING PRODUCT-SHAPED IS ASKED - its "
   "brand came off its own row", B["all"]["unresolved"], 0)

near("B6a net sales is the sum of the rows in view", B["all"]["netSales"], 11600.0)
near("B6b ad spend likewise", B["all"]["spend"], 1360.0)
near("B6  /!\\ BE ACOS IS SALES-WEIGHTED: 4210 of break-even headroom over "
     "11,600 of net sales", B["all"]["beAcos"], 36.2931, 0.001)
ok(abs(B["all"]["beAcos"] - B["columnMean"]) > 15,
   "B6c /!\\ ...and that is 16 points from the straight mean of the column "
   "(%.1f%%), which is the switch this assertion exists to catch"
   % B["columnMean"])
near("B7  Actual ACOS divides by the SAME net sales", B["all"]["acAcos"], 11.7241, 0.001)
near("B7b so Headroom is their difference, not a subtraction across two "
     "populations (the v12.44 trap)", B["all"]["headroomPts"], 24.5690, 0.001)
eq("B8  Past Break-Even counts PER SKU - strictly above, so a SKU running "
   "exactly at its break-even is not past it", B["all"]["past"], 1)
near("B8b ...with the spend at risk beside it", B["all"]["pastSpend"], 300.0)

near("B9  the strip follows the filter: Doggijuana alone breaks even at 10%",
     B["brand"]["beAcos"], 10.0)
near("B9b ...and is running 30%, which is past it", B["brand"]["acAcos"], 30.0)
near("B9c so its headroom is NEGATIVE", B["brand"]["headroomPts"], -20.0)

eq("B10 a filter that matches nothing yields no rows...", B["none"]["skus"], [])
eq("B10b ...and the strip reports nothing rather than a strip of zeros",
   B["none"]["n"], 0)
eq("B11 /!\\ THE EMPTY STATE NAMES THE FILTERS, so an operator standing in "
   "front of an empty table is not sent looking at the data (v12.52)",
   B["none"]["note"], "brand Meowijuana · category Treats")
eq("B11b ...and says nothing when nothing is filtering", B["all"]["note"], "")
eq("B11c the tab's own toggles are named too",
   B["under"]["note"], "past break-even only")

# ===========================================================================
print("\nC. ONE spelling of the three product-attribute filters")
# ===========================================================================
eq("C1  /!\\ catVisPass('pnl_amazon') is spelled ONCE. It was three identical "
   "lines in three aggregation loops and Break-Even would have been a fourth",
   js.count("catVisPass('pnl_amazon'"), 1)
eq("C2  ...inside pnlProdAttrPass, which four call sites read",
   js.count("pnlProdAttrPass(prod, cat, season)"), 4)
ok("function pnlProdAttrPass(" in js, "C2b and it is a real top-level function")
# /!\ A CENSUS WITH A KNOWN HOLE, WRITTEN DOWN (the v12.55 rule). Three
# copies survive and neither of the other two is a pnl_amazon copy: the
# Shopify P&L reads its own spnl-cat under its own visibility key, and the
# Opportunities engine carries the category line ALONE - no visibility, no
# seasonal - so folding it into the helper would change what it returns.
eq("C3  the category resolution is pinned at three, and only one of them is "
   "the Amazon P&L's",
   js.count("allCategories.find(c => c.id === prod.category_id)?.category"), 3)
ok("function pnlProdAttrPass(" in js
   and js.index("function pnlProdAttrPass(")
       < js.index("allCategories.find(c => c.id === prod.category_id)?.category",
                  js.index("function pnlProdAttrPass(")),
   "C3b ...and the helper is one of them")
eq("C4  and so is the seasonal test",
   js.count("pnlSeasonalMatches(prod, season)"), 1)
# The brand test is deliberately NOT folded in: the three sites disagree about
# placeholder rows on purpose (renderPnl captures them as hidden orphans,
# buildPnlPrevAgg lets them through, the fee loop buckets them).
ok("prod._placeholder" in js, "C5  the per-site brand/placeholder handling survives")
eq("C6  one spelling of the PostgREST numeric read as well",
   js.count("const num = beNum;"), 1)

# ===========================================================================
print("\nD. the table, the strip and the CSV describe the SAME rows")
# ===========================================================================
REND = fn_flat("renderBreakeven")
CSV  = fn_flat("downloadBreakevenCSV")
eq("D1  /!\\ ONE PREDICATE, THREE SURFACES - a second copy is how a strip "
   "comes to describe a different population from the rows under it",
   js.count("breakevenVisibleRows()"), 3)
ok("const sel  = breakevenVisibleRows();" in REND, "D1b the table runs it")
ok("breakevenVisibleRows();" in CSV, "D1c and so does the export")
ok("sel.rows.map(r => breakevenCols.map" in CSV,
   "D2  the CSV writes the rows ON SCREEN...")
ok("breakevenCols" in CSV and "breakevenVisibleCols" not in CSV,
   "D2b ...and still EVERY column, which is Blake's contract (v10.19)")
ok("FILTERED:" in CSV,
   "D3  /!\\ and the context line NAMES the filters - a persisted Top Products "
   "chip could otherwise hand Blake a one-SKU file that looks like the set")
ok("breakevenFilterNote(sel)" in CSV and "breakevenFilterNote(sel)" in REND,
   "D3b through the same note builder the empty state uses")
ok("nothing to export" in CSV,
   "D4  an empty filtered set REFUSES rather than writing a header-only file")

ok("const over = rows.filter" in REND and "const over = breakevenRows.filter" not in REND,
   "D5  /!\\ 'N spending past break-even' counts the ROWS IN VIEW. It counted "
   "the whole result beside a line reading '44 of 163', so one sentence "
   "described two populations")
ok("const lowVol = rows.filter" in REND,
   "D5b and so does the low-volume count")
ok("sel.unresolved" in REND,
   "D6  a row the catalog cannot resolve is named on the line, not dropped")

# ===========================================================================
print("\nE. the strip is the app's own card renderer")
# ===========================================================================
CARDS = fn_flat("breakevenRenderCards")
eq("E1  /!\\ pnlCard, not a tenth bespoke card markup (hard rule #1, v10.49)",
   CARDS.count("pnlCard({"), 1)
ok("sc-lbl" not in CARDS and "sc-val" not in CARDS,
   "E1b ...and no hand-rolled card classes")
# v12.63 re-point: the Actual card is 'Actual TACoS %' now. Its denominator
# is sum(se.net_sales), which is TOTAL sell-through, so the old label named a
# measure the number was not. test_v1263 owns that guarantee.
for lbl in ["Ad Spend", "Net Sales", "BE ACOS %", "Actual TACoS %",
            "ACOS Headroom pts", "Past Break-Even"]:
    ok(("'%s'" % lbl) in CARDS, "E2  the strip carries %s" % lbl)
ok("'BE ACOS %'" in js and "'BE ACOS %'" in open(
       os.path.join(ROOT, "index.html"), encoding="utf-8").read(),
   "E3  /!\\ 'BE ACOS %' and 'Past Break-Even' are the CHEWY Break-Even tab's "
   "declared labels, reused rather than re-coined (rule 3a)")
ok("ACOS Headroom pts" in js and "BREAKEVEN_ACOS_HEADROOM_COL" in js,
   "E3b and 'ACOS Headroom pts' is this tab's own column name (v10.41)")
ok("sales-weighted" in CARDS,
   "E4  /!\\ the basis is ON THE CARD, so the figure cannot be read as the "
   "mean of the column beside it")
ok("breakevenRenderCards(null)" in REND and "breakevenRenderCards(breakevenTotals(rows))" in REND,
   "E5  the strip is cleared when nothing has been run and filled when it has")
ok("if (!tot || !tot.n) { el.innerHTML = ''; return; }" in CARDS,
   "E5b /!\\ an empty filtered set clears the strip rather than printing $0 - "
   "a row of zeros reads as 'we spent nothing' (v11.16)")

# ===========================================================================
print("\nF. the filter repaints the tab it is standing on")
# ===========================================================================
reg = js[js.index("const PNL_AMZN_LIVE_VIEWS"):]
reg = reg[:reg.index("\n};") + 3]
ok("breakeven:" in reg.replace(" ", "") and "renderBreakeven()" in reg,
   "F1  /!\\ Break-Even is in PNL_AMZN_LIVE_VIEWS, or a Brand change would "
   "leave the grid showing the previous filter's rows (the v12.57 defect)")
ok(re.search(r"breakeven:\s*\{ render:[^}]*onEmpty: true", reg) is not None,
   "F1b ...with onEmpty, because its rows come from its OWN query: a region "
   "with no sku_economics rows stops the Summary and must not stop this")
ok("if (view === 'breakeven')   { renderBreakeven(); }" in js,
   "F2  and the entry call stays - it paints the last result on tab entry")
CHIPFN = fn_flat("clearPageFiltersForTopProductChip")
ok("reset('be-search', '')" in CHIPFN,
   "F3  /!\\ a Top Products chip clears THIS tab's search too, or the chip "
   "lands on an empty table (v8.76's whole point)")

# ===========================================================================
print("\nG. the release names itself")
# ===========================================================================
C_ = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
chip = re.search(r"(v\d+\.\d+)\s*·\s*(\d{4}-\d{2}-\d{2})", s)
decl = re.search(r"current version \*\*(v\d+\.\d+)\*\*", C_)
ok(chip is not None and decl is not None and chip.group(1) == decl.group(1),
   "G1  the version chip and CLAUDE.md name the SAME release",
   "%s vs %s" % (chip.group(1) if chip else None, decl.group(1) if decl else None))
ok("v12.62" in C_, "G2  CLAUDE.md carries the entry")

print("\n" + "-" * 70)
print("  %d passed, %d failed" % (passed, failed))
print("-" * 70)
sys.exit(1 if failed else 0)
