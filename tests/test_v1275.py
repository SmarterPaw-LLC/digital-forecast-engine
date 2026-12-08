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
ok("th('Target %'" in head, "B6  the column is on the table")
ok("numIn('targetPct'" in head, "B6b as an input, not a read-only cell")
# /!\ GIVE THE CONTROL, NOT THE EXPLANATION. A target he cannot set on the row
# that needs it is the v12.54 defect - a correct view that cannot act.
i_gm, i_tgt, i_max = (head.index("th('Contribution %'"), head.index("th('Target %'"),
                      head.index("th('Max cost'"))
ok(i_gm < i_tgt < i_max,
   "B6c and it sits between Contribution % and the Max cost it drives")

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
near("D1c so it can pay at most", D["chewy"]["maxCost"], 1.8753 * (1 - .23 - .48))
eq("D2  the discount route carries its own 25%", D["discount"]["target"], 25)
near("D2b and a different ceiling", D["discount"]["maxCost"],
     3.99 * 0.60 * (1 - .11 - .25))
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
near("D4d sheet row 60 - max FG at a 40% target", D["pet"]["maxCost"], 0.879795)

# /!\ A CLEARED TARGET IS NOT A 0% TARGET. At 0 the ceiling would read as the
# whole price less deductions and say this route can pay almost anything.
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
# v12.92 - /!\ THE TARGET COLOURS `Contribution %`, NOT `GM %`. It is the
# after-deduction test - it is what sets Max cost - so colouring the true
# gross margin against it would say a route passed on a number the target was
# never stated in. E1c pins that the GM pair is NOT coloured against it.
eq("E1b both Contribution cells pass the row's own target",
   out_fn.count("gmCol(r.contribPct, r.target)"), 2)
eq("E1c and the GM pair is not coloured against the target",
   out_fn.count("gmCol(r.gmPct, r.target)"), 0)
# /!\ ONE SHARED THRESHOLD WOULD PAINT A CHEWY ROW GREEN ON A NUMBER A
# DISCOUNT ROUTE SETS.
eq("E2  nothing colours against a card-level target",
   len(re.findall(r"gmCol\((?!r\.)", out_fn)), 0)
ok("r.target + '%.'" in out_fn,
   "E3  and the Max cost tooltip names the row's own rate (RULES.md #3)")

# ══════════════════════════════════════════════════════════════════════
print("\nF. A new product is CREATED here, through the one writer")
# ══════════════════════════════════════════════════════════════════════
save_fn = fn_flat("costingSaveAsProduct")
# /!\ STILL EXACTLY ONE PRODUCTS WRITER (hard rule #1). This release ends the
# trip on this tab; it does not add a second way to write a product.
eq("F1  the tab still never writes products itself", save_fn.count("from('products')"), 0)
eq("F1b nor product_cogs", save_fn.count("from('product_cogs')"), 0)
eq("F1c nor generates a master id", save_fn.count("SP-"), 0)
ok("await saveProduct()" in save_fn, "F2  it CALLS the one writer")
ok("openProductModal(" in save_fn, "F2b after filling that writer's own card")
# /!\ ABSENT MEANS UNTOUCHED, NOT NULL (the v12.04 rule), unchanged from v12.74.
ok("if (pm && inp.msrp != null)" in save_fn, "F3  a blank MSRP leaves pf-msrp alone")
ok("if (pl && inp.fg != null)" in save_fn, "F3b a blank FG leaves pf-cb-landed alone")

# /!\ saveProduct REPORTS INTO ITS OWN NOTE AND RETURNS NOTHING, including when
# it refuses. Reading that note is the only way to tell a save from a refusal,
# and v12.60's rule says a write that did not land may never read as one that
# did.
ok("productSaveNote" in save_fn, "F4  it reads the writer's own verdict")
ok("return;" in save_fn.split("productSaveNote")[1].split("if (inp.mid)")[0],
   "F4b and stops on a refusal")

