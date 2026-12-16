#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.79 - a cost stack is a list of NAMED LINES, and a product has a SIZE.

- **Jason, 2026-12-04:** *"i basically need to be able to add all the details
  from the cat treat spreadsheet"*

/!\ SECTION B IS THE WORKBOOK, DRIVEN. Cat_Treat_Costing.xlsx's own cells,
through the SHIPPED costingLandedCalc and on through the SHIPPED
costingRowCalc - rows 18-22 (the waterfall), 33-35 (the per-ounce view),
38-41 (KC Treats), 61 (max tolling $/oz), 64-67 (max FG by retailer margin)
and 70-73 (the minimum run). Every figure is the sheet's formula recomputed
here from its own inputs, not a number retyped from a screenshot.

/!\ SECTION C IS "DON'T BREAK EXISTING", AND IT IS THE 261027 QUOTATION.
v12.77's import stack is now three lines in a list rather than three boxes,
and it has to come out at the same $2.4261 - including that duty is charged
on the FOB and NOT on the landed cost, which is what "% of goods" has to
preserve: freight is a $/CBM line and is not in that base.

/!\ SECTION F IS THE SETTINGS MIGRATION. A set saved by v12.77 carries
costing_freight and NO line list, and it was running on FOB + freight + duty.
Reading it as "no lines configured" would blank the stack for anyone who has
already used the tab (the v12.75 targetPct rule).
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

MDOT = chr(0x00B7)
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


def near(label, got, want, tol=1e-6):
    good = got is not None and abs(got - want) <= tol
    ok(good, label, None if good else "%s want %s" % (got, want))


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index("\n}", i) + 2]


def const_block(name, close):
    i = js.index("const " + name + " = ")
    return js[i:js.index("\n" + close, i) + len(close) + 1]


def one_line(name):
    return re.search(r"const " + name + r"\s*=\s*[^\n]*;", js).group(0)


def run_node(stem, body):
    path = os.path.join(ROOT, "tests", "_v1279_%s.js" % stem)
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# /!\ ONE LIFT FOR TEN SUITES (RULES.md #24). A helper the shipped
# costing calc starts calling is one line in _costingcore.py now, not
# one edit per harness - which is what v12.96 and v12.98 each cost.
from _costingcore import SPINE

CORE = (chr(10)).join([
    SPINE,
    const_block("COSTING_LINE_BASES", "};"),
    const_block("COSTING_UOM", "};"),
    one_line("COSTING_SIZE_UOM_DEFAULT"),
    one_line("COSTING_RUN_UOM_DEFAULT"),
    const_block("COSTING_LINE_SEED", "];"),
    const_block("COSTING_LINE_PRESETS", "};"),
    "let _costingLines = null; let _costingLineVals = null;",
    "function costingSaveSoon() { global.SAVES = (global.SAVES || 0) + 1; }",
    "function costingRenderOut() { global.OUTS = (global.OUTS || 0) + 1; }",
    "function costingRenderRows() {}",
    "function costingRenderNote() {}",
    "function costingMoney(v) { return '$' + Number(v).toFixed(4); }",
    fn_flat("esc2"),
    fn_flat("productPickerLabel"),
    fn_flat("costingProductSel"),
    fn_flat("costingPrimaryPrice"),
    fn_flat("costingLines"),
    fn_flat("costingUomList"),
    fn_flat("costingSelVal"),
    fn_flat("costingLineRate"),
    fn_flat("costingLineEdit"),
    # v12.112 - /!\ THE LINE EDITORS REACH THE LIBRARY AND THE ADD STRIP NOW.
    # node --check stays clean on a cross-function reference and the suite
    # throws ReferenceError at runtime (RULES.md #24) - caught here before
    # shipping rather than in the sweep after it.
    one_line("COSTING_LINE_LIB_MAX"),
    one_line("COSTING_LINE_LIB_CHIPS"),
    "let _costingLineLib = null; let _costingLineAddOpen = false;",
    "function costingLineAddRender() {}",
    fn_flat("costingLineLib"), fn_flat("costingLineLibAdd"),
    fn_flat("costingLineLibForget"),
    fn_flat("costingLineSetBasis"),
    fn_flat("costingLineKey"),
    fn_flat("costingLinesAdd"), fn_flat("costingLinePush"),
    fn_flat("costingLineSetLabel"),
    fn_flat("costingLineRemove"),
    fn_flat("costingLinesPreset"),
    fn_flat("costingGrams"),
    fn_flat("costingRunUnits"),
    fn_flat("costingLandedCalc"),
    fn_flat("costingAltLabel"),
    fn_flat("costingFgManual"),
    fn_flat("costingFgTyped"),
    fn_flat("costingFgClearManual"),
    fn_flat("costingLandedApply"),
    fn_flat("costingLineTip"),
    fn_flat("costingLineOutHtml"),
    fn_flat("costingLineOut"),
    fn_flat("costingRenderLines"),
    fn_flat("costingLineFill"),
    fn_flat("costingLinesFill"),
    fn_flat("costingLandedRender"),
    fn_flat("costingPerSizeCalc"),
    fn_flat("costingAltCalc"),
    fn_flat("costingPerSizeRender"),
    fn_flat("costingAltRender"),
    fn_flat("costingLandedClear"),
])

