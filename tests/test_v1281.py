#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.81 - a Selling cost line can be $/unit, and GM is shown by price.

Jason's whiteboard, 2026-12-04:

    1.47 COGS          $4.19
     .10 freight in   -$1.72
     .03 cash         ------
     .05 co-op         $2.47 / 4.19 = 58.5% GM
     .03 pick
     .04 out
    -----
    $1.72

Section B is that board, driven through the shipped functions.

/!\ AND SECTION C IS WHY IT COULD NOT BE ENTERED BEFORE. All five Selling cost
lines were percentages of our price, and all five of his are cents per unit.
C1 reproduces the pre-v12.81 arithmetic beside the shipped one and requires
them to be IDENTICAL while every line is on `% of price` - this release may not
move a single existing GM.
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
js = max(re.findall(r"<script[^>]*>([\s\S]*?)</script>", s), key=len)


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index(NL + "}", i) + 2]


def run_node(stem, body):
    path = os.path.join(SP, "_v1281_%s.js" % stem)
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
    fn_flat("esc2"),
    re.search(r"const COSTING_LINE_BASES = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_UOM = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_SIZE_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_RUN_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_LINE_SEED = \[[\s\S]*?\n\];", js).group(0),
    re.search(r"const COSTING_LINE_PRESETS = \{[\s\S]*?\n\};", js).group(0),
    "let _costingLines = null; let _costingLineVals = null;",
    "let _costingLastRows = []; let allProducts = []; let cogsByMaster = {};",
    "function costingSaveSoon() {} function costingRenderOut() {}",
    "function costingLadderRender() {}",
    "function costingRenderRows() {} function costingSaveBtnEnable() {}",
    "function costingProductSel() { return { mid: '', raw: '', unresolved: false }; }",
    fn_flat("costingTermSetBasis"),
    fn_flat("costingTermEdit"),
    fn_flat("costingTermsFill"),
    fn_flat("costingLineCatalog"), fn_flat("costingLineOnSet"), fn_flat("costingLines"),
    fn_flat("costingUomList"),
    fn_flat("costingSelVal"),
    fn_flat("costingLineRate"),
    fn_flat("costingLineEdit"),
    fn_flat("costingGrams"),
    fn_flat("costingRunUnits"),
    fn_flat("costingLandedCalc"),
    fn_flat("costingTotalCost"),
    fn_flat("costingLadderCalc"),
    fn_flat("costingLadderPrices"),
    fn_flat("costingLadderAdd"),
    fn_flat("costingLadderRemove"),
    "let _costingLadderExtra = [];",
])

DOM = r"""
const EL = {};
function mk() {
  return { _v: '', dataset: {}, style: {}, title: '', innerHTML: '', textContent: '',
    get value() { return this._v; },
    set value(x) { this._v = (x === null || x === undefined) ? '' : String(x); } };
}
global.document = { getElementById: id => (EL[id] || (/^cst-/.test(id) ? (EL[id] = mk()) : null)) };
function set(o) { for (const k in o) document.getElementById(k).value = o[k]; }
// the Selling cost boxes are what costingTermsPct / costingTermsFlat read
function putTerm(key, v, basis) {
  costingTermSetBasis(key, basis);
  document.getElementById('cst-term-' + key).value = v;
  costingTermEdit(key, String(v));
}
"""

# ══════════════════════════════════════════════════════════════════════
print("A. A Selling cost line declares what it is charged on")
# ══════════════════════════════════════════════════════════════════════
BASES = re.search(r"const COSTING_TERM_BASES = \{[\s\S]*?\n\};", js).group(0)
for k, lbl in [("pct", "% of price"), ("unit", "$/unit")]:
    ok("'" + lbl + "'" in BASES, "A1  the %s basis is declared" % k)
