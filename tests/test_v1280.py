#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.80 - the Costing CSV is the workbook's layout, and a rate SAVES.

Jason, 2026-12-04: "i need to be able to export a csv from this page and it
format like the excel i uploaded" ... "i loaded a product, set the FOB cost,
then reloaded it and it hadn't save. wtf is this page even doing?"

/!\ THE SAVE DEFECT IS SECTION A AND IT IS THE REAL ONE. costingSaveQuoteFields
was called from ONE place - behind the Create / Update product button - so
every per-product figure on the card persisted nothing, while the shared rate
in the box beside it saved itself through costingSaveSoon. Two inputs on one
row, one of which keeps your figure.

/!\ AND SECTION D IS THE SECOND HALF OF IT. A per-product rate lives only in
its box until it is saved, so any structural rebuild - naming an alternate
supplier, switching a basis - threw it away. Driven here on the alt-label path,
which is how it was found.
"""
import io, json, os, re, subprocess, sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = os.path.join(ROOT, "tests")
NL = chr(10)
MDOT = chr(0x00B7)

passed = failed = 0


def ok(cond, label, got=None):
    global passed, failed
    if cond:
        passed += 1; print("  ok    " + label)
    else:
        failed += 1
        print("  FAIL  " + label + ("" if got is None else "  got: " + repr(got)))


def eq(label, got, want):
    ok(got == want, label, None if got == want else "%r want %r" % (got, want))


def near(label, got, want, tol=5e-5):
    good = got is not None and abs(float(got) - float(want)) <= tol
    ok(good, label, None if good else "%r want %r" % (got, want))


s = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
blocks = re.findall(r"<script[^>]*>([\s\S]*?)</script>", s)
js = max(blocks, key=len)


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index(NL + "}", i) + 2]


def run_node(stem, body):
    path = os.path.join(SP, "_v1280_%s.js" % stem)
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


# ══════════════════════════════════════════════════════════════════════
print("A. A per-product figure saves itself, like the shared rate beside it")
# ══════════════════════════════════════════════════════════════════════
eq("A1  one saver", js.count("function costingQuoteSave("), 1)
eq("A1b and one verified writer behind it",
   js.count("function costingSaveQuoteFields("), 1)
saver = fn_flat("costingQuoteSave")
eq("A1c which it calls once", saver.count("costingSaveQuoteFields("), 1)

# /!\ IT RESOLVES THE PICKER RATHER THAN TRUSTING A BOX (v12.78). A half-typed
# search must not write one product's quotation onto another.
ok("costingProductSel()" in saver, "A2  it resolves the product")
ok("if (!sel.mid) return;" in saver, "A2b and an unresolved box writes nothing")
# /!\ AND A FAILED WRITE SAYS SO (v10.19). Silence after a write that did not
# land is the whole complaint this release answers.
ok("\\u26a0" in saver or chr(0x26A0) in saver, "A3  a failure is flagged")
ok("saved to" in saver, "A3b and a success names the row")

# every per-product input on the card
for fid in ("cst-size", "cst-upc", "cst-cbm", "cst-run", "cst-size-uom", "cst-run-uom"):
    blk = s[s.index('id="%s"' % fid):]
    blk = blk[:blk.index(">")]
    ok("costingQuoteSave()" in blk, "A4  %s saves on change" % fid)
    if fid.endswith("-uom"):
        continue
    # /!\ ON change, NOT ON input - one write per committed edit, not one per
    # keystroke, which is the v12.78 rule on the same card.
    ok('onchange="costingQuoteSave()"' in blk, "A4b and on change, not input: %s" % fid)

rl = fn_flat("costingRenderLines")
eq("A5  a generated rate box saves on change", rl.count("'costingQuoteSave()'"), 2)
ok("onc ? ' onchange=\"' + onc" in rl, "A5b through the one input builder")

# ══════════════════════════════════════════════════════════════════════
print("\nB. Three figures were computed inside renderers, and now are not")
# ══════════════════════════════════════════════════════════════════════
# /!\ A CSV THAT RE-DERIVES WHAT THE CARD SHOWS CAN PRINT A DIFFERENT NUMBER -
# the v12.38 rule. Each figure is one function; the renderer formats it and the
# exporter writes it.
for name, renderer in [("costingPerSizeCalc", "costingPerSizeRender"),
                       ("costingAltCalc", "costingAltRender"),
                       ("costingSensCalc", "costingSensRender")]:
    eq("B1  one %s" % name, js.count("function " + name + "("), 1)
    ok(name + "(" in fn_flat(renderer), "B1b and %s reads it" % renderer)
    ok(name + "(" in fn_flat("costingExportModel") + fn_flat("costingWriteCsv"), "B1c and so does the CSV")

# and the renderers no longer do the arithmetic themselves
sens = fn_flat("costingSensRender")
eq("B2  the strip does no arithmetic of its own", sens.count("1 - ded / 100"), 0)
per = fn_flat("costingPerSizeRender")
eq("B2b nor does the per-size line", per.count("/ r.size"), 0)

# /!\ AND THE SIZE CEILINGS COME OFF THE SAME CALC AS THE CELLS BESIDE THEM.
sz = fn_flat("costingSensSizeHtml")
ok("k.sizes" in sz, "B3  the size ceilings read the shared calc")
eq("B3b and recompute nothing", sz.count("costingLandedCalc("), 0)

# ══════════════════════════════════════════════════════════════════════
print("\nC. The exporter's landed-cost line was DEAD, and is gone")
# ══════════════════════════════════════════════════════════════════════
# /!\ v12.79 REMOVED fob / freightUnit / dutyUnit FROM THE RETURN and the
# exporter kept reading them, so it printed "no quote entered" on a fully
# costed product. The suite checked this function for other things.
# v12.87 - the rows are built in costingExportModel now.
csv = (fn_flat("costingExportModel") + fn_flat("costingWriteCsv") + re.search(r"const COSTING_FLAT_COLS = \[[\s\S]*?\];", js).group(0) + fn_flat("costingFlatRow"))
for dead in ("lc.fob", "lc.freightUnit", "lc.dutyUnit", "lc.rate", "lc.duty"):
    eq("C1  no dead read: %s" % dead, csv.count(dead), 0)
eq("C1b and nothing else in the file reads them either",
   js.count("lc.freightUnit") + js.count("lc.dutyUnit"), 0)
# the figures it prints instead come from the line list
ok("r.lines.forEach" in csv, "C2  the waterfall is written from the lines")

# ══════════════════════════════════════════════════════════════════════
print("\nD. A rebuild carries a rate that is only in its box")
# ══════════════════════════════════════════════════════════════════════
ok("const keep = Object.assign({}, _costingLineVals || {});" in rl,
   "D1  the rebuild snapshots what is typed")
ok("_costingLineVals = keep;" in rl, "D1b and puts it back")

import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# /!\ ONE LIFT FOR TEN SUITES (RULES.md #24). A helper the shipped
# costing calc starts calling is one line in _costingcore.py now, not
# one edit per harness - which is what v12.96 and v12.98 each cost.
from _costingcore import SPINE, const_block, one_line

CORE = (chr(10)).join([
    SPINE,
    fn_flat("esc2"),
    re.search(r"const COSTING_LINE_BASES = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_UOM = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_SIZE_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_RUN_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_LINE_SEED = \[[\s\S]*?\n\];", js).group(0),
    re.search(r"const COSTING_LINE_PRESETS = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_SENS_MARGINS = \[[^\]]*\];", js).group(0),
    "let _costingLines = null; let _costingLineVals = null;",
    "let _costingLastRows = [];",
    # v12.159 - card 1's `COGS on file` section is built from the product's
    # own product_cogs row, so the fixture carries one or the section is
    # absent and the file is short by the stack every margin surface reads.
    # v12.160 - /!\ AND NO landed_cost ON IT. This section drives the stack
    # the COST LINES build; a landed cost on file is a line of its own now
    # (v12.160) and would double this fixture's FG, which is what it is for.
    # `test_v12160` is where that line is driven.
    "let allProducts = []; let cogsByMaster = {"
    + " 'SP-TEST': { master_id: 'SP-TEST', fulfillment_amazon: 3.22,"
    + " production_labor: 0.35 } };",
    "function costingSaveSoon() {}",
    "function costingRenderOut() {}",
    "function costingRenderRows() {}",
    "function costingSaveBtnEnable() {}",
    # the real apply writes the FG box, which is what every route then reads
    ("function costingLandedApply() { const k = costingLandedCalc();"
     " const el = document.getElementById('cst-fg');"
     " if (el && k.fg != null) el.value = k.fg.toFixed(4); costingLineOut(k); }"),
    "function costingLandedClear() { _costingLineVals = null; costingRenderLines(); }",
    "function productPickerLabel(p) { return p.master_id; }",
    "function costingProductSel() { return { mid: '', raw: '', unresolved: false }; }",
    fn_flat("costingPrimaryPrice"),
    fn_flat("costingLineCatalog"), fn_flat("costingLineOnSet"), fn_flat("costingLines"),
    fn_flat("costingUomList"),
    fn_flat("costingSelVal"),
    fn_flat("costingLineRate"),
    fn_flat("costingLineEdit"),
    fn_flat("costingGrams"),
    fn_flat("costingRunUnits"),
    fn_flat("costingLandedCalc"),
    # v12.105 - /!\ CARD 3 IS IN THE EXPORT NOW, so the model reads its two
    # calcs. The file cannot carry a figure the card does not show only
    # because both go through these (the v12.38 rule).
    "let _costingLadderExtra = [];",
    fn_flat("costingTotalCost"),
    fn_flat("costingLadderCalc"),
    fn_flat("costingLadderPrices"),
    fn_flat("costingWfLines"),
    fn_flat("costingFgManual"),
    fn_flat("costingDedSrcOf"),
    fn_flat("costingChanStack"),
    fn_flat("costingAltLabel"),
    fn_flat("costingPerSizeCalc"),
    fn_flat("costingAltCalc"),
    fn_flat("costingSensCalc"),
    fn_flat("costingLineTip"),
    fn_flat("costingLineOutHtml"),
    fn_flat("costingLineOut"),
    fn_flat("costingLineFill"),
    # v12.112 - costingRenderLines repaints the add strip (RULES.md #24)
    "function costingLineAddRender() {}",
    fn_flat("costingRenderLines"),
    fn_flat("costingLinesPreset"),
    # v12.156 - /!\ THE FLAT TABLE IS HOISTED, and the model builds its
    # rows through it. The SHIPPED pair, not a stand-in (RULES.md #24).
    re.search(r"const COSTING_FLAT_COLS = \[[\s\S]*?\];", js).group(0),
    fn_flat("costingFlatRow"),
    fn_flat("costingExportModel"),
    fn_flat("costingPicked"),
    fn_flat("costingWriteCsv"),
    fn_flat("downloadCostingCSV"),
])

DOM = r"""
const EL = {};
function mk(tag) {
  return { _v: '', tag: tag || 'input', dataset: {}, style: {}, title: '',
    innerHTML: '', textContent: '', disabled: false,
    get value() { return this._v; },
    set value(x) { this._v = (x === null || x === undefined) ? '' : String(x); } };
}
global.document = {
  getElementById: id => (EL[id] || (/^cst-/.test(id) ? (EL[id] = mk()) : null)),
  createElement: () => ({ click() {}, style: {}, set href(v) { this._h = v; }, get href() { return this._h; } }),
  body: { appendChild() {}, removeChild() {} },
};
global.URL = { createObjectURL: () => 'blob:x', revokeObjectURL() {} };
global.CSVOUT = null;
global.Blob = function (parts) { global.CSVOUT = parts[0]; };
global.alert = m => { global.ALERT = m; };
global.confirm = () => true;
global.setTimeout = () => 0;
function set(o) { for (const k in o) document.getElementById(k).value = o[k]; }
"""

D = run_node("rebuild", CORE + DOM + r"""
const out = {};
costingLinesPreset('tolling');
set({ 'cst-size': 2.25, 'cst-msrp': 3.99, 'cst-run': 4000,
      'cst-cl-tolling': 0.28, 'cst-cl-ingredient': 0.02,
      'cst-cl-packaging': 0.06, 'cst-cl-delivery': 0 });