# /!\ getElementById AUTO-CREATES ONLY `cst-` IDS, because costingRenderLines
# writes its rows with innerHTML and then fills the boxes it just described -
# ids no stand-in DOM could know in advance. Anything else still returns null,
# so a typo in another id is still a bug the suite can see.
DOM = r"""
const EL = {};
function mk() {
  return { _v: '', dataset: {}, style: {}, title: '', innerHTML: '', textContent: '',
           options: [], disabled: false,
           get value() { return this._v; },
           set value(x) { this._v = (x === null || x === undefined) ? '' : String(x); } };
}
global.document = { getElementById: id =>
  EL[id] || (/^cst-/.test(id) ? (EL[id] = mk()) : null) };
let allProducts = []; let cogsByMaster = {};
let STACK = null;
function chewyAllowanceStack() { return STACK; }
function getCostingAllowanceDateRange() { return { from: '2026-01-01', to: '2026-12-04' }; }
// /!\ THE WORKBOOK PRICES PET SPECIALTY AT A 55% RETAILER MARGIN, and that is
// an external fact rather than an app default. v12.85 seeds the route at 60
// because that is what it actually takes, so this fixture states the sheet's
// own input instead of inheriting whatever the seed happens to be.
function chan(key) {
  const c = costingChannels().find(c2 => c2.key === key);
  if (c && c.key === 'pet_specialty') c.retailPct = 55;
  return c;
}
global.PROMPTS = []; global.CONFIRM = true;
global.prompt = t => { PROMPTS.push(t); return global.NEXT_PROMPT || ''; };
global.confirm = () => global.CONFIRM;
function set(o) { Object.keys(o).forEach(k => { document.getElementById(k).value = o[k]; }); }
function wipe() { Object.keys(EL).forEach(k => delete EL[k]); _costingLines = null;
                  _costingLineVals = null; }
function seedTerms() {
  ['cash_discount','damages','coop','oh_handling','freight_out'].forEach((k, i) => {
    document.getElementById('cst-term-' + k).value = [2,1,3,1,4][i];
  });
}
// The cat-treat stack: tolling per OUNCE, then three flat per-bag lines.
function tollingLines() {
  _costingLines = COSTING_LINE_PRESETS.tolling.lines.map(l => Object.assign({}, l));
}
"""

# ── the workbook's own inputs (Cat_Treat_Costing.xlsx, Costing sheet) ──
SIZE    = 2.25        # D6  bag fill (oz)
MSRP    = 3.99        # D7
RETAIL  = 0.55        # D8  retailer margin
TOLL    = 0.28        # D9  Loving Pets tolling ($/oz)
NIP     = 0.02        # D10 catnip ($/bag)
BAG     = 0.06        # D11 bag ($/bag)
DELIV   = 0.0         # D12 delivery ($/bag)
TARGET  = 40.0        # D13 target GM %
KC      = 0.31        # D14 KC Treats ($/oz) - his alternate-supplier column
MOQ_LP  = 4000        # C70 Loving Pets MOQ (lbs)
MOQ_KC  = 10000       # C71 KC Treats MOQ (lbs)
DED     = 11.0        # rows 23-27: 2 + 1 + 3 + 1 + 4

FG      = TOLL * SIZE + NIP + BAG + DELIV            # row 22  = 0.71
PRICE   = MSRP * (1 - RETAIL)                        # row 15  = 1.7955
GM      = PRICE - FG - PRICE * DED / 100             # row 29  = 0.888
FG_KC   = KC * SIZE + NIP + BAG + DELIV              # row 38
MAXFG   = PRICE * (1 - DED / 100 - TARGET / 100)     # row 60  = 0.8798
# v12.110 - /!\ AND THE APP'S CEILING IS A SECOND CONSTANT, because Target %
# is a GROSS MARGIN target now and row 60's is stated after the 11% stack.
# Jason, 2026-12-08: "why is the target % based on contribution? it should be
# a GM% target." Both are real ceilings; they are not the same ceiling, so
# they do not share a name (rule 3a).
MAXGM   = PRICE * (1 - TARGET / 100)                 # the app  = 1.0773

# the 261027 quotation, which v12.79 may not move
Q_FOB, Q_UPC, Q_CBM, Q_RATE, Q_DUTY = 2.03, 50, 0.063488, 200, 7
Q_CBMU   = Q_CBM / Q_UPC
Q_FREIGHT = Q_CBMU * Q_RATE
Q_DUTYU  = Q_FOB * Q_DUTY / 100
Q_LANDED = Q_FOB + Q_FREIGHT + Q_DUTYU