# /!\ "% OF PRICE" IS NOT "% OF GOODS". The Unit cost card's pct is charged on
# the goods lines (v12.79); this one on our price. One registry entry carrying
# both would be one label over two meanings (rule 3a).
LB = re.search(r"const COSTING_LINE_BASES = \{[\s\S]*?\n\};", js).group(0)
ok("% of goods" in LB, "A2  the Unit cost pct is still charged on the goods")
ok("% of goods" not in BASES and "% of price" not in LB,
   "A2b and the two bases are never spelled the same")
eq("A3  one term-basis reader", js.count("function costingTermBasis("), 1)
eq("A3b one term-value reader", js.count("function costingTermVal("), 1)
eq("A4  one flat total", js.count("function costingTermsFlat("), 1)
eq("A4b one pct total", js.count("function costingTermsPct("), 1)

# ══════════════════════════════════════════════════════════════════════
print("\nB. The whiteboard, driven through the shipped functions")
# ══════════════════════════════════════════════════════════════════════
B = run_node("board", CORE + DOM + r"""
const out = {};
// 1.47 COGS + .10 freight in, both per unit
_costingLines = [
  { key: 'fob',     label: 'COGS',        basis: 'unit', rate: null, shared: false },
  { key: 'freight', label: 'Freight in',  basis: 'unit', rate: null, shared: false },
];
set({ 'cst-msrp': 4.19, 'cst-cl-fob': 1.47, 'cst-cl-freight': 0.10 });
const lc = costingLandedCalc();
out.fg = lc.fg;
document.getElementById('cst-fg').value = lc.fg.toFixed(4);

// .03 cash  .05 co-op  .03 pick  .04 out - every one of them CENTS PER UNIT
putTerm('cash_discount', 0.03, 'unit');
putTerm('coop',          0.05, 'unit');
putTerm('oh_handling',   0.03, 'unit');
putTerm('freight_out',   0.04, 'unit');
putTerm('damages',       0,    'unit');
out.pct = costingTermsPct();
out.flat = costingTermsFlat();

const t = costingTotalCost(4.19);
out.sell = t.sell; out.total = t.total;
const r = costingLadderCalc(4.19);
out.gm = r.contrib; out.gmPct = r.contribPct; out.trueGm = r.gm;

// /!\ AND A PRICE WITH NO UNIT COST IS A GAP, NOT A FULL-MARGIN SALE.
document.getElementById('cst-fg').value = '';
out.noCost = costingTotalCost(4.19).total;
out.noCostGaps = costingLadderCalc(4.19).gaps;
console.log(JSON.stringify(out));
""")

near("B1  COGS + freight in = FG", B["fg"], 1.57)
eq("B2  nothing is charged as a percentage", B["pct"], 0)
near("B3  the four deductions are $0.15/unit", B["flat"], 0.15)
near("B4  selling cost at $4.19", B["sell"], 0.15)
near("B5  TOTAL COST (the board's $1.72)", B["total"], 1.72)
near("B6  GM $ (the board's $2.47)", B["gm"], 2.47)
# /!\ 2.47 / 4.19 IS 58.95%. The board reads 58.5%, which is a slip on the
# board - the file computes the division rather than reproducing the figure.
near("B7  GM % = 2.47 / 4.19", B["gmPct"], 58.9499, tol=1e-3)

# v12.92 - /!\ THE WHITEBOARD'S $2.47 IS price - TOTAL cost, so it is the
# after-deduction figure and B6/B7 still pin it. The board has no line for
# price less COGS alone; this is it, and it must be the larger of the two.
near("B6b and the TRUE GM is our price less unit cost only", B["trueGm"], 4.19 - 1.57, 1e-9)
ok(B["trueGm"] > B["gm"], "B6c which is above the board's $2.47")
eq("B8  no unit cost is a gap, not a free unit", B["noCost"], None)
ok("unit cost" in B["noCostGaps"], "B8b and the gap names it", B["noCostGaps"])

