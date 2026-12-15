#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.114 - the chart's header block, as an export section.

Jason, 2026-12-08: "on the csv export for the units sold give me an option
for a summary which gives this info" - pointing at the block above the
chart: the view, the window, the total, which channels are on, which
products, and what is still incomplete.

/!\ IT IS READ OFF WHAT WAS DRAWN, NEVER RE-DERIVED. `_salesSub` is the
stash of the ONE writer both chart tabs go through, so the file is a COPY of
the header rather than a second derivation of it (the v12.38 rule).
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
print("  v12.114  the header block, as a section")
print("=" * 70)

# ===========================================================================
print("\nA. /!\\ ONE SPELLING OF WHAT IS MISSING")
# ===========================================================================
# The chip wraps the sentence in markup and the summary writes it as text.
# Two spellings is how a file and the screen it was taken from start
# disagreeing about which channels have not reported (rule 3a).
eq("A1  the sentence is built in one function", js.count("function salesCovGapText("), 1)
eq("A1b and the channel list beside it", js.count("function salesCovGapNames("), 1)
eq("A2  the boundary label is built in one function", js.count("function salesCovEndsText("), 1)
chip = fn_flat("salesCovChipHtml")
ok("salesCovGapText(cov)" in chip, "A3  the chip renders that sentence")
ok("incomplete (" not in chip, "A3b and no longer spells it itself")
ok("salesCovGapNames(cov)" in chip, "A3c the link names the same channels")
ok("salesCovEndsText(c)" in js, "A4  the chart's own boundary label goes through it")
eq("A4b and nobody builds it by hand any more",
   js.count("` ends ${salesFmtWk("), 0)
sumfn = fn_flat("salesSummarySection")
ok("salesCovGapText(cov)" in sumfn, "A5  the summary reads the same sentence")
ok("salesCovEndsText(c)" in sumfn, "A5b and the same boundary label")

A = run_node(os.path.join(SP, "_v12114_a.js"),
             fn_flat("salesCovGapNames") + fn_flat("salesCovGapText") + r"""
function salesFmtWk(w) { return w; }
""" + fn_flat("salesCovEndsText") + r"""
const mk = (gap, chans) => ({ weeks: ['w1', 'w2', 'w3'], firstGapWeek: gap, channels: chans });
const A = { label: 'Amazon US', firstGap: 'w3', last: '2026-11-30' };
const B = { label: 'Chewy',     firstGap: 'w2', last: '2026-11-23' };
const C = { label: 'Shopify DTC', firstGap: null, last: '2026-12-07' };
console.log(JSON.stringify({
  none:   salesCovGapText(mk(null, [A, B])),
  nullCov: salesCovGapText(null),
  one:    salesCovGapText(mk('w3', [A, C])),
  two:    salesCovGapText(mk('w2', [A, B, C])),
  names:  salesCovGapNames(mk('w2', [A, B, C])),
  ends:   salesCovEndsText(A),
}));
""")
eq("A6  no gap, no sentence", [A["none"], A["nullCov"]], ["", ""])
eq("A7  /!\\ the singular reads `week`, not `weeks`",
   A["one"], "last 1 week incomplete (Amazon US not reported)")
eq("A7b and the plural counts the buckets at or past the gap",
   A["two"], "last 2 weeks incomplete (Amazon US + Chewy not reported)")
eq("A8  /!\\ a channel that is up to date is NOT named as missing",
   A["names"], "Amazon US + Chewy")
eq("A9  the boundary names the channel and its last week",
   A["ends"], "Amazon US ends 2026-11-30")

# ===========================================================================
print("\nB. /!\\ THE HEADLINE IS STASHED BY THE ONE WRITER")
# ===========================================================================
setsub = fn_flat("salesSetSub")
i_st = setsub.index("_salesSub = {")
i_el = setsub.index("getElementById('salesDrillSub')")
ok(i_st < i_el,
   "B1  /!\\ it is stashed BEFORE the host is looked for, so a headline "
   "computed with the panel closed is still on record")