F = run_node(os.path.join(SP, "_v1275_f.js"), CORE + """
// Both cards are on the page when this runs - the Costing tab's own fields and
// the product card's - so every id resolves, exactly as it does in the browser.
// /!\ AND .value STRINGIFIES, the way HTMLInputElement does - the shipped code
// assigns the parsed NUMBER to pf-msrp and the browser coerces it. A stand-in
// that stored the number would hide whether what reaches the card is what the
// one writer then parses back.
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
const TERMS = { 'cst-term-cash_discount': '2', 'cst-term-damages': '1',
                'cst-term-coop': '3', 'cst-term-oh_handling': '1',
                'cst-term-freight_out': '4' };
function getCostingAllowanceDateRange() { return { from: '2026-01-01', to: '2026-12-04' }; }
function chewyAllowanceStack() { return null; }

let allProducts = [{ master_id: 'SP-0001', title: 'Old', brand: 'Meowijuana' }];
let VERDICT = 'ok', OPENED = null, SAVED = 0, PICKER = 0;
async function openProductModal(mid) { OPENED = mid; el('productSaveNote').textContent = ''; }
async function saveProduct() {
  SAVED++;
  if (VERDICT === 'refuse') { el('productSaveNote').textContent = '\\u26a0 Title and Brand are required'; return; }
  el('productSaveNote').textContent = '\\u2713 Saved';
  allProducts = allProducts.concat([{ master_id: 'SP-0002', title: el('pf-title').value, brand: el('pf-brand').value }]);
}
function costingFillProductPicker() { PICKER++; }
function costingOnProduct() {}
function costingRenderOut() {}
function costingPrimaryPrice() { return { price: 1.7955, label: 'Pet specialty retail' }; }
let cogsByMaster = {}, records = [];
function logAudit() {}
function renderInventoryTbl() {}
function ipPageVisible() { return false; }
// v12.77 - costingSaveAsProduct now carries the supplier quote down behind
// saveProduct, so the real helpers are lifted rather than stubbed: node
// --check passes a cross-function reference that throws at runtime
// (RULES.md #24), which is exactly how this suite went red.
// /!\ THE QUOTE BOXES ARE EMPTY IN THIS HARNESS, so it returns '' without
// sending anything - which is itself the guarantee that a save with no quote
// entered is unchanged from v12.75.
""" + LINE_CORE + NL
    + fn_flat("costingLandedCalc") + fn_flat("setProductCaseQty")     + fn_flat("costingSaveQuoteFields") + save_fn + """
(async () => {
  const out = {};
  const reset = (vals, verdict) => {
    for (const k of Object.keys(VALS)) delete VALS[k];
    for (const k of Object.keys(EL)) delete EL[k];
    Object.assign(VALS, TERMS, vals);
    allProducts = [{ master_id: 'SP-0001', title: 'Old', brand: 'Meowijuana' }];
    VERDICT = verdict || 'ok'; OPENED = null; SAVED = 0; PICKER = 0;
  };
  const note = () => el('cst-prod-note').textContent;

  // 1. A new product, created without leaving the tab.
  reset({ 'cst-product': '', 'cst-msrp': '3.99', 'cst-fg': '0.71',
          'cst-title': 'Crunchie Munchies Salmon 3 oz', 'cst-brand': 'Meowijuana', 'cst-cat': 'treats' });
  await costingSaveAsProduct();
  out.made = { note: note(), saved: SAVED, opened: OPENED, picked: VALS['cst-product'],
               // v12.78 - the box holds a label; what matters is what it
               // RESOLVES to, which is what "lands on it" always meant.
               sel: costingProductSel().mid, raw: el('cst-product').value,
               title: el('pf-title').value,
               brand: el('pf-brand').value, msrp: el('pf-msrp').value,
               fg: el('pf-cb-landed').value, wholesale: el('pf-wholesale').value,
               refill: PICKER };

  // 2. The one writer REFUSES. The card stays open and this tab says so.
  reset({ 'cst-product': '', 'cst-msrp': '3.99', 'cst-fg': '0.71',
          'cst-title': 'X', 'cst-brand': 'Meowijuana' }, 'refuse');
  await costingSaveAsProduct();
  out.refused = { note: note(), count: allProducts.length };

  // 3. Missing title/brand never reaches the writer at all.
  reset({ 'cst-product': '', 'cst-msrp': '3.99', 'cst-fg': '0.71' });
  await costingSaveAsProduct();
  out.blank = { note: note(), saved: SAVED, opened: OPENED };

  // 4. An EXISTING product is updated, and the picker is not disturbed.
  reset({ 'cst-product': 'SP-0001', 'cst-msrp': '4.49', 'cst-fg': '0.80' });
  await costingSaveAsProduct();
  out.existing = { note: note(), saved: SAVED, opened: OPENED,
                   sel: costingProductSel().mid, refill: PICKER,
                   title: el('pf-title').value };
  console.log(JSON.stringify(out));
})();
""")
eq("F5  the writer ran exactly once", F["made"]["saved"], 1)
eq("F5b on a NEW product", F["made"]["opened"], None)
ok(F["made"]["note"].startswith("✓ Created SP-0002"),
   "F5c and the tab reports the id it just made", F["made"]["note"])
# /!\ THE TAB THEN COSTS WHAT IT JUST MADE. Leaving the picker on "New
# product" would make the next keystroke start a second one.
eq("F5d and the picker lands on it", F["made"]["sel"], "SP-0002")
eq("F5e after being refilled with the new row", F["made"]["refill"], 1)
eq("F6  title reached the card", F["made"]["title"], "Crunchie Munchies Salmon 3 oz")
eq("F6b brand reached the card", F["made"]["brand"], "Meowijuana")
eq("F6c MSRP reached the card", F["made"]["msrp"], "3.99")
eq("F6d FG reached the landed_cost block", F["made"]["fg"], "0.71")
# /!\ products.wholesale MEANS OUR INVOICE PRICE, so it comes off the first
# WHOLESALE route, never a marketplace (v12.74's G5, unchanged).
eq("F6e wholesale came from the first wholesale route", F["made"]["wholesale"], "1.80")

ok(F["refused"]["note"].startswith("⚠"),
   "F7  a refusal reads as a refusal here", F["refused"]["note"])
ok("product card" in F["refused"]["note"],
   "F7b and says where to fix it", F["refused"]["note"])