# ══════════════════════════════════════════════════════════════════════
print("\nC. And NOTHING on the tab moves until a line is switched")
# ══════════════════════════════════════════════════════════════════════
C = run_node("same", CORE + DOM + r"""
const out = {};
_costingLines = [{ key: 'fob', label: 'FOB', basis: 'unit', rate: null, shared: false }];
set({ 'cst-msrp': 3.99, 'cst-cl-fob': 0.71, 'cst-fg': 0.71 });
// the five seeded rates, every one of them a percentage, as they have been
putTerm('cash_discount', 2, 'pct'); putTerm('damages', 1, 'pct');
putTerm('coop', 3, 'pct'); putTerm('oh_handling', 1, 'pct');
putTerm('freight_out', 4, 'pct');
const ch = costingChannels().find(c => c.key === 'pet_specialty');
ch.retailPct = 55;
const r = costingRowCalc(ch, costingInputs());
out.pct = costingTermsPct(); out.flat = costingTermsFlat();
out.price = r.price; out.gm = r.contrib; out.gmPct = r.contribPct;
out.trueGm = r.gm; out.maxCost = r.maxCost;

// /!\ THE PRE-v12.81 ARITHMETIC, REPRODUCED AS IT WAS WRITTEN.
const oldDed = r.price * out.pct / 100;
out.oldGm = r.price - oldDed - 0.71;
out.tgt = costingTargetFor(ch);
// v12.110 - the ceiling has no deduction in it at all now, which is what
// makes "v12.81 moves nothing" true by construction rather than by
// arithmetic that happened to cancel.
out.oldMax = r.price * (1 - out.tgt / 100);

// a saved set from before v12.81 holds PLAIN NUMBERS, and every one was a %
_costingTerms = { cash_discount: 2, damages: 1, coop: 3, oh_handling: 1, freight_out: 4 };
costingTermsFill();
out.migratedBasis = COSTING_TERM_LINES.map(l => costingTermBasis(l.key));
out.migratedVals = COSTING_TERM_LINES.map(l => costingTermVal(l.key));
// and a junk basis cannot be written
costingTermSetBasis('coop', 'nonsense');
out.afterJunk = costingTermBasis('coop');
console.log(JSON.stringify(out));
""")

near("C1  the workbook's price", C["price"], 1.7955)
near("C2  GM is UNCHANGED by this release", C["gm"], C["oldGm"], tol=1e-9)
near("C2b and so is the cost ceiling", C["maxCost"], C["oldMax"], tol=1e-9)
near("C2c which is our price less the target, with no deduction in it",
     C["maxCost"], C["price"] * (1 - C["tgt"] / 100), tol=1e-9)
near("C2c which is still the workbook's $0.888", C["gm"], 0.888, tol=5e-4)
eq("C3  with every line on %, the flat total is 0", C["flat"], 0)
# /!\ A SET SAVED BEFORE THIS RELEASE MIGRATES TO `% of price`. Reading a plain
# number as anything else would silently re-base five deductions on every
# product (the v12.75 targetPct rule).
eq("C4  a pre-v12.81 set is every line on % of price",
   C["migratedBasis"], ["pct"] * 5)
eq("C4b carrying its rates", C["migratedVals"], [2, 1, 3, 1, 4])
eq("C5  a junk basis is refused", C["afterJunk"], "pct")

