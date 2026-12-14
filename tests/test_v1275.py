#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.75 - the page is Costing, a product is CREATED here, the target is per route.

- **Jason, 2026-12-04:**
  1. *"Pricing Scenarios should become 'Costing'"*
  2. *"The PRODUCT drop-down requires me to select an existing product. I should
      be able to create a NEW product here."*
  3. *"Gross margin is different by channel, eg. we need higher GM% for chewy
      than for a discount retailer, so setting a target doesn't make sense, the
      target should be by sales channel."*

/!\ SECTION C IS THE ONE THAT MATTERS MOST. A channel set saved by v12.74
carries NO `targetPct` at all, and it was running on the single 40% box. If
absent read as null, Max cost would go blank on every row for anyone who has
already used the tab - a silent regression dressed as a feature. Absent is the
default; a target the operator CLEARED is a real null and stays one (v11.16,
and the v10.4 column-set migration in miniature).

/!\ AND SECTION D DRIVES THE SHIPPED costingRowCalc WITH TWO ROUTES ON
DIFFERENT TARGETS, which is the whole of request 3 as a number: v12.74 would
have returned the same Max cost for both.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)
doc  = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()

MDOT = chr(0x00B7)
NL = chr(10)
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


# v12.79 - the three fixed boxes became a named-line list, so the lift is
# the line registry rather than the freight seed. The guarantee this suite
# holds is costingSaveAsProduct, which reaches costingLandedCalc through
# costingSaveQuoteFields (RULES.md #24).
LINE_CORE = (chr(10)).join([
    re.search(r"const COSTING_LINE_BASES = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_UOM = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_SIZE_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_RUN_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_LINE_SEED = \[[\s\S]*?\n\];", js).group(0),
    "let _costingLines = null; let _costingLineVals = null;",
    fn_flat("costingLines"), fn_flat("costingSelVal"), fn_flat("costingLineRate"),
    fn_flat("costingGrams"), fn_flat("costingRunUnits"),
])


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


_tgt_default = re.search(r"const COSTING_TARGET_DEFAULT = (\d+);", js)
assert _tgt_default, "COSTING_TARGET_DEFAULT is not declared"

REGS = "\n".join([
    _tgt_default.group(0),
    const_block("COSTING_TERM_LINES", "];"),
    const_block("COSTING_BASES", "};"),
    const_block("COSTING_CHANNEL_SEED", "];"),
    const_block("COSTING_COST_LABELS", "};"),
])

import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# /!\ ONE LIFT FOR TEN SUITES (RULES.md #24). A helper the shipped
# costing calc starts calling is one line in _costingcore.py now, not
# one edit per harness - which is what v12.96 and v12.98 each cost.
from _costingcore import SPINE

