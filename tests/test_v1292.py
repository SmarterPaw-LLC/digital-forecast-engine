#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.92 - GM is revenue less COGS. The after-deduction figure is Contribution.

- **Jason, 2026-12-07:** *"why does it say 'margin before deduct'? this is what
  GM is! it is literally revenue - COGS. the GM% you have is closer to a
  contribution %. I DON'T UNDERSTAND WHY WE ARE GOING ROUND AND AROUND WITH
  THIS"*

He is right twice over. A gross margin IS revenue less COGS, and the figure
v12.74 put the `GM` name on - our price less DEDUCTIONS less unit cost - is a
contribution measure. v12.91 made it worse by inventing `Margin before deduct`
for the real one instead of fixing the name that was wrong.

The name was not coined here. The Amazon P&L has declared this chain since
v4.x: `Contribution Profit` = "Net Proceeds - Total COGS", and
`Contribution %` = "Contribution Profit / Net Sales", sub-labelled
"(net proceeds - COGS) / net sales". With our price as the top line and the
deductions as what separates it from net proceeds, that is this arithmetic
exactly - so the label is REUSED verbatim (CLAUDE.md rule #3).

/!\ THE GUARANTEE THIS RELEASE TURNS ON IS SECTION B: **not one number moves.**
Every figure on the card is the figure it was before; only the names did. B2 is
the identity that proves the two measures are one derivation - on a row with no
deduction at all they must be EQUAL - and B3 requires them to differ by exactly
the deductions on every row that has them.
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


def near(label, got, want, tol=0.0005):
    good = got is not None and abs(got - want) <= tol
    ok(good, label, None if good else "%s want %s" % (got, want))


def nocomment(t):
    t = re.sub(r"/\*[\s\S]*?\*/", "", t)
    return re.sub(r"^\s*//.*$", "", t, flags=re.M)


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index("\n}", i) + 2]


def const_block(name, close):
    i = js.index("const " + name + " = ")
    return js[i:js.index("\n" + close, i) + len(close) + 1]


def run_node(path, body):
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
])


DOM = """
const VALS = {};
global.document = { getElementById: id => (id in VALS)
  ? { value: VALS[id], style: {}, innerHTML: '', title: '', removeAttribute() {}, options: [] }
  : null };
function setVals(o) { for (const k of Object.keys(VALS)) delete VALS[k]; Object.assign(VALS, o); }
const TERMS = { 'cst-term-cash_discount': '2', 'cst-term-damages': '1',
                'cst-term-coop': '3', 'cst-term-oh_handling': '1',
                'cst-term-freight_out': '4' };
function getCostingAllowanceDateRange() { return { from: '2026-01-01', to: '2026-12-07' }; }
let STACK = null;
function chewyAllowanceStack() { return STACK; }
function chan(key, over) {
  const c = costingChannels().find(c2 => c2.key === key);
  return Object.assign(c, over || {});
}
"""

print("\n" + "=" * 70)
print("  v12.92  GM is revenue less COGS; the rest is Contribution")
print("=" * 70)

# ===========================================================================
print("\nA. ONE derivation, off ONE price and ONE cost")
# ===========================================================================
calc = fn_flat("costingRowCalc")
eq("A1  gm is our price less the unit cost, and nothing else",
   calc.count("const gm = price - cost.v;"), 1)
eq("A1b contrib takes the deductions out as well",
   calc.count("const contrib = price - dedDol - cost.v;"), 1)
# /!\ BOTH OFF THE SAME `price` AND THE SAME `cost.v`. Two derivations of one
# margin agree only until one of them is edited (the v12.38 rule).
eq("A2  one price is resolved, once", calc.count("const price = "), 1)
eq("A2b and one unit cost", calc.count("const cost = costingCostFor("), 1)
ok("gmGross" not in js, "A3  /!\\ v12.91's `gmGross` is GONE, not left beside them")
ok("'Margin before deduct" not in js and '"Margin before deduct' not in js,
   "A3b and no user-facing surface still carries the invented name")
ok("margin_before_deduct" not in js, "A3c nor does the export")

# /!\ THE LABEL IS THE AMAZON P&L's, REUSED. Its own scorecard declares the
# definition this release adopts, so the word is not coined here (rule #3).
ok("'ƒ Net Proceeds − Total COGS'" in js or "Net Proceeds − Total COGS" in js,
   "A4  the P&L still declares Contribution Profit as Net Proceeds less COGS")