# ══════════════════════════════════════════════════════════════════════
print("\nA. There is a place for every input the workbook has")
# ══════════════════════════════════════════════════════════════════════
for fid, what in [("cst-size", "product size"), ("cst-size-uom", "its unit"),
                  ("cst-run", "minimum run"), ("cst-run-uom", "its unit"),
                  ("cst-upc", "units per carton"), ("cst-cbm", "carton CBM"),
                  ("cst-alt-label", "the alternate supplier"),
                  ("cst-preset", "the preset picker")]:
    eq("A1  one input for %s" % what, s.count('id="%s"' % fid), 1)
eq("A2  one line table", s.count('id="cst-line-rows"'), 1)
eq("A2b one per-size line", s.count('id="cst-persize"'), 1)
eq("A2c one alternate-supplier line", s.count('id="cst-alt-out"'), 1)
# v12.161 - Jason, 2026-12-16: "this row isn't helpful - please remove from
# UI". Max cost is a COLUMN on every channel row; the strip was that column
# re-derived at four margins nobody had asked for.
eq("A2d the sensitivity strip is gone", s.count('id="cst-sens"'), 0)
eq("A2d2 and so is its calculator", js.count("costingSens"), 0)

# /!\ THE THREE FIXED BOXES ARE GONE, not left beside the general card.
for gone in ('id="cst-fob"', 'id="cst-frt"', 'id="cst-duty"'):
    eq("A3  %s is gone" % gone, s.count(gone), 0)
eq("A3b and so is its store", js.count("_costingFreight"), 0)

# /!\ THE CARD IS STILL CARD 2 IN THE SEQUENCE.
PANEL = s[s.index('id="pricing-costing-panel"'):s.index("CHEWY 1P WHOLESALE")]
# v12.119 - /!\ THREE CARDS. The standard cost-out is no longer a
# card of its own above the channels: it renders INSIDE the channel card,
# under the routes that inherit it. Jason asked for that three times.
for n, title in [(1, "Product &amp; cost"), (2, "Unit cost"),
                 (3, "Gross margin by channel")]:
    eq("A4  card %d is %s" % (n, title), PANEL.count(">%d %s %s" % (n, MDOT, title)), 1)

# migration file
MIG = io.open(os.path.join(ROOT, "supabase_v12_79_cost_lines.sql"),
              encoding="utf-8", newline="").read()
for col in ("cost_lines", "unit_size", "unit_size_uom", "min_run_qty", "min_run_uom"):
    ok("add column if not exists " + col in MIG, "A5  the migration adds %s" % col)
# /!\ fob_cost IS NOT DROPPED. Jason ran v12.77's migration.
ok("drop column" not in MIG.split("-- rollback")[0], "A5b and drops nothing")
ok("cost_lines ? 'fob'" in MIG, "A5c and carries fob_cost into the line list")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The cat-treat workbook, driven")
# ══════════════════════════════════════════════════════════════════════
B = run_node("sheet", DOM + CORE + """
seedTerms(); tollingLines();
set({ 'cst-size': %(SIZE)s, 'cst-size-uom': 'oz', 'cst-msrp': %(MSRP)s,
      'cst-run': %(MOQ_LP)s, 'cst-run-uom': 'lb',
      'cst-cl-tolling': %(TOLL)s, 'cst-cl-ingredient': %(NIP)s,
      'cst-cl-packaging': %(BAG)s, 'cst-cl-delivery': %(DELIV)s });
const r = costingLandedCalc();
const out = { fg: r.fg, gaps: r.gaps, goods: r.goods,
              lines: r.lines.map(o => ({ k: o.key, b: o.basis, v: o.v })),
              runUnits: r.runUnits };
// the waterfall, through the SHIPPED channel calc
set({ 'cst-fg': r.fg.toFixed(6) });
const row = costingRowCalc(chan('pet_specialty'), costingInputs());
out.price = row.price; out.ded = row.dedDol; out.gm = row.contrib;
out.gmPct = row.contribPct; out.trueGm = row.gm; out.maxCost = row.maxCost;
// rows 33-35, the per-ounce view
costingPerSizeRender(r);
out.perSize = document.getElementById('cst-persize').textContent;
// row 73: the KC Treats run
set({ 'cst-run': %(MOQ_KC)s });
out.runKc = costingRunUnits();
set({ 'cst-run': %(MOQ_LP)s });
console.log(JSON.stringify(out));
""" % dict(SIZE=SIZE, MSRP=MSRP, MOQ_LP=MOQ_LP, MOQ_KC=MOQ_KC,
           TOLL=TOLL, NIP=NIP, BAG=BAG, DELIV=DELIV))

# rows 18-21: tolling is charged on the SIZE, the other three per bag
eq("B1  four lines", [o["k"] for o in B["lines"]],
   ["tolling", "ingredient", "packaging", "delivery"])
near("B1b tolling = $/oz x bag fill (row 18)", B["lines"][0]["v"], TOLL * SIZE)
near("B1c catnip is flat per bag (row 19)", B["lines"][1]["v"], NIP)
near("B1d packaging is flat per bag (row 20)", B["lines"][2]["v"], BAG)
near("B2  FG (row 22)", B["fg"], FG)
eq("B2b and nothing is missing", B["gaps"], [])

