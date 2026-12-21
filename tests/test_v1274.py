#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.74 - Costing tab 1: gross margin in every route to market.

- **Jason:** *"under pricing scenarios page, this information needs to become
  rearranged. the first tab needs to be basic costing related to gross margin
  across different channels. take the cat treat spreadsheet as an example. I
  need to be able to add these inputs for a new product and. when i save that
  product, it should become a product on the backend. i need sales channels
  (retail, grocery and mass, discount retailers, chewy, amazon etc) so that i
  can reflect margins across marketplaces."*

/!\ SECTION B IS THE WHOLE POINT. It drives the SHIPPED costingRowCalc over the
2.25 oz column of Cat_Treat_Costing.xlsx and requires it to land on the
workbook's own figures to the cent:

    FG 0.710 + 55% retailer margin + 11% selling cost at $3.99 MSRP
      -> our price $1.7955   GM $0.888   GM 49.5%        (sheet rows 15/29/30)
    two-step 50% then 30%    -> $1.3965  GM $0.533       (sheet rows 52/53)
    Chewy 53% -> 47% of MSRP -> $1.8753  GM $0.734       (sheet rows 55/56)
    max FG at a 40% target   -> $0.8798                  (sheet row 60)

That is "it matches the spreadsheet" as four numbers rather than a claim.

/!\ AND SECTION A4 PINS THE TWO KEYS THIS RELEASE MAY NOT OVERLOAD. `src:` is
v10.57's PROVENANCE key, which test_v1060 requires to resolve to a DATA_SOURCES
table, and `GM $/u` / `GM %` are CHEWY_MEASURE_VOCAB's declared wholesale-basis
pair. The first cut used `src:` for "which field did this come from" and went
red; the labels are reused verbatim rather than coined (rule #3).
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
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


def near(label, got, want, tol=0.0005):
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


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


# v12.75 - COSTING_CHANNEL_SEED references COSTING_TARGET_DEFAULT now, so
# the declaration is lifted with it rather than restated here.
_tgt_default = re.search(r"const COSTING_TARGET_DEFAULT = \d+;", js)
assert _tgt_default, "COSTING_TARGET_DEFAULT is not declared"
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
// The five seeded trade terms, as the markup ships them.
const TERMS = { 'cst-term-cash_discount': '2', 'cst-term-damages': '1',
                'cst-term-coop': '3', 'cst-term-oh_handling': '1',
                'cst-term-freight_out': '4' };
function getCostingAllowanceDateRange() { return { from: '2026-01-01', to: '2026-12-04' }; }
let STACK = null;
function chewyAllowanceStack() { return STACK; }
// /!\ THE WORKBOOK PRICES PET SPECIALTY AT A 55% RETAILER MARGIN, and that is
// an external fact rather than an app default. v12.85 seeds the route at 60
// because that is what it actually takes, so this fixture states the sheet's
// own input instead of inheriting whatever the seed happens to be.
function chan(key) {
  const c = costingChannels().find(c2 => c2.key === key);
  if (c && c.key === 'pet_specialty') c.retailPct = 55;
  return c;
}
"""

# ══════════════════════════════════════════════════════════════════════
print("\nA. The registries, and the two keys this release may not overload")
# ══════════════════════════════════════════════════════════════════════
eq("A1  COSTING_TERM_LINES declared once", js.count("const COSTING_TERM_LINES = ["), 1)
eq("A1b COSTING_CHANNEL_SEED declared once", js.count("const COSTING_CHANNEL_SEED = ["), 1)

seed = const_block("COSTING_CHANNEL_SEED", "];")
for key in ["pet_specialty", "grocery_mass", "discount", "two_step", "chewy", "amazon", "shopify"]:
    ok("key: '%s'" % key in seed, "A2  seeded: %s" % key)
# /!\ A BUCKET WITH NO DENOMINATOR IS A GAP, NEVER A ZERO (RULES.md #11).
# Grocery & mass and discount retail ship with NO retailer margin on purpose -
# the rate is not known here, so the row must read as a gap with its own input
# beside it rather than carry a made-up number.
for key in ["grocery_mass", "discount"]:
    row = [l for l in seed.split("\n") if "key: '%s'" % key in l][0]
    ok("retailPct: null" in row, "A2b %s ships with NO retailer margin" % key)

# /!\ `src:` IS v10.57's PROVENANCE KEY. test_v1060 requires every one to
# resolve to a DATA_SOURCES table, so this block must not use it for "which
# field did this number come from". The first cut did and went red.
blk = js[js.index("// v12.74 - CHANNEL MARGINS"):js.index("const PRICING_MODES = [")]
eq("A4  the costing block introduces no src: provenance key", blk.count("src:"), 0)
ok("origin:" in blk, "A4b it names the field it read as `origin` instead")

# /!\ AND THE MEASURE IS THE DECLARED ONE, NOT A NEW WORD (rule #3).
rows_fn = fn_flat("costingRenderRows")
vocab = js[js.index("const CHEWY_MEASURE_VOCAB = {"):]
vocab = vocab[:vocab.index("\n};")]
for lbl in ["GM $/u", "GM %"]:
    ok("th('%s'," % lbl in rows_fn, "A5  the header reuses the declared label %r" % lbl)
    ok("'%s':" % lbl in vocab, "A5b and %r is declared in CHEWY_MEASURE_VOCAB" % lbl)
# The denominator ships as its own column, because WHICH price is ours is the
# one thing that differs between a wholesale route and a marketplace.
ok("th('Our price'," in rows_fn, "A5c and the denominator is on screen as a column")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The workbook's own numbers, out of the shipped function")
# ══════════════════════════════════════════════════════════════════════
B = run_node(os.path.join(SP, "_v1274_b.js"), DOM + CORE + """
const out = {};
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '3.99',
                                   'cst-fg': '0.71' }));