eq("B2  one declaration of the stash", js.count("let _salesSub = null;"), 1)
eq("B3  /!\\ and one writer of it", js.count("_salesSub = {"), 1)
ok("_salesSub = null;   // v12.114" in fn_flat("closeSalesDrill"),
   "B4  the chart going away takes its headline with it")
eq("B4b the detail list is stripped once, and both readers use that one list",
   setsub.count("const d = (detail"), 1)

B = run_node(os.path.join(SP, "_v12114_b.js"), r"""
let _salesSub = null;
let HOST = null;
global.document = { getElementById: () => HOST };
function salesCovChipHtml() { return ''; }
""" + fn_flat("salesSetSub") + r"""
const out = {};
salesSetSub('33 months · 10,689 units', [' · one', '', null, '  · two  '],
            { firstGapWeek: 'w' }, false);
out.noHost = _salesSub;
HOST = { style: {}, textContent: '', title: '',
         removeAttribute() { this.title = ''; }, insertAdjacentHTML() {} };
salesSetSub('head2', ['a'], null, false);
out.withHost = _salesSub;
out.onScreen = HOST.textContent;
out.tooltip = HOST.title;
console.log(JSON.stringify(out));
""")
eq("B5  /!\\ the headline is recorded with no host at all",
   B["noHost"]["head"], "33 months · 10,689 units")
eq("B5b the notes are stripped of their separator and the blanks dropped",
   B["noHost"]["detail"], ["one", "two"])
eq("B5c and the coverage travels with it", B["noHost"]["cov"], {"firstGapWeek": "w"})
eq("B6  a second paint replaces it", B["withHost"]["head"], "head2")
eq("B6b /!\\ and an absent coverage is recorded as null, not dropped",
   B["withHost"]["cov"], None)
eq("B7  the line on screen is still the head", B["onScreen"], "head2")
eq("B7b and the tooltip is still the detail", B["tooltip"], "a")

# ===========================================================================
print("\nC. /!\\ THE BUCKET UNIT IS READ OFF THE CHART'S OWN KEYS")
# ===========================================================================
# `salesChartGrain()` answers from the PERIOD control; these keys are what
# was actually drawn. v11.97 put this test in `salesCoverage` for exactly
# that reason - it is declared once now instead of spelled in four places.
eq("C1  one declaration", js.count("function salesBucketUnit("), 1)
ok("g.bucketNoun" in fn_flat("salesGridSecLabel"),
   "C2a /!\\ the export section reads the noun the RENDERER resolved, so the "
   "panel and the file cannot name the same chart two different things")
for who in ("salesCoverage", "renderSalesChartGrid", "salesSummarySection"):
    ok("salesBucketUnit(" in fn_flat(who), "C2  %s reads the keys" % who)
eq("C3  /!\\ and nobody asks the period control for a bucket unit any more",
   js.count("salesChartGrain() === 'month' ? 'months' : 'weeks'"), 0)
ok("/^\\d{4}-\\d{2}$/" in fn_flat("salesBucketUnit"),
   "C4  the monthly shape is the one v11.97 declared")
ok("/^\\d{4}-\\d{2}$/" not in fn_flat("salesCoverage"),
   "C4b and salesCoverage no longer carries its own copy")

C = run_node(os.path.join(SP, "_v12114_c.js"), fn_flat("salesBucketUnit") + r"""
console.log(JSON.stringify({
  months: salesBucketUnit(['2026-10', '2026-11']),
  weeks:  salesBucketUnit(['2026-10-05', '2026-10-12']),
  numbers: salesBucketUnit([1, 2, 3]),
  empty:  salesBucketUnit([]),
  nullish: salesBucketUnit(null),
}));
""")
eq("C5  YYYY-MM keys are months", C["months"], "months")
eq("C5b /!\\ YYYY-MM-DD keys are WEEKS - a prefix must not pass for a month",
   C["weeks"], "weeks")
eq("C6  anything else falls back to weeks",
   [C["numbers"], C["empty"], C["nullish"]], ["weeks", "weeks", "weeks"])