ok("(net proceeds − COGS) / net sales" in js,
   "A4b and Contribution % as that over net sales")

# ===========================================================================
print("\nB. /!\\ NOT ONE NUMBER MOVES - the identity that proves it")
# ===========================================================================
B = run_node(os.path.join(SP, "_v1292_b.js"), DOM + CORE + """
const out = {};
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '9.99',
                                   'cst-fg': '2.08' }));
const inp = costingInputs();
const grab = r => ({ price: r.price, ded: r.dedDol, cost: r.cost.v,
                     gm: r.gm, gmPct: r.gmPct, contrib: r.contrib,
                     contribPct: r.contribPct, maxCost: r.maxCost, gaps: r.gaps });
// His own figures, and the two routes he asked about by name.
out.chewy  = grab(costingRowCalc(chan('chewy',  { retailPct: 50, dedSrc: 'own', dedPct: 23 }), inp));
out.amazon = grab(costingRowCalc(chan('amazon', { dedPct: 48 }), inp));
out.pet    = grab(costingRowCalc(chan('pet_specialty'), inp));
// /!\ A ROUTE THAT DEDUCTS NOTHING: the two measures MUST be the same number.
out.nodeduct = grab(costingRowCalc(chan('shopify', { dedSrc: 'own', dedPct: 0 }), inp));
// and one carrying a FLAT deduction, so the identity is not a % artefact
out.flat = grab(costingRowCalc(chan('amazon', { dedPct: 0 }),
                Object.assign({}, inp)));
console.log(JSON.stringify(out));
""")

# Chewy at 50% off a $9.99 MSRP invoices at $4.995 against a $2.08 cost.
near("B1  Chewy: our price", B["chewy"]["price"], 4.995)
near("B1b GM $/u is our price less the unit cost", B["chewy"]["gm"], 4.995 - 2.08, 1e-9)
near("B1c GM % is 58.4%", B["chewy"]["gmPct"], 58.357, 0.01)
near("B1d Contribution $/u", B["chewy"]["contrib"], 4.995 - 4.995 * 0.23 - 2.08, 1e-9)
near("B1e Contribution % is 35.4%", B["chewy"]["contribPct"], 35.357, 0.01)

# Amazon at the 48% fee share measured off sku_economics.
near("B2  Amazon: our price is the MSRP", B["amazon"]["price"], 9.99)
near("B2b GM % is 79.2%", B["amazon"]["gmPct"], 79.179, 0.01)
near("B2c Contribution % is 31.2%", B["amazon"]["contribPct"], 31.179, 0.01)

# /!\ THIS IS THE RELEASE'S OWN PROOF. One derivation, so with nothing
# deducted the two readings are the SAME NUMBER. Two implementations of one
# margin could pass every assertion above and still fail this one.
near("B3  /!\\ with NO deduction the two are EQUAL, in dollars",
     B["nodeduct"]["gm"] - B["nodeduct"]["contrib"], 0.0, 1e-12)
near("B3b and in percent",
     B["nodeduct"]["gmPct"] - B["nodeduct"]["contribPct"], 0.0, 1e-12)
near("B4  /!\\ and they differ by EXACTLY the deductions on Chewy",
     B["chewy"]["gm"] - B["chewy"]["contrib"], B["chewy"]["ded"], 1e-12)
near("B4b on Amazon", B["amazon"]["gm"] - B["amazon"]["contrib"],
     B["amazon"]["ded"], 1e-12)
near("B4c and on pet specialty", B["pet"]["gm"] - B["pet"]["contrib"],
     B["pet"]["ded"], 1e-12)
for k in ("chewy", "amazon", "pet"):
    ok(B[k]["gm"] > B[k]["contrib"],
       "B5  a deduction can only make the margin smaller: %s" % k)
    ok(B[k]["gmPct"] > B[k]["contribPct"], "B5b the same in percent: %s" % k)