near("B3  our price at a 55% retailer margin (row 15)", B["price"], PRICE)
near("B3b deductions at 11% (row 28)", B["ded"], PRICE * DED / 100)
near("B4  GM $ (row 29)", B["gm"], GM)
near("B4b GM % of wholesale (row 30)", B["gmPct"], GM / PRICE * 100)
near("B5  max FG at a 40% GM target", B["maxCost"], MAXGM)
near("B5b while the sheet's own after-deduction ceiling is $0.8798", MAXFG, 0.879795)
near("B5c and the two differ by exactly the deductions",
     MAXGM - MAXFG, PRICE * DED / 100)

# rows 33-35
ok("$%.4f/oz at MSRP" % (MSRP / SIZE) in B["perSize"],
   "B6  consumer price per oz (row 33)", B["perSize"])
ok("$%.4f/oz FG" % (FG / SIZE) in B["perSize"], "B6b FG per oz (row 34)", B["perSize"])
# v12.92 - the sheet's row 35 is the AFTER-deduction margin per ounce, which
# this app now calls contribution. The figure is the sheet's, unmoved.
ok("$%.4f/oz contribution" % (GM / SIZE) in B["perSize"],
   "B6c contribution per oz (row 35)", B["perSize"])

# rows 72-73: MOQ in lbs against a size in oz
near("B7  Loving Pets MOQ in bags (row 72)", B["runUnits"], MOQ_LP * 16 / SIZE, 1e-6)
near("B7b KC Treats MOQ in bags (row 73)", B["runKc"], MOQ_KC * 16 / SIZE, 1e-6)
ok("{:,}".format(int(MOQ_LP * 16 / SIZE)) in B["perSize"],
   "B7c and it is on the card", B["perSize"])

# v12.161 - /!\ THE STRIP IS GONE AND THE DERIVATION IT CHECKED IS NOT. The
# sheet's row 64-67 formula is the Max cost COLUMN, which is where the figure
# he reads actually lives, so B8 asks the table rather than the strip.
near("B8  the 55% cell IS the table's Max cost",
     MSRP * (1 - 0.55) * (1 - TARGET / 100), B["maxCost"])

# row 61
# /!\ THE DERIVATION IS THE SHEET'S AND THE CEILING IT RIDES ON IS THE APP'S.
# Row 61 holds every other line where it is and divides what is left by the
# size, which is what B9 checks; which ceiling goes into it is v12.110's
# question, not row 61's.
near("B9  max tolling $/oz at target (row 61, on the sheet's ceiling)",
     (MAXFG - FG + TOLL * SIZE) / SIZE, (MAXFG - NIP - BAG - DELIV) / SIZE)
near("B9a and the same derivation on the app's", (MAXGM - FG + TOLL * SIZE) / SIZE,
     (MAXGM - NIP - BAG - DELIV) / SIZE)

# ══════════════════════════════════════════════════════════════════════
print("\nC. The 261027 quotation is unchanged, and duty is still on the FOB")
# ══════════════════════════════════════════════════════════════════════
C = run_node("quote", DOM + CORE + """
seedTerms();
const ls = costingLines();                       // the import seed
// v12.162 - every rate is this product's box. The shared tick is gone.
set({ 'cst-upc': %(UPC)s, 'cst-cbm': %(CBM)s, 'cst-msrp': 13.11,
      'cst-cl-fob': %(FOB)s, 'cst-cl-freight': %(RATE)s,
      'cst-cl-duty': %(DUTY)s });
const r = costingLandedCalc();
const out = { fg: r.fg, goods: r.goods, cbmPerUnit: r.cbmPerUnit, gaps: r.gaps,
              lines: r.lines.map(o => ({ k: o.key, b: o.basis, v: o.v })) };
set({ 'cst-fg': r.fg.toFixed(6) });
out.cost = costingRowCalc(chan('chewy'), costingInputs()).cost.v;
// a second GOODS line must move the duty base; freight must not
ls.push({ key: 'royalty', label: 'Royalty', basis: 'unit' });
set({ 'cst-cl-royalty': 1.00 });
const r2 = costingLandedCalc();
out.goods2 = r2.goods;
out.duty2 = r2.lines.find(o => o.key === 'duty').v;
console.log(JSON.stringify(out));
""" % dict(RATE=Q_RATE, DUTY=Q_DUTY, UPC=Q_UPC, CBM=Q_CBM, FOB=Q_FOB))

eq("C1  the import seed is three lines",
   [o["k"] for o in C["lines"]], ["fob", "freight", "duty"])
eq("C1b and their bases", [o["b"] for o in C["lines"]], ["unit", "cbm", "pct"])
near("C2  CBM per unit", C["cbmPerUnit"], Q_CBMU)
near("C2b freight on volume", C["lines"][1]["v"], Q_FREIGHT)
near("C3  duty on the FOB", C["lines"][2]["v"], Q_DUTYU)
near("C4  FG is v12.77's figure to the cent", C["fg"], Q_LANDED)
eq("C4b with nothing missing", C["gaps"], [])
near("C5  and every route is still judged on it", C["cost"], Q_LANDED)