out.terms = costingTermsPct();
const inp = costingInputs();
for (const key of ['pet_specialty', 'two_step', 'chewy', 'amazon', 'grocery_mass']) {
  const r = costingRowCalc(chan(key), inp);
  out[key] = { price: r.price, ded: r.dedDol, cost: r.cost.v, gm: r.contrib,
               gmPct: r.contribPct, trueGm: r.gm, trueGmPct: r.gmPct,
               maxCost: r.maxCost, gaps: r.gaps,
               costFrom: r.cost.origin };
}
// no MSRP at all
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '', 'cst-fg': '0.71' }));
out.noMsrp = costingRowCalc(chan('pet_specialty'), costingInputs());
// no cost at all
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '3.99', 'cst-fg': '' }));
out.noCost = costingRowCalc(chan('pet_specialty'), costingInputs());
console.log(JSON.stringify(out));
""")

near("B1  selling cost sums to the sheet's 11%", B["terms"], 11)
near("B1b pet specialty: our price is the sheet's $1.7955", B["pet_specialty"]["price"], 1.7955)
near("B1c deductions are the sheet's $0.1975", B["pet_specialty"]["ded"], 0.197505)
near("B1d GM $/u is the sheet's $0.888", B["pet_specialty"]["gm"], 0.888, 0.001)
near("B1e GM % is the sheet's 49.5%", B["pet_specialty"]["gmPct"], 49.46, 0.01)
# v12.110 - /!\ AND THIS FIGURE OF THE SHEET'S IS DELIBERATELY NO LONGER
# REPRODUCED. Row 60 states its 40% target AFTER the 11% selling-cost stack:
# 1.7955 x (1 - .11 - .40) = $0.8798. Jason, 2026-12-08: "why is the target %
# based on contribution? it should be a GM% target" - so the column means the
# gross margin now and the ceiling is 1.7955 x (1 - .40) = $1.0773. The
# sheet's own arithmetic is pinned beside it, so the divergence is measured
# rather than lost, and the app's ceiling must be the LOOSER of the two by
# exactly the deductions.
near("B1f max cost at a 40% GM target", B["pet_specialty"]["maxCost"],
     1.7955 * 0.60)
near("B1f2 while the sheet's own after-deduction ceiling is $0.8798",
     B["pet_specialty"]["price"] * (1 - .11 - .40), 0.879795)
ok(B["pet_specialty"]["maxCost"] > 0.879795,
   "B1f3 /!\\ so a GM target is the looser ceiling of the two")

near("B2  two-step: 50% then 30% is the sheet's $1.3965", B["two_step"]["price"], 1.3965)
near("B2b and GM $/u is the sheet's $0.533", B["two_step"]["gm"], 0.532885)

# 53% off MSRP IS 47% of MSRP - the workbook states Chewy the other way round
# and the two have to agree, or the row quietly prices a different deal.
near("B3  Chewy: 53% margin lands on the sheet's 47% of MSRP, $1.8753",
     B["chewy"]["price"], 1.8753)
near("B3b and GM $/u is the sheet's $0.734", B["chewy"]["gm"], 0.733981)

# /!\ A MARKETPLACE'S PRICE IS THE MSRP, because we are the seller. Running it
# through the margin chain would discount a price nobody discounts.
near("B4  a marketplace row prices at MSRP itself", B["amazon"]["price"], 3.99)

# /!\ AND A BLANK RETAILER MARGIN IS A GAP, NOT A 0% MARGIN (v11.16). At 0% the
# row would read our price as the full MSRP - the best margin in the table, off
# a number nobody entered.
eq("B5  a blank retailer margin gaps", B["grocery_mass"]["gaps"], ["retailer margin"])
eq("B5b and prices nothing", B["grocery_mass"]["price"], None)
eq("B6  no MSRP gaps", B["noMsrp"]["gaps"], ["MSRP"])
eq("B6b and no GM is claimed", B["noMsrp"]["gm"], None)
eq("B7  no unit cost gaps", B["noCost"]["gaps"], ["unit cost"])
eq("B7b and no GM is claimed", B["noCost"]["gm"], None)

# v12.92 - /!\ THE SHEET'S "GM" IS THIS APP'S `Contribution`, and the rows above
# still pin it to the cent. These pin the measure that took the GM name back:
# our price less unit cost, with NOTHING deducted. On the sheet's own 2.25 oz
# column that is $1.7955 - $0.71 = $1.0855, which is the figure the sheet never
# states because it only ever reports the after-deduction one.
near("B1f and the TRUE GM is our price less unit cost",
     B["pet_specialty"]["trueGm"], 1.7955 - 0.71, 0.001)
near("B1g over our price", B["pet_specialty"]["trueGmPct"],
     (1.7955 - 0.71) / 1.7955 * 100, 0.01)
ok(B["pet_specialty"]["trueGm"] > B["pet_specialty"]["gm"],
   "B1h and a deduction can only make the margin smaller")
near("B1i the two differ by exactly the deductions",
     B["pet_specialty"]["trueGm"] - B["pet_specialty"]["gm"],
     B["pet_specialty"]["ded"], 1e-9)
# /!\ noMsrp / noCost ARE THE RAW ROW OBJECTS, so their keys are the shipped
# field names - B6b and B7b above already pin that `gm`, which IS the true
# gross margin after v12.92, is null on a gap row. These pin the complement,
# so neither half of the pair can quietly come back as a 0 (RULES.md #11).
eq("B6c and no contribution is claimed with no MSRP", B["noMsrp"]["contrib"], None)
eq("B6d nor a contribution percent", B["noMsrp"]["contribPct"], None)
eq("B7c nor with no unit cost", B["noCost"]["contrib"], None)
eq("B7d nor a contribution percent", B["noCost"]["contribPct"], None)

# ══════════════════════════════════════════════════════════════════════
print("\nC. The cost is the CHANNEL'S OWN COGS where there is one")
# ══════════════════════════════════════════════════════════════════════
# /!\ product_cogs ALREADY DERIVES amazon_cogs / dtc_cogs / chewy_cogs from
# landed_cost PLUS that channel's fulfilment (COGS_DERIVED_INPUTS). Charging raw
# FG against an Amazon row would drop the FBA fee and overstate the margin.
C = run_node(os.path.join(SP, "_v1274_c.js"), DOM + CORE + """
global.cogsByMaster = { 'SP-0055': { landed_cost: 2.10, amazon_cogs: 5.60,
                                     dtc_cogs: 4.40, chewy_cogs: 2.45 },
                        'SP-0999': { landed_cost: 1.00 } };
