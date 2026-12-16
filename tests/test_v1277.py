#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.77 - a landed cost is FOB + freight + duty, and now there are boxes for it.

- **Jason, 2026-12-04**, with a factory quotation open beside the tab:
  *"i don't have a place to add those details here"*

/!\ SECTION B IS THE QUOTATION, DRIVEN. Every figure comes off the real
261027 kraft paper cat tunnel quote - FOB $2.03, 50 per master carton,
0.063488 CBM per carton - through the SHIPPED costingLandedCalc, and then
through the SHIPPED costingRowCalc, because the thing that matters is not
that the builder adds three numbers but that the number it makes is the one
every channel row is then judged on.

/!\ SECTION C IS THE GAP RULE. A freight rate nobody has typed is NOT a
freight rate of zero (RULES.md #11): costed at nothing, the margin reads too
good and the row looks like an answer. fg is still offered on a partial stack
because a quote with no duty rate yet is worth pricing - but gaps rides beside
it and the line on screen is orange and says which term is missing.

/!\ AND SECTION D IS "DON'T BREAK EXISTING" FOR THE ONE BOX THAT ALREADY
WORKED. cst-fg was an input before this release and some products carry a
landed cost with no quotation behind it. A builder that silently took that box
back would be a regression dressed as a feature, so a hand-typed figure wins
and the derived one is offered as a link.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

MDOT  = chr(0x00B7)
ARROW = chr(0x2199)
WARN  = chr(0x26A0)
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


def near(label, got, want, tol=1e-9):
    good = got is not None and abs(got - want) <= tol
    ok(good, label, None if good else "%s want %s" % (got, want))


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index("\n}", i) + 2]