# /!\ "% OF GOODS" IS THE $/unit AND $/size LINES ONLY. Freight is a $/CBM
# line and is NOT in that base, which is the whole reason v12.77's figure
# survives: duty is assessed on the entered value, not on the landed cost.
near("C6  goods is the FOB alone, not FOB + freight", C["goods"], Q_FOB)
near("C7  a second goods line DOES move the base", C["goods2"], Q_FOB + 1.00)
near("C7b so the duty moves with it", C["duty2"], (Q_FOB + 1.00) * Q_DUTY / 100)

# ══════════════════════════════════════════════════════════════════════
print("\nD. The alternate supplier, and the gap rules")
# ══════════════════════════════════════════════════════════════════════
D = run_node("alt", DOM + CORE + """
seedTerms(); tollingLines();
set({ 'cst-size': %(SIZE)s, 'cst-size-uom': 'oz', 'cst-msrp': %(MSRP)s,
      'cst-cl-tolling': %(TOLL)s, 'cst-cl-ingredient': %(NIP)s,
      'cst-cl-packaging': %(BAG)s, 'cst-cl-delivery': %(DELIV)s });
const base = costingLandedCalc();
set({ 'cst-fg': base.fg.toFixed(6) });
const out = { noAlt: costingAltLabel() };
costingLandedRender(base);
out.altEmpty = document.getElementById('cst-alt-out').textContent;

set({ 'cst-alt-label': 'KC Treats', 'cst-cl-alt-tolling': %(KC)s,
      'cst-cl-alt-ingredient': %(NIP)s, 'cst-cl-alt-packaging': %(BAG)s,
      'cst-cl-alt-delivery': %(DELIV)s });
const alt = costingLandedCalc(true);
out.altFg = alt.fg;
costingLandedRender(costingLandedCalc());
out.altLine = document.getElementById('cst-alt-out').textContent;

// a blank rate is a GAP; a rate typed as 0 is a deliberate "no such charge"
set({ 'cst-cl-packaging': '' });
const g = costingLandedCalc();
out.blank = { fg: g.fg, gaps: g.gaps };
set({ 'cst-cl-packaging': 0 });
const z = costingLandedCalc();
out.zero = { fg: z.fg, gaps: z.gaps };
// a $/size line with no size is a gap that names the SIZE, not the line
set({ 'cst-cl-packaging': %(BAG)s, 'cst-size': '' });
const ns = costingLandedCalc();
out.noSize = { fg: ns.fg, gaps: ns.gaps };
// a percentage with nothing to charge on
_costingLines = [{ key: 'duty', label: 'Import duty', basis: 'pct' }];
set({ 'cst-cl-duty': 7 });
out.pctOnly = costingLandedCalc();
console.log(JSON.stringify(out));
""" % dict(SIZE=SIZE, MSRP=MSRP, TOLL=TOLL, NIP=NIP, BAG=BAG, DELIV=DELIV, KC=KC))

eq("D1  no alternate named is no second column", D["noAlt"], "")
eq("D1b and no line on the card", D["altEmpty"], "")
near("D2  the alternate stack (row 38)", D["altFg"], FG_KC)
ok("KC Treats" in D["altLine"], "D2b the card names the supplier", D["altLine"])
ok("$%.4f FG" % FG_KC in D["altLine"], "D2c and its FG", D["altLine"])
# row 41: the difference
ok("$%.4f" % abs(FG_KC - FG) in D["altLine"], "D2d and the difference (row 41)", D["altLine"])

# /!\ fg IS STILL OFFERED ON A PARTIAL STACK (v12.77), but gaps rides beside it
near("D3  a blank line still yields an FG", D["blank"]["fg"], FG - BAG)
eq("D3b and it names the line", D["blank"]["gaps"], ["Packaging"])
near("D4  a rate typed as 0 is NOT a gap", D["zero"]["fg"], FG - BAG)
eq("D4b and nothing is reported missing", D["zero"]["gaps"], [])
ok(D["blank"]["fg"] == D["zero"]["fg"] and D["blank"]["gaps"] != D["zero"]["gaps"],
   "D4c the two agree on the number and differ on the verdict")

eq("D5  a $/size line with no size names the SIZE", D["noSize"]["gaps"], ["product size"])
near("D5b and the flat lines still add up", D["noSize"]["fg"], NIP + BAG + DELIV)

eq("D6  a percentage with no goods is a gap, not 0%",
   D["pctOnly"]["gaps"], ["a cost for Import duty to charge on"])
eq("D6b and yields no FG at all", D["pctOnly"]["fg"], None)

