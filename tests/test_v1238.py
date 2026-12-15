#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.38 - the chart's own numbers, as a table, exportable.

Jason: "i would also like a table below the graph that filters the way the
page filters, that i can export"

/!\ THE PRODUCT TABLE ALREADY DID THAT, which is the clue to what he meant.
It filters the way the page filters and it exports, and he had just hidden
it. What is missing is a table of what the CHART draws - the bands he
picked, over the buckets he picked, in the measure he picked - and it
filters the way the page filters BY CONSTRUCTION, because it is built from
the chart's own datasets rather than from a second pass over the rows.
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


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index("\n}", i) + 2]


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-2000:]); print(r.stderr[-2000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


print("\n" + "=" * 70)
print("  v12.38  the chart as a table  (v12.158: on five hosts, not one)")
print("=" * 70)

# ===========================================================================
print("\nA. /!\\ A GOAL IS NOT AN ACTUAL")
# ===========================================================================
# Both the goal line and the previous-period overlay ride in `datasets` so
# the chart can draw them. Neither is something that sold, and summing them
# into a total is the trap `stack:'_goal'` was added for in v10.76.
#
# v12.158 - /!\ ONE FILTER OVER BOTH PAGE GROUPS. The P&L charts carry the
# same previous-period overlay (`stack:'_prev'`, v11.68), so the rule that
# keeps it out of Units Sold's total keeps it out of theirs.
A = run_node(os.path.join(SP, "_v1238_a.js"), fn_flat("chartGridSeries") + r"""
const ds = [
  { label: 'Toys', data: [1, 2] },
  { label: 'Blends', data: [3, 4] },
  { label: 'Goal', data: [9, 9], _isGoal: true, stack: '_goal' },
  { label: 'Previous period', data: [5, 5], stack: '_prev' },
];
console.log(JSON.stringify({
  kept: chartGridSeries(ds).map(d => d.label),
  none: chartGridSeries(null).length,
  empty: chartGridSeries([]).length,
  nullish: chartGridSeries([null, undefined, { label: 'x', data: [] }]).map(d => d.label),
}));
""")
eq("A1  /!\\ the goal and the previous period are left out", A["kept"], ["Toys", "Blends"])
eq("A2  a missing dataset list is not a crash", A["none"], 0)
eq("A3  nor an empty one", A["empty"], 0)
eq("A4  nor a null inside one", A["nullish"], ["x"])
ok(js.count("function chartGridSeries") == 1 and "function salesGridSeries" not in js,
   "A5  /!\\ and there is ONE of it - the page-scoped copy is gone, not left "
   "standing beside the shared one (v10.60: a consolidation that leaves "
   "copies behind is not a consolidation)")

# ===========================================================================
print("\nB. it is built FROM the chart, not beside it")
# ===========================================================================
TOT = fn_flat("updateSalesChart")
CHAN = fn_flat("updateChannelChart")
ok("renderSalesChartGrid(weeks, datasets, measure," in TOT,
   "B1  /!\\ the Total chart hands it the very datasets it just drew")
ok("renderSalesChartGrid(weeks, datasets, measure, 'Channel')" in CHAN,
   "B2  ...and By Channel hands it its own")
ok(js.count("function renderSalesChartGrid") == 1,
   "B3  /!\\ ONE grid renderer - two would be two answers to 'what is on the "
   "chart'")
ok(TOT.index("renderSalesChartGrid") > TOT.index("new Chart(ctx"),
   "B4  /!\\ drawn AFTER the chart, so a throw in Chart.js cannot leave the "
   "table describing something that was never rendered")
GRID  = fn_flat("chartGridRender")
ADAPT = fn_flat("renderSalesChartGrid")
ok("salesData" not in GRID and "inRange" not in GRID,
   "B5  /!\\ it never touches the rows - re-deriving the filters here is how "
   "a table and the chart above it come to disagree (hard rule #1)")
ok("salesFmtVal(" in ADAPT and "salesBucketLabel(" in ADAPT,
   "B6  and it formats through the page's own helpers")

# v12.158 - /!\ ONE RENDERER OVER FIVE HOSTS. Units Sold had this to itself
# for two months; a second copy for the four P&L charts would be hard rule #1
# in its exact shape, so the assertions that pinned it to one page now pin
# that it is shared and that nothing re-spells it.
ok(js.count("function chartGridRender") == 1,
   "B7  /!\\ ONE shared grid renderer, not one per page")
ok("salesFmtVal" not in GRID and "salesBucketLabel" not in GRID
   and "salesPeriodLabel" not in GRID and "measure" not in GRID,
   "B8  /!\\ ...and it knows nothing about Units Sold - the formatter, the "
   "bucket labels, the period and the measure all arrive from the caller")
for _h in ("pnl", "spnl", "wmpnl", "chpnl"):
    ok(("gridHost: '%s'" % _h) in js,
       "B9  the %s chart declares the grid, the way periodHost is declared" % _h)
    ok(('id="%s-grid"' % _h) in s,
       "B9b ...and has a slot for it inside its own chart panel")
    # /!\ THE SLOT IS INSIDE THE CHART PANEL, so it hides with the chart with
    # no second show/hide to keep in step (the v11.26 shape).
    _p = s.index('id="%s-chart-panel"' % _h)
    _g = s.index('id="%s-grid"' % _h)
    ok(_p < _g < s.index('id="%s-chart-panel"' % _h) + 4000,
       "B9c ...inside it, so it cannot be left on screen under a hidden chart")
ok(js.count("dataGrid: cfg.gridHost ?") == 1,
   "B10 /!\\ declared ONCE in the shared chart renderer, so a fifth P&L chart "
   "cannot get the table on a different spelling")

# /!\ THE TABLE IS A PLUGIN, NOT A CALL AFTER THE RENDER. Hiding a series
# from the HTML legend calls chart.update() and nothing else, so a table
# built once beside `new Chart` would keep a row for a line that is no longer
# drawn - the v11.69 defect, where a narrowed legend left the overlay
# describing a population that was not on screen.
PLUG = js[js.index("const CHART_DATA_GRID = {"):js.index("const CHART_HTML_LEGEND = {")]
ok("afterUpdate(chart, args, opts)" in PLUG,
   "B11 /!\\ the table follows every chart update, the legend included")
ok("chart.isDatasetVisible(j)" in PLUG and "vis[j]" in PLUG,
   "B12 /!\\ ...and a series hidden from the legend leaves the table with it")
ok("chart.$gridSig === sig" in PLUG,
   "B13 ...but it rebuilds only when the picture changes, so a resize does "
   "not throw away the scroll position mid-read")
ok("CHART_DATA_GRID]" in js,
   "B14 and it is registered on the shared chart renderer")

# ===========================================================================
print("\nC. the grid itself")
# ===========================================================================
C = run_node(os.path.join(SP, "_v1238_c.js"),
             fn_flat("chartGridSeries") + "\n" + fn_flat("salesFmtVal") + "\n"
             + fn_flat("esc2") + "\n"
             + fn_flat("salesMeasureUnit") + "\n" + fn_flat("salesBucketLabel") + r"""
let _chartGrid = {};
const SEEN = {};
const STORE = {};
globalThis.localStorage = { getItem: k => (k in STORE ? STORE[k] : null),
                            setItem: (k, v) => { STORE[k] = String(v); } };
function salesChartGrain() { return 'month'; }
function salesPeriodLabel() { return 'Last 12 months'; }
globalThis.document = { getElementById: (id) => (SEEN[id] = SEEN[id] || {
  style: {}, set innerHTML(v) { this._html = v; }, get innerHTML() { return this._html; },
  set textContent(v) { this._t = v; }, get textContent() { return this._t; },
}) };
""" + fn_flat("chartGridOn") + fn_flat("chartGridApply") + fn_flat("chartGridClear")
     + fn_flat("salesBucketUnit") + fn_flat("chartGridRender")
     + fn_flat("renderSalesChartGrid") + r"""
const buckets = ['2026-09', '2026-10', '2026-11'];
renderSalesChartGrid(buckets, [
  { label: 'Blends', data: [1, 0, 3], borderColor: '#111' },   // a zero bucket
  { label: 'Toys',   data: [40, 50, 60], borderColor: '#222' },
  { label: 'Goal',   data: [99, 99, 99], _isGoal: true },
], 'revenue', 'Category');
const g = _chartGrid['sales'];
const out = {
  order: g.rows.map(r => r.label),
  totals: g.rows.map(r => r.total),
  colTotals: g.colTotals,
  grand: g.grand,
  title: g.title,
  sub: g.sub,
  canTotal: g.canTotal,
  unitCol: g.unitCol,
  hasDollar: SEEN['sales-grid'].innerHTML.includes('$150'),
  dashForZero: SEEN['sales-grid'].innerHTML.includes('—'),
  totalHead: g.totalHead,
};
// /!\ A PERCENTAGE DOES NOT SUM. The P&L charts can plot one and Units Sold
// never could, so the Total it would have printed is a GAP with its reason.
chartGridRender('pct', {
  buckets, datasets: [{ label: 'Contribution %', data: [40, 50, 60] }],
  what: 'Metric', bucketNoun: 'months',
  unitOf: () => ({ unit: '%', isPct: true }), fmtOf: () => v => v + '%',
});
out.pctTotal = _chartGrid['pct'].canTotal;
out.pctNote  = _chartGrid['pct'].note;
out.pctGrand = _chartGrid['pct'].grand;
out.pctRow   = _chartGrid['pct'].rows[0].total;
// ...and a ROAS multiple does not either.
chartGridRender('roas', {
  buckets, datasets: [{ label: 'ROAS', data: [2, 3, 4] }],
  what: 'Metric', bucketNoun: 'months',
  unitOf: () => ({ unit: 'x', isPct: false }), fmtOf: () => v => v + 'x',
});
out.roasTotal = _chartGrid['roas'].canTotal;
// ...and two metrics in two units have no common total either.
chartGridRender('mix', {
  buckets, what: 'Metric', bucketNoun: 'months',
  datasets: [{ label: 'Net Sales', data: [1, 2, 3], $u: '$' },
             { label: 'Net Units', data: [4, 5, 6], $u: '#' }],
  unitOf: d => ({ unit: d.$u, isPct: false }), fmtOf: () => v => String(v),
});
out.mixTotal   = _chartGrid['mix'].canTotal;
out.mixNote    = _chartGrid['mix'].note;
out.mixUnitCol = _chartGrid['mix'].unitCol;
out.mixOrder   = _chartGrid['mix'].rows.map(r => r.label);
// ...but two metrics in ONE unit do, and the Total says how many it is over.
chartGridRender('two', {
  buckets, what: 'Metric', bucketNoun: 'months',
  datasets: [{ label: 'Net Sales', data: [10, 10, 10], $u: '$' },
             { label: 'Fees', data: [1, 1, 1], $u: '$' },
             { label: 'Margin', data: [50, 50, 50], $p: 1 }],
  unitOf: d => ({ unit: d.$p ? '%' : '$', isPct: !!d.$p }),
  fmtOf: () => v => String(v),
});
out.twoTotal   = _chartGrid['two'].canTotal;
out.twoGrand   = _chartGrid['two'].grand;
out.twoColTot  = _chartGrid['two'].colTotals;
out.twoNote    = _chartGrid['two'].note;
// a null bucket stays a gap, and a {x,y} point is unwrapped
chartGridRender('gap', {
  buckets, what: 'Metric', bucketNoun: 'months',
  datasets: [{ label: 'Spend', data: [10, null, { y: 30 }] }],
  unitOf: () => ({ unit: '$', isPct: false }), fmtOf: () => v => String(v),
});
out.gapRow = _chartGrid['gap'].rows[0].data;
// an empty window clears the slot rather than drawing an empty table
renderSalesChartGrid([], [{ label: 'x', data: [] }], 'units', 'Product');
out.emptyHides = SEEN['sales-grid'].innerHTML ? 'block' : 'none';
out.emptyGrid  = _chartGrid['sales'];
console.log(JSON.stringify(out));
""")
eq("C1  /!\\ biggest band first, which is the order the stacked chart draws "
   "them in - reading the table against the chart should not need a search",
   C["order"], ["Toys", "Blends"])
eq("C2  each band's own total", C["totals"], [150, 4])
eq("C3  and each bucket's", C["colTotals"], [41, 50, 63])
eq("C4  the grand total is the sum of both ways round", C["grand"], 154)
ok("$154" in C["sub"], "C5  the sub-line carries the measure's format", C["sub"])
ok("our revenue" in C["sub"], "C6  ...and names the basis", C["sub"])
ok("Category" in C["title"] and "2 " in C["title"] and "3 months" in C["title"],
   "C7  the title says what the bands are and how many buckets", C["title"])
ok(C["hasDollar"], "C8  a dollar measure renders as dollars")
ok(C["dashForZero"], "C9  /!\\ a zero bucket renders as a dash, not a 0 - the "
   "band drew nothing there")
eq("C10 /!\\ an empty window CLEARS the slot rather than drawing an empty "
   "table (the v10.19 rule)", C["emptyHides"], "none")
eq("C11 ...and clears the grid, so a stale CSV cannot be exported from it",
   C["emptyGrid"], None)
eq("C12 Units Sold's Total column keeps its name", C["totalHead"], "Total_Our_Revenue_USD")
eq("C13 ...and one unit needs no Unit column", C["unitCol"], False)

# v12.158 - the three shapes a P&L chart can draw that Units Sold never could.
eq("C14 /!\\ a PERCENTAGE has no Total - summing one is a figure nobody can "
   "use and every reader would take for one", C["pctTotal"], False)
eq("C14b ...on the row as well as the foot", C["pctRow"], None)
ok("no total" in C["pctNote"], "C15 ...and the table says why", C["pctNote"])
eq("C16 ...with no grand total invented behind it", C["pctGrand"], None)
eq("C17 /!\\ nor does a ROAS multiple", C["roasTotal"], False)
eq("C18 /!\\ nor do two metrics in two units", C["mixTotal"], False)
ok("different units" in C["mixNote"], "C19 ...naming THAT reason, not the "
   "other one", C["mixNote"])
eq("C20 ...and the unit rides in its own column instead", C["mixUnitCol"], True)
eq("C21 /!\\ with no common total there is no size to sort by, so the chart's "
   "own order is kept rather than invented - which is the registry's order, "
   "and the legend's (v12.153)", C["mixOrder"], ["Net Sales", "Net Units"])
eq("C22 two metrics in ONE unit do total", C["twoTotal"], True)
eq("C23 ...over the summable rows only", C["twoGrand"], 33)
eq("C24 ...bucket by bucket", C["twoColTot"], [11, 11, 11])
ok("2 of 3" in C["twoNote"], "C25 /!\\ ...and it says so, because a total "
   "that silently drops a row is a total nobody can check", C["twoNote"])
eq("C26 /!\\ a null bucket is a GAP, and a {x,y} point is not a number",
   C["gapRow"], [10, None, 30])

# ===========================================================================
print("\nD. the export is what is on screen")
# ===========================================================================
CSV = fn_flat("downloadChartGridCSV")
ok("const g = chartGridOf(host);" in CSV,
   "D1  /!\\ written from the grid that was LAST RENDERED, not re-derived - "
   "there is no window in which the file and the table can disagree")
ok("if (!g) { alert(" in CSV,
   "D2  ...and refuses rather than downloading an empty file")
ok("Our_Revenue_USD" in ADAPT and "'Units'" in ADAPT,
   "D3  the header names the measure, as v12.35's export does")
# v12.158 - /!\ THIS WAS THE ELEVENTH HAND-ROLLED CSV ANCHOR. Its own
# escaper, its own Blob and NO BOM - so a product title carrying anything but
# ASCII arrived mangled in Excel (the v12.87 rule) on the one page that has
# had this table since v12.38.
ok("exportSimpleCsv({" in CSV,
   "D4  /!\\ through the ONE writer, which is what carries the BOM")
for _bad in ("promptCsvName(", "createObjectURL", "new Blob(", "replace(/\"/g"):
    ok(_bad not in CSV,
       "D4b /!\\ and it spells none of the writer's job itself: %r" % _bad)
ok("g.labels" in CSV,
   "D5  and the column headers are the chart's own bucket labels")
ok("downloadChartGridCSV('${esc(host)}')" in js
   and js.count("function downloadChartGridCSV") == 1,
   "D6  one button, one function, over every host")
ok("function downloadSalesGridCSV" not in js,
   "D6b /!\\ and the page-scoped copy is gone, not left beside it")
# /!\ THE UNIT COLUMN IS IN THE FILE WHEREVER IT IS ON SCREEN. The screen is
# self-describing because each row is formatted in its own unit; a CSV
# carries raw numbers and would otherwise put 48.3 beside 57042.
ok("g.unitCol ? ['Unit'] : []" in CSV and "g.unitCol ? [r.unit" in CSV,
   "D7  /!\\ head and body agree about whether the Unit column is there")
ok("g.canTotal ? [g.totalHead] : []" in CSV,
   "D8  ...and a total that does not exist is not a column of blanks")
ok("g.note" in CSV,
   "D9  the context line carries the reason there is no total")

# ===========================================================================
print("\nE. the panel")
# ===========================================================================
ok(s.index('id="sales-grid"') > s.index('id="salesDrillPanel"'),
   "E1  below the graph, which is where he asked for it")
ok('class="ds"' in GRID,
   "E2  /!\\ built from the app's own panel pattern, not a tenth look "
   "(hard rule #1 - v12.28 shipped an invented class and rendered as bare "
   "text)")
ok(s.count('id="salesGridPanel"') == 0,
   "E2b /!\\ and the hand-written panel is gone - one markup, five hosts")
CLOSE = fn_flat("closeSalesDrill")
ok("chartGridClear('sales')" in CLOSE,
   "E3  it closes with the chart, because it IS the chart's numbers")
TOG = fn_flat("chartGridToggle")
ok("localStorage.setItem('chartGridOn:' + host" in TOG,
   "E4  hiding it persists, like every other display preference here")
ON = fn_flat("chartGridOn")
ok("host === 'sales'" in ON,
   "E5  /!\\ ...and Units Sold still defaults ON, because it is what he asked "
   "for and it has been open since v12.38")
# v12.158 - /!\ AND THE FOUR P&L CHARTS DEFAULT CLOSED. A table nobody asked
# for under every P&L chart in the app is a page changed for everyone, where
# the ask was for one to be AVAILABLE. The button is drawn either way, so the
# affordance is not hidden behind the state (RULES.md #10).
ok("v === null ? (host === 'sales')" in ON,
   "E6  /!\\ ...and every other host defaults closed")
APPLY = fn_flat("chartGridApply")
ok("-grid-toggle" in GRID and "chartGridToggle('${esc(host)}')" in GRID,
   "E7  /!\\ the toggle is drawn whether it is open or shut, so the table is "
   "reachable without having to know it is there")
ok("Show table" in APPLY and "Hide table" in APPLY,
   "E7b ...and it says which way it will go, in one place for both")
# /!\ THE GATE IS READ, NOT CLEARED AT NINE SITES. Every "nothing to draw"
# path hides the chart panel; clearing the state at each is how one gets
# missed and the CSV writes a chart nobody is looking at (the v12.138 rule).
OF = fn_flat("chartGridOf")
ok("gate.style.display === 'none'" in OF,
   "E8  /!\\ a chart that is off screen is not a table")
ok("gateId: cfg.gridHost + '-chart-panel'" in js
   and "gateId: 'salesDrillPanel'" in js,
   "E9  ...and every host names the element that gates it")
ok(js.count("function chartGridApply") == 1 and "function salesGridApply" not in js,
   "E10 one toggle applier, not one per page")

print("\n" + "-" * 70)
print("  %d passed, %d failed" % (passed, failed))
print("-" * 70)
sys.exit(1 if failed else 0)