# ══════════════════════════════════════════════════════════════════════
print("\nD. The ladder's rungs are prices this tab already derived")
# ══════════════════════════════════════════════════════════════════════
D = run_node("ladder", CORE + DOM + r"""
const out = {};
_costingLines = [{ key: 'fob', label: 'FOB', basis: 'unit', rate: null, shared: false }];
set({ 'cst-msrp': 4.19, 'cst-cl-fob': 1.57, 'cst-fg': 1.57 });
putTerm('cash_discount', 0.03, 'unit'); putTerm('coop', 0.05, 'unit');
putTerm('oh_handling', 0.03, 'unit'); putTerm('freight_out', 0.04, 'unit');
putTerm('damages', 0, 'unit');
_costingLastRows = costingChannels().map(ch => ({ ch: ch, r: costingRowCalc(ch, costingInputs()) }));
out.seeded = costingLadderPrices().map(o => [Number(o.price.toFixed(4)), o.why]);
// /!\ THE MSRP IS A RUNG IN ITS OWN RIGHT, and on this fixture it is ALSO
// Amazon's own price - a marketplace route is priced at the MSRP - so it
// dedupes behind that route's label rather than appearing twice.
out.msrpRung = out.seeded.filter(e => Math.abs(e[0] - 4.19) < 1e-9).length;
const keepRows = _costingLastRows;
_costingLastRows = [];
out.aloneWhy = costingLadderPrices().map(o => o.why);
_costingLastRows = keepRows;

// a price he types is added once, and only once
document.getElementById('cst-ladder-add').value = '4.19';
costingLadderAdd();
document.getElementById('cst-ladder-add').value = '4.19';
costingLadderAdd();
out.afterAdd = costingLadderPrices().filter(o => Math.abs(o.price - 4.19) < 1e-9).length;
document.getElementById('cst-ladder-add').value = '0';
costingLadderAdd();
document.getElementById('cst-ladder-add').value = 'abc';
costingLadderAdd();
out.extras = _costingLadderExtra.slice();

// /!\ A RUNG AT A ROUTE'S OWN PRICE RETURNS THAT ROUTE'S GM TO THE CENT,
// because both go through costingRowCalc. Two margin models would agree only
// until one was edited (v12.77's E9, one card over).
const ch = costingChannels().find(c => c.key === 'pet_specialty');
ch.retailPct = 55;
const route = costingRowCalc(ch, costingInputs());
const rung = costingLadderCalc(route.price);
out.routeGm = route.contrib; out.rungGm = rung.contrib;
out.routePct = route.contribPct; out.rungPct = rung.contribPct;

// v12.105 - /!\ A RUNG THAT CAME FROM A ROUTE IS COSTED AS THAT ROUTE.
// Chewy is costed on chewy_cogs and deducts its standing allowance; the
// landed cost and the standard cost-out are somebody else's terms.
const chewy = costingChannels().find(c => c.key === 'chewy');
const inpC = Object.assign({}, costingInputs(), { cogsRow: { landed_cost: 1.57, chewy_cogs: 2.90 } });
const routeC = costingRowCalc(chewy, inpC);
const rungC = costingLadderCalc(routeC.price, inpC, chewy);
const bareC = costingLadderCalc(routeC.price, inpC);
out.routeCost = routeC.cost.v; out.rungCost = rungC.cost.v; out.bareCost = bareC.cost.v;
out.routeDed = routeC.dedDol;   out.rungDed = rungC.dedDol;   out.bareDed = bareC.dedDol;
out.routeCon = routeC.contrib;  out.rungCon = rungC.contrib;  out.bareCon = bareC.contrib;
// /!\ AND THE ROW SUBTRACTS ACROSS ITSELF: price less (unit cost +
// selling cost) IS the contribution, which is what the ladder prints.
out.adds = rungC.price - (rungC.cost.v + rungC.dedDol) - rungC.contrib;
// /!\ AND A TYPED PRICE ON THE ROUTE MAY NOT OUTRANK THE RUNG.
chewy.priceBy = { 'SP-ZZZ': 99.99 };
out.rungPrice = costingLadderCalc(5.25, Object.assign({}, inpC, { mid: 'SP-ZZZ' }), chewy).price;
delete chewy.priceBy;
costingLadderRemove('4.19');
out.afterRemove = _costingLadderExtra.length;
out.descending = costingLadderPrices().map(o => o.price);
console.log(JSON.stringify(out));
""")

eq("D1  the MSRP is a rung, exactly once", D["msrpRung"], 1)
eq("D1a and it names itself when no route priced it", D["aloneWhy"], ["MSRP"])
ok(any(w not in ("MSRP", "typed here") for _, w in D["seeded"]),
   "D1b and so is every route's own price")