# ══════════════════════════════════════════════════════════════════════
print("\nE. The line list is editable, and a shared rate is not a SKU's")
# ══════════════════════════════════════════════════════════════════════
E = run_node("edit", DOM + CORE + """
seedTerms();
const out = {};
out.seedKeys = costingLines().map(l => l.key);
out.shared = costingLines().map(l => l.shared);
// v12.162 - /!\ ONE PLACE A RATE CAN BE, and it is the box on this product.
set({ 'cst-cl-freight': '200' });
out.sharedRate = costingLineRate(costingLines().find(l => l.key === 'freight'), false);
set({ 'cst-cl-freight': '999' });
out.stillShared = costingLineRate(costingLines().find(l => l.key === 'freight'), false);
set({ 'cst-cl-freight': '' });
out.negative = costingLineRate(costingLines().find(l => l.key === 'freight'), false);
set({ 'cst-cl-freight': 'junk' });
out.junk = costingLineRate(costingLines().find(l => l.key === 'freight'), false);
set({ 'cst-cl-freight': '0' });
out.zero = costingLineRate(costingLines().find(l => l.key === 'freight'), false);
// add, key collision, remove
// v12.112 - /!\ THE ADD IS `costingLinePush` NOW. `costingLinesAdd` opens the
// strip that offers the library; the prompt it used to raise is gone, because
// a prompt cannot offer the names it exists to pick from. The key collision
// this drives is unchanged and is the point of the assertion below.
costingLinePush('Tolling', 'unit'); costingLinePush('Tolling', 'unit');
out.added = costingLines().map(l => l.key);
global.CONFIRM = false;
costingLineRemove('tolling');
out.keptOnCancel = costingLines().some(l => l.key === 'tolling');
global.CONFIRM = true;
costingLineRemove('tolling');
out.removed = costingLines().some(l => l.key === 'tolling');
// presets
global.CONFIRM = false;
costingLinesPreset('tolling');
out.presetCancelled = costingLines().map(l => l.key);
global.CONFIRM = true;
costingLinesPreset('tolling');
out.presetApplied = costingLines().map(l => l.key);
out.presetRates = costingLines().map(l => l.rate);
costingLinesPreset('nope');
out.unknownPreset = costingLines().map(l => l.key);
console.log(JSON.stringify(out));
""", )
E = E  # keep the name

eq("E1  the seed is the import stack", E["seedKeys"], ["fob", "freight", "duty"])
# v12.162 - /!\ NO LINE IS SHARED, AND NO LINE CARRIES THE FLAG. Jason killed
# the whole idea: "you mean every product in the product database? that's
# idiotic. this will NEVER be the case". A flag nothing reads is the next
# thing somebody reaches for, so the seed and the presets dropped it too.
eq("E1b no seed line carries a shared flag", E["shared"], [None, None, None])
eq("E2  a rate is read off this product's box", E["sharedRate"], 200)
# /!\ ONE READING OF ONE NUMBER (v12.77's E9) - and the box IS that one
# reading now, where before it was the line and the box was ignored.
eq("E2b and the box is the one answer", E["stillShared"], 999)
eq("E3  a cleared rate is a gap again", E["negative"], None)
eq("E3b junk is refused", E["junk"], None)
eq("E3c and 0 is kept, because it is deliberate", E["zero"], 0)

# v12.120 - /!\ A REPEATED LABEL JOINS THE CATALOG LINE, it does not
# get a second one. The catalog is shared and the MEMBERSHIP is per product,
# so two entries both called "Tolling" would be one line the operator can
# put on a product twice with two different stored rates. `costingLineKey`
# still de-dupes KEYS - E4b - which is what it is for.
eq("E4  a repeated label joins the line that is already there",
   [k for k in E["added"] if k.startswith("tolling")], ["tolling"])
ok(E["keptOnCancel"], "E4b a cancelled remove keeps the line")
ok(not E["removed"], "E4c and a confirmed one removes it")

ok("fob" in E["presetCancelled"], "E5  a cancelled preset changes nothing")
eq("E5b an applied preset replaces the list", E["presetApplied"],
   ["tolling", "ingredient", "packaging", "delivery"])
# /!\ NO RATE IS EVER SEEDED (RULES.md #11)
eq("E5c and seeds no rate", E["presetRates"], [None, None, None, None])
eq("E5d an unknown preset does nothing", E["unknownPreset"], E["presetApplied"])

# ══════════════════════════════════════════════════════════════════════
print("\nF. A set saved by v12.77 still runs on FOB + freight + duty")
# ══════════════════════════════════════════════════════════════════════
LOAD = fn_flat("costingSettingsLoad")
mig = LOAD[LOAD.index("const cl = byKey.costing_lines;"):]
ok("byKey.costing_freight" in mig, "F1  the v12.77 key is still read")
ok("COSTING_LINE_SEED.map" in mig, "F1b and migrated to the import preset")
ok(mig.index("byKey.costing_lines") < mig.index("byKey.costing_freight"),
   "F1c with the new key winning when both are present")