# ===========================================================================
print("\nD. THE SUMMARY IS A COPY OF THE HEADER")
# ===========================================================================
D = run_node(os.path.join(SP, "_v12114_d.js"), r"""
const SALES_EXPORT_SUMMARY_LABEL = 'Summary';
const SALES_ROLLUPS = { product: { label: 'Product' }, category: { label: 'Category' } };
let _salesSub = null;
let salesCurrentTab = 'channel';
let salesSelected = new Set();
let salesVisibleRows = [{}, {}, {}];
let allProducts = [
  { master_id: 'SP-1', title: 'Catnip & Honeysuckle Bubbles', short_name: 'Bubbles' },
  { master_id: 'SP-2', title: '', short_name: 'Two-pack' },
];
let ROLLUP = 'category';
let TITLE = 'By category · 1 across 2 products';
let CHARTTYPE = { options: [{ text: 'Area (Combined)' }], selectedIndex: 0 };
function salesChartMeasure() { return MEASURE; }
let MEASURE = 'units';
function salesPeriodLabel() { return 'All time'; }
function salesChartRollup() { return ROLLUP; }
function salesFmtWk(w) { return w; }
global.document = { getElementById: id => (id === 'salesDrillTitle' ? { textContent: TITLE }
                                         : id === 'salesChartType' ? CHARTTYPE : null) };
global.Date = class extends global.Date { toLocaleString() { return 'STAMP'; } };
""" + fn_flat("salesCovGapNames") + fn_flat("salesCovGapText") + fn_flat("salesCovEndsText") \
    + fn_flat("salesBucketUnit") + fn_flat("salesSummarySection") + r"""
const out = {};
out.noChart = salesSummarySection('all');
const months = []; for (let i = 0; i < 33; i++) months.push((2024 + Math.floor(i / 12)) + '-' + String(i % 12 + 1).padStart(2, '0'));
_salesSub = {
  head: '33 months · 10,689 units · All time',
  detail: ['Channels: Amazon US, Shopify DTC, Chewy'],
  cov: { weeks: months, firstGapWeek: months[32], channels: [
    { label: 'Amazon US', firstGap: months[32], last: '2026-11-30' },
    { label: 'Shopify DTC', firstGap: null, last: '2026-12-07' },
    { label: 'Chewy', firstGap: months[32], last: '2026-11-23' },
  ] },
};
const sec = salesSummarySection('all');
out.meta = { key: sec.key, label: sec.label, sheet: sec.sheet, plain: sec.plain,
             head: sec.head, widths: sec.widths.length };
out.rows = sec.rows;
const get = (k) => sec.rows.filter(r => r[0] === k).map(r => r[1]);
out.boundary = get('Boundary');
out.note = get('Note');
out.incomplete = get('Incomplete');

// nothing missing is an ANSWER, not a dropped line
_salesSub.cov.firstGapWeek = null;
out.cleanIncomplete = salesSummarySection('all').rows.filter(r => r[0] === 'Incomplete')[0];
out.cleanBoundary = salesSummarySection('all').rows.filter(r => r[0] === 'Boundary').length;
_salesSub.cov.firstGapWeek = months[32];

// the product list, both ways round
out.noSelection = salesSummarySection('all').rows.filter(r => r[0] === 'Products on the chart')[0][1];
salesSelected = new Set(['SP-1', 'SP-2', 'SP-404']);
out.selection = salesSummarySection('all').rows.filter(r => r[0] === 'Products on the chart')[0][1];

// the controls it copies
MEASURE = 'revenue'; ROLLUP = 'product'; salesCurrentTab = 'total';
const s2 = salesSummarySection('filtered');
const g2 = (k) => s2.rows.filter(r => r[0] === k)[0][1];
out.rev = [g2('Measure'), g2('Rolled up by'), g2('Chart tab'), g2('Row scope'), g2('Chart type')];
console.log(JSON.stringify(out));
""")
eq("D1  /!\\ no chart drawn, no summary", D["noChart"], None)
eq("D2  the section declares itself",
   [D["meta"]["key"], D["meta"]["label"], D["meta"]["sheet"], D["meta"]["plain"]],
   ["summary", "Summary", "Summary", True])