# ===========================================================================
print("\nC. A row that cannot be priced is a GAP on BOTH, never a 0")
# ===========================================================================
C = run_node(os.path.join(SP, "_v1292_c.js"), DOM + CORE + """
const out = {};
const grab = r => ({ gm: r.gm, gmPct: r.gmPct, contrib: r.contrib,
                     contribPct: r.contribPct, gaps: r.gaps });
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '', 'cst-fg': '2.08' }));
out.noMsrp = grab(costingRowCalc(chan('pet_specialty'), costingInputs()));
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '9.99', 'cst-fg': '' }));
out.noCost = grab(costingRowCalc(chan('pet_specialty'), costingInputs()));
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '9.99', 'cst-fg': '2.08' }));
out.noMargin = grab(costingRowCalc(chan('grocery_mass'), costingInputs()));
console.log(JSON.stringify(out));
""")
# /!\ RULES.md #11 - a bucket with no denominator is a GAP, never a zero. A 0%
# GM reads as "this route makes nothing", which is an answer; null is not.
for case in ("noMsrp", "noCost", "noMargin"):
    for f in ("gm", "gmPct", "contrib", "contribPct"):
        eq("C1  %s: %s is a gap, not a 0" % (case, f), C[case][f], None)
    ok(len(C[case]["gaps"]) > 0, "C1b %s names what it is missing" % case)

# ===========================================================================
print("\nD. The card - four columns, and the target colours the right one")
# ===========================================================================
rows_fn = fn_flat("costingRenderRows")
head = rows_fn[rows_fn.index("head.innerHTML"):]
order = [lbl for lbl in re.findall(r"th\('([^']*)'", head)]
# v12.121 - /!\ FIFTEEN, and the count is the DECLARATION's, so the
# header and the colspan can never be re-pointed apart.
eq("D1  the header lists every declared column", len(order),
   int(re.search(r"const COSTING_CHAN_COLS = ([0-9]+);", js).group(1)))
for lbl in ("GM $/u", "GM %", "Contribution $/u", "Contribution %"):
    ok(lbl in order, "D1b the header carries %r" % lbl)
# /!\ GM COMES FIRST, because the deduction is what turns it into the other.
# v12.121 - /!\ THE TARGET MOVED NEXT TO WHAT IT IS A TARGET FOR. It has
# been a GROSS MARGIN target since v12.110 and sat four columns away at the
# far end of the row, which is how a target gets read against the wrong
# pair. `Max cost` follows it because it IS the target: price x (1 - t).
ok(order.index("Unit cost") < order.index("GM $/u") < order.index("GM %")
   < order.index("Target GM %") < order.index("Max cost")
   < order.index("Contribution $/u") < order.index("Contribution %"),
   "D2  and in the order the arithmetic runs", order)
# /!\ AND THE RETAILER PAIR IS ADJACENT, for the same reason: the margin
# we assumed and the one our price makes are read against each other.
ok(order.index("Retailer % act") == order.index("Retailer % tgt") + 1,
   "D2b the assumed retailer margin and the actual sit together", order)
# /!\ ONE BODY CELL PER HEADER. v12.91's first cut wrote a duplicate `gmpct`
# id, which renders but makes the later write address the wrong element.
cells = re.findall(r"out\(ch\.key, '([a-z]+)'", rows_fn)
eq("D3  the four output cells are spelled once each",
   sorted(c for c in cells if c in ("gm", "gmpct", "contrib", "contribpct")),
   ["contrib", "contribpct", "gm", "gmpct"])
eq("D3b and no id is emitted twice", len(cells), len(set(cells)))

out_fn = fn_flat("costingRenderOut")
# v12.110 - /!\ THE TARGET IS A GROSS MARGIN TARGET, so it colours GM %.
# Colouring the after-deduction figure against it would say a route missed on
# a number the target was never stated in - which is this comment's own
# sentence with the two measures swapped, and v12.92's half of it is why the
# pair had to move together with the name.
eq("D4  /!\\ the target colours the GM pair",
   out_fn.count("gmCol(r.gmPct, r.target)"), 2)
eq("D4b and never the Contribution pair",
   out_fn.count("gmCol(r.contribPct, r.target)"), 0)
ok("maxCost" in calc and "tgt / 100" in calc,
   "D4c and Max cost is still derived off that same target")
# The target's own header has to say which measure it is stated in.
tgt_tip = re.search(r"th\('Target GM %', '([^']*)'", head)
ok(tgt_tip and "GM %" in tgt_tip.group(1),
   "D5  the Target % tooltip names the measure it is stated in",
   tgt_tip.group(1) if tgt_tip else None)
ok(tgt_tip and "Contribution %" not in tgt_tip.group(1),
   "D5b and does not claim to be the gross margin")