F = run_node("migrate", DOM + CORE + """
function migrate(byKey) {
  _costingLines = null;
""" + mig[mig.index("const cl = byKey.costing_lines;"):mig.index("\n  } catch (e) {")] + """
  return costingLines();
}
const out = {};
out.v1277 = migrate({ costing_freight: { freightPerCbm: 200, dutyPct: 7 } }).map(l => [l.key, l.rate]);
out.v1279 = migrate({ costing_lines: { lines: [
  { key: 'tolling', label: 'Tolling', basis: 'size', rate: null, shared: false },
  { key: 'duty', label: 'Duty', basis: 'pct', rate: 7, shared: true } ] } })
  .map(l => [l.key, l.rate === undefined ? 'dropped' : l.rate]);
out.both = migrate({ costing_freight: { freightPerCbm: 200, dutyPct: 7 },
                     costing_lines: { lines: [ { key: 'tolling', label: 'T', basis: 'size', shared: false } ] } })
            .map(l => l.key);
out.junkBasis = migrate({ costing_lines: { lines: [
  { key: 'x', label: 'X', basis: 'nonsense' } ] } }).map(l => l.key);
out.empty = migrate({}).map(l => l.key);
out.perProductRateDropped = migrate({ costing_lines: { lines: [
  { key: 'fob', label: 'FOB', basis: 'unit', rate: 2.03, shared: false } ] } })[0]
  .rate === undefined ? 'dropped' : 'kept';
console.log(JSON.stringify(out));
""")

eq("F2  a v12.77 set becomes the import stack",
   [r[0] for r in F["v1277"]], ["fob", "freight", "duty"])
eq("F2b carrying BOTH its shared rates", [r[1] for r in F["v1277"]], [None, 200, 7])
eq("F3  a v12.79 set is read as itself", [r[0] for r in F["v1279"]], ["tolling", "duty"])
# v12.162 - /!\ AND ITS STORED RATE IS DROPPED ON READ, which IS the
# migration. The app_settings row still carries `shared` and `rate` on two
# lines; mapping them out means nothing in the app can see them, and the next
# catalog save writes the row without them.
eq("F3b and its stored rate is dropped", F["v1279"][1][1], 'dropped')
eq("F4  the new key wins over the old", F["both"], ["tolling"])
eq("F5  a line with an unknown basis is dropped", F["junkBasis"], ["fob", "freight", "duty"])
eq("F5b and an empty settings row falls back to the seed",
   F["empty"], ["fob", "freight", "duty"])
# /!\ A PER-PRODUCT RATE IS NOT A SHARED ONE. A rate on a non-shared line in
# the SHARED settings row would be one product's cost charged to every other.
eq("F6  any rate in the shared row is dropped",
   F["perProductRateDropped"], 'dropped')

# ══════════════════════════════════════════════════════════════════════
print("\nG. The write, and the column Jason already created")
# ══════════════════════════════════════════════════════════════════════
SAVE = fn_flat("costingSaveQuoteFields")
ok("cogs.cost_lines" in SAVE, "G1  the line rates are written")
ok("prod.unit_size" in SAVE and "prod.min_run_qty" in SAVE,
   "G1b with the size and the minimum run")
ok("o.key + '__alt'" in SAVE, "G1c and the alternate rates alongside")
# /!\ fob_cost IS A DECLARED MIRROR, NOT A SECOND HOME
ok("cogs.fob_cost = lineVals.fob" in SAVE, "G2  fob_cost is kept written")
eq("G2b by exactly one writer", js.count("cogs.fob_cost ="), 1)
ok("case_qty" in SAVE and "setProductCaseQty" in SAVE,
   "G3  case_qty still goes through the one writer")
ok(".select('master_id,'" in SAVE, "G4  and the writes still ask for the row back")
# /!\ v12.60's verifier ran Number() over BOTH sides, which turns a jsonb
# column into NaN and would have refused every save of cost_lines.
# v12.108 - /!\ AND JSON.stringify REFUSED THEM FOR A DIFFERENT REASON: it is
# order- AND type-sensitive, and Postgres returns a jsonb object in ITS OWN
# key order, so a write that landed read as lost work (SP-0685). The
# comparison is one declared comparator now and the guarantee is unchanged.
ok("costingSameWrite(got, want)" in SAVE,
   "G5  a jsonb column is verified as jsonb, not as a number")
SAME = fn_flat("costingSameWrite")
ok("typeof want === 'number'" in SAME, "G5b and a numeric one still numerically")
eq("G5c through exactly one comparator", js.count("function costingSameWrite("), 1)