# v12.79 - the three fixed boxes are three seed LINES now.
LINE_SEED = re.search(r"const COSTING_LINE_SEED = \[[\s\S]*?\n\];", js).group(0)
PRESETS = re.search(r"const COSTING_LINE_PRESETS = \{[\s\S]*?\n\};", js).group(0)
LINE_BASES = re.search(r"const COSTING_LINE_BASES = \{[\s\S]*?\n\};", js).group(0)
UOM = re.search(r"const COSTING_UOM = \{[\s\S]*?\n\};", js).group(0)
UOM_D = (re.search(r"const COSTING_SIZE_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0)
         + chr(10)
         + re.search(r"const COSTING_RUN_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0))


def const_block(name, close):
    i = js.index("const " + name + " = ")
    return js[i:js.index("\n" + close, i) + len(close) + 1]


def run_node(stem, body):
    path = os.path.join(ROOT, "tests", "_v1277_%s.js" % stem)
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


# ── the shipped code, lifted where it sits ────────────────────────────
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# /!\ ONE LIFT FOR TEN SUITES (RULES.md #24). A helper the shipped
# costing calc starts calling is one line in _costingcore.py now, not
# one edit per harness - which is what v12.96 and v12.98 each cost.
from _costingcore import SPINE

CORE = (chr(10)).join([
    SPINE,
    LINE_BASES,
    UOM,
    UOM_D,
    LINE_SEED,
    PRESETS,
    "let _costingLines = null; let _costingLineVals = null;",
    "function costingSaveSoon() { global.SAVES = (global.SAVES || 0) + 1; }",
    "function costingRenderOut() { global.OUTS = (global.OUTS || 0) + 1; }",
    # v12.78 - costingInputs reads the product box through one resolver now,
    # so the lift needs it (RULES.md #24: node --check passes a
    # cross-function reference that throws at runtime).
    fn_flat("productPickerLabel"),
    fn_flat("costingProductSel"),
    fn_flat("costingLineCatalog"), fn_flat("costingLineOnSet"), fn_flat("costingLines"),
    fn_flat("costingSelVal"),
    fn_flat("costingUomList"),
    fn_flat("costingLineRate"),
    fn_flat("costingLineEdit"),
    fn_flat("costingGrams"),
    fn_flat("costingRunUnits"),
    fn_flat("costingLineTip"),
    fn_flat("esc2"),
    fn_flat("costingAltLabel"),
    fn_flat("costingLineOutHtml"),
    fn_flat("costingLineOut"),
    fn_flat("costingRenderLines"),
    fn_flat("costingLineFill"),
    fn_flat("costingLinesFill"),
    fn_flat("costingLandedCalc"),
    fn_flat("costingFgManual"),
    fn_flat("costingFgTyped"),
    fn_flat("costingFgClearManual"),
    fn_flat("costingLandedApply"),
    fn_flat("costingLandedRender"),
    fn_flat("costingPerSizeCalc"),
    fn_flat("costingAltCalc"),
    fn_flat("costingPerSizeRender"),
    fn_flat("costingAltRender"),
    fn_flat("costingPrimaryPrice"),
    fn_flat("costingLandedClear"),
    fn_flat("setProductCaseQty"),
    fn_flat("costingSaveQuoteFields"),
])

# /!\ `.value` STRINGIFIES THE WAY HTMLInputElement DOES, or costingNum would
# be handed numbers it never sees in the browser and parseFloat would hide a
# bug the real page has. dataset is real too - it is what the manual flag is.
DOM = """
const EL = {};
function mk(id) {
  return { _v: '', dataset: {}, style: {}, title: '', innerHTML: '', textContent: '',
           get value() { return this._v; },
           set value(x) { this._v = (x === null || x === undefined) ? '' : String(x); },
           removeAttribute(a) { if (a === 'title') this.title = ''; } };
}
('cst-product cst-msrp cst-fg cst-fg-src cst-upc cst-cbm cst-landed-out cst-size '
 + 'cst-size-uom cst-run cst-run-uom cst-line-head cst-line-rows cst-persize '
 + 'cst-alt-out cst-alt-label cst-preset cst-cl-fob cst-cl-freight cst-cl-duty')
  .split(' ').forEach(id => { EL[id] = mk(id); });
['cash_discount','damages','coop','oh_handling','freight_out'].forEach((k, i) => {
  EL['cst-term-' + k] = mk(k); EL['cst-term-' + k].value = [2,1,3,1,4][i];
});
global.document = { getElementById: id => EL[id] || null };
function set(o) { Object.keys(o).forEach(k => { EL[k].value = o[k]; }); }
function clearAll() { 'cst-cl-fob cst-upc cst-cbm cst-cl-freight cst-cl-duty cst-msrp cst-fg'.split(' ')
  .forEach(id => { EL[id].value = ''; delete EL[id].dataset.manual; }); }
let STACK = null;
function chewyAllowanceStack() { return STACK; }
function getCostingAllowanceDateRange() { return { from: '2026-01-01', to: '2026-12-04' }; }
let allProducts = []; let cogsByMaster = {};
function chan(key) { return costingChannels().find(c => c.key === key); }
// v12.162 - the rates are BOXES again. Jason killed the shared tick, so a
// line's rate lives in its own box on this product and nowhere else. This
// reads it the way the shipped costingLandedCalc does: through costingNum.
function costingFreight() {
  const g = k => costingNum('cst-cl-' + k);
  return { freightPerCbm: g('freight'), dutyPct: g('duty') };
}
function costingFreightEdit(key, raw) {
  const k = key === 'freightPerCbm' ? 'freight'
          : key === 'dutyPct' ? 'duty' : key;
  const el = document.getElementById('cst-cl-' + k);
  if (el) el.value = String(raw == null ? '' : raw);
  costingLineEdit(k, false, raw);
}
function costingFreightFill() { costingRenderLines(); }

"""

# The 261027 quotation, as it reads.
FOB, UPC, CBM = 2.03, 50, 0.063488
RATE, DUTY = 200, 7          # fixture rates: a lane Jason has not set yet
CBM_U   = CBM / UPC                      # 0.00126976
FREIGHT = CBM_U * RATE                   # 0.253952
DUTY_U  = FOB * DUTY / 100               # 0.1421
LANDED  = FOB + FREIGHT + DUTY_U         # 2.426052

# ══════════════════════════════════════════════════════════════════════
print("\nA. There is a place to add them, and it is one card")
# ══════════════════════════════════════════════════════════════════════
# v12.79 - the per-product rate boxes are GENERATED, one per cost line, so
# the three that are still static markup are asserted there and the three
# seed lines are asserted on the renderer that writes them.
for fid, label in [("cst-upc", "units per master carton"), ("cst-cbm", "carton CBM"),
                   ("cst-size", "product size")]:
    eq("A1  one input for %s" % label, s.count('id="%s"' % fid), 1)
    ok('for="%s"' % fid in s, "A1b and it is labelled: %s" % fid)
eq("A1c one line table", s.count('id="cst-line-rows"'), 1)
for key in ("fob", "freight", "duty"):
    ok("'" + key + "'" in LINE_SEED, "A1d the seed still carries the %s line" % key)
ok("'cst-cl-' + o.key" in fn_flat("costingRenderLines"),
   "A1e and each line gets its own rate box")
eq("A2  one output line", s.count('id="cst-landed-out"'), 1)

# /!\ THE CARD IS NUMBERED INTO THE SEQUENCE, NOT APPENDED AFTER IT. Two
# cards both reading "2" one scroll apart is the kind of thing nobody reports
# and everybody trips on.
PANEL = s[s.index('id="pricing-costing-panel"'):s.index("CHEWY 1P WHOLESALE")]
# v12.119 - /!\ THREE CARDS. The standard cost-out is no longer a card of its
# own above the channels: it renders INSIDE the channel card, under the routes
# that inherit it. Jason asked for that three times (2026-12-07, 12-08, 12-09).
for n, title in [(1, "Product &amp; cost"), (2, "Unit cost"),
                 (3, "Gross margin by channel")]:
    pat = ">%d %s %s" % (n, MDOT, title)
    eq("A3  card %d is %s" % (n, title), PANEL.count(pat), 1)
eq("A3b and there is no card 4", PANEL.count(">4 %s " % MDOT), 0)
eq("A3c the standard cost-out is not a card of its own",
   PANEL.count("%s Standard cost-out" % MDOT), 0)

# /!\ UNITS PER CARTON IS case_qty. products.case_qty already means units per
# case and Inventory Planning's Cases column already divides by it, so a
# units_per_carton column would be one measure under two labels (rule 3a).
eq("A4  no second units-per-carton column exists", s.count("units_per_carton"), 0)
ok("case_qty" in fn_flat("costingSaveQuoteFields"),
   "A4b the builder writes the column that already means it")

# /!\ INBOUND FREIGHT IS NOT THE OUTBOUND LINE IN THE SELLING COST STACK. One
# is dollars per cubic metre, the other a percentage of our price - same word,
# two measures, and folding them together would be rule 3a broken on purpose.
terms = const_block("COSTING_TERM_LINES", "];")
ok("freight_out" in terms, "A5  the outbound freight line is untouched")
ok("freight_out" not in fn_flat("costingLandedCalc"),
   "A5b and the landed stack does not read it")
ok("$/CBM" in s, "A5c the inbound rate names its own unit")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The quotation, driven through the shipped builder")
# ══════════════════════════════════════════════════════════════════════
B = run_node("b", CORE + DOM + """
const out = {};
// /!\ v12.79 - a term's amount is on its LINE now, so the suite asks the line
// for it rather than expecting the return to name three of them.
const amt = (k, r) => { const l = (r.lines || []).find(x => x.key === k);
                        return l ? l.v : undefined; };
set({ 'cst-cl-fob': %r, 'cst-upc': %r, 'cst-cbm': %r });
costingFreightEdit('freightPerCbm', String(%r));
costingFreightEdit('dutyPct', String(%r));
const r = costingLandedCalc();
out.cbmPerUnit = r.cbmPerUnit; out.freightUnit = amt('freight', r);
out.dutyUnit = amt('duty', r); out.fg = r.fg; out.gaps = r.gaps;
out.fobUnit = amt('fob', r); out.goods = r.goods;

// the builder writes the FG box, and the FG box is what every channel reads
costingLandedApply();
out.fgBox = document.getElementById('cst-fg').value;
out.inputsFg = costingInputs().fg;
out.srcLine = document.getElementById('cst-fg-src').textContent;

// and the row calc then judges the routes on exactly that number
set({ 'cst-msrp': 13.11 });
const chewy = costingRowCalc(chan('chewy'), costingInputs());
out.chewyCost = chewy.cost.v; out.chewyOrigin = chewy.cost.origin;
out.chewyPrice = chewy.price; out.chewyGm = chewy.contrib;
out.chewyGmPct = chewy.contribPct; out.chewyTrueGm = chewy.gm;

// 3,000 pcs is 60 cartons, and the ocean rate is charged on volume
out.cartons = 3000 / r.upc;
out.totalCbm = 3000 * r.cbmPerUnit;
console.log(JSON.stringify(out));
""" % (FOB, UPC, CBM, RATE, DUTY))

near("B1  CBM per unit = 0.063488 / 50", B["cbmPerUnit"], CBM_U)
near("B2  freight per unit = CBM/unit x $200", B["freightUnit"], FREIGHT)
near("B3  duty per unit = 7% of the FOB, not of the landed", B["dutyUnit"], DUTY_U)
near("B4  FG = 2.03 + 0.253952 + 0.1421", B["fg"], LANDED)
# /!\ AND THE DUTY BASE IS THE FOB ALONE. Freight is a $/CBM line, so it is
# NOT in `goods` - the one property that keeps v12.77's arithmetic true on a
# stack that now has four bases.
near("B4c the goods base is the FOB, not the landed cost", B["goods"], FOB)
near("B4d so duty is 7% of exactly that", B["dutyUnit"], FOB * DUTY / 100.0)
eq("B4b and nothing is missing", B["gaps"], [])
eq("B5  the FG box is written to four places", B["fgBox"], "%.4f" % LANDED)
near("B5b and costingInputs reads it back", B["inputsFg"], round(LANDED, 4))
ok(ARROW in B["srcLine"], "B5c and the FG box says where it came from", B["srcLine"])

# /!\ THIS IS THE WHOLE POINT. The builder is not three sums on a card: the
# number it makes is the unit cost every route to market is then judged on.
near("B6  Chewy's unit cost IS the landed cost", B["chewyCost"], round(LANDED, 4))
eq("B6b and it says so", B["chewyOrigin"], "fg")
near("B7  Chewy's price at 53% off a $13.11 MSRP", B["chewyPrice"], 13.11 * 0.47)
near("B8  GM $/u after 23% allowances", B["chewyGm"],
     13.11 * 0.47 - 13.11 * 0.47 * 0.23 - round(LANDED, 4))

near("B9  3,000 pcs is 60 master cartons", B["cartons"], 60.0)
near("B9b and 3.80928 CBM", B["totalCbm"], 3.80928, tol=1e-6)
# 534 kg against 3.81 CBM: volume governs the rate, which is why the carton
# cube is an input at all and the item weight is not.
ok(B["totalCbm"] > 3000 * 0.178 / 1000, "B9c volume governs, not weight")

# ══════════════════════════════════════════════════════════════════════
print("\nC. A rate nobody typed is a GAP, not a rate of zero")
# ══════════════════════════════════════════════════════════════════════
C = run_node("c", CORE + DOM + """
const out = {};
const amt = (key, r) => { const l = (r.lines || []).find(x => x.key === key);
                          return l ? l.v : undefined; };
const snap = k => ({ gaps: k.gaps, fg: k.fg, freightUnit: amt('freight', k),
                     dutyUnit: amt('duty', k) });

clearAll(); _costingLines = null;
set({ 'cst-cl-fob': 2.03, 'cst-upc': 50, 'cst-cbm': 0.063488 });
costingLandedApply();
out.noRates = snap(costingLandedCalc());
out.noRatesLine = document.getElementById('cst-landed-out').innerHTML;
out.noRatesColor = document.getElementById('cst-landed-out').style.color;
out.noRatesTip = document.getElementById('cst-landed-out').title;

clearAll(); set({ 'cst-cl-fob': 2.03, 'cst-upc': 50, 'cst-cbm': 0.063488 });
costingFreightEdit('freightPerCbm', '0'); costingFreightEdit('dutyPct', '0');
costingLandedApply();
out.zeroRates = snap(costingLandedCalc());
out.zeroColor = document.getElementById('cst-landed-out').style.color;

clearAll();
costingLandedApply();
out.emptyLine = document.getElementById('cst-landed-out').innerHTML;
out.emptyFg = costingLandedCalc().fg;
out.emptyBox = document.getElementById('cst-fg').value;

clearAll(); set({ 'cst-cl-fob': 2.03, 'cst-upc': 0, 'cst-cbm': 0.063488 });
costingFreightEdit('freightPerCbm', '200');
out.zeroUpc = snap(costingLandedCalc());
console.log(JSON.stringify(out));
""")

eq("C1  no rates typed: both terms are gaps, each NAMED",
   sorted(C["noRates"]["gaps"]), ["Import duty", "Inbound freight"])
eq("C1b freight is null, never 0", C["noRates"]["freightUnit"], None)
eq("C1c duty is null, never 0", C["noRates"]["dutyUnit"], None)
near("C1d fg is still offered, as the FOB alone", C["noRates"]["fg"], FOB)
ok("not set" in C["noRatesLine"], "C1e and the line says which term is missing")
eq("C1f and it is orange", C["noRatesColor"], "var(--sp-orange)")
ok("costed at nothing" in C["noRatesTip"], "C1g the tooltip is blunt about it")

# /!\ A RATE TYPED AS ZERO IS A DELIBERATE "no such charge" - the same rule
# the five Selling cost lines already run on - and it must NOT read as unset.
eq("C2  rates typed as 0 are not gaps", C["zeroRates"]["gaps"], [])
eq("C2b and the terms are 0, not null", [C["zeroRates"]["freightUnit"],
                                         C["zeroRates"]["dutyUnit"]], [0, 0])
near("C2c so fg is the FOB, and says nothing is missing", C["zeroRates"]["fg"], FOB)
ok(C["zeroColor"] != "var(--sp-orange)", "C2d and the line is not a warning")

eq("C3  no FOB: fg is null, never 0", C["emptyFg"], None)
ok("Add a cost line rate" in C["emptyLine"], "C3b and the line asks for one")
eq("C3c and the FG box is left alone", C["emptyBox"], "")

# A carton holding 0 units cannot be divided by, and must not read as one unit.
ok("carton cube" in C["zeroUpc"]["gaps"],
   "C4  0 units per carton leaves the $/CBM line a gap", C["zeroUpc"]["gaps"])
eq("C4b and it is costed at nothing, not at zero", C["zeroUpc"]["freightUnit"], None)
eq("C4b and the freight term stays null", C["zeroUpc"]["freightUnit"], None)

# ══════════════════════════════════════════════════════════════════════
print("\nD. A hand-typed FG is not taken back")
# ══════════════════════════════════════════════════════════════════════
D = run_node("d", CORE + DOM + """
const out = {};
const box = document.getElementById('cst-fg');
const line = document.getElementById('cst-landed-out');

clearAll(); set({ 'cst-cl-fob': 2.03, 'cst-upc': 50, 'cst-cbm': 0.063488 });
costingFreightEdit('freightPerCbm', '200'); costingFreightEdit('dutyPct', '7');
costingLandedApply();
out.derived = box.value;

// he types a figure of his own
box.value = '0.99'; costingFgTyped(box);
out.manualFlag = costingFgManual();
out.afterTyping = box.value;

// and the builder must not take it back on the next keystroke on the card
costingFreightEdit('freightPerCbm', '250');
out.survives = box.value;
out.offered = line.innerHTML;
out.srcLine = document.getElementById('cst-fg-src').textContent;
out.tip = line.title;

// the link hands the box back
costingFgClearManual();
out.afterClear = box.value;
out.flagAfterClear = costingFgManual();

// and a programmatic refill from the catalogue is not a hand-typed figure
box.value = '1.11'; costingFgTyped(box);
out.flagBeforeRefill = costingFgManual();
console.log(JSON.stringify(out));
""")

eq("D1  the builder fills the box", D["derived"], "%.4f" % LANDED)
eq("D2  typing in it sets the manual flag", D["manualFlag"], True)
eq("D2b and the figure is his", D["afterTyping"], "0.99")
eq("D3  a later keystroke on the card does not take it back", D["survives"], "0.99")
ok("use it" in D["offered"], "D3b and the derived figure is OFFERED, not forced")
eq("D3c the FG box stops claiming the stack wrote it", D["srcLine"], "")
ok("typed by hand" in D["tip"], "D3d and the tooltip says why")
eq("D4  the link hands the box back", D["afterClear"], "%.4f" % (FOB + CBM / UPC * 250 + DUTY_U))
eq("D4b and clears the flag", D["flagAfterClear"], False)

# /!\ costingOnProduct FILLS cst-fg DIRECTLY from the catalogue. Leaving the
# flag set would carry one product's override onto the next one.
onprod = fn_flat("costingOnProduct")
ok("delete f.dataset.manual" in onprod,
   "D5  picking a product clears the manual flag")
ok("costingLandedClear()" in onprod,
   "D5b and New product empties the quote boxes rather than keeping the last one's")

# ══════════════════════════════════════════════════════════════════════
print("\nE. The two rates are shared, and they ship UNSEEDED")
# ══════════════════════════════════════════════════════════════════════
seed = LINE_SEED
# /!\ WHAT A LANE COSTS IS NOT THIS FILE'S TO INVENT - the grocery & mass
# precedent from v12.74. A seeded $200/CBM would put a made-up number into
# every product's cost and look exactly like a measured one.
# /!\ EVERY LINE IN EVERY PRESET, not only the two that used to be boxes.
ok(seed.count("rate: null") == seed.count("rate:"),
   "E1  no seed line carries a rate")
for p in ("import", "tolling"):
    blk = re.search(r"%s: \{[\s\S]*?\n  \] \}" % p, PRESETS)
    ok(blk is not None, "E1b the %s preset is declared" % p)
    ok(blk.group(0).count("rate: null") == blk.group(0).count("rate:"),
       "E1c and no %s line carries one either" % p)

load = fn_flat("costingSettingsLoad")
ok("'costing_lines'" in load, "E2  the settings read asks for the key")
# /!\ AND IT STILL READS v12.77's KEY, because a set saved by that release
# carries `costing_freight` and no line list at all. Blanking the stack for
# anyone who has already used the tab is the v12.75 targetPct rule.
ok("'costing_freight'" in load, "E2c and ASKS FOR the one v12.77 saved")
ok("byKey.costing_freight" in load, "E2d and migrates it")
# /!\ BOTH HALVES, IN ONE ASSERTION. The read asked for three keys while the
# migration read a fourth, so the path was dead: green in the suite that
# drives the function, blank on the tab that uses it.
keylist = re.search(r"\.in\('key', \[([^\]]*)\]\)", load)
ok(keylist is not None, "E2e the read declares its keys")
for k in re.findall(r"byKey\.(\w+)", load):
    ok(("'" + k + "'") in keylist.group(1),
       "E2f the read asks for every key it migrates: %s" % k)
ok("_costingLines = null;" in load,
   "E2b and a failed read drops the rates with the channel set")
save = fn_flat("costingSettingsSave")
ok("key: 'costing_lines'" in save, "E3  and the save writes it back")

E = run_node("e", CORE + DOM + """
const out = {};
out.seeded = Object.assign({}, costingFreight());
out.seededFob = costingLineRate(costingLines().find(l => l.key === 'fob'), false);
costingFreightEdit('freightPerCbm', '200');
costingFreightEdit('dutyPct', '7');
out.typed = Object.assign({}, costingFreight());
out.saves = global.SAVES || 0;
costingFreightEdit('dutyPct', '');
out.cleared = costingFreight().dutyPct;
costingFreightEdit('dutyPct', 'abc');
out.junk = costingFreight().dutyPct;
costingFreightEdit('dutyPct', '-4');
out.negative = costingFreight().dutyPct;
costingFreightEdit('dutyPct', '0');
out.zero = costingFreight().dutyPct;
costingLineEdit('nonsense', false, '99');
out.unknownKey = Object.keys(costingFreight()).sort();
out.unknownAdded = costingLines().length;

// /!\ THE ROWS HAVE TO BE DRAWN BEFORE A RATE CAN BE PUT BACK IN ONE. That
// is the v12.79b defect: the fill ran at boot, before the boxes existed.
_costingLineVals = { freight: 150, duty: 3 };
document.getElementById('cst-cl-freight').value = '';
document.getElementById('cst-cl-duty').value = '';
costingLineFill();
out.filled = [document.getElementById('cst-cl-freight').value,
              document.getElementById('cst-cl-duty').value];
_costingLineVals = {};
document.getElementById('cst-cl-freight').value = '';
document.getElementById('cst-cl-duty').value = '';
costingLineFill();
out.filledEmpty = [document.getElementById('cst-cl-freight').value,
                   document.getElementById('cst-cl-duty').value];
console.log(JSON.stringify(out));
""")

eq("E4  nothing is seeded", E["seeded"], {"freightPerCbm": None, "dutyPct": None})
eq("E4d and no per-product rate either", E["seededFob"], None)
eq("E4b typed rates are kept", E["typed"], {"freightPerCbm": 200, "dutyPct": 7})
# v12.162 - /!\ AND A RATE QUEUES NO SHARED SAVE, because it is not shared.
# This asserted the opposite while the tick existed. The rate goes down with
# the QUOTE - costingQuoteSave, on the box's own change handler - so a shared
# settings write here would be this product's figure written over everyone's.
eq("E4c a typed rate queues no shared save", E["saves"], 0)
# v12.163 - /!\ AND THE COMMIT IS ROUTED BY THE OPEN SCENARIO. A rate typed
# under a non-default scenario must NOT reach product_cogs: B is a quote being
# tried, and writing it there would move the FG every channel P&L costs on
# while nobody was looking at this card. costingScenCommit is the one place
# that decides, and on the default it calls costingQuoteSave as before.
_rowf = fn_flat("costingRenderLines")
ok("costingScenCommit()" in _rowf, "E4c2 the rate box commits on change")
ok("costingQuoteSave()" in fn_flat("costingScenCommit"),
   "E4c3 and the default scenario is the product's own cost")
eq("E5  a cleared rate is a gap again", E["cleared"], None)
eq("E5b junk is a gap, not NaN", E["junk"], None)
# v12.162 - /!\ A RATE BOX TAKES WHAT IS TYPED. The >= 0 refusal lived in
# the shared-rate editor and left with it; every OTHER rate box on this card
# - fob, jar, label, the lot - has read costingNum since v12.79 and has never
# refused a negative. One reading of a rate, not two.
eq("E5c a box takes what is typed, as every other rate box does",
   E["negative"], -4)
eq("E5d but 0 is a deliberate zero", E["zero"], 0)
eq("E6  an unknown key writes nothing", E["unknownKey"], ["dutyPct", "freightPerCbm"])
eq("E6b and does not invent a line", E["unknownAdded"], 3)
eq("E7  the boxes fill from the product's own saved rates",
   E["filled"], ["150", "3"])
eq("E7b and an unset rate leaves an empty box", E["filledEmpty"], ["", ""])

# /!\ AND BOOT NO LONGER CHASES A BOX THAT DOES NOT EXIST YET. The shared
# rates are put back by costingLineFill, which runs immediately after
# costingRenderLines writes the rows - one place that puts a value in a box,
# for both kinds of rate. H3b requires every renderer to have a caller.
fill = fn_flat("costingLineFill")
ok("_costingLineVals" in fill, "E8  the fill reads the product's own store")
ok("l.shared" not in fill, "E8a and there is no shared branch left in it")
ok("cst-cl-" in fill, "E8b into the generated box")
eq("E8c and the renderer calls it", fn_flat("costingRenderLines").count("costingLineFill("), 1)

# /!\ ONE READING OF THE RATE. costingFreightEdit is the only place that
# decides what a typed rate MEANS, so the stack reads the store it writes -
# not the input box a second time. Reading the box again would agree with
# the store only while a keystroke was what last moved it, and every other
# path (a settings load, a reset, another operator's change) would leave
# the stack costing a rate the card is no longer showing.
calcfn = fn_flat("costingLandedCalc")
eq("E9  the stack reads the LINE", calcfn.count("costingLineRate("), 1)
# /!\ AND NEVER A RATE BOX, FOR EITHER KIND OF RATE. v12.77 could only pin
# the two fixed ids; a generated box makes the whole family checkable, so a
# second reading cannot creep back in on a per-product rate either.
eq("E9b and never a rate box", len(re.findall(r"costingNum\('cst-cl-", calcfn)), 0)
# /!\ EXACTLY ONE READER, AND IT IS THE ACCESSOR. A per-product rate has no
# store - the box IS where it lives until the save - so the guarantee is not
# "nobody reads the box", it is "one function does, and everything else asks
# that function". v12.77's defect was a SECOND reader beside the store.
eq("E9c exactly one function reads a rate box",
   len(re.findall(r"costingNum\('cst-cl-", js)), 1)
ok("costingNum('cst-cl-" in fn_flat("costingLineRate"),
   "E9c2 and it is costingLineRate")
eq("E9d and one function validates a typed rate",
   js.count("function costingLineEdit("), 1)
eq("E9e one function answers what a rate IS",
   js.count("function costingLineRate("), 1)

# ══════════════════════════════════════════════════════════════════════
print("\nF. The quote rides along behind the one product writer")
# ══════════════════════════════════════════════════════════════════════
F = run_node("f", CORE + DOM + r"""
const out = {};
let SENT = [];
let FAIL = null;
let ROWS = undefined;
// /!\ eq() IS AWAITED DIRECTLY BY setProductCaseQty AND HAS .select() CALLED
// ON IT BY THE VERIFIED WRITER, which is what supabase-js's builder does.
function result(payload) {
  const p = Promise.resolve(payload);
  p.select = () => Promise.resolve(payload);
  return p;
}
global.getSB = async () => ({
  from: t => ({ update: d => ({ eq: (c, v) => {
    SENT.push({ table: t, data: d, on: v });
    if (FAIL) return result({ data: null, error: FAIL });
    return result({ data: ROWS === undefined
      ? [Object.assign({ master_id: v }, d)] : ROWS, error: null });
  } }) })
});
allProducts = [{ master_id: 'SP-0681', title: 'Paper Cat Tunnel', case_qty: 12 }];
cogsByMaster = { 'SP-0681': { landed_cost: 2.43 } };
// the caches a case_qty write has to reach, and the surfaces it has to tell
let records = [{ master_id: 'SP-0681', case_qty: 12 }];
let AUDIT = [], RENDERS = 0;
function logAudit(a, b) { AUDIT.push([a, b]); }
function renderInventoryTbl() { RENDERS++; }
function ipPageVisible() { return true; }

(async () => {
  clearAll(); set({ 'cst-cl-fob': 2.03, 'cst-upc': 50, 'cst-cbm': 0.063488 });
  out.full = await costingSaveQuoteFields('SP-0681');
  out.fullSent = SENT.slice();
  out.cached = [allProducts[0].carton_cbm, allProducts[0].case_qty,
                cogsByMaster['SP-0681'].fob_cost];
  out.records = records[0].case_qty;
  out.audit = AUDIT.map(a => a[0]);
  out.caseAudit = (AUDIT.find(a => a[0] === 'product.case_qty') || [])[1];
  out.renders = RENDERS;

  // /!\ ABSENT MEANS UNTOUCHED, NOT NULL (v12.04). A blank box must never
  // wipe a figure the product already carries.
  SENT = []; clearAll(); set({ 'cst-cl-fob': 2.03 });
  out.fobOnly = await costingSaveQuoteFields('SP-0681');
  out.fobOnlySent = SENT.slice();

  SENT = []; clearAll();
  out.nothing = await costingSaveQuoteFields('SP-0681');
  out.nothingSent = SENT.length;

  SENT = []; clearAll(); set({ 'cst-cl-fob': 2.03 });
  out.noMid = await costingSaveQuoteFields('');
  out.noMidSent = SENT.length;

  // the migration has not been run yet
  SENT = []; FAIL = { message: "column product_cogs.fob_cost does not exist" };
  clearAll(); set({ 'cst-cl-fob': 2.03 });
  out.preMigration = await costingSaveQuoteFields('SP-0681');

  FAIL = { message: "network unreachable" };
  out.otherError = await costingSaveQuoteFields('SP-0681');

  // 50.4 units per carton is not a thing
  SENT = []; FAIL = null; clearAll(); set({ 'cst-upc': 50.4 });
  allProducts[0].case_qty = 12; records[0].case_qty = 12;
  await costingSaveQuoteFields('SP-0681');
  out.rounded = SENT[0].data.case_qty;
  // and a case pack that has not changed sends no write at all
  SENT = []; clearAll(); set({ 'cst-upc': 50 });
  await costingSaveQuoteFields('SP-0681');
  out.unchangedSent = SENT.length;

  // /!\ A 204 IS NOT A SAVE (v12.60). PostgREST answers a no-match UPDATE
  // exactly as it answers one that changed a row.
  clearAll(); set({ 'cst-cl-fob': 2.03 });
  ROWS = [];
  out.noMatch = await costingSaveQuoteFields('SP-0681');
  ROWS = [{ master_id: 'SP-0681', fob_cost: 2.03 },
          { master_id: 'SP-0681', fob_cost: 2.03 }];
  out.twoRows = await costingSaveQuoteFields('SP-0681');
  ROWS = [{ master_id: 'SP-0681', cost_lines: { fob: 2.03, freight: null, duty: null }, fob_cost: 9.99 }];
  out.wrongValue = await costingSaveQuoteFields('SP-0681');
  // /!\ AND A jsonb THAT CAME BACK CARRYING SOMETHING ELSE IS REFUSED TOO.
  // v12.60's verifier ran Number() over both sides, which turns a jsonb into
  // NaN and would have called this a save.
  ROWS = [{ master_id: 'SP-0681', cost_lines: { fob: 9.99, freight: null, duty: null }, fob_cost: 2.03 }];
  out.wrongJson = await costingSaveQuoteFields('SP-0681');
  // a numeric that comes back as a STRING, the way PostgREST sends them
  ROWS = [{ master_id: 'SP-0681', cost_lines: { fob: 2.03, freight: null, duty: null }, fob_cost: '2.0300' }];
  out.stringNumeric = await costingSaveQuoteFields('SP-0681');
  ROWS = undefined;
  console.log(JSON.stringify(out));
})();
""")

# /!\ case_qty IS ITS OWN WRITE, because it is NOT this tab's column. It goes
# through setProductCaseQty, which mirrors into `records` and logs the audit -
# the two things a plain update beside carton_cbm would have dropped.
eq("F1  a full quote writes case_qty, the cube and the FOB",
   [x["table"] for x in F["fullSent"]], ["products", "products", "product_cogs"])
eq("F1b the case pack goes through the one writer", F["fullSent"][0]["data"],
   {"case_qty": 50})
eq("F1c products gets only the cube", F["fullSent"][1]["data"], {"carton_cbm": CBM})
# v12.120 - /!\ cost_lines IS THE MEMBERSHIP, NOT ONLY THE RATES. A key
# carrying an explicit null says *this line is on this product, with no rate
# yet* - which is the whole mechanism that makes the line list per-product.
# Dropping the unrated keys would put the line back on every other product.
MEMB = {"fob": FOB, "freight": None, "duty": None}
eq("F1d product_cogs gets the FOB", F["fullSent"][2]["data"],
   {"cost_lines": MEMB, "fob_cost": FOB})
eq("F1d2 /!\\ and the unrated lines ride as explicit nulls, not dropped",
   sorted(k for k, v in F["fullSent"][2]["data"]["cost_lines"].items() if v is None),
   ["duty", "freight"])
# /!\ AND THE MIRROR IS WRITTEN FROM THE SAME FIGURE, IN THE SAME UPDATE. A
# mirror that can disagree with what it mirrors is a second home for one fact
# (rule 3a), and two updates could land one and lose the other.
eq("F1e fob_cost mirrors cost_lines.fob exactly",
   F["fullSent"][2]["data"]["fob_cost"],
   F["fullSent"][2]["data"]["cost_lines"]["fob"])
eq("F1e all on the master id", sorted(set(x["on"] for x in F["fullSent"])), ["SP-0681"])
eq("F1f and no warning", F["full"], "")
eq("F1g the in-memory catalogue is patched, not re-queried",
   F["cached"], [CBM, 50, FOB])
# /!\ `records` IS WHAT THE INVENTORY GRID DIVIDES BY (v7.34). A write that
# reached the database and not this array leaves the Cases column serving the
# old divisor until a reload.
eq("F1h and `records` is mirrored, so the Cases column is not stale",
   F["records"], 50)
ok("product.case_qty" in F["audit"], "F1i the case pack keeps its audit history")
eq("F1j and the entry names the tab that set it",
   F["caseAudit"]["source"], "costing_tab")
eq("F1k and the from/to is the real change", [F["caseAudit"]["from"],
   F["caseAudit"]["to"]], [12, 50])
ok("product.landed_quote" in F["audit"], "F1l and the quote itself is audited")
ok(F["renders"] >= 1, "F1m a visible Inventory grid is repainted", F["renders"])

eq("F2  a blank box sends nothing for that field",
   [x["table"] for x in F["fobOnlySent"]], ["product_cogs"])
eq("F2b so products is not touched at all",
   [x["data"] for x in F["fobOnlySent"]], [{"cost_lines": MEMB, "fob_cost": FOB}])
eq("F3  no quote at all sends no write", F["nothingSent"], 0)
eq("F3b and reports nothing", F["nothing"], "")
eq("F4  no master id sends no write", F["noMidSent"], 0)

# /!\ THE PRODUCT IS ALREADY SAVED WHEN THIS RUNS. A failure here must report
# itself and must never read as a product that did not save (v10.19).
ok("supabase_v12_77_landed_cost.sql" in F["preMigration"],
   "F5  a missing column names the migration", F["preMigration"])
ok(WARN in F["preMigration"], "F5b and it is flagged")
ok("did not save" in F["otherError"] and "unreachable" in F["otherError"],
   "F5c any other error surfaces as itself", F["otherError"])
ok("supabase_v12_77" not in F["otherError"],
   "F5d and does not blame the migration")
eq("F6  a fractional case qty is rounded, not stored", F["rounded"], 50)
eq("F6b an unchanged case pack sends no write", F["unchangedSent"], 0)

# /!\ THE v12.60 RULE: A WRITE THAT MATCHED NOTHING MAY NOT READ AS ONE
# THAT SAVED. Both rows exist in practice - saveProduct has just landed the
# product and upserted its product_cogs row - so this changes no outcome
# today. It changes what happens the one time it does not.
ok("matched 0 rows" in F["noMatch"], "F7  a no-match write is refused", F["noMatch"])
ok("matched 2 rows" in F["twoRows"], "F7b so is a write that hit two rows", F["twoRows"])
ok("fob_cost came back as 9.99" in F["wrongValue"],
   "F7c and a row carrying something else is refused by name", F["wrongValue"])
ok("cost_lines came back as" in F["wrongJson"],
   "F7c2 and so is a jsonb carrying something else", F["wrongJson"])
# /!\ POSTGREST SENDS NUMERICS AS STRINGS. A === comparison here would
# refuse every real save (the v12.62 fixture lesson).
eq("F7d a numeric returned as a string still verifies", F["stringNumeric"], "")
writer = fn_flat("costingSaveQuoteFields")
eq("F7e one verified-write helper", writer.count(".select('master_id,"), 1)
# /!\ setProductCaseQty IS NOT CONVERTED, and that is written down rather
# than quietly done: it is v10.14's write, it is on v12.60's own list of ~20
# unconverted products writers, and it is now SHARED with the Chewy Cost tab -
# so verifying it is a behaviour change on a surface nobody reported.
eq("F7f and the shared case_qty writer is deliberately left on v12.60's list",
   fn_flat("setProductCaseQty").count(".select("), 0)

# ══════════════════════════════════════════════════════════════════════
print(chr(10) + "I. One case_qty writer, and the Chewy tab calls it too")
# ══════════════════════════════════════════════════════════════════════
# /!\ chewyCaseSave HAS BEEN THE ONLY WRITER OF THIS COLUMN SINCE v10.14, and
# the first cut of this release copied its update and left behind the mirror,
# the audit entry and the repaint. Copying is what hard rule #1 forbids: the
# core is lifted and both surfaces call it.
eq("I1  the column is updated in exactly one place",
   js.count("update({ case_qty:"), 1)
eq("I1b in the one writer", fn_flat("setProductCaseQty").count("update({ case_qty:"), 1)
chewy = fn_flat("chewyCaseSave")
ok("setProductCaseQty(masterId, val, 'chewy_cost_tab')" in chewy,
   "I2  the Chewy tab delegates")
eq("I2b and keeps no copy of the update", chewy.count("from('products')"), 0)
eq("I2c nor of the mirror", chewy.count("r.case_qty = val"), 0)
eq("I2d nor of the audit", chewy.count("logAudit('product.case_qty'"), 0)
# its own input handling, alert and repaint are the TABLE's, not the column's
ok("alert('Could not save units per case" in chewy, "I2e its alert stays")
ok("renderChewyPnlCost();" in chewy, "I2f and its repaint stays")
eq("I3  the Costing tab delegates too",
   fn_flat("costingSaveQuoteFields").count("setProductCaseQty("), 1)
eq("I3b and never updates the column itself",
   fn_flat("costingSaveQuoteFields").count("case_qty:"), 0)
eq("I4  one audit action for the column", js.count("logAudit('product.case_qty'"), 1)

opener = fn_flat("costingOpenProductCard")
# v12.107 - /!\ AND NOW THERE IS NO PATH AT ALL. The update path went in
# v12.97 and the create path in v12.107, so this button writes nothing and the
# ORDER these assertions were about has nothing left to order. What the
# section protects is unchanged: the quote is written by one function, from
# one place, and it is not this button.
eq("G1  the button carries no quote write", opener.count("costingSaveQuoteFields("), 0)
eq("G1b nor a product write", opener.count("from('products')"), 0)
eq("G1c nor the card's own writer", opener.count("saveProduct("), 0)
ok("await openProductModal(inp.mid);" in opener, "G1d it opens the card and stops")
eq("G1e and the create path is gone from the file", js.count("costingSaveAsProduct"), 0)
# /!\ ONE WRITER OF THE QUOTE, AND IT IS THE ON-CHANGE SAVER (v12.97).
eq("G2  one caller of the quote writer", js.count("costingSaveQuoteFields("), 2)
saver = fn_flat("costingQuoteSave")
eq("G2b which is costingQuoteSave", saver.count("costingSaveQuoteFields("), 1)
# /!\ AND IT RESOLVES THE PICKER RATHER THAN TRUSTING THE BOX, so a half-typed
# search cannot write one product's quotation onto another (the v12.80 rule).
ok("const sel = costingProductSel();" in saver and "if (!sel.mid) return;" in saver,
   "G2c and it refuses without a resolved product")

# ══════════════════════════════════════════════════════════════════════
print("\nH. The export carries the stack, and the census holds")
# ══════════════════════════════════════════════════════════════════════
# v12.87 - the rows are built in costingExportModel now.
csv = fn_flat("costingExportModel") + fn_flat("costingWriteCsv")
# /!\ v12.80 REPLACED A ONE-LINE SUMMARY WITH THE WATERFALL ITSELF, and the
# old line was DEAD anyway - it read lc.fob / lc.freightUnit / lc.dutyUnit,
# all removed in v12.79, so it printed "no quote entered" on a costed product.
# The guarantee is unchanged and better served: the file carries the
# DERIVATION, not just the answer (RULES.md #12).
ok("'Cost waterfall'" in csv,
   "H1  the CSV carries the stack line by line (RULES.md #12)")
ok("o.rate == null ? 'not set' : o.rate" in csv,
   "H1b each line's rate, and a gap says so")
ok("'Carton CBM'" in csv and "'Units per master carton'" in csv,
   "H1c and the carton figures the $/CBM line divides")
ok("'FG (finished goods cost)'" in csv, "H1d down to the FG they add up to")
ok("costingLandedCalc()" in csv, "H1d read from the shipped builder, not re-derived")

eq("H2  one landed builder", js.count("function costingLandedCalc("), 1)
eq("H2b one applier", js.count("function costingLandedApply("), 1)
eq("H2c one rate accessor", js.count("function costingLineRate("), 1)
eq("H2d one rate editor", js.count("function costingLineEdit("), 1)
eq("H2e one line list", js.count("function costingLines("), 1)
# /!\ THE FG BOX IS STILL ONE BOX. A second cost input beside it would be the
# divergence every one of these releases exists to stop.
eq("H3  one FG input", s.count('id="cst-fg"'), 1)
eq("H3b and one reader of it", js.count("costingNum('cst-fg')"), 1)

# RULES.md #1 - the visible line is the stack, and everything else is title.
render = fn_flat("costingLandedRender")
ok("el.title = tip.join(' ')" in render, "H4  the derivation is a tooltip")
ok("Add a cost line rate to build an FG cost here." in render,
   "H4b and the empty state is one short sentence")
# /!\ AND A GAP RIDES INLINE ONLY BESIDE A FIGURE. With nothing priced every
# line is a gap, and printing them all put 133 characters of prose on a line
# whose whole job is to show the stack (RULES.md #1). The title still names
# every one of them.
ok("if (parts.length) { for (const g of r.gaps)" in render,
   "H4d the gap list is inline only when something is priced")
ok("r.gaps.join(', ')" in render, "H4e and the title names them regardless")
def visible(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", html)).strip()
for lbl, html in [("a stack with two gaps", C["noRatesLine"]),
                  ("the empty state", C["emptyLine"])]:
    v = visible(html)
    ok(len(v) < 110, "H4c %s is inside the budget (%d chars)" % (lbl, len(v)), v)

ok(os.path.exists(os.path.join(ROOT, "supabase_v12_77_landed_cost.sql")),
   "H5  the migration is written")
mig = io.open(os.path.join(ROOT, "supabase_v12_77_landed_cost.sql"),
              encoding="utf-8").read()
ok("add column if not exists carton_cbm" in mig, "H5b products.carton_cbm")
ok("add column if not exists fob_cost" in mig, "H5c product_cogs.fob_cost")
ok("units_per_carton" not in mig, "H5d and no second units-per-carton column")
ok("drop column" in mig, "H5e with a rollback beside it")


# ---------------------------------------------------------------- v12.135b
# Jason, 2026-12-10: "i have to scroll over to remove these channels. just
# make the center pane wider here"
# /!\ v7.12 TOOK THIS CAP OFF THE P&L PAGE AND PRICING KEPT ITS OWN COPY.
# It was the only one of the six sub-views still capped, and it carries the
# widest table in the app - seventeen columns whose last one is the remove x.
_views = ("amazon", "shopify", "walmart", "chewy", "cogs", "pricing")
for _v in _views:
    _i = s.index('id="pnl-view-%s"' % _v)
    _seg = s[_i:_i + 400]
    ok("max-width:1" not in _seg,
       "W1  the %s P&L view is not width-capped" % _v)
eq("W1b and no px cap survives anywhere on the P&L page",
   s[s.index('id="page-pnl"'):s.index('id="page-pnl"') + 200000]
   .count("max-width:1200px"), 0)

for stem in "bcdef":
    p = os.path.join(ROOT, "tests", "_v1277_%s.js" % stem)
    if os.path.exists(p):
        os.remove(p)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