// v12.78 - the product box holds a LABEL and resolves against the catalogue,
// so a fixture that puts a master_id in it has to put the product in
// allProducts too. A bare id still resolves when it names exactly one.
global.allProducts = [{ master_id: 'SP-0055' }, { master_id: 'SP-0999' }];
const out = {};
const pick = (mid, fg, key) => {
  setVals(Object.assign({}, TERMS, { 'cst-product': mid, 'cst-msrp': '3.99',
                                     'cst-fg': fg }));
  const r = costingRowCalc(chan(key), costingInputs());
  return { v: r.cost.v, from: r.cost.origin };
};
out.amazon      = pick('SP-0055', '2.10', 'amazon');
out.chewy       = pick('SP-0055', '2.10', 'chewy');
out.wholesale   = pick('SP-0055', '2.10', 'pet_specialty');
out.noChanCogs  = pick('SP-0999', '1.25', 'amazon');
out.fgBlank     = pick('SP-0999', '',     'amazon');
out.nothing     = pick('',        '',     'amazon');
console.log(JSON.stringify(out));
""")
eq("C1  an Amazon row is charged amazon_cogs, not FG", C["amazon"]["v"], 5.6)
eq("C1b and the cell names the field", C["amazon"]["from"], "amazon_cogs")
eq("C2  a Chewy row is charged chewy_cogs", C["chewy"]["v"], 2.45)
eq("C3  a wholesale route is charged the FG typed above", C["wholesale"]["v"], 2.1)
eq("C3b and says so", C["wholesale"]["from"], "fg")
eq("C4  a product with no channel COGS falls back to FG", C["noChanCogs"]["v"], 1.25)
eq("C5  and to landed_cost when FG is blank too", C["fgBlank"]["v"], 1.0)
eq("C5b naming landed_cost", C["fgBlank"]["from"], "landed_cost")
# /!\ ABSENT IS NOT ZERO (v11.16). A row with nothing to charge claims no cost.
eq("C6  nothing to charge returns null, never 0", C["nothing"]["v"], None)

# ══════════════════════════════════════════════════════════════════════
print("\nD. The deduction rate, and the window every Chewy caller passes")
# ══════════════════════════════════════════════════════════════════════
D = run_node(os.path.join(SP, "_v1274_d.js"), DOM + CORE + """
const out = {};
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '3.99', 'cst-fg': '0.71' }));
out.terms = costingDedPct(chan('pet_specialty'));
out.own   = costingDedPct(chan('amazon'));
STACK = { source: 'invoices', standingPct: 24.5, promoPct: 0, uncoveredPct: 18 };
out.fromInvoices = costingDedPct(chan('chewy'));
STACK = { source: 'none', standingPct: 0 };
out.seeded = costingDedPct(chan('chewy'));
STACK = null;
out.noStack = costingDedPct(chan('chewy'));
// a cleared term line counts as zero - these five are rates we either charge
// or do not, and all five are on screen
// v12.103 - /!\ AND THE RATE IS WHAT IS CLEARED, NOT THE BOX THAT EDITS IT.
// Every reader asks costingTermVal now, because the channel rows are priced
// BEFORE the card holding these boxes is drawn - so reading the DOM had a
// saved 11% cost-out charging 0 on every wholesale route, one paint behind
// for ever. costingTermCell is the one writer and this is the shape it writes.
setVals(Object.assign({}, TERMS, { 'cst-product': '',
                                   'cst-msrp': '3.99', 'cst-fg': '0.71' }));