CORE = (chr(10)).join([
    SPINE,
    # v12.78 - costingInputs reads the product box through one resolver now,
    # so the lift needs it (RULES.md #24: node --check passes a
    # cross-function reference that throws at runtime).
    "global.allProducts = global.allProducts || [];",
    fn_flat("productPickerLabel"),
    fn_flat("costingProductSel"),
    fn_flat("costingSelectProduct"),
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
print("\nA. The page is called Costing, on every surface")
# ══════════════════════════════════════════════════════════════════════
# /!\ THE OLD NAME IS GONE FROM THE FILE, NOT JUST FROM THE NAV BUTTON. Nine
# other strings named this page to the operator - the Chewy allowance notes,
# the Chewy P&L cost tooltip, two alerts - and a page renamed in one place
# while a tooltip one click away still sends him to the old name is rule #8
# broken by the rename itself.
eq("A1  the old page name is gone from index.html", s.count("Pricing Scenarios"), 0)
nav = re.search(r'id="pv-pricing"[^>]*>([^<]+)<', s)
ok(nav is not None, "A2  the nav button is still there")
ok(nav and "Costing" in nav.group(1), "A2b and reads Costing",
   nav.group(1).strip() if nav else None)
ok(nav and "Pricing" not in nav.group(1), "A2c and not the old name")

# /!\ THE PAGE KEY IS NOT THE PAGE NAME. Renaming 'pricing' would move every
# saved view, the hash route and switchPnlView's own argument - a rename that
# changes behaviour is not a rename (the v7.79 lesson).
ok("switchPnlView('pricing')" in s, "A3  the page KEY is untouched")
ok("pnlView === 'pricing'" in js, "A3b and so is the CSV router's test")
for el in ["pricing-costing-panel", "pricing-mode-costing", "pricing-mode-chewy"]:
    ok('id="%s"' % el in s, "A3c id untouched: %s" % el)

hdr = [l for l in s.split("\n") if "pricing-costing-panel" in l]
ok(hdr, "A4  the Channel Margins panel still exists")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The target is on the ROW, and the one box is gone")
# ══════════════════════════════════════════════════════════════════════
# /!\ TWO SPELLINGS OF ONE NUMBER IS RULE #8. Leaving the card-level box in
# place while each row carries its own would have the card and the table
# disagreeing about what "the target" is, one scroll apart.
eq("B1  the single Target GM % control is gone", s.count('id="cst-target"'), 0)
eq("B1b and nothing still reads it", js.count("costingNum('cst-target')"), 0)
eq("B1c and nothing labels it", s.count('for="cst-target"'), 0)

eq("B2  COSTING_TARGET_DEFAULT declared once",
   js.count("const COSTING_TARGET_DEFAULT ="), 1)
seed = const_block("COSTING_CHANNEL_SEED", "];")
seed_rows = [l for l in seed.split("\n") if "key: '" in l]
eq("B3  every seeded route carries a target", len(seed_rows),
   len([l for l in seed_rows if "targetPct:" in l]))
# /!\ AND NOT ONE OF THEM IS A MADE-UP RATE. What a route's target should be
# is Jason's policy, not this file's to invent: every seed is the SAME default,
# which IS the 40% the whole table ran on before, so v12.74's figures do not
# move and the column is the control that differentiates them.
eq("B3b and every one is the declared default, not an invented rate",
   len([l for l in seed_rows if "targetPct: COSTING_TARGET_DEFAULT" in l]),
   len(seed_rows))

# v12.86 split the one adder in two: costingChanAdd is now the picker's
# toggle, a custom route comes from costingChanAddCustom, and a removed preset
# is restored by costingChanAddPreset. BOTH ways in have to land on the
# declared default, so this drives both rather than whichever one kept the name.
add_fn = fn_flat("costingChanAddCustom")
ok("targetPct: COSTING_TARGET_DEFAULT" in add_fn,
   "B4  a channel added by hand gets the same default")
# /!\ AND A RESTORED PRESET COPIES THE SEED, which B3b has just pinned at that
# same default - so it inherits the guarantee rather than re-spelling it.
# v12.100 - the copy moved into costingChanRestore, which is the ONE state
# change behind both the per-route add and the restore-all link. The
# guarantee follows it, and B4d requires the caller to go through it.
pre_fn = fn_flat("costingChanRestore")
# v12.88 - the restore source is costingDefaults(), which with nothing saved
# IS the seed B3b pins and after an edit is Jason's own set. Either way the
# route comes back whole, from one place.
ok("defs[mine]" in pre_fn and "costingDefaults()" in pre_fn,
   "B4b  and a restored preset is copied from the defaults, seeded by B3b")
eq("B4c  not rebuilt field by field", pre_fn.count("targetPct:"), 0)
eq("B4d  and the add goes through it, never round it",
   fn_flat("costingChanAddPreset").count("costingChanRestore("), 1)
eq("B4e  as does restore-all", fn_flat("costingChanRestoreAll").count("costingChanRestore("), 1)

calc = fn_flat("costingRowCalc")
ok("costingTargetFor(ch)" in calc, "B5  the row calc reads the ROW's target")
eq("B5b and never the old one", calc.count("inp.target"), 0)
inputs_fn = fn_flat("costingInputs")
eq("B5c costingInputs no longer returns one", inputs_fn.count("target"), 0)

head = fn_flat("costingRenderRows")
# v12.121 - /!\ `Target GM %`. It has been a gross-margin target since
# v12.110 and the label finally says so, beside the `GM %` it is a target
# for. B6d pins that the bare `Target %` is gone from this table, so the
# two spellings cannot drift back apart (rule 3a).
ok("th('Target GM %'" in head, "B6  the column is on the table")
eq("B6d and the bare Target % is gone from this header",
   head.count("th('Target %'"), 0)
ok("numIn('targetPct'" in head, "B6b as an input, not a read-only cell")
# /!\ GIVE THE CONTROL, NOT THE EXPLANATION. A target he cannot set on the row
# that needs it is the v12.54 defect - a correct view that cannot act.
i_gm, i_tgt, i_max = (head.index("th('GM %'"), head.index("th('Target GM %'"),
                      head.index("th('Max cost'"))
ok(i_gm < i_tgt < i_max,
   "B6c and it sits between the GM % it targets and the Max cost it drives")

# ══════════════════════════════════════════════════════════════════════
print("\nC. /!\\ ABSENT IS THE DEFAULT, CLEARED IS A GAP")
# ══════════════════════════════════════════════════════════════════════
load_fn = fn_flat("costingChanLoad") + fn_flat("costingSettingsLoad")
ok("'targetPct' in c" in load_fn,
   "C1  the migration tests the KEY, not the value")
eq("C1b so a cleared target is never silently refilled",
   load_fn.count("c.targetPct != null ?"), 0)

C = run_node(os.path.join(SP, "_v1275_c.js"), CORE + DOM + """
const SETS = {};
global.getSB = async () => ({ from: () => ({ select: () => ({
  in: async () => SETS.resp }) }) });
""" + fn_flat("costingSettingsLoad") + """
(async () => {
  const out = {};
  const load = async rows => { SETS.resp = { data: rows, error: null };
    _costingChannels = null; await costingSettingsLoad();
    // v12.102 - /!\ READ WHERE THE TABLE READS. A route that was merely
    // carrying the seeded 40 no longer stores one, because it INHERITS it -
    // and costingChannelsFor is what every display and every calc goes
    // through. The expected figures below are unchanged, which is the point.
    return costingChannelsFor(null).map(c => ({ key: c.key, targetPct: c.targetPct,
      has: ('targetPct' in costingChannels().find(x => x.key === c.key)) })); };

  // A set written by v12.74: no targetPct key anywhere.
  out.v1274 = await load([{ key: 'costing_channels', value: [
    { key: 'chewy',    label: 'Chewy (1P)',         basis: 'wholesale', retailPct: 53, dedSrc: 'chewy' },
    { key: 'discount', label: 'Discount retailers', basis: 'wholesale', retailPct: 40, dedSrc: 'terms' },
  ] }]);

  // A set written by v12.75: one route set high, one deliberately CLEARED.
  out.v1275 = await load([{ key: 'costing_channels', value: [
    { key: 'chewy',    label: 'Chewy (1P)',         basis: 'wholesale', retailPct: 53, dedSrc: 'chewy', targetPct: 48 },
    { key: 'discount', label: 'Discount retailers', basis: 'wholesale', retailPct: 40, dedSrc: 'terms', targetPct: null },
  ] }]);

  // A read that cannot complete still fills the table, on the seed.
  SETS.resp = { data: null, error: { message: 'offline' } };
  _costingChannels = null; await costingSettingsLoad();
  out.offline = costingChannelsFor(null).map(c => c.targetPct);
  console.log(JSON.stringify(out));
})();
""")
eq("C2  a v12.74 set comes back on the default it was running on",
   [r["targetPct"] for r in C["v1274"]], [40, 40])
eq("C3  a target that was SET survives", C["v1275"][0]["targetPct"], 48)
# /!\ THIS IS THE HALF A `!= null` TEST WOULD GET WRONG. A cleared target is a
# deliberate "do not judge this route", and refilling it to 40 would print a
# Max cost nobody asked for (RULES.md #11).
eq("C3b a target he CLEARED stays cleared", C["v1275"][1]["targetPct"], None)
eq("C4  and a failed read still seeds every route", C["offline"], [40] * 7)
# v12.102 - /!\ AND THE DROP CANNOT MOVE A FIGURE, WHICH IS WHY IT IS SAFE TO
# RUN SILENTLY. A field is dropped only when it EQUALS the default the route
# then reads back, so C2 and C4 above are that as an equality.
eq("C4b a route that was carrying the seed stores nothing of its own now",
   [r["has"] for r in C["v1274"]], [False, False])
eq("C4c and one he CLEARED is an override, so it is kept",
   C["v1275"][1]["has"], True)

# ══════════════════════════════════════════════════════════════════════
print("\nD. Two routes, two targets - the request as a number")
# ══════════════════════════════════════════════════════════════════════
D = run_node(os.path.join(SP, "_v1275_d.js"), CORE + DOM + """
const out = {};
setVals(Object.assign({}, TERMS, { 'cst-msrp': '3.99', 'cst-fg': '0.71' }));
const inp = costingInputs();
const pick = ch => { const r = costingRowCalc(ch, inp);
  return { price: r.price, gm: r.contrib, gmPct: r.contribPct, trueGm: r.gm,
           trueGmPct: r.gmPct, target: r.target, maxCost: r.maxCost }; };

// His example, stated as rates: Chewy has to clear more than a discount route.
chan('chewy').targetPct = 48;
chan('discount').targetPct = 25;
chan('discount').retailPct = 40;
out.chewy    = pick(chan('chewy'));
out.discount = pick(chan('discount'));

// The workbook's own row 60 is unchanged on the seeded 40.
out.pet = pick(chan('pet_specialty'));

// A cleared target gaps Max cost and leaves GM alone - it is not a 0% target.
chan('two_step').targetPct = null;
out.cleared = pick(chan('two_step'));

// /!\ AND v12.74 IS REPRODUCED BESIDE IT. One target for the whole table
// returns the SAME Max cost for two routes that need different ones, which is
// the defect this release exists to fix.
const old = (ch, tgt) => { const r = costingRowCalc(ch, inp);
  return r.price == null || r.ded.pct == null ? null
    : r.price * (1 - r.ded.pct / 100 - tgt / 100); };
out.old = { chewy: old(chan('chewy'), 40), discount: old(chan('discount'), 40) };
console.log(JSON.stringify(out));
""")
near("D1  Chewy prices at 47% of MSRP", D["chewy"]["price"], 1.8753)
eq("D1b on its own 48% target", D["chewy"]["target"], 48)
# v12.110 - /!\ THE 23% ALLOWANCE IS OUT OF THE CEILING. A gross margin is
# before fees and deductions by definition, so Chewy's standing allowance has
# no place in what the unit may cost to still make 48% GM.
near("D1c so it can pay at most", D["chewy"]["maxCost"], 1.8753 * (1 - .48))
eq("D2  the discount route carries its own 25%", D["discount"]["target"], 25)
near("D2b and a different ceiling", D["discount"]["maxCost"],
     3.99 * 0.60 * (1 - .25))
# /!\ THE TWO CEILINGS ARE NOT THE SAME NUMBER, which is the whole request.
ok(abs(D["chewy"]["maxCost"] - D["discount"]["maxCost"]) > 0.05,
   "D2c the two routes answer with DIFFERENT ceilings")
# ...and under v12.74's one box they both answered to 40%.
near("D3  v12.74 judged Chewy on 40%", D["old"]["chewy"], 1.8753 * (1 - .23 - .40))
near("D3b and the discount route on the same 40%", D["old"]["discount"],
     3.99 * 0.60 * (1 - .11 - .40))

# The workbook's figures are untouched by any of this.
near("D4  sheet row 15 - our price", D["pet"]["price"], 1.7955)
near("D4b sheet row 29 - GM $", D["pet"]["gm"], 0.888)
near("D4c sheet row 30 - GM %", D["pet"]["gmPct"], 49.46, 0.05)
# v12.110 - /!\ AND THIS FIGURE OF THE SHEET'S IS DELIBERATELY NO LONGER
# REPRODUCED. Row 60 states its 40% target AFTER the 11% selling-cost stack:
# 1.7955 x (1 - .11 - .40) = $0.8798. Jason, 2026-12-08: "why is the target %
# based on contribution? it should be a GM% target" - so the column means the
# gross margin now and the ceiling is 1.7955 x (1 - .40) = $1.0773. The
# sheet's own arithmetic is pinned beside it, so the divergence is measured
# rather than lost, and the app's ceiling must be the LOOSER of the two by
# exactly the deductions.
near("D4d max FG at a 40% GM target", D["pet"]["maxCost"], 1.7955 * 0.60)
near("D4d2 against the sheet's own $0.8798 after deductions",
     D["pet"]["price"] * (1 - .11 - .40), 0.879795)

# /!\ A CLEARED TARGET IS NOT A 0% TARGET. At 0 the ceiling would read as the
# whole price and say this route can pay anything at all.
eq("D5  a cleared target yields NO ceiling", D["cleared"]["maxCost"], None)
ok(D["cleared"]["gm"] is not None, "D5b and leaves the margin itself alone")

# ══════════════════════════════════════════════════════════════════════
print("\nE. The colour is read against the ROW's target")
# ══════════════════════════════════════════════════════════════════════
out_fn = fn_flat("costingRenderOut")
ok("gmCol = (v, tgt)" in out_fn, "E1  the colour helper takes a target")
# /!\ BOTH GM CELLS, not just the percentage one. A dollar coloured against a
# different threshold from the percentage beside it is one row answering two
# questions.
# v12.110 - /!\ THE TARGET COLOURS `GM %`, NOT `Contribution %`. Jason:
# "it should be a GM% target" - so colouring the after-deduction figure
# against it would say a route missed on a number the target was never stated
# in, which is v12.92's own sentence with the two measures swapped. E1c pins
# that the Contribution pair is NOT coloured against it.
eq("E1b both GM cells pass the row's own target",
   out_fn.count("gmCol(r.gmPct, r.target)"), 2)
eq("E1c and the Contribution pair is not coloured against the target",
   out_fn.count("gmCol(r.contribPct, r.target)"), 0)
# /!\ ONE SHARED THRESHOLD WOULD PAINT A CHEWY ROW GREEN ON A NUMBER A
# DISCOUNT ROUTE SETS.
eq("E2  nothing colours against a card-level target",
   len(re.findall(r"gmCol\((?!r\.)", out_fn)), 0)
ok("'Our price x (1 - ' + r.target + '%)" in out_fn,
   "E3  and the Max cost tooltip names the row's own rate (RULES.md #3)")
ok("gross margin here" in out_fn,
   "E3b and the measure that rate is stated in")

# ══════════════════════════════════════════════════════════════════════
print("\nF. Nothing is created here, and the opener only opens")
# ══════════════════════════════════════════════════════════════════════
open_fn = fn_flat("costingOpenProductCard")
# v12.107 - /!\ THE TAB DOES NOT CREATE A PRODUCT ANY MORE. Jason, 2026-12-08:
# "there is now no longer a create product flow from the costing page ... i'm
# fine if this only exists on product page." What this section held - exactly
# one products writer, and it is not here - is unchanged and now unconditional.
eq("F1  the tab still never writes products itself", open_fn.count("from('products')"), 0)
eq("F1b nor product_cogs", open_fn.count("from('product_cogs')"), 0)
eq("F1c nor generates a master id", open_fn.count("SP-"), 0)
eq("F1d nor calls the one writer at all", open_fn.count("saveProduct("), 0)
eq("F1e and the create path is gone from the file", js.count("costingSaveAsProduct"), 0)
ok("await openProductModal(inp.mid);" in open_fn, "F2  it opens that writer's own card")
eq("F2b reading the box through the one resolver", open_fn.count("costingInputs()"), 1)

# /!\ ABSENT MEANS UNTOUCHED, NOT NULL (the v12.04 rule), unchanged from v12.74
# - and still held, one function over. costingSaveQuoteFields is what writes
# this tab's two product figures now.
quote_fn = fn_flat("costingSaveQuoteFields")
ok("if (msrp != null) prod.msrp = msrp;" in quote_fn,
   "F3  a blank MSRP leaves products.msrp alone")
# v12.133 - /!\ THE QUOTE IS NOT THE ESTABLISHED COST. Jason:
# "i don't want the costing tab to write to the COGS table, please
# break this link - it is not 1:1." The rule is unchanged - absent
# means untouched - and the field it holds for is quote_fg now.
ok("if (fg != null) cogs.quote_fg = fg;" in quote_fn,
   "F3b a blank FG leaves quote_fg alone")
# /!\ AND IT HAS ONE CALLER, WHICH IS THE ON-CHANGE SAVER (v12.97). The button
# is not a second write path - that is what F1d says, read from the other end.
eq("F4  one declaration and one caller of the quote writer",
   js.count("costingSaveQuoteFields("), 2)
ok("costingSaveQuoteFields(sel.mid)" in fn_flat("costingQuoteSave"),
   "F4b and the caller is costingQuoteSave, on change")
# v12.107 - /!\ AND THE LAST WRITER OF products.wholesale WENT WITH THE CREATE
# PATH. v12.97 left "the create path still writes it" on its Still-open list.
eq("F4c this tab's writer does not touch products.wholesale",
   quote_fn.count("wholesale"), 0)
eq("F4d nor fills the product card's own boxes",
   open_fn.count("getElementById('pf-"), 0)

NOPROD = js[js.index("const COSTING_NO_PRODUCT = "):
            js.index("Products page.';") + len("Products page.';")]

F = run_node(os.path.join(SP, "_v1275_f.js"), CORE + NL + NOPROD + """
const VALS = {}, EL = {};
function el(id) {
  if (!(id in EL)) {
    let v = VALS[id] === undefined ? '' : String(VALS[id]);
    EL[id] = { style: {}, textContent: '', innerHTML: '', title: '',
               removeAttribute() {}, options: [],
               get value() { return v; }, set value(x) { v = String(x); } };
  }
  return EL[id];
}
global.document = { getElementById: id => el(id) };
let allProducts = [{ master_id: 'SP-0001', title: 'Old', brand: 'Meowijuana' }];
let cogsByMaster = {};
let OPENED = null, THROW = false;
async function openProductModal(mid) {
  if (THROW) throw new Error('the card would not load');
  OPENED = mid;
}
""" + open_fn + """
(async () => {
  const out = {};
  const reset = (raw) => {
    for (const k of Object.keys(VALS)) delete VALS[k];
    for (const k of Object.keys(EL)) delete EL[k];
    VALS['cst-product'] = raw; OPENED = null; THROW = false;
  };
  const note = () => el('cst-prod-note').textContent;

  // 1. A half-typed search opens nothing and says what it could not match.
  reset('paw');
  await costingOpenProductCard();
  out.unresolved = { note: note(), opened: OPENED };

  // 2. /!\ AN EMPTY BOX IS NOT A NEW PRODUCT. It is nothing to open, and the
  //    button says so in the one declared sentence.
  reset('');
  await costingOpenProductCard();
  out.empty = { note: note(), opened: OPENED, declared: COSTING_NO_PRODUCT };

  // 3. A resolved product opens its own card and writes nothing.
  reset(costingSelectProduct('SP-0001'));
  await costingOpenProductCard();
  out.good = { note: note(), opened: OPENED, sel: costingProductSel().mid,
               title: el('pf-title').value };

  // 4. /!\ A CARD THAT DID NOT OPEN MAY NEVER READ AS ONE THAT DID (v10.19).
  reset(costingSelectProduct('SP-0001'));
  THROW = true;
  await costingOpenProductCard();
  out.failed = { note: note(), opened: OPENED };
  console.log(JSON.stringify(out));
})();
""")

eq("F5  a half-typed search opens nothing", F["unresolved"]["opened"], None)
ok("paw" in F["unresolved"]["note"], "F5b and the note quotes what it could not match",
   F["unresolved"]["note"])
ok("clear the box" in F["unresolved"]["note"], "F5c and says how to get out of it")

eq("F6  an empty box opens nothing either", F["empty"]["opened"], None)
# /!\ ONE SENTENCE FOR "THERE IS NO PRODUCT HERE" (rule 3a). The note under
# the button and the button's own disabled reason are the same declared
# string, so the two can never drift.
eq("F6b and the note IS the declared reason",
   F["empty"]["note"], F["empty"]["declared"])
ok("Products page" in F["empty"]["declared"],
   "F6c which says where a new product is created", F["empty"]["declared"])
eq("F6d and that reason is spelled once",
   js.count("No product is selected, so there is nothing to open."), 1)

eq("F7  a resolved product opens on its own id", F["good"]["opened"], "SP-0001")
eq("F7b the picker stays where it was", F["good"]["sel"], "SP-0001")
# /!\ AN EXISTING PRODUCT'S TITLE IS NOT TOUCHED FROM THIS TAB - there is no
# longer a box here that could carry one.
eq("F7c its title is left alone", F["good"]["title"], "")
ok("card open for SP-0001" in F["good"]["note"],
   "F7d and the note says what it did", F["good"]["note"])

eq("F8  a card that would not open did not open", F["failed"]["opened"], None)
ok("Could not open" in F["failed"]["note"],
   "F8b and the tab says so rather than reading as a success", F["failed"]["note"])
ok("would not load" in F["failed"]["note"],
   "F8c naming the failure it was given", F["failed"]["note"])

# ══════════════════════════════════════════════════════════════════════
print("\nG. One button, and it says which of the two things it does")
# ══════════════════════════════════════════════════════════════════════
eq("G1  there is one save control on the tab", s.count('id="cst-save-btn"'), 1)
onp = fn_flat("costingOnProduct")
# v12.107 - the handler names the button through the one helper that owns
# its disabled state and its tooltip, rather than reaching for the id itself.
ok("costingSaveBtnEnable(" in onp, "G1b whose state follows the picker")
eq("G1b2 through the one helper that owns it",
   js.count("function costingSaveBtnEnable("), 1)
# v12.107 - /!\ THERE IS ONE STATE LEFT, SO THE LABEL IS IN THE MARKUP AND
# costingOnProduct DOES NOT REWRITE IT. It swapped the text between Create and
# Open while both existed; a swapper with one thing to say is a second
# spelling waiting to drift.
eq("G1c the label is not rewritten at runtime", onp.count("btn.textContent"), 0)
eq("G1c1 nor named in the handler at all", onp.count("Open product card"), 0)
ok('Open product card</button>' in s, "G1c2 it is in the markup, once")
# v12.97 - /!\ AND THE CREATE TOOLTIP IS A DECLARED PAIR. costingOnProduct
# swaps it for the open-the-card one, so it has to be able to put the markup's
# own title back - and the two spellings may never drift (the v10.22 rule).
tip = re.search(r'id="cst-save-btn"[^>]*title="([^"]*)"', s).group(1)
ok("Opens this product" in tip,
   "G1d the markup carries the open-the-card tooltip", tip)
# /!\ AND IT IS SPELLED ONCE NOW. The pair existed because costingOnProduct
# swapped the title and had to put the markup's own back; nothing swaps it, and
# costingSaveBtnEnable stashes the real one in dataset.tip0. v12.97's own
# "THE CREATE TOOLTIP IS SPELLED TWICE" closes here.
eq("G1d2 with no declared constant left to drift from",
   js.count("COSTING_OPEN_TIP") + js.count("COSTING_CREATE_TIP"), 0)
ok("btn.dataset.tip0" in fn_flat("costingSaveBtnEnable"),
   "G1d3 and the real tooltip is stashed rather than lost (v12.62)")
pick_fn = fn_flat("costingFillProductPicker")
# v12.78 - "+ New product" was an OPTION in a <select>; the searchable box
# expresses the same state as an EMPTY box, which is why costingProductSel
# returns it unresolved:false while a half-typed search is unresolved:true.
# The affordance did not disappear, it moved - and the field's own hint says
# so, which is what G2 now reads.
hint = re.search(r'<div class="field-hint" id="cst-prod-hint">([^<]*)</div>', s).group(1)
ok("Products page" in hint,
   "G2  and the hint says where a new product is created now", hint)
sel_fn = fn_flat("costingProductSel")
ok("unresolved: false" in sel_fn,
   "G2b and an empty box is NOT read as a gap, unlike a half-typed one")

# ══════════════════════════════════════════════════════════════════════
print("\nH. The CSV carries the target it was judged on")
# ══════════════════════════════════════════════════════════════════════
# v12.87 - the rows are built in costingExportModel now.
# v12.156 - the flat table is one declaration and one builder now.
csv_fn = (fn_flat("costingExportModel") + fn_flat("costingWriteCsv") + re.search(r"const COSTING_FLAT_COLS = \[[\s\S]*?\];", js).group(0) + fn_flat("costingFlatRow"))
# v12.121 - /!\ `target_gm_pct`, matching the column it exports.
ok("'target_gm_pct'" in csv_fn, "H1  the per-row column is in the header row")
ok("c.target == null ? '' : Number(c.target).toFixed(2)" in csv_fn,
   "H1b written from the same row the table rendered")
# /!\ AND THE CARD-LEVEL LINE IS GONE WITH THE CARD-LEVEL CONTROL. A file
# header naming one target while every row carries its own is rule #8 in a
# spreadsheet.
eq("H2  the context lines no longer name one target",
   csv_fn.count("Target GM: "), 0)
# v12.87 - the flat table is a keyed section of the model now, so its
# header is a `head:` list rather than a line pushed into the file.
# v12.156 - /!\ ONE LIST AND ONE BUILDER, which is the same guarantee this
# has always made - that the header cannot carry a column the body does not
# write - now that both are read by the catalog as well.
cols = re.search(r"const COSTING_FLAT_COLS = \[([\s\S]*?)\];", js)
ok(cols is not None, "H3  the header row is still one list")
n_cols = len(re.findall(r"'[a-z_]+'", cols.group(1)))
# /!\ THE LAST forEach IS THE FLAT TABLE. v12.80 writes the workbook layout
# from an earlier one, and counting cells across both would compare this
# header row against another section's rows.
# v12.87 - csv_fn is the model AND the writer concatenated, so rindex() ran
# past the flat table into the writer. The block is bounded on BOTH ends now:
# the one push that builds a flat row, up to its own close.
rowblk = fn_flat("costingFlatRow")
rowblk = rowblk[rowblk.index("return ["):rowblk.index("\n  ];")]
n_cells = rowblk.count("\n    ")
eq("H3b and the body writes exactly that many cells", n_cells, n_cols)

# ══════════════════════════════════════════════════════════════════════
print("\nI. The release says what it is")
# ══════════════════════════════════════════════════════════════════════
chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
ok(chip is not None, "I1  the version chip carries a real middot in markup")
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(docv is not None, "I1b CLAUDE.md names a version")
eq("I2  the chip and CLAUDE.md name the SAME release",
   chip.group(1) if chip else None, docv.group(1) if docv else None)
ok("## v12.75 -" in doc, "I2b and this release has an entry")

print("\n%d passed, %d failed" % (passed, failed))
for f in ["_v1275_c.js", "_v1275_d.js", "_v1275_f.js"]:
    try: os.remove(os.path.join(SP, f))
    except OSError: pass
sys.exit(1 if failed else 0)