eq("D2b it is a key/value sheet with its own widths",
   [D["meta"]["head"], D["meta"]["widths"]], [["Field", "Value"], 2])
rows = dict((r[0], r[1]) for r in D["rows"])
eq("D3  the view is the string on screen", rows["View"], "By category · 1 across 2 products")
eq("D3b the headline is the one that was written",
   rows["Headline"], "33 months · 10,689 units · All time")
eq("D4  /!\\ the buckets are counted off the keys, and named by their shape",
   rows["Buckets"], "33 months")
eq("D5  the incomplete sentence is the chip's own",
   D["incomplete"], ["last 1 week incomplete (Amazon US + Chewy not reported)"])
eq("D6  /!\\ one boundary per LAGGING channel, and none for the one up to date",
   D["boundary"], ["Amazon US ends 2026-11-30", "Chewy ends 2026-11-23"])
eq("D7  the tooltip's own lines ride as notes",
   D["note"], ["Channels: Amazon US, Shopify DTC, Chewy"])
eq("D8  /!\\ `nothing missing` IS AN ANSWER (RULES.md #11, read the other way)",
   D["cleanIncomplete"],
   ["Incomplete", "nothing missing — every channel on the chart has reported"])
eq("D8b and with nothing missing there is no boundary to draw", D["cleanBoundary"], 0)
eq("D9  no selection: the chart is the table, and it says how many",
   D["noSelection"], "every product the table is showing (3)")
eq("D9b a selection names the products, falling back to the id it cannot resolve",
   D["selection"], "Catnip & Honeysuckle Bubbles; Two-pack; SP-404")
eq("D10 the controls are copied, not re-decided",
   D["rev"], ["Our Revenue", "Product", "Total", "Filtered results", "Area (Combined)"])
eq("D11 the stamp is on it", rows["Generated"], "STAMP")
eq("D11b and the file says what it is", rows["Report"], "SmarterForecast — Units Sold")

# ===========================================================================
print("\nE. IT IS OFFERED WHEN THERE IS A CHART, AND IT LEADS")
# ===========================================================================
picks = fn_flat("salesExportPicks")
ok("if (_salesSub) picks.push({ key: 'summary'" in picks,
   "E1  /!\\ the summary is offered behind the same gate its section is built behind")
model = fn_flat("salesExportModel")
i_sum = model.index("sections.push(summary)")
i_prod = model.index("key: 'products'")
ok(i_sum < i_prod, "E2  /!\\ it LEADS the file, because it is what the rest of it is OF")
eq("E3  one label", js.count("const SALES_EXPORT_SUMMARY_LABEL ="), 1)
eq("E3b and the picks and the section read the same one",
   js.count("SALES_EXPORT_SUMMARY_LABEL"), 3)

# ===========================================================================
print("\nF. A KEY/VALUE SHEET IS NOT A GRID")
# ===========================================================================
xw = fn_flat("exportWriteXlsx")
ok("sec.widths ||" in xw, "F1  a section can carry its own column widths")
ok("if (!sec.plain) ws.autoFilter" in xw,
   "F2  /!\\ no auto-filter on Field / Value - a control that sorts nothing")
ok("(i && !sec.plain) ? 'right' : 'left'" in xw,
   "F3  and its header is left-aligned, because the column is not numbers")

# ===========================================================================
print("\nG. THE CHIP AND THE DOC")
# ===========================================================================
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
chip = re.search(r"v(\d+\.\d+) · (\d{4}-\d{2}-\d{2})", s)
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(chip is not None, "G1  the version chip is in the markup")
eq("G2  the chip and CLAUDE.md name the same release", chip.group(1), docv.group(1))
ok("## v12.114" in doc, "G3  the release has an entry")
ok("option for a summary" in doc, "G4  carrying his own words")

print("\n" + "=" * 70)
print("  v12.114:  %d passed, %d failed" % (passed, failed))
print("=" * 70)
sys.exit(1 if failed else 0)