costingTerms().coop = { v: null, basis: 'pct' };
out.clearedCoop = costingTermsPct();
// /!\ AND A 0 TYPED ON PURPOSE READS THE SAME, because these five are
// charges we either make or do not - unlike a margin, where blank is a gap.
costingTerms().coop = { v: 0, basis: 'pct' };
out.zeroCoop = costingTermsPct();
costingTerms().coop = { v: 3, basis: 'pct' };
out.backCoop = costingTermsPct();
console.log(JSON.stringify(out));
""")
near("D1  a wholesale route deducts the Selling cost stack", D["terms"]["pct"], 11)
# v12.83 renamed the card the rates live on, and v12.84 made the origin say
# whether the route is on it or on its own rates.
eq("D1b and names it", D["terms"]["origin"], "the standard cost-out set in the channel defaults")
near("D2  a marketplace deducts its own typed fee", D["own"]["pct"], 15)
near("D3  Chewy prefers the rate the invoices carry", D["fromInvoices"]["pct"], 24.5)
ok("chewy_rebates" in D["fromInvoices"]["origin"] and "365" in D["fromInvoices"]["origin"],
   "D3b and names the feed and the window", D["fromInvoices"]["origin"])
# /!\ THE DARK SHARE RIDES ALONG, because a rate read over a window that is 18%
# uncovered is still the rate charged (v11.05) but the reader should know.
ok("18%" in D["fromInvoices"]["origin"], "D3c and reports the window's dark share",
   D["fromInvoices"]["origin"])
near("D4  no invoices falls back to the seeded 23% floor", D["seeded"]["pct"], 23)
near("D4b and so does a resolver that answers nothing", D["noStack"]["pct"], 23)
near("D5  a cleared term line counts as zero", D["clearedCoop"], 8)
near("D5b and a 0 typed on purpose is the same figure", D["zeroCoop"], 8)
near("D5c and putting it back restores the stack", D["backCoop"], 11)

# /!\ EVERY chewyAllowanceStack CALLER PASSES A WINDOW (v11.04 / test_v1104 B4).
# An unwindowed call is v11.03 behaviour and reports no coverage at all.
eq("D6  no unwindowed chewyAllowanceStack call survives",
   js.count("chewyAllowanceStack()"), 0)
ok("chewyAllowanceStack(getCostingAllowanceDateRange())" in js,
   "D6b this tab resolves the stack over its own window")
eq("D6c and that resolver is declared once",
   js.count("function getCostingAllowanceDateRange("), 1)

# ══════════════════════════════════════════════════════════════════════
print("\nE. Switching the basis moves its inputs with it")
# ══════════════════════════════════════════════════════════════════════
# /!\ THE v12.46 DEFECT, ONE CONTROL OVER: a row left holding the other basis's
# margin chain would keep answering with it while the control reads the new one.
E = run_node(os.path.join(SP, "_v1274_e.js"), DOM + CORE + """
var costingSaveSoon = () => {}; var costingRenderRows = () => {};
var costingRenderOut = () => {};
""" + fn_flat("costingChanEdit") + """
const out = {};
costingChanEdit('pet_specialty', 'basis', 'marketplace');
out.toMkt = Object.assign({}, chan('pet_specialty'));
out.toMktSrc = costingDedSrcOf(chan('pet_specialty'));
out.toMktDed = costingDedPct(chan('pet_specialty')).pct;
costingChanEdit('pet_specialty', 'basis', 'wholesale');
out.back = Object.assign({}, chan('pet_specialty'));
out.backSrc = costingDedSrcOf(chan('pet_specialty'));
out.backDed = costingDedPct(chan('pet_specialty')).pct;
costingChanEdit('amazon', 'dedPct', '8.5');
out.edited = chan('amazon').dedPct;
costingChanEdit('amazon', 'dedPct', '');
// v12.102 - /!\ CLEARING IS NOW "GO BACK TO THE DEFAULT", NOT "WRITE A NULL".
// A null is a value the route carries, so it would shadow the default for ever
// and clearing a box would be a one-way door. Both halves are pinned: the
// route stores nothing, and what it reads is the default - never a 0.
out.cleared = ('dedPct' in chan('amazon')) ? chan('amazon').dedPct : null;
out.clearedHas = ('dedPct' in chan('amazon'));
out.clearedReads = costingChannelsFor(null).find(c => c.key === 'amazon').dedPct;
costingChanEdit('amazon', 'dedPct', 'not-a-number');
out.junk = ('dedPct' in chan('amazon')) ? chan('amazon').dedPct : null;
costingChanEdit('nope', 'dedPct', '5');
out.unknownSurvived = true;
out.junkBasis = (costingChanEdit('discount', 'basis', 'wat'), chan('discount').basis);
console.log(JSON.stringify(out));
""")
# /!\ THE MARGIN CHAIN IS KEPT, NOT CLEARED. Found in the live smoke check:
# the first cut nulled retailPct on the way to a marketplace, so a basis flipped
# back by mistake had lost the 55% he typed. costingRowCalc never READS those two
# on a marketplace row (it short-circuits to factor = 1), so nulling them could
# not change a figure and could only lose a rate.
eq("E1  to marketplace KEEPS the retailer margin", E["toMkt"]["retailPct"], 55)
eq("E1b and the distributor margin", E["back"]["distPct"], None)
# v12.96 - /!\ AND THE DEDUCTION STILL FOLLOWS THE BASIS, WITH NO STORED
# FIELD REWRITTEN TO MAKE IT. v12.74 flipped `dedSrc` on the way through, which
# only meant anything while a dropdown read it. costingDedSrcOf reads the basis
# itself: a marketplace with no typed rate and no lines of its own GAPS rather
# than falling through to our trade terms, which is the same guarantee off one
# fewer piece of state - and the saved field is left exactly as it was, so a
# flip back by mistake loses nothing (E2b, one line down, is the other half).
eq("E1c the deduction GAPS on a marketplace with no fee of its own",
   E["toMktSrc"], "none")
eq("E1d so the row cannot quote the trade stack it is no longer on",
   E["toMktDed"], None)
eq("E1e and the stored source is not rewritten behind it",
   E["toMkt"]["dedSrc"], E["back"]["dedSrc"])
eq("E2  back to wholesale puts the Selling cost stack back", E["backSrc"], "terms")
ok(E["backDed"] is not None,
   "E2d and it reads the standard cost-out again rather than gapping")
eq("E2b with the margin still there", E["back"]["retailPct"], 55)
eq("E3  a typed rate is kept as a number", E["edited"], 8.5)
eq("E3b a cleared box is null, not 0", E["cleared"], None)
eq("E3c and it stores nothing, which is what lets it inherit", E["clearedHas"], False)
eq("E3d so the row reads the channel default, never a 0", E["clearedReads"], 15)
eq("E3c junk is null, not NaN", E["junk"], None)
ok(E["unknownSurvived"], "E4  an unknown channel key is a no-op, not a throw")
eq("E5  an unknown basis normalises to wholesale", E["junkBasis"], "wholesale")

# ══════════════════════════════════════════════════════════════════════
print("\nF. The shared set, and failing open on the seed")
# ══════════════════════════════════════════════════════════════════════
F = run_node(os.path.join(SP, "_v1274_f.js"), DOM + CORE + """
let _costingSrcNote = '';
""" + fn_flat("costingSettingsLoad") + """
function mkSB(resp) { return { from: () => ({ select: () => ({ in: async () => resp }) }) }; }
let SB = null;
global.getSB = async () => { if (!SB) throw new Error('offline'); return SB; };
(async () => {
  const out = {};
  SB = mkSB({ data: [
    { key: 'costing_channels', value: [{ key: 'club', label: 'Club', basis: 'wat',
                                         retailPct: 44, dedSrc: 'nonsense' }] },
    { key: 'costing_terms', value: { cash_discount: 3, damages: 'x' } },
  ], error: null });
  await costingSettingsLoad();
  out.stored = costingChannels().map(c => ({ key: c.key, basis: c.basis, dedSrc: c.dedSrc }));
  out.terms = Object.assign({}, costingTerms());
  out.note1 = _costingSrcNote;

  _costingChannels = null; _costingTerms = null;
  SB = mkSB({ data: [{ key: 'costing_channels', value: { not: 'an array' } }], error: null });
  await costingSettingsLoad();
  out.junk = costingChannels().length;

  _costingChannels = null; _costingTerms = null;
  SB = null;
  await costingSettingsLoad();
  out.offline = costingChannels().length;
  out.note2 = _costingSrcNote;
  console.log(JSON.stringify(out));
})();
""")
eq("F1  a stored set is used", [c["key"] for c in F["stored"]], ["club"])
eq("F1b with a junk basis normalised", F["stored"][0]["basis"], "wholesale")
eq("F1c and a junk dedSrc normalised", F["stored"][0]["dedSrc"], "terms")
eq("F2  a stored term is read", F["terms"]["cash_discount"], 3)
eq("F2b and an unreadable one falls back to its default", F["terms"]["damages"], 1)
eq("F3  a stored non-array is ignored for the seed", F["junk"], 7)
# /!\ FAIL OPEN ON THE SEED, AND SAY SO - the v9.82 / v10.26 / v10.95
# precedence. An empty table would read as "no channels are configured".
eq("F4  a read that cannot complete still fills the table", F["offline"], 7)
ok(F["note2"], "F4b and says the saved set could not be read", F["note2"])
eq("F4c a successful read says nothing", F["note1"], "")

# ══════════════════════════════════════════════════════════════════════
print("\nG. One product writer, and it is not this tab")
# ══════════════════════════════════════════════════════════════════════
# v12.107 - /!\ AND IT NO LONGER WRITES ONE AT ALL. Creation left this tab
# for the Products page, so this button's whole job is to OPEN the card. The
# guarantee the section has always held - exactly one products writer, and it
# is not this tab - is true by construction now rather than by inspection.
open_fn = fn_flat("costingOpenProductCard")
eq("G1  the tab never writes products itself", open_fn.count("from('products')"), 0)
eq("G1b it never writes product_cogs either", open_fn.count("from('product_cogs')"), 0)
eq("G1c nor reaches the card's own writer", open_fn.count("saveProduct("), 0)
ok("openProductModal(" in open_fn, "G1d it opens the card the one writer belongs to")
eq("G1e and the create path is gone from the file", js.count("costingSaveAsProduct"), 0)

# /!\ ABSENT MEANS UNTOUCHED, NOT NULL (the v12.04 rule). A blank box here must
# never wipe a figure already on the product - and v12.107 did not take that
# rule away with the create path. costingSaveQuoteFields is what writes this
# tab's two product figures now, so it is where the rule has to hold.
quote_fn = fn_flat("costingSaveQuoteFields")
ok("if (msrp != null) prod.msrp = msrp;" in quote_fn,
   "G2  a blank MSRP leaves products.msrp alone")
# v12.133 - /!\ THE QUOTE IS NOT THE ESTABLISHED COST. Jason:
# "i don't want the costing tab to write to the COGS table, please
# break this link - it is not 1:1." The rule is unchanged - absent
# means untouched - and the field it holds for is quote_fg now.
ok("if (fg != null) cogs.quote_fg = fg;" in quote_fn,
   "G2b a blank FG leaves quote_fg alone")

# /!\ A NEW PRODUCT CANNOT BE REFUSED HERE BECAUSE IT CANNOT BE STARTED HERE.
# G3 pinned the title/brand refusal; the three fields it refused on are gone.
for dead in ["cst-title", "cst-brand", "cst-cat", "cst-cat-host", "cst-new-fields"]:
    eq("G3  the new-product field is gone: %s" % dead, s.count('id="%s"' % dead), 0)
hint_g = re.search(r'<div class="field-hint" id="cst-prod-hint">([^<]*)</div>', s).group(1)
ok("Products page" in hint_g,
   "G3b and the hint says where a product is created now", hint_g)

ok("cogs.quote_fg = fg" in quote_fn, "G4  FG lands on its OWN field")
# /!\ AND THE COGS TABLE IS NOT WRITTEN FROM THIS TAB AT ALL.
for _d in ("cogs.landed_cost", "cogs.amazon_cogs", "cogs.dtc_cogs",
           "cogs.chewy_cogs"):
    eq("G4b the quote save does not touch %s" % _d, quote_fn.count(_d), 0)
ok("cogsDerived(" not in quote_fn,
   "G4c nor re-derives a channel total behind the operator")
# /!\ AND CHANGING COGS IS ITS OWN EDIT, which DOES re-derive (v12.97).
cogs_ed = fn_flat("costingCogsEdit")
ok("cogsDerived(next, k)" in cogs_ed,
   "G4d a COGS edit re-derives the channel totals")
ok("cogsIsOverride(prev, k)" in cogs_ed,
   "G4e and leaves an overridden total where it is")
ok("'pf-cb-landed'" in js and "'landed_cost'," in js,
   "G4b which is the block PF_COGS_BLOCKS maps to landed_cost")

# v12.107 - /!\ AND NOTHING ON THIS TAB WRITES products.wholesale ANY MORE.
# v12.97 took the update path's write and v12.107 took the create path, so
# costingPrimaryPrice is a DISPLAY reader now - the per-oz line and the
# export. The rule it encodes does not change with the caller: our invoice
# price comes off a wholesale route, never a marketplace.
prim = fn_flat("costingPrimaryPrice")
ok("basis === 'marketplace') continue" in prim,
   "G5  our invoice price is taken from a wholesale route, never a marketplace")
# /!\ THE TWO SURVIVING pf-wholesale REFERENCES ARE THE PRODUCT CARD'S OWN -
# its loader reads the box, its saver writes the column - which is where that
# column belongs. What this pins is that the COSTING tab does not reach it.
eq("G5b the card still owns its own wholesale box", js.count("pf-wholesale"), 2)
eq("G5c and this tab's writer does not touch it",
   fn_flat("costingSaveQuoteFields").count("wholesale"), 0)
eq("G5d nor does the opener", fn_flat("costingOpenProductCard").count("wholesale"), 0)
# v12.156 - /!\ IT TAKES ITS INPUTS NOW, so the no-argument call is no
# longer what counts. Declared once, and every caller named: the two
# display readers that pass nothing, and the catalog, which passes the
# product it is costing because that product is not in the boxes.
eq("G5e costingPrimaryPrice is declared once",
   js.count("function costingPrimaryPrice("), 1)
eq("G5e2 and the display readers still pass nothing",
   js.count("costingPrimaryPrice()"), 2)
ok("costingPrimaryPrice(inp)" in fn_flat("costingCatalogModel"),
   "G5e3 while the catalog passes the product it is costing")
ok("const i = inp || costingInputs();" in prim,
   "G5e4 and omitted, they are the card's own")

# ══════════════════════════════════════════════════════════════════════
print("\nH. The CSV, and the top-bar button that used to write another page")
# ══════════════════════════════════════════════════════════════════════
# v12.139 - the routing left the if/else for EXPORT_VIEWS, the registry the
# top-bar button looks the active view up in. Same guarantee, re-pointed on
# to where it lives: the pattern ties the KEY to its exporter on one line, so
# an entry cannot be pointed at another view's writer.
exp = fn_flat("exportCSV")
ok(bool(re.search(r"'pnl/pricing/costing':[^\n]*costingExportDialog\(\)", js)),
   "H1  the top-bar button routes Costing")
# v12.87 - the top-bar button opens this tab's export DIALOG, which asks
# for a format and which sections. It still reaches one exporter.
ok("EXPORT_VIEWS[key]" in exp,
   "H1b to this tab's own exporter, through the one registry every view is "
   "looked up in")
dlg = fn_flat("costingExportDialog")
ok("costingExportModel()" in dlg, "H1b2 and the dialog reads the one model")
ok("costingWriteCsv(" in dlg and "costingWriteXlsx(" in dlg,
   "H1b3 offering both writers")
# /!\ IT HAD NO BRANCH AT ALL, so every Costing sub-tab fell through
# to doDownloadPnlAmazonCSV - another page's rows under this page's button,
# which is the v12.64 defect (RULES.md #12).
# v12.139 - there is no ORDER left to assert: the button is a registry
# lookup, so a view cannot be reached by falling PAST another one. What has
# to hold is that all four Costing modes carry a key of their own and that
# none of those entries names the Amazon writer.
_i = js.index("const EXPORT_VIEWS = {")
REG = js[_i:js.index("\n};", _i)]
for _m in ["costing", "new", "existing", "chewy"]:
    ok("'pnl/pricing/%s':" % _m in REG,
       "H1c the %s mode has an entry of its own, so it cannot be reached by "
       "falling past one - it used to reach doDownloadPnlAmazonCSV" % _m)
ok("doDownloadPnlAmazonCSV" not in REG[REG.index("'pnl/pricing/costing'"):],
   "H1c2 and no Costing entry names the Amazon writer")

# v12.87 split the exporter: costingExportModel builds the rows,
# costingWriteCsv writes them. The question is unchanged.
# v12.156 - /!\ THE FLAT TABLE IS DECLARED ONCE AND BUILT ONCE NOW, so
# the catalog file and this one cannot carry different columns. Same
# guarantee, re-pointed onto where the columns and the row live.
csv_fn = (fn_flat("costingExportModel") + fn_flat("costingWriteCsv") + re.search(r"const COSTING_FLAT_COLS = \[[\s\S]*?\];", js).group(0) + fn_flat("costingFlatRow"))
ok("_costingLastRows" in csv_fn, "H2  the file is written from the rendered rows")
# /!\ v12.80 LAID THE FILE OUT LIKE THE WORKBOOK, so the Inputs and
# waterfall sections do price the primary route and the alternate supplier.
# The guarantee is about the TABLE: its rows are the rendered ones, never
# re-derived, so the file and the screen cannot disagree about a route.
flat = csv_fn[csv_fn.rindex("_costingLastRows.map"):]
eq("H2b and the table is never re-derived", flat.count("costingRowCalc("), 0)
for col in ["our_price", "unit_cost", "gm_per_unit", "gm_pct", "max_cost_at_target", "gaps"]:
    ok("'%s'" % col in csv_fn, "H3  the CSV carries %s" % col)
# the five Selling cost lines are numbered rows 6-10 of the waterfall now,
# each with its own rate, rather than one summary header line.
ok("COSTING_TERM_LINES.forEach" in csv_fn,
   "H3b and the inputs behind it, line by line")

# ══════════════════════════════════════════════════════════════════════
print("\nI. The tab strip, and the house rules")
# ══════════════════════════════════════════════════════════════════════
# One registry of modes, so a panel cannot be shown without a button or a button
# wired to a panel that is not there (the v10.19 shape).
modes = const_block("PRICING_MODES", "];")
panels = const_block("PRICING_MODE_PANELS", "};")
for m in ["costing", "new", "existing", "chewy"]:
    ok("'%s'" % m in modes, "I1  mode declared: %s" % m)
    ok("%s:" % m in panels, "I1b and mapped to a panel: %s" % m)
    ok('id="pricing-mode-%s"' % m in s, "I1c and has a button: %s" % m)
    ok('id="pricing-%s-panel"' % m in s or m in ("new", "existing", "chewy"),
       "I1d and the panel exists: %s" % m)
ok('class="subtab on" id="pricing-mode-costing"' in s,
   "I2  Channel Margins is the tab that starts active")
ok("'costing' : 'costing'" not in js and "_pricingMode = 'costing';" in js,
   "I2b and the default the switcher falls back to")

# RULES.md #1 - the visible line is short and the derivation is on the title.
top = s[s.index('<div id="pricing-costing-panel"'):]
top = top[:top.index("</div>") + 6]
vis = re.sub(r"<[^>]*>", "", top).strip()
ok(len(vis) <= 110, "I3  the panel's visible intro is inside the text budget", len(vis))
# v12.92 - the tooltip has to name BOTH measures, because the card shows both
# and the whole defect was one of them wearing the other's name.
ok('title="' in top and "GM $/u is our price less unit cost" in top,
   "I3b with the derivation on the tooltip (RULES.md #3)")
ok("Contribution $/u takes the deductions out as well" in top,
   "I3c and the after-deduction one is named too")

# /!\ A DEAD CONTROL IS DISABLED WITH THE REASON, NEVER LEFT LIVE (RULES.md #10)
ok("disabled title=" in rows_fn, "I4  a marketplace row's margin inputs are disabled")
ok("Not used on a marketplace" in rows_fn, "I4b with the reason on them")
ok("Kept in case the basis goes back" in rows_fn,
   "I4c and the reason says the number is kept rather than discarded")
# v12.107 - /!\ AND THE TWO PICKERS WENT WITH THE FIELDS THEY FED. I5 pinned
# a category picker whose unwirable "+ Add new" option had to be removed by
# hand; I6 pinned a brand list read off the product card rather than copied a
# fourth time. Neither control exists on this tab now, so neither can drift -
# which is the stronger form of both.
eq("I5  the category picker is gone",
   js.count("function costingFillCategoryPicker("), 0)
eq("I5b and nothing is left calling it", js.count("costingFillCategoryPicker("), 0)
eq("I6  the brand picker is gone",
   js.count("function costingFillBrandPicker("), 0)
eq("I6b and nothing is left calling it", js.count("costingFillBrandPicker("), 0)

# Parent ASINs stay off this picker too (v12.73).
# v12.78 - the filter moved into costingProductList, the ONE population that
# feeds both the datalist and the resolver, so a parent is neither offered nor
# resolvable by its id.
pick_fn = fn_flat("costingProductList")
ok("prodIsParent" in pick_fn, "I7  a parent ASIN is not offered as a product")
ok("costingProductList()" in fn_flat("costingFillProductPicker"),
   "I7b and the picker is built from that one list")
ok("costingProductList()" in fn_flat("costingProductSel"),
   "I7c as is the resolver, so it cannot offer what it will not resolve")

chip = re.search(r"v(\d+)\.(\d+)\s*" + re.escape(MDOT) + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "I8  the version chip carries a real middot in markup")
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
dm = re.search(r"current version \*\*v(\d+)\.(\d+)\*\*", doc)
ok(chip and dm and chip.group(1, 2) == dm.group(1, 2),
   "I8b the chip and CLAUDE.md name the SAME release",
   None if not (chip and dm) else "chip %s.%s / doc %s.%s" % (chip.group(1, 2) + dm.group(1, 2)))
ok("## v12.74" in doc, "I8c and this release has an entry")

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