# ===========================================================================
print("\nE. The export carries both, and its head matches its rows")
# ===========================================================================
exp = fn_flat("costingExportModel")
for lbl in ("'GM $/u'", "'GM %'", "'Contribution $/u'", "'Contribution %'"):
    ok(lbl in exp, "E1  the channel section writes %s" % lbl)
# v12.156 - /!\ THE FLAT TABLE IS DECLARED ONCE AND BUILT ONCE NOW, because
# the catalog writes the same eighteen facts about the same row object. Same
# guarantee, re-pointed onto where it lives.
COLS = re.search(r"const COSTING_FLAT_COLS = \[([\s\S]*?)\];", js).group(1)
# v12.159 - /!\ THE ORDER IS CARD 3'S OWN NOW. The table is the card's
# columns rather than a second flat rendering beside it, so `target_gm_pct`
# and `max_cost_at_target` sit between the GM pair and the contribution pair,
# which is where the card reads them. Same four facts, same list.
_ix = [COLS.index("'%s'" % c) for c in
       ("gm_per_unit", "gm_pct", "contribution_per_unit", "contribution_pct")]
ok(_ix == sorted(_ix), "E2  the flat table declares all four in order", _ix)
ok("COSTING_FLAT_COLS" in exp, "E2b and the model's channel section reads that one list")
# /!\ A HEAD THAT IS NOT THE ROW'S LENGTH SILENTLY SHIFTS EVERY COLUMN AFTER IT.
n_head = len(re.findall(r"'[a-z_]+'", COLS))
# v12.121 - /!\ EIGHTEEN: `retailer_pct` became the target and the actual.
# v12.159 - /!\ TWENTY: MSRP and MAP, which the card has shown since v12.129
# and the file did not carry. Its own Still-open list said so.
eq("E3  the flat head is 20 columns", n_head, 20)
for _c in ("'msrp'", "'map'"):
    ok(_c in COLS, "E3a2 and %s is in it" % _c)
row = fn_flat("costingFlatRow")
eq("E3b and the builder writes exactly that many cells",
   row[row.index("return ["):row.index("\n  ];")].count("\n    "), n_head)

# ===========================================================================
print("\nF. The vocabulary - reused, and the collision it did NOT widen")
# ===========================================================================
vocab = js[js.index("const CHEWY_MEASURE_VOCAB = {"):]
vocab = vocab[:vocab.index("\n};")]
# /!\ `GM $/u` AND `GM %` ARE STILL DECLARED, and their Chewy-tab meaning is
# unchanged by this release: price less ALLOWANCES less COGS. Allowances are
# contra-revenue that reach net sales, so gross margin is right there - what
# this release fixed is a card where the deduction is a MARKETPLACE FEE.
for lbl in ("GM $/u", "GM %"):
    ok("'%s':" % lbl in vocab, "F1  %r is still declared" % lbl)
ok("allowances" in vocab[vocab.index("'GM $/u':"):vocab.index("'GM $/u':") + 120],
   "F1b and the Chewy definition still says allowances, not fees")
# /!\ AND THE PRE-EXISTING Contrib COLLISION IS PINNED, NOT GROWN. The Chewy
# registry declares Net Proceeds as ALREADY NET OF COGS; the Amazon P&L
# declares it BEFORE COGS. That conflict predates this release and is on the
# Still-open list. This asserts it has not changed, so it cannot creep.
ok("'Net Proceeds':       'Merch Sales minus COGS (retail basis)'" in vocab,
   "F2  the Chewy Net Proceeds definition is untouched")
eq("F2b and Contribution % / Contrib % are still ONE declared pair",
   js.count("'Contribution %':        'Contrib %',"), 1)

# ===========================================================================
print("\nG. The chip and the handoff agree")
# ===========================================================================
md = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
ver = re.search(r"current version \*\*(v[\d.]+)\*\*", md)
ok(ver, "G1  CLAUDE.md names a current version")
ok(ver and (ver.group(1) + " ·") in s,
   "G1b and the chip in the page agrees with it", ver.group(1) if ver else None)
ok("## v12.92 -" in md, "G2  and this release has an entry")

print("\n" + "=" * 70)
print("  %d passed, %d failed" % (passed, failed))
print("=" * 70)
sys.exit(1 if failed else 0)