eq("F7c and nothing was created", F["refused"]["count"], 1)

eq("F8  no title and no brand never opens the card", F["blank"]["opened"], None)
eq("F8b nor reaches the writer", F["blank"]["saved"], 0)
ok(F["blank"]["note"].startswith("⚠"), "F8c and says what is missing")

# v12.97 - /!\ AN EXISTING PRODUCT IS NOT SAVED FROM HERE ANY MORE: THE
# BUTTON OPENS THE CARD AND STOPS. Jason: "the 'update product' shouldn't be
# necessary, and should just open the product card instead." MSRP and the FG
# cost carry onchange="costingQuoteSave()" now, so there is nothing left for a
# second Save to do - and F9 is that as an assertion rather than a claim.
eq("F9  /!\ an existing product reaches NO writer", F["existing"]["saved"], 0)
eq("F9b opened on its own id", F["existing"]["opened"], "SP-0001")
eq("F9c the picker stays where it was", F["existing"]["sel"], "SP-0001")
eq("F9d and is not refilled", F["existing"]["refill"], 0)
# /!\ AN EXISTING PRODUCT'S TITLE IS NOT OVERWRITTEN from this tab's box - the
# Title field is for a NEW product and is hidden once one is picked.
eq("F9e its title is left alone", F["existing"]["title"], "")
ok("card open for SP-0001" in F["existing"]["note"],
   "F9f and the note says what it did", F["existing"]["note"])

# ══════════════════════════════════════════════════════════════════════
print("\nG. One button, and it says which of the two things it does")
# ══════════════════════════════════════════════════════════════════════
eq("G1  there is one save control on the tab", s.count('id="cst-save-btn"'), 1)
onp = fn_flat("costingOnProduct")
ok("cst-save-btn" in onp, "G1b whose label follows the picker")
ok("Open product card" in onp and "Create product" in onp,
   "G1c naming both states")
# v12.97 - /!\ AND THE CREATE TOOLTIP IS A DECLARED PAIR. costingOnProduct
# swaps it for the open-the-card one, so it has to be able to put the markup's
# own title back - and the two spellings may never drift (the v10.22 rule).
tip = re.search(r'id="cst-save-btn"[^>]*title="([^"]*)"', s).group(1)
decl = re.search(r"const COSTING_CREATE_TIP = ([\s\S]*?);" + chr(10), js).group(1)
built = "".join(a or b for a, b in re.findall(r"'([^']*)'|" + chr(34)
                                              + "([^" + chr(34) + "]*)" + chr(34), decl))
eq("G1d the markup title and COSTING_CREATE_TIP are the same string", built, tip)
pick_fn = fn_flat("costingFillProductPicker")
# v12.78 - "+ New product" was an OPTION in a <select>; the searchable box
# expresses the same state as an EMPTY box, which is why costingProductSel
# returns it unresolved:false while a half-typed search is unresolved:true.
# The affordance did not disappear, it moved - and the field's own hint says
# so, which is what G2 now reads.
hint = re.search(r'<div class="field-hint" id="cst-prod-hint">([^<]*)</div>', s).group(1)
ok("empty" in hint and "new product" in hint,
   "G2  the new-product state is still offered, as an empty box", hint)
sel_fn = fn_flat("costingProductSel")
ok("unresolved: false" in sel_fn,
   "G2b and an empty box is NOT read as a gap, unlike a half-typed one")

# ══════════════════════════════════════════════════════════════════════
print("\nH. The CSV carries the target it was judged on")
# ══════════════════════════════════════════════════════════════════════
# v12.87 - the rows are built in costingExportModel now.
csv_fn = fn_flat("costingExportModel") + fn_flat("costingWriteCsv")
ok("'target_pct'" in csv_fn, "H1  the per-row column is in the header row")
ok("c.target == null ? '' : Number(c.target).toFixed(2)" in csv_fn,
   "H1b written from the same row the table rendered")
# /!\ AND THE CARD-LEVEL LINE IS GONE WITH THE CARD-LEVEL CONTROL. A file
# header naming one target while every row carries its own is rule #8 in a
# spreadsheet.
eq("H2  the context lines no longer name one target",
   csv_fn.count("Target GM: "), 0)
# v12.87 - the flat table is a keyed section of the model now, so its
# header is a `head:` list rather than a line pushed into the file.
cols = re.search(r"head: \['channel',([\s\S]*?)\],", csv_fn)
ok(cols is not None, "H3  the header row is still one list")
n_cols = len(re.findall(r"'[a-z_]+'", "['channel'," + cols.group(1) + "]"))
# /!\ THE LAST forEach IS THE FLAT TABLE. v12.80 writes the workbook layout
# from an earlier one, and counting cells across both would compare this
# header row against another section's rows.
# v12.87 - csv_fn is the model AND the writer concatenated, so rindex() ran
# past the flat table into the writer. The block is bounded on BOTH ends now:
# the one push that builds a flat row, up to its own close.
i0 = csv_fn.index("flat.rows.push([")
rowblk = csv_fn[i0:csv_fn.index("]);", i0)]
n_cells = rowblk.count("\n      ")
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
