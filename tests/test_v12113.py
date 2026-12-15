#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.113 - the Units Sold page export carries the chart table and the chart.

Jason, 2026-12-08: "when i do an export of this page it doesn't export the
weekly table or the cart image"

/!\ THE TOP-BAR BUTTON WROTE ONE OF THE THREE THINGS ON THE PAGE. The product
table went to disk; the chart's own numbers - the table v12.38 added, the one
his screenshot is open on - and the chart itself did not. The weekly table
had an export of its own two cards down, which is why this was never nothing:
it was unreachable from the button he pressed.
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
        print(r.stdout[-2500:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


print("\n" + "=" * 70)
print("  v12.113  the page export carries the chart")
print("=" * 70)

# ===========================================================================
print("\nA. /!\\ ONE ExcelJS LOADER, NOT FOUR")
# ===========================================================================
# Three copies of the same lazy load stood in this file - costingWriteXlsx,
# pnlGrowthExportXlsx and downloadInventoryXlsx - each with its own CDN
# string and its own failure sentence. The Units Sold workbook would have
# been a fourth, which is hard rule #1 in its exact shape.
eq("A1  /!\\ the CDN url is spelled ONCE", js.count("exceljs.min.js"), 1)
eq("A1b the url is a declared const", js.count("const EXCELJS_CDN ="), 1)
eq("A2  getExcelJS: one declaration + four callers", js.count("getExcelJS("), 5)
for site in ("costingWriteXlsx", "pnlGrowthExportXlsx", "downloadInventoryXlsx", "exportWriteXlsx"):
    body = fn_flat(site)
    ok("getExcelJS(" in body, "A3  %s goes through the loader" % site)
    ok("document.createElement('script')" not in body,
       "A3b %s carries no copy of the load" % site)
eq("A4  /!\\ nobody tests window.ExcelJS by hand any more",
   len(re.findall(r"if \(!window\.ExcelJS\) \{", js)), 0)
eq("A5  one failure sentence", js.count("const EXCELJS_FAIL ="), 1)
# /!\ AND THE WAITING MESSAGE STAYS THE CALLER'S. Each of the three reports
# progress on the surface its operator is looking at, so the note is passed
# in rather than decided inside the loader.
ok("getExcelJS(m => note(m," in fn_flat("downloadInventoryXlsx"),
   "A6  /!\\ Inventory still reports the wait on its own count line")
ok("_xlBtn.textContent = m || _xlLbl" in fn_flat("pnlGrowthExportXlsx"),
   "A6b /!\\ the Growth Model still reports it on its own button")
ok("if (!await getExcelJS()) return;" in fn_flat("costingWriteXlsx"),
   "A6c the Costing dialog has no note, and passes none")

A = run_node(os.path.join(SP, "_v12113_a.js"), fn_flat("getExcelJS") + r"""
const EXCELJS_CDN = 'x://exceljs';
const EXCELJS_LOADING = 'loading';
const EXCELJS_FAIL = 'fail';
const log = [];
let made = null;
global.alert = m => log.push('alert:' + m);
global.window = {};
global.document = {
  createElement: () => (made = { set src(v) { this._src = v; }, get src() { return this._src; } }),
  head: { appendChild: el => { if (global.__OK) { window.ExcelJS = {}; el.onload(); } else el.onerror(); } },
};
(async () => {
  const out = {};
  global.__OK = true;
  out.loads = await getExcelJS(m => log.push('note:' + m));
  out.afterLoad = log.slice();
  out.cached = await getExcelJS(m => log.push('note:' + m));   // already there: no note at all
  out.afterCached = log.slice();
  window.ExcelJS = undefined; global.__OK = false; log.length = 0;
  out.fails = await getExcelJS(m => log.push('note:' + m));
  out.afterFail = log.slice();
  out.noNote = await getExcelJS();        // a caller with no surface to write to
  console.log(JSON.stringify(out));
})();
""")
eq("A7  a load that lands answers true", A["loads"], True)
eq("A7b it says what it is waiting for, then clears",
   A["afterLoad"], ["note:loading", "note:"])
eq("A8  /!\\ ExcelJS already in hand says NOTHING and answers true",
   [A["cached"], A["afterCached"]], [True, ["note:loading", "note:"]])
eq("A9  a refusal answers FALSE rather than throwing", A["fails"], False)
eq("A9b it clears the note and names itself", A["afterFail"], ["note:loading", "note:", "alert:fail"])
eq("A10 a caller with no note is not an error", A["noNote"], False)

# ===========================================================================
print("\nB. /!\\ THE DIALOG CANNOT OFFER A SECTION THE FILE HAS NOT GOT")
# ===========================================================================
# The v12.87 rule. With the chart closed there is no `_salesGrid` and no
# canvas, so neither the table nor the picture is a tick that writes nothing.
B = run_node(os.path.join(SP, "_v12113_b.js"), r"""
const SALES_EXPORT_SUMMARY_LABEL = 'Summary';   // v12.114
const SALES_EXPORT_PRODUCTS_LABEL = 'Product table';
const SALES_EXPORT_IMAGE_LABEL = 'Chart image';
let _salesSub = null;                           // v12.114 - no chart drawn here
let _chartGrid = {};
function chartGridOf(h) { return _chartGrid[h] || null; }
let CHART = null;
function salesLiveChart() { return CHART; }
""" + fn_flat("salesBucketUnit") + fn_flat("salesGridSecLabel") + fn_flat("salesExportPicks") + r"""
const out = {};
const keys = () => salesExportPicks().map(p => p.key);
out.bare = keys();
_chartGrid['sales'] = { what: 'Channel', buckets: [1, 2, 3], bucketNoun: 'weeks',
  labels: ['1', '2', '3'], rows: [{ label: 'a' }] };
out.withGrid = keys();
out.gridLabel = salesGridSecLabel();
// v12.114 - the unit comes off the KEYS now, not off the period control.
_chartGrid['sales'] = { what: 'Channel', buckets: ['2026-10', '2026-11', '2026-12'],
  bucketNoun: 'months', labels: ['Oct 26', 'Nov 26', 'Dec 26'], rows: [{ label: 'a' }] };
out.monthLabel = salesGridSecLabel();
_chartGrid['sales'] = { what: 'Channel', buckets: [1, 2, 3], bucketNoun: 'weeks',
  labels: ['1', '2', '3'], rows: [{ label: 'a' }] };
CHART = { canvas: {} };
out.withChart = keys();
out.imgIsXlsxOnly = salesExportPicks().filter(p => p.xlsxOnly).map(p => p.key);
_chartGrid['sales'] = { what: 'Channel', buckets: [1], bucketNoun: 'weeks',
  labels: ['1'], rows: [] };
out.emptyGrid = keys();
_chartGrid['sales'] = null;
out.chartOnly = keys();
out.labels = salesExportPicks().map(p => p.label);
console.log(JSON.stringify(out));
""")
eq("B1  /!\\ nothing open: the product table and nothing else", B["bare"], ["products"])
eq("B2  the chart table appears with the grid", B["withGrid"], ["products", "chart"])
eq("B2b it is named the way the panel names it", B["gridLabel"], "Channel \u00d7 3 weeks")
eq("B2c a monthly chart says months", B["monthLabel"], "Channel \u00d7 3 months")
eq("B3  the picture appears with the canvas", B["withChart"], ["products", "chart", "image"])
eq("B3b /!\\ and ONLY the picture is marked Excel-only", B["imgIsXlsxOnly"], ["image"])
eq("B4  /!\\ a grid with no series is NOT a section", B["emptyGrid"], ["products", "image"])
eq("B5  the chart can be open with the table hidden", B["chartOnly"], ["products", "image"])
eq("B6  the labels are the declared ones", B["labels"], ["Product table", "Chart image"])

# ===========================================================================
print("\nC. ONE MODEL, TWO WRITERS")
# ===========================================================================
# The costing exporter's shape (v12.87), so the workbook cannot carry a
# figure the CSV has not got. Neither writer derives anything.
CORE = r"""
const SALES_EXPORT_SUMMARY_LABEL = 'Summary';   // v12.114
const SALES_EXPORT_PRODUCTS_LABEL = 'Product table';
const SALES_EXPORT_IMAGE_LABEL = 'Chart image';
// v12.114 - the summary has its own suite; here it stands in, so these
// assertions keep testing the two sections they were written for.
let SUMMARY_SEC = null;
function salesSummarySection() { return SUMMARY_SEC; }
let MEASURE = 'units';
let HIDE_BUNDLES = false;
let CHART = null;
let _chartGrid = {};
function chartGridOf(h) { return _chartGrid[h] || null; }
let salesVisibleRows = [];
let topProductFilterId = null;
let salesData = {};
let allProducts = [
  { master_id: 'SP-1', brand: 'Meowijuana', title: 'Bubbles, 5 Oz', short_name: 'Bubbles', asin: 'B1', sp_sku: 'CF1', is_bundle: false },
  { master_id: 'SP-2', brand: 'Kitty Ka-Zoom', title: 'Zoom, big', short_name: '', asin: '', sp_sku: 'KK2', is_bundle: true },
];
function salesLiveChart() { return CHART; }
function salesChartGrain() { return 'week'; }
function salesChartMeasure() { return MEASURE; }
function salesPeriodLabel() { return 'Last 90d'; }
function salesBucketLabel(b) { return b; }
function salesCatRow(p) { return { category: 'Cat Toys', subcategory: 'Bubbles' }; }
function getSalesPeriodDates() { return { from: 'a', to: 'b' }; }
function sumUnits(rows, f, t, c, m) { return m === 'revenue' ? 12.5 : 9824; }
function exportChartPng() { return PNG; }
function salesChartPng() { return PNG; }
let PNG = null;
let FILES = [];
global.document = {
  getElementById: () => ({ checked: HIDE_BUNDLES }),
  createElement: () => ({ click() { FILES.push({ name: this.download, body: this.href }); } }),
  body: { appendChild() {}, removeChild() {} },
};
global.Blob = function (parts) { this._t = parts.join(''); };
global.URL = { createObjectURL: b => b._t, revokeObjectURL() {} };
global.setTimeout = () => {};
function promptCsvName(d) { return d; }
""" + fn_flat("csvEsc") + fn_flat("salesBucketUnit") + fn_flat("salesGridSecLabel") \
    + fn_flat("salesExportModel") + fn_flat("exportPickedSecs") + fn_flat("exportWriteCsv")

C = run_node(os.path.join(SP, "_v12113_c.js"), CORE + r"""
const out = {};
_chartGrid['sales'] = { what: 'Channel', buckets: ['11/23/26', '11/30/26'],
  bucketNoun: 'weeks', labels: ['11/23/26', '11/30/26'],
  rows: [{ label: 'Shopify DTC', data: [165, 4], total: 169 },
         { label: 'Amazon US',   data: [35, 38],  total: 73 }],
  colTotals: [200, 42], grand: 242 };
let m = salesExportModel('all');
out.keys = m.sections.map(s => s.key);
out.sheets = m.sections.map(s => s.sheet);
out.headProducts = m.sections[0].head;
out.headChart = m.sections[1].head;
out.rowsProducts = m.sections[0].rows;
out.rowsChart = m.sections[1].rows;
out.name = m.name;
out.title = m.title;

// /!\ THE MEASURE TRAVELS WITH THE ROWS (v12.35). Both headers move with it.
MEASURE = 'revenue';
m = salesExportModel('all');
out.revHeadProducts = m.sections[0].head.slice(-2);
out.revHeadChart = m.sections[1].head[1];
out.revName = m.name;
MEASURE = 'units';

// the bundle toggle and the chip filter still scope "Everything"
HIDE_BUNDLES = true;
out.hiddenBundles = salesExportModel('all').sections[0].rows.map(r => r[0]);
HIDE_BUNDLES = false;
topProductFilterId = 'SP-2';
out.chipped = salesExportModel('all').sections[0].rows.map(r => r[0]);
topProductFilterId = null;

// filtered reads the rows the table is showing, not the catalogue
salesVisibleRows = [{ p: allProducts[0], periodUnits: 7, alltimeUnits: 8 }];
const f = salesExportModel('filtered');
out.filtered = f.sections[0].rows;
out.filteredName = f.name;
salesVisibleRows = [];

// ---- the writer
FILES = [];
m = salesExportModel('all');
exportWriteCsv(m, null);
exportWriteCsv(m, ['products']);
exportWriteCsv(m, ['chart']);
out.beforeEmpty = FILES.length;
exportWriteCsv(m, []);
out.afterEmpty = FILES.length;
out.files = FILES.map(f => f.name);
out.both = FILES[0].body;
out.productsOnly = FILES[1].body;
out.chartOnly = FILES[2].body;
out.bom = FILES[0].body.charCodeAt(0);

// an image pick on its own writes no csv at all
FILES = [];
exportWriteCsv(m, ['image']);
out.imageAlone = FILES.length;

// /!\ ESCAPING IS csvEsc's, not a second escaper
allProducts = [{ master_id: 'SP-3', brand: 'A, Inc', title: 'He said "hi"', short_name: '', asin: '', sp_sku: '', is_bundle: false }];
FILES = [];
exportWriteCsv(salesExportModel('all'), ['products']);
out.escaped = FILES[0].body.split('\n')[1];
console.log(JSON.stringify(out));
""")
eq("C1  two sections when the chart is open", C["keys"], ["products", "chart"])
eq("C1b each names its own sheet", C["sheets"], ["Products", "Chart data"])
eq("C2  the product header is the one v12.37 wrote", C["headProducts"],
   ["Master_ID", "Brand", "Category", "Subcategory", "Title", "Short_Name", "ASIN", "SP_SKU",
    "Units_Last_90d", "Units_All_Time"])
eq("C2b the chart header is the grid's own buckets", C["headChart"],
   ["Channel", "Total_Units", "11/23/26", "11/30/26"])
eq("C3  the product rows carry the category pair", C["rowsProducts"][0],
   ["SP-1", "Meowijuana", "Cat Toys", "Bubbles", "Bubbles, 5 Oz", "Bubbles", "B1", "CF1", 9824, 9824])
eq("C4  /!\\ the chart rows end on the grid's OWN total row", C["rowsChart"][-1],
   ["Total", 242, 200, 42])
eq("C4b and every series is a row above it", [r[0] for r in C["rowsChart"]],
   ["Shopify DTC", "Amazon US", "Total"])
eq("C5  /!\\ a dollar figure cannot ship under a units header (v12.35)",
   C["revHeadProducts"], ["Our_Revenue_USD_Last_90d", "Our_Revenue_USD_All_Time"])
eq("C5b the chart table moves with it", C["revHeadChart"], "Total_Our_Revenue_USD")
ok(C["revName"].startswith("smarterpaw-our-revenue-"), "C5c and so does the filename", C["revName"])
ok(C["name"].startswith("smarterpaw-units-sold-"), "C6  the units filename is unchanged", C["name"])
ok(C["filteredName"].startswith("smarterpaw-units-sold-filtered-"),
   "C6b a filtered file says so", C["filteredName"])
eq("C7  Hide bundles still scopes Everything (v7.52)", C["hiddenBundles"], ["SP-1"])
eq("C7b the Top-product chip still scopes it (v7.22)", C["chipped"], ["SP-2"])
eq("C8  filtered writes the rows the table is showing",
   C["filtered"], [["SP-1", "Meowijuana", "Cat Toys", "Bubbles", "Bubbles, 5 Oz", "Bubbles", "B1", "CF1", 7, 8]])
# /!\ ONE SECTION WRITES THE FILE IT ALWAYS WROTE - no banner, no blank line.
eq("C9  /!\\ one section carries NO banner and no blank line",
   C["productsOnly"].split("\n")[0],
   "\ufeffMaster_ID,Brand,Category,Subcategory,Title,Short_Name,ASIN,SP_SKU,Units_Last_90d,Units_All_Time")
ok("# " not in C["productsOnly"], "C9b nor a comment anywhere in it")
eq("C10 /!\\ the BOM leads the file (the v12.87 fix)", C["bom"], 0xFEFF)
ok(C["both"].startswith("\ufeff# Product table\n"), "C11 two sections: each under its own name")
ok("\n\n# Channel \u00d7 2 weeks\n" in C["both"], "C11b and parted by one blank line")
ok(C["both"].rstrip().endswith("Total,242,200,42"), "C11c the chart table is really in the file")
eq("C12 a chart-only pick writes the chart table alone",
   C["chartOnly"].split("\n")[0], "\ufeffChannel,Total_Units,11/23/26,11/30/26")
eq("C13 three picks, three files", len(C["files"]), 3)
eq("C13b /!\\ nothing picked writes NOTHING", [C["beforeEmpty"], C["afterEmpty"]], [3, 3])
eq("C14 /!\\ the picture alone is not a csv", C["imageAlone"], 0)
eq("C15 the escaping is csvEsc's", C["escaped"], '''SP-3,"A, Inc",Cat Toys,Bubbles,"He said ""hi""",,,,9824,9824''')

# ===========================================================================
print("\nD. /!\\ THE PICTURE IS THE CANVAS REDRAWN ON ITS OWN SURFACE")
# ===========================================================================
# A Chart.js canvas is transparent, so a PNG lifted straight off it arrives
# in a workbook as this theme's ink on whatever happens to be behind it.
D = run_node(os.path.join(SP, "_v12113_d.js"), r"""
let CHART = null;
function salesLiveChart() { return CHART; }
let SURFACE = '#141a0e';
const calls = [];
global.getComputedStyle = () => ({ getPropertyValue: k => (k === '--surface' ? SURFACE + ' ' : '') });
global.document = {
  documentElement: {},
  createElement: () => ({
    width: 0, height: 0,
    getContext() { const c = this; return {
      set fillStyle(v) { calls.push('fill:' + v); },
      fillRect: (x, y, w, h) => calls.push('rect:' + [x, y, w, h].join(',')),
      drawImage: (src) => calls.push('draw:' + src.width + 'x' + src.height),
    }; },
    toDataURL: () => 'data:image/png;base64,QUJD',
  }),
};
""" + fn_flat("exportChartPng") + r"""
const out = {};
out.noChart = exportChartPng(CHART);
CHART = { canvas: null };
out.noCanvas = exportChartPng(CHART);
CHART = { canvas: { width: 0, height: 0 } };
out.unsized = exportChartPng(CHART);
CHART = { canvas: { width: 800, height: 300, clientWidth: 400, clientHeight: 150 } };
calls.length = 0;
out.png = exportChartPng(CHART);
out.calls = calls.slice();
SURFACE = '';
calls.length = 0;
exportChartPng(CHART);
out.noVar = calls[0];
console.log(JSON.stringify(out));
""")
eq("D1  no chart, no picture", D["noChart"], None)
eq("D1b no canvas, no picture", D["noCanvas"], None)
eq("D2  /!\\ a canvas with no size is a GAP, not a blank image", D["unsized"], None)
eq("D3  /!\\ the surface is painted FIRST, over the whole canvas, then the chart",
   D["calls"], ["fill:#141a0e", "rect:0,0,800,300", "draw:800x300"])
eq("D4  /!\\ the fill is `--surface`, read off the page",
   D["calls"][0], "fill:#141a0e")
eq("D4b with no such variable it still paints rather than going transparent",
   D["noVar"], "fill:#ffffff")
eq("D5  the backing store keeps its retina size", [D["png"]["w"], D["png"]["h"]], [800, 300])
eq("D5b /!\\ but it goes into the sheet at the size it was drawn on screen",
   [D["png"]["cw"], D["png"]["ch"]], [400, 150])
eq("D6  /!\\ the data: prefix is stripped, because ExcelJS wants the base64",
   D["png"]["b64"], "QUJD")

# ===========================================================================
print("\nE. /!\\ A PICTURE CANNOT GO IN A .csv, AND THE TICK SAYS SO")
# ===========================================================================
# RULES.md #10. A control that comes and goes as the format radio moves makes
# the list jump under the pointer, and a tick left live on a CSV would
# promise a picture the file cannot hold.
dlg = fn_flat("showExportDialog")
eq("E1  the reason is declared ONCE", js.count("const EXPORT_IMG_NEEDS_XLSX ="), 1)
eq("E1b and spelled nowhere else", js.count("EXPORT_IMG_NEEDS_XLSX"), 2)
ok("A CSV file holds text" in js, "E1c it says why rather than just refusing")
ok("c.disabled = !xl;" in dlg, "E2  the tick is disabled, not removed")
ok("lab.title = xl ? '' : EXPORT_IMG_NEEDS_XLSX" in dlg, "E2b carrying the reason")
ok("c.dataset.want" in dlg, "E3  /!\\ it remembers what it was last set to")
# v12.141 - the writers left Units Sold's names for shared ones, because
# every tab that offers the Format chooser needs the same three. Same
# guarantee, re-pointed on to where it lives.
# /!\ AND THE THREE HARDCODED TAB TESTS BECAME A DESCRIPTOR (v12.141).
# "as we did on the units sold page" was reachable only BY BEING that page.
# The guarantees are unchanged and read EXPORT_TABS: Units Sold offers the
# Format chooser because it declares the Excel line, and one test decides
# both so they cannot drift.
TABS = js[js.index('const EXPORT_TABS = {'):]
TABS = TABS[:TABS.index('\n};')]
SALESTAB = TABS[TABS.index('  sales: {'):]
SALESTAB = SALESTAB[:SALESTAB.index('\n  },')]
ok('xlsxTip:' in SALESTAB, "E4  Units Sold gets the Format chooser")
ok('the product table and the chart table' in SALESTAB,
   "E4b with the line that names ITS workbook")
ok("const showFormat = !!T.xlsxTip;" in dlg,
   "E4b2 /!\\ ONE TEST, not a showFormat list beside an xlsxTip ternary - two "
   "that can disagree about whether a tab offers Excel")
ok('Report info sheet' in TABS, "E4c and Inventory's own line is untouched")
ok('salesExportRun(mode, picks, fmt)' in SALESTAB,
   "E5  /!\\ the dialog dispatches straight to the sales writers")
ok("if (T.run) return T.run(" in dlg,
   "E5b through the tab's own dispatch rather than an if/else on its name - "
   "the shape v12.139 deleted from exportCSV one level up")
ok("secPicks.length > 1" in dlg,
   "E6  /!\\ a Sections box with ONE tick in it is not offered")
eq("E6b the picks come from the one builder", TABS.count("salesExportPicks()"), 1)
# v7.36 - the radio state is read while the dialog is still mounted.
i_dis = dlg.index("const dispatch = (mode)")
i_cle = dlg.index("dispatch('all'); cleanup()")
ok(i_dis < i_cle, "E7  the dispatch still reads the dialog before it is removed (v7.36)")

# ===========================================================================
print("\nF. THE WORKBOOK IS THE INVENTORY ONE'S CONVENTIONS")
# ===========================================================================
xw = fn_flat("exportWriteXlsx")
ok("COSTING_XLSX_C" in xw, "F1  the palette is the shared one, not a second look")
ok("costingXlsxCell(" in xw, "F1b and so is the number-or-text cell writer")
ok("state: 'frozen', xSplit: 1, ySplit: 2" in xw, "F2  header and first column frozen")
ok("ws.autoFilter" in xw, "F2b the header row filters")
# /!\ THE BAND IS SET, NOT SET-IF-ABSENT. `cell.fill` answers with a default
# object rather than undefined on a cell nobody has filled.
xw_code = "\n".join(l for l in xw.split("\n") if not l.strip().startswith("//"))
ok("if (!c.fill)" not in xw_code and "if (!cell.fill)" not in xw_code,
   "F3  /!\\ the zebra band is SET, never set-if-absent")
ok("cell.fill" in xw, "F3b and the trap is written down beside it")
ok("wb.addImage({ base64: model.png.b64, extension: 'png' })" in xw,
   "F4  the picture goes in as the base64 the model carries")
ok("ext: { width: model.png.cw, height: model.png.ch }" in xw,
   "F4b at the size it was drawn on screen")
ok("if (!secs.length && !wantImg) return;" in xw,
   "F5  /!\\ nothing picked writes no workbook either")
ok("promptExportName(model.name + '.xlsx', 'xlsx')" in xw,
   "F6  it asks for an .xlsx name, not a .csv one (v9.92)")

# ===========================================================================
print("\nG. THE OLD BUILDER IS GONE, NOT LEFT BESIDE THE NEW ONE")
# ===========================================================================
# Two builders for one file is how a chart table and a product table in the
# same workbook come to disagree about the measure (hard rule #1).
dx = fn_flat("doExportCSV")
ok("return salesExportRun(mode, null, 'csv');" in dx,
   "G1  doExportCSV hands the sales file to the model")
ok("salesHideBundlesExp" not in js,
   "G1b /!\\ and its hand-built row set is GONE from the file")
eq("G2  the product header is spelled once", js.count("'Master_ID', 'Brand', 'Category'"), 1)
eq("G3  one model builder", js.count("function salesExportModel("), 1)
eq("G3b one section picker", js.count("function exportPickedSecs("), 1)
eq("G4  the grid's own CSV still exists, beside the page export",
   js.count("function downloadChartGridCSV("), 1)
# v12.158 - /!\ AND IT IS ONE FUNCTION OVER FIVE HOSTS, not one per page.
eq("G4b /!\\ ...and the page-scoped copy is gone, not left standing beside it",
   js.count("function downloadSalesGridCSV("), 0)
ok("chartGridOf('sales')" in fn_flat("salesExportModel"),
   "G5  /!\\ the chart table is READ, never re-derived (v12.38)")
ok("salesGridSeries" not in fn_flat("salesExportModel"),
   "G5b so a goal line cannot reach the file through it")

# ===========================================================================
print("\nH. THE CHIP AND THE DOC")
# ===========================================================================
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
chip = re.search(r"v(\d+\.\d+) \u00b7 (\d{4}-\d{2}-\d{2})", s)
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(chip is not None, "H1  the version chip is in the markup")
eq("H2  the chip and CLAUDE.md name the same release", chip.group(1), docv.group(1))
ok("## v12.113" in doc, "H3  the release has an entry")
ok("cart image" in doc, "H4  /!\\ and it carries his own words")

print("\n" + "=" * 70)
print("  v12.113:  %d passed, %d failed" % (passed, failed))
print("=" * 70)
sys.exit(1 if failed else 0)