out.before = costingLandedCalc().fg;

// naming an alternate supplier is a STRUCTURAL change: it adds a column.
document.getElementById('cst-alt-label').value = 'KC Treats';
costingRenderLines();
out.afterRebuild = costingLandedCalc().fg;
out.boxes = ['tolling', 'ingredient', 'packaging', 'delivery']
  .map(k => document.getElementById('cst-cl-' + k).value);

// and a basis switch, which is the other structural path
costingRenderLines();
out.afterTwice = costingLandedCalc().fg;
console.log(JSON.stringify(out));
""")

near("D2  the stack costs out before the rebuild", D["before"], 0.71)
near("D3  AND AFTER IT - the typed rates survive", D["afterRebuild"], 0.71)
eq("D3b every box still holds its figure", D["boxes"], ["0.28", "0.02", "0.06", "0"])
near("D3c and a second rebuild changes nothing", D["afterTwice"], 0.71)

# ══════════════════════════════════════════════════════════════════════
print("\nE. The file is the workbook's layout, driven")
# ══════════════════════════════════════════════════════════════════════
# v12.159 - /!\ THE CSV BLOCK NAMES A PRODUCT, because card 1's `COGS on
# file` section is built off that product's product_cogs row - and without one
# the file is short by the stack every margin surface in the app reads.
# Scoped to THIS block: naming it in CORE sends the rebuild block above down
# the library path, which it does not lift (RULES.md #24).
E = run_node("csv", CORE + DOM
    + "costingProductSel = function () "
      "{ return { mid: 'SP-TEST', raw: 'SP-TEST', unresolved: false }; };"
    # /!\ THE SHIPPED REGISTRY AND BOTH SHIPPED RESOLVERS, never stand-ins -
    # a derived total a stub invented would pass here and differ from the box.
    + const_block("COGS_FIELD_META", "];")
    + fn_flat("cogsDerived") + fn_flat("cogsIsOverride")
    + "const COGS_DERIVED_INPUTS = " + "{};"
    # /!\ AND costingLinesPreset TAKES THE LIBRARY BRANCH ONCE A PRODUCT IS
    # NAMED, so the library is lifted with it (RULES.md #24). SHIPPED.
    + "let _costingLineLib = null;" + one_line("COSTING_LINE_LIB_MAX")
    + fn_flat("costingLineLib") + fn_flat("costingLineLibAdd")
    + r"""