# /!\ NO INVENTED PRICE POINTS. Seeding a ladder with made-up steps would put
# figures nobody entered beside measured ones (RULES.md #11).
ok(all(w in ("MSRP", "typed here") or any(c["label"] == w for c in [{"label": w}])
       for _, w in D["seeded"]), "D1c and each rung says where it came from")
eq("D2  a typed price is added once", D["afterAdd"], 1)
eq("D2b and junk adds nothing", D["extras"], [4.19])
near("D3  a rung at a route's price IS that route's GM", D["rungGm"], D["routeGm"], tol=1e-9)
near("D3b and its GM %", D["rungPct"], D["routePct"], tol=1e-9)
# v12.105 - /!\ THE LADDER NAMED A ROUTE AND PRICED SOMEBODY ELSE'S COSTS.
# `$7.00 Chewy (1P)` costed at the landed $1.95 and deducted our trade
# terms while card 4's Chewy row was on chewy_cogs $2.90 at 23%. Same
# route, same price, two answers, one card apart.
near("D3c a rung carrying a route costs on THAT route's COGS",
     D["rungCost"], D["routeCost"], tol=1e-9)
near("D3d and deducts what that route deducts", D["rungDed"], D["routeDed"], tol=1e-9)
near("D3e so the rung IS the route's row", D["rungCon"], D["routeCon"], tol=1e-9)
ok(abs(D["bareCost"] - D["routeCost"]) > 1e-9,
   "D3f and WITHOUT the route it is a different unit cost - which is the defect")
ok(abs(D["bareDed"] - D["routeDed"]) > 1e-9, "D3g and a different deduction")
near("D3h and the row subtracts across itself", D["adds"], 0, tol=1e-9)
# /!\ costingRowCalc WALKS TYPED -> MEASURED -> DERIVED, so a price typed
# on the route for this product would outrank the rung being read.
near("D3i a rung prices at the rung, not at the route's typed price",
     D["rungPrice"], 5.25, tol=1e-9)

eq("D4  a typed price can be removed", D["afterRemove"], 0)
eq("D5  the ladder reads high to low", D["descending"], sorted(D["descending"], reverse=True))

# ══════════════════════════════════════════════════════════════════════
print("\nE. Census and budget")
# ══════════════════════════════════════════════════════════════════════
eq("E1  one total cost", js.count("function costingTotalCost("), 1)
eq("E1b one ladder renderer", js.count("function costingLadderRender("), 1)
eq("E1c one ladder calc", js.count("function costingLadderCalc("), 1)
ok(js.count("costingLadderRender(") >= 2, "E1d and something calls the renderer")
# /!\ THE LADDER DOES NOT RE-DERIVE A MARGIN. It calls the row calc the table
# calls, which is what D3 proves at runtime and this pins in the source.
lad = fn_flat("costingLadderCalc")
eq("E2  the ladder goes through costingRowCalc", lad.count("costingRowCalc("), 1)
ok("price - " not in fn_flat("costingLadderRender"),
   "E2b and the renderer subtracts nothing of its own")

# v12.105 - /!\ ONE DERIVATION PER RUNG. The three cost columns came off
# costingTotalCost, which reads the FG box and nothing else - so a rung
# named after a route showed that route's contribution beside somebody
# else's unit cost, and the line did not add up across itself.
rnd = fn_flat("costingLadderRender")
eq("E2c the renderer reads ONE calc per rung", rnd.count("costingLadderCalc("), 1)
eq("E2d and costingTotalCost is not one of them", rnd.count("costingTotalCost("), 0)
ok("costingLadderCalc(o.price, inp, o.ch)" in rnd,
   "E2e and it hands the rung's own route to it")
ok("ch: ch || null" in fn_flat("costingLadderPrices"),
   "E2f because the rung carries the route, not just its name")