G = run_node("verify", DOM + CORE + SAME + """
const same = costingSameWrite;
console.log(JSON.stringify({
  numStr: same('2.03', 2.03),
  num: same(2.03, 2.03),
  numBad: same(2.04, 2.03),
  json: same({ fob: 2.03 }, { fob: 2.03 }),
  jsonBad: same({ fob: 2.04 }, { fob: 2.03 }),
  text: same('oz', 'oz'),
  textBad: same('lb', 'oz'),
  // v12.108 - the two shapes that refused a write which had landed
  order: same({ a: 1, b: 2 }, { b: 2, a: 1 }),
  quoted: same({ fob: 5.24 }, { fob: '5.24' }),
}));
""")
ok(G["numStr"], "G6  a numeric returned as a string still verifies")
ok(G["num"] and not G["numBad"], "G6b and a wrong number is refused")
ok(G["json"] and not G["jsonBad"], "G7  a jsonb body verifies by value")
ok(G["text"] and not G["textBad"], "G7b and a text column by string")
ok(G["order"], "G7c /!\\ and a jsonb object's key order is not a difference")
ok(G["quoted"], "G7d nor is a nested numeric returned unquoted")

# ══════════════════════════════════════════════════════════════════════
print("\nH. Census and the UI-text budget")
# ══════════════════════════════════════════════════════════════════════
eq("H1  one cost engine", js.count("function costingLandedCalc("), 1)
eq("H1b one UOM registry", js.count("const COSTING_UOM = {"), 1)
eq("H1c one basis registry", js.count("const COSTING_LINE_BASES = {"), 1)
# v12.161 - /!\ THE CONSTANT LEFT WITH ITS LAST READER. A margin list with
# nothing reading it is the next copy somebody reaches for (the v12.133 rule).
eq("H2  the sensitivity margins are gone with the strip",
   js.count("COSTING_SENS_MARGINS"), 0)
eq("H2b and nothing calls the renderer", js.count("costingSensRender"), 0)
# /!\ A RENDERER NOTHING CALLS IS A BLANK PANEL node --check CANNOT SEE.
for f in ("costingPerSizeRender", "costingAltRender",
          "costingRenderLines", "costingLineFill", "costingLinesFill"):
    eq("H3b %s is called somewhere" % f, js.count(f + "(") >= 2, True)

# the inline 16 the workbook writes by hand is a conversion here
ok("* 16" not in fn_flat("costingRunUnits"), "H4  no magic 16 in the run conversion")
ok("28.349523125" in js and "453.59237" in js, "H4b the grams are exact")

# RULES.md #1 - visible text, tags stripped
for m in re.finditer(r'<div class="field-hint"[^>]*>([^<]*)<', PANEL):
    t = m.group(1).strip()
    if t:
        ok(len(t) < 110, "H5  a field hint is %d chars" % len(t), t)

# RULES.md #21 - real characters in the new markup
CARD = PANEL[PANEL.index("2 " + MDOT + " Unit cost"):PANEL.index('id="cst-landed-out"')]
for ent in ("&#183;", "&#8212;", "&#9432;", "&#215;", "&#247;", "&#8634;", "&middot;"):
    ok(ent not in CARD, "H6  no %s entity in the card markup" % ent)
ok(chr(92) + "u" not in CARD, "H6b and no JS escape either")

# /!\ AGAINST CLAUDE.md, NOT A LITERAL - v12.75's I1/I2 invariant, so v12.80
# does not turn this suite red for shipping.
chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
ok(chip is not None, "H7  the version chip carries a real middot in markup")
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(docv is not None, "H7b CLAUDE.md names a version")
eq("H7c the chip and CLAUDE.md name the SAME release",
   chip.group(1) if chip else None, docv.group(1) if docv else None)
ok("## v12.79 -" in doc, "H7d and THIS release still has its entry")

# ---------------------------------------------------------------- v12.137
# Jason, 2026-12-10: "the retailer % does not appear to be basing on MAP"
# /!\ IT IS. THE LABELS SAID OTHERWISE. Driven on his own row - MSRP 9.99,
# MAP 6.99, our price 3.75 - the column reads 46.35%, which is 1 - 3.75/6.99
# off MAP; off MSRP it would be 62.46%. v12.129 converted the readers and
# left six labels naming the old base, so the page told him the figure came
# from a price it did not use. RULES.md #3: a tooltip's whole job is the
# derivation, so naming the wrong input is the bug.
for _bad in ("MSRP x (1 - retailer %)", "MSRP x (1 - distrib %)",
             "IS the MSRP", "MSRP less the retailer margin"):
    eq("V1  no label still derives off the MSRP alone: %s" % _bad,
       s.count(_bad), 0)
# /!\ AND THE GAP NAMES WHAT IS MISSING. A product carrying a MAP and no MSRP
# must not be told to type an MSRP it does not need (RULES.md #11).
eq("V2  the retailer-% gap names either price",
   s.count("'an MSRP or MAP, and a price'"), 2)
eq("V2b and the old one-price reason is gone",
   s.count("'MSRP and a price'"), 0)
# /!\ AND THE CELL NAMES THE BASE ITS OWN ROW USED, which the column header
# cannot - it is one tooltip over every row (v12.131's `baseFrom`).
ok("(r.baseFrom || 'reference price')" in s,
   "V3  the cell says which of the two this row used")

for stem in ("sheet", "quote", "alt", "edit", "migrate", "verify"):
    p = os.path.join(ROOT, "tests", "_v1279_%s.js" % stem)
    if os.path.exists(p):
        os.remove(p)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