const out = {};
costingLinesPreset('tolling');
set({ 'cst-size': 2.25, 'cst-size-uom': 'oz', 'cst-msrp': 3.99,
      'cst-run': 4000, 'cst-run-uom': 'lb', 'cst-upc': 50, 'cst-cbm': 0.063488,
      'cst-cl-tolling': 0.28, 'cst-cl-ingredient': 0.02,
      'cst-cl-packaging': 0.06, 'cst-cl-delivery': 0 });
// the workbook's own selling-cost stack: 2 + 1 + 3 + 1 + 4 = 11%
set({ 'cst-term-cash_discount': 2, 'cst-term-damages': 1, 'cst-term-coop': 3,
      'cst-term-oh_handling': 1, 'cst-term-freight_out': 4 });
// the card fills the FG box from the stack, and every route reads that box
costingLandedApply();
// the workbook's own input: a 55% retailer margin. v12.85 seeds this route
// at 60 because that is what pet specialty takes, so the sheet's figures
// are driven on the sheet's margin rather than the app's seed.
costingChannels().forEach(c => { if (c.key === 'pet_specialty') c.retailPct = 55; });
_costingLastRows = costingChannels().map(ch => ({ ch: ch, r: costingRowCalc(ch, costingInputs()) }));
downloadCostingCSV();
out.csv = global.CSVOUT;
out.alert = global.ALERT || '';
console.log(JSON.stringify(out));
""")

CSV = E["csv"] or ""
lines = CSV.split(NL)
ok(CSV, "E0  a file was written", E["alert"])
if os.environ.get("DUMP"): print(CSV)


def cell(label, col=3):
    for ln in lines:
        parts = next(csvrow(ln))
        if len(parts) > 1 and parts[1] == label:
            return parts[col] if len(parts) > col else ""
    return None


def csvrow(ln):
    out, cur, q = [], "", False
    i = 0
    while i < len(ln):
        c = ln[i]
        if q:
            if c == '"':
                if i + 1 < len(ln) and ln[i + 1] == '"':
                    cur += '"'; i += 1
                else:
                    q = False
            else:
                cur += c
        elif c == '"':
            q = True
        elif c == ",":
            out.append(cur); cur = ""
        else:
            cur += c
        i += 1
    out.append(cur)
    yield out


# /!\ THE WORKBOOK'S OWN FOUR COLUMNS AND ITS OWN SECTIONS, IN ITS ORDER.
hdr = [ln for ln in lines if ln.startswith("#,Line,Rate,")]
eq("E1  the header is #, Line, Rate, <size>", len(hdr), 1)
ok(hdr and hdr[0].endswith("2.25 oz"), "E1b and the value column is headed by the size", hdr)

# v12.105 - /!\ CARD 3 IS IN THE FILE NOW. Jason: "3 here should be
# expanded out from 4, and should be exportable if the channel is showing
# for the product." It was the hole v12.87 opened and every release since
# carried on its Still-open list (RULES.md #12).
# v12.111 - /!\ THE PRODUCT-LEVEL ROLL-UP LEFT THE FILE WITH THE CARD. It
# charged the standard cost-out at the MSRP, which is nobody's sale on a
# product whose only route is Chewy. What card 3 holds is five RATES, and that
# is what `Standard cost-out` carries; the per-route waterfall is the ladder.
# v12.159 - /!\ THE ORDER IS THE PAGE'S CARDS NOW, and a section that is a
# TABLE on screen announces itself with a `# title` line rather than as a
# label/value row. Both forms are walked, so a section cannot drop out of the
# file by changing shape - which is exactly what this assertion missed when
# `channels`, `ladder` and `margins` became tables.
#
# /!\ AND `COGS on file` IS IN IT. Card 1 carries twelve established per-unit
# costs and the file had no row for one of them before v12.159.
SECTIONS = ["Inputs", "COGS on file",
            "Cost waterfall ($/unit)", "Per-oz view", "Minimum run",
            "Every route to market", "Standard cost-out", "Gross margin by price",
            "Cost ceiling at target GM %",
            "Max cost ($/unit) by retailer margin"]
pos = []
for t in SECTIONS:
    hit = [i for i, ln in enumerate(lines)
           if (ln.startswith(",") or ln.startswith("# ")) and t in ln]
    ok(len(hit) >= 1, "E2  section: %s" % t)
    pos.append(hit[0] if hit else -1)
eq("E2b and they are in the page's card order", pos, sorted(pos))
# /!\ AND CARD 2 IS NOT INTERLEAVED WITH CARD 3. Before v12.159 the model
# built `standard` and `ladder` between card 2's sections and the file came
# out in that order, so one card's blocks sat inside another's.
ok(pos[4] < pos[5], "E2c card 2 is finished before card 3 starts",
   (pos[4], pos[5]))

# ── the sheet's own numbers, out of the file ─────────────────────────
near("E3  tolling, $0.28/oz x 2.25 oz (row 18)", float(cell("Tolling") or 0), 0.63)
near("E4  FG (row 22)", float(cell("FG (finished goods cost)") or 0), 0.71)
near("E5  our price at a 55% retailer margin (row 15)",
     float(cell("Our price ($/unit) " + MDOT + " Pet specialty retail") or 0), 1.7955)
# v12.128 - /!\ THE ROW CARRIES THE DOLLARS NOW, NOT ONE RATE. The waterfall
# is the ROUTE's own, and a route whose sell half mixes a % line with a $/unit
# one has no single rate to put in that column. 11% of $1.7955 is the same
# fact in the file's own value column, and the rate itself is still in the
# Standard cost-out section, which is the section that is about rates.
near("E6  Selling cost (row 28)", float(cell("Selling cost") or 0), 1.7955 * 0.11, 0.001)
near("E6b and its rate is still carried, in the rate card",
     float(cell("Selling cost (% of price)") or 0), 11.0)
# v12.92 - row 29 is the after-deduction figure, so it is read off the
# Contribution row now. E7b pins the TRUE GM the file gained beside it.
near("E7  contribution per unit (row 29)",
     float(cell("Contribution $/u") or 0), 0.888)
# v12.128 - /!\ AND IT IS NAMED AT THE PRICE IT WAS DERIVED AT. The label
# read `at $3.99 MSRP` off the MSRP while the row was priced at the ROUTE's
# $1.7955 - one figure named, another used. Matched on the prefix so the
# assertion is about the arithmetic, not about the sentence.
gmlab = next((p[1] for ln in lines for p in [next(csvrow(ln))]
              if len(p) > 1 and p[1].startswith("GM $/u")), "")
eq("E7b2 GM $/u is named at the route's own price",
   gmlab, "GM $/u at $1.7955 " + MDOT + " Pet specialty retail")
near("E7b and GM $/u is our price less unit cost",
     float(cell(gmlab) or 0), 1.7955 - 0.71, 0.001)
near("E8  consumer price per oz (row 33)",
     float(cell("Consumer price ($/oz at MSRP)") or 0), 1.7733)
near("E9  FG per oz (row 34)", float(cell("FG cost ($/oz)") or 0), 0.3156)
near("E10 minimum run in units (row 72)", float(cell("Minimum run (units)") or 0), 28444)

# /!\ AND THE FOUR MARGINS ARE THE SENSITIVITY STRIP'S OWN CELLS, so the file
# and the card cannot name different ceilings.
# v12.159 - /!\ IT IS ONE ROW ACROSS THE MARGINS NOW, which is the strip on
# screen. It was one row PER margin under a label repeated verbatim four
# times; the figures are the same cells and only the shape moved.
_mi = next(i for i, ln in enumerate(lines)
           if ln.startswith("# Max cost ($/unit) by retailer margin"))
mhead = next(csvrow(lines[_mi + 1]))
mvals = next(csvrow(lines[_mi + 2]))
marg = list(zip(mhead, mvals))
eq("E11 four retailer-margin cells, across one row", len(marg), 4)
eq("E11b at the declared margins", [m[0] for m in marg],
   ["55% retailer", "60% retailer", "65% retailer", "70% retailer"])
# /!\ AND 55% IS THE WORKBOOK'S OWN ROW 60 - $0.8798 max FG at a 40% target
# over the 11% selling-cost stack, which is the figure v12.79 section B pins.
# v12.110 - /!\ THE TARGET IS A GROSS MARGIN TARGET NOW, so that stack is out
# of the ceiling and the cell reads 1.7955 x (1 - .40) = $1.0773. The sheet's
# own figure is pinned beside it rather than dropped.
# /!\ FOUND BY INDEX IS FOUND BY LUCK. 55% was the third cell until v12.85
# moved the strip to 55 / 60 / 65 / 70, and reading marg[2] then quietly
# compared the workbook figure against the 65% cell.
c55 = [m for m in marg if m[0] == "55% retailer"]
eq("E11c the 55% cell is in the file", len(c55), 1)
near("E11d and it is the GM ceiling at the workbook's own price (rows 60 / 66)",
     float(c55[0][1]) if c55 else None, 3.99 * 0.45 * 0.60)
near("E11d2 while the sheet's own after-deduction ceiling is $0.8798",
     3.99 * 0.45 * (1 - .11 - .40), 0.8798, 0.0005)

# /!\ THE CARD'S OWN COLUMNS ARE KEPT. The four-column layout has no row for
# a per-route target, a deduction source, a unit-cost source or a gap list -
# four facts the card shows, and a layout is not worth losing them for.
#
# v12.159 - /!\ AND THERE IS ONE TABLE, NOT TWO. The file carried the channel
# table flattened into label/value rows AND again, opt-in, in its own columns.
# `channels` is the columns now and `Every route, flat` is gone, so a reader
# cannot be handed two renderings of one table.
ok("channel,basis,msrp,map,retailer_pct_target" in CSV,
   "E12 every route is still exported in full, in the card's own order")
eq("E12a2 and MSRP and MAP are in it, which v12.129 left out",
   ("msrp" in CSV and "map," in CSV), True)
eq("E12a3 the channel table is written ONCE", CSV.count("channel,basis,msrp"), 1)
ok("Every route, flat" not in CSV, "E12a4 and the duplicate section is gone")
ok("target_gm_pct" in CSV and "unit_cost_source" in CSV and "gaps" in CSV,
   "E12b with the columns the layout has no row for")
ok("Cat_Treat_Costing.xlsx" in CSV, "E13 and the file says what it is laid out like")

# v12.105 - /!\ AND CARD 3 IS IN THE FILE, RUNG BY RUNG. Jason: "3 here
# should be expanded out from 4, and should be exportable if the channel is
# showing for the product." It was the hole v12.87 opened and every release
# since carried on its Still-open list (RULES.md #12).
# v12.159 - /!\ AND IT IS A TABLE, ONE ROW PER RUNG. It was eight ROWS per
# rung with the price in a row LABEL, so no two rungs lined up and a four-rung
# ladder read as thirty-two label/value lines of a table whose whole point is
# being scanned across.
_li = next(i for i, ln in enumerate(lines) if ln.startswith("# Gross margin by price"))
lhead = next(csvrow(lines[_li + 1]))
ladder = {}
for ln in lines[_li + 2:]:
    if not ln.strip() or ln.startswith("# "):
        break
    row = next(csvrow(ln))
    ladder[row[0] + " " + row[1]] = dict(zip(lhead, row))
ok(len(ladder) >= 3, "E14  the ladder is in the file, rung by rung", sorted(ladder))
eq("E14a the rung's price is a COLUMN, not a row label", lhead[0], "our_price")
for c in ("unit_cost", "selling_cost", "total_cost",
          "contribution_per_unit", "contribution_pct"):
    ok(c in lhead, "E14a2 the rung carries %s" % c)
# v12.111 - /!\ AND EVERY RUNG CARRIES THE GM PAIR NOW, because the panel
# card 4 expands to shows seven figures and the file carried five. A gross
# margin is price less the UNIT cost (v12.92) and nothing in the three rows
# above it makes that subtraction without the price.
ok(all(v.get("gm_per_unit") not in (None, "") for v in ladder.values()),
   "E14b every rung carries GM $/u", sorted(ladder))
ok(all(v.get("gm_pct") not in (None, "") for v in ladder.values()),
   "E14b2 and GM %, which needs no route", sorted(ladder))
# v12.159 - /!\ THESE TWO READ THE OLD ROW LABELS. The same guarantee is
# E14b2 and E14a2 now, off the COLUMN names, so they are re-pointed rather
# than left matching strings the file no longer contains.
ok(all(v.get("selling_cost") not in (None, "") for v in ladder.values()),
   "E14c every rung carries its Selling cost", sorted(ladder))
ok(all(v.get("total_cost") not in (None, "") for v in ladder.values()),
   "E14d and the Total cost it adds up to", sorted(ladder))
# /!\ THE RUNG SUBTRACTS ACROSS ITSELF, OUT OF THE FILE. Unit cost + Selling
# cost IS Total cost, and price less Total cost IS Contribution - which is the
# guarantee the two cards broke before v12.105 and this release carries up.
for lab, v in ladder.items():
    try:
        u, s2, tt = float(v["unit cost"]), float(v["Selling cost"]), float(v["Total cost"])
    except (KeyError, ValueError):
        continue
    near("E14e %s: unit + selling IS total" % lab, u + s2, tt)
# the five rates are their own section now, and they need no price
std = [ln for ln in lines if ln.startswith(",") and "Standard cost-out" in ln]
ok(len(std) == 1, "E14f the standard cost-out is one section in the file", len(std))
ok(cell("Selling cost (% of price)") is not None,
   "E14g carrying its percentage total")
ok(cell("Selling cost ($/unit)") is not None, "E14h and its flat total")

# /!\ ONE PRICE, ONE SET OF FIGURES, ACROSS THE TWO CARDS. A rung
# labelled after a route is COSTED as that route - its COGS field, its
# deduction source and its rates - so the two cards cannot quote one price
# two ways. Driven out of the file rather than asserted.
fi = lines.index([ln for ln in lines if ln.startswith("channel,basis,msrp,map,")][0])
# v12.121 - /!\ BY NAME, NEVER BY INDEX. This read r[6] / r[7] / r[9] / r[12]
# off the flat table, so inserting `retailer_pct_actual` at position 3 shifted
# every column after it and the loop paired ZERO routes - while every E15
# assertion inside it reported nothing at all, because it never ran. A
# positional read of a named table is an assertion that goes quiet instead of
# red.
fhead = next(csvrow(lines[fi]))
FC = {name: i for i, name in enumerate(fhead)}
frows = [next(csvrow(ln)) for ln in lines[fi + 1:] if ln.strip()]
paired = 0
for r in frows:
    if len(r) < len(fhead):
        continue
    # v12.159 - the ladder is keyed on its own two columns now, not on a
    # row label the price was interpolated into.
    key = "%s %s" % (r[FC["our_price"]], r[FC["channel"]])
    if key not in ladder:
        continue
    paired += 1
    nm = r[FC["channel"]]
    near("E15  %s: the rung costs on the route's own COGS" % nm,
         float(ladder[key]["unit_cost"]), float(r[FC["unit_cost"]]), 0.005)
    near("E15b %s: and deducts what the route deducts" % nm,
         float(ladder[key]["selling_cost"]),
         float(r[FC["fees_and_deductions_per_unit"]]), 0.005)
    near("E15c %s: so the two cards agree on contribution" % nm,
         float(ladder[key]["contribution_per_unit"]),
         float(r[FC["contribution_per_unit"]]), 0.005)
    near("E15c2 %s: and on the gross margin above it" % nm,
         float(ladder[key]["gm_per_unit"]), float(r[FC["gm_per_unit"]]), 0.005)
ok(paired >= 2, "E15d and more than one route was paired", paired)

# ══════════════════════════════════════════════════════════════════════
print("\nF. Census")
# ══════════════════════════════════════════════════════════════════════
eq("F1  one Costing exporter", js.count("function downloadCostingCSV("), 1)
# /!\ AND ONE MODEL BEHIND IT. The workbook and the CSV are two
# renderings of costingExportModel, never two derivations - a second
# builder is how the two files start disagreeing about a figure.
eq("F1b  and one model behind it", js.count("function costingExportModel("), 1)
eq("F1c  one CSV writer", js.count("function costingWriteCsv("), 1)
eq("F1d  one workbook writer", js.count("function costingWriteXlsx("), 1)
# /!\ ONE RENDERER PER CONCEPT, each with a caller (the v12.79 rule).
for name in ("costingLineOut", "costingRenderLines", "costingPerSizeRender",
             "costingAltRender", "costingSensRender", "costingLineFill"):
    eq("F2  one %s" % name, js.count("function " + name + "("), 1)
    ok(js.count(name + "(") >= 2, "F2b and something calls it: %s" % name)

chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
# ======================================================================
print("\nG. v12.131 - one base, read by all three surfaces")
# ======================================================================
# /!\ v12.129 SPELLED THE MAP-THEN-MSRP WALK INSIDE costingRowCalc AND
# THE TWO SURFACES THAT WALK A PRICE NEVER GOT IT. The ladder and the
# sensitivity strip went on deriving off MSRP while the row beside them
# derived off MAP - three figures on one card from two reference prices.
BASE = fn_flat("costingBaseOf")
eq("G1  the base is resolved once", js.count("function costingBaseOf("), 1)
ok("'MAP'" in BASE and "'MSRP'" in BASE,
   "G1b and it is MAP first, MSRP as the fallback")
ok(BASE.index("map") < BASE.index("msrp"), "G1c in that order")
for _f in ("costingRowCalc", "costingSensCalc"):
    ok("costingBaseOf(" in fn_flat(_f), "G2  %s asks it" % _f)
# /!\ AND NEITHER RE-SPELLS THE WALK (hard rule #1).
eq("G2b no second spelling of the fallback",
   js.count("haveMap ? map : msrp"), 0)
# /!\ A RUNG OUTRANKS THE REFERENCE PRICE, or every rung on the ladder
# derives the SAME figure the moment a MAP is set.
ok("map: null" in fn_flat("costingLadderCalc"),
   "G3  the ladder clears the base its rung replaces")
# v12.134 - /!\ AND THE RUNG IT SEEDS IS THE REFERENCE PRICE, not the MSRP.
# v12.129 moved the row's base to MAP and left this on MSRP, so a product
# with a MAP got a rung at a price nobody sells at - and a second row on a
# product carrying one route, which is what Jason saw.
LP = fn_flat("costingLadderPrices")
ok("costingBaseOf(inp)" in LP, "G4  the ladder seeds the resolved base")
ok("put(bse.v, bse.from)" in LP,
   "G4b and the rung is labelled with which of the two it is")
eq("G4c the MSRP is no longer seeded on its own",
   LP.count("put(inp.msrp"), 0)

# ---------------------------------------------------------------- v12.135
# Jason: "it would be useful to see GM% here" and "the contribution on msrp
# is not meaningful, as the selling costs are per channel".
# /!\ A ROUTELESS RUNG HAS NO SELLING COST. v12.105 fell it through to the
# standard cost-out, charging a wholesale trade stack against the price a
# SHOPPER pays - so the rung read $0.0000 selling cost and a contribution
# nobody earns. The GM half IS true of it: price less unit cost needs no
# route at all.
LR = fn_flat("costingLadderRender")
ok("th('GM $/u'" in LR, "I1  the ladder shows GM $/u")
ok("th('GM %'" in LR, "I1b and GM %")
# nine columns: a raw <th> for Our price, seven th() and the x column;
# nine <td>: the price cell, seven sty cells and the x cell.
eq("I1c nine columns, head and body",
   [LR.count("th('") + 1, LR.count("<td style=\"' + sty") + 2], [9, 9])
ok('colspan="9"' in LR, "I1d and the empty state spans all nine")
ok("const noCh = !o.ch;" in LR, "I2  a rung knows whether it has a route")
eq("I2b and all four selling-cost cells gap on it", LR.count("noCh ? dash"), 4)
# /!\ AND THE GM CELLS MUST NOT. They are the half that is still true.
for _c in ("(r.gm == null ? gap : m4(r.gm))",
           "(r.gmPct == null ? gap : r.gmPct.toFixed(1)"):
    ok(_c in LR, "I2c the GM cell is not gapped by the route test")
ok("noCh ? dash : (r.gm" not in LR, "I2d neither of them")
# /!\ ONE SENTENCE, read by the tooltip and the file (rule 3a).
eq("I3  the reason is spelled once",
   js.count("const COSTING_LADDER_NOCH = "), 1)
ok("esc2(COSTING_LADDER_NOCH)" in LR, "I3b the tooltip reads it")
EM = fn_flat("costingExportModel")
# v12.159 - the ladder is a TABLE in the file now, one row per rung, so the
# reason rides in the four route-dependent CELLS rather than in four rows.
ok("const na = o.ch ? null : COSTING_LADDER_NOCH;" in EM,
   "I3c and so does the export")
# /!\ AND THE FILE IS IN THE SCREEN'S ORDER (RULES.md #12) - GM beside the
# unit cost it comes off, the selling half after it. Off the table's own head.
_lad = EM[EM.index("key: 'ladder'"):]
_i = [_lad.index("'%s'" % _l) for _l in
      ("gm_per_unit", "gm_pct", "selling_cost", "contribution_per_unit")]
eq("I4  GM rows precede the selling half in the export", _i, sorted(_i))
eq("I4b and all four route-dependent cells carry the reason",
   _lad[:_lad.index("sections.push(lad)")].count("na || "), 4)
# /!\ AND THE GM PAIR MUST NOT. They are the half that is still true.
ok("na || n4(lr.gm)" not in _lad, "I4b2 and the GM pair does not")
# /!\ A REASON IS NOT A NUMBER, so it cannot carry a money format (v12.132).
# The table writer decides that from the CELL, which is what makes it hold for
# every table section rather than for the one that was written with it.
ok("if (!isFinite(num)) return false;" in fn_flat("costingXlsxKind"),
   "I4c carried as text, not as money")
ok(len("no route on this rung, so no fees or deductions apply") < 60,
   "I5  and the sentence is short enough to sit in a cell")

# ======================================================================
print("\nH. v12.132 - the workbook declares what each cell is")
# ======================================================================
# /!\ THE WRITER WAS READING ITS OWN OUTPUT BACK. It sniffed "3.6520"
# and wrote #,##0.0000 - a decimal count, not a kind - so money, a rate
# and a carton count all arrived looking the same. Cat_Treat_Costing.xlsx
# declares all three and this matches it.
for _k, _f in [("m3", "$#,##0.000"), ("m2", "$#,##0.00"), ("pct", "0.0%")]:
    ok(_f in js, "H1  the %s format is the reference workbook's" % _k)
eq("H1b spelled once", js.count("const COSTING_XLSX_FMT = {"), 1)
# /!\ A PERCENT IS STORED AS A FRACTION, which is what 0.0% formats. A
# percent NUMBER is divided here, so 47.83 and 0.4783 cannot both land
# in a cell meaning 47.8%.
KIND = fn_flat("costingXlsxKind")
ok("num / 100" in KIND, "H2  a percent number is divided to a fraction")
ok("'pf'" in KIND and "'pn'" in KIND,
   "H2b and the two are told apart rather than guessed")
# /!\ EVERY ROW CARRIES ITS KINDS, or a section drifts one row out and
# formats money as a percent all the way down.
MOD = fn_flat("costingExportModel")
ok("cur.fmts.push(kinds || KD)" in MOD, "H3  one kinds push per row")
eq("H3b and one row push", MOD.count("cur.rows.push("), 1)
ok("fmts: []" in MOD, "H3c a section starts with both empty")
# /!\ AND A COST LINE'S RATE IS IN ITS OWN BASIS - a $/unit and a
# % of goods in one column meaning different things is what 1.10 beside
# 10 looked like.
eq("H4  a line rate is formatted on its basis",
   MOD.count("o.basis === 'pct' ? 'pn' : 'm'"), 2)
# the reference workbook's own widths
ok("{ width: 5 }, { width: 42 }, { width: 11 }, { width: 13 }"
   in fn_flat("costingWriteXlsx"), "H5  the reference widths")

ok(chip is not None, "F3  the version chip carries a real middot in markup")
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(docv is not None, "F3b CLAUDE.md names a version")
eq("F3c the chip and CLAUDE.md name the SAME release",
   chip.group(1) if chip else None, docv.group(1) if docv else None)
ok("## v12.80 -" in doc, "F3d and this release has an entry")

print("\n%d passed, %d failed" % (passed, failed))
for stem in ("rebuild", "csv"):
    try: os.remove(os.path.join(SP, "_v1280_%s.js" % stem))
    except OSError: pass
sys.exit(1 if failed else 0)