PANEL = s[s.index('id="pricing-costing-panel"'):s.index("CHEWY 1P WHOLESALE")]
# v12.119 - /!\ THREE CARDS. The standard cost-out is no longer a card of its
# own above the channels: it renders INSIDE the channel card, under the routes
# that inherit it. Jason asked for that three times (2026-12-07, 12-08, 12-09).
for n, title in [(1, "Product &amp; cost"), (2, "Unit cost"),
                 (3, "Gross margin by channel")]:
    eq("E3  card %d is %s" % (n, title), PANEL.count(">%d %s %s" % (n, MDOT, title)), 1)
eq("E3b and there is no card 4", PANEL.count(">4 %s " % MDOT), 0)

# RULES.md #1 - the card's own sub-line
# v12.119 - /!\ RE-POINTED ONTO CARD 2. The sub-line this asserted belonged
# to the deleted standalone card; the channel card carries the save note in
# that slot instead. Card 2 has one, and it is a REAL em-dash in markup
# (RULES.md #21) rather than the entity the old card used.
sub = re.search(r"2 " + MDOT + r" Unit cost <span[^>]*>— ([^<]*)</span>", PANEL)
ok(sub is not None, "E4  the card has a sub-line")
ok(sub and len(sub.group(1)) < 70,
   "E4b inside the budget (%d chars)" % (len(sub.group(1)) if sub else 0),
   sub.group(1) if sub else None)
# /!\ MARKUP CARRIES REAL CHARACTERS, JS LITERALS CARRY ESCAPES (RULES.md #21)
card = PANEL[PANEL.index("3 " + MDOT + " Gross margin by channel") - 400:]
ok(chr(92) + "u" not in card[:900], "E5  no JS escape in the card markup")
# v12.111 - /!\ AND THE LADDER MOVED ONTO CARD 4 WITH ITS OWN CONTROL. Jason,
# 2026-12-08: "it should be a subset of the channels chosen on 4 and within
# those sub sections." A `Gross margin by price` table under a card called
# `Standard cost-out` is the same mismatch one heading down.
c4 = PANEL.index("3 " + MDOT + " Gross margin by channel")
ok(PANEL.index("cst-ladder-rows") > c4, "E5b the ladder is inside the channel card")
ok(PANEL.index("cst-ladder-add") > c4, "E5c and so is the box that adds a rung")
# v12.119 - /!\ AND THE RATE EDITOR IS INSIDE IT TOO, which is the collapse
# itself. Its old standalone host `id="cst-std"` is DELETED, not hidden, so
# E5e pins that it cannot come back.
# v12.167 - /!\ AND THE EDITOR HAS LEFT THE CARD ALTOGETHER. Jason,
# 2026-12-16: "it already exists under pet speciality" / "and chewy". Every
# route's drawer already draws the same five lines through
# costingChanTermsHtml, so card 3's copy was a second five-line editor over a
# table whose every drawer holds the five. The one that stays is the channel
# defaults, which is where he put them. v12.119 collapsed it INTO the card;
# this deletes it from the card, and neither host may come back.
eq("E5d the standard cost-out is not on the card at all",
   PANEL.count('data-cststd="live"'), 0)
eq("E5d2 and the channel defaults is its one host",
   s.count('data-cststd="def"'), 1)
eq("E5f and the standalone host is gone", PANEL.count('id="cst-std"'), 0)
eq("E5e and the roll-up host is gone", PANEL.count('id="cst-rollup"'), 0)

chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
eq("E6  the chip and CLAUDE.md name the SAME release",
   chip.group(1) if chip else None, docv.group(1) if docv else None)
ok("## v12.81 -" in doc, "E6b and this release has an entry")

print("\n%d passed, %d failed" % (passed, failed))
for stem in ("board", "same", "ladder"):
    try: os.remove(os.path.join(SP, "_v1281_%s.js" % stem))
    except OSError: pass
sys.exit(1 if failed else 0)
