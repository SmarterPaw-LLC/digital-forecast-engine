#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.93 - the deduct SOURCE is named, and a route can carry its own lines.

- **Jason, 2026-12-07:** *"1. i should be able to set all of these as defaults,
  and i should be able to set different by channel - eg amazon has fees instead
  of deductions. 2. what is this deduct from? we just went over this - it would
  be deducted after GM"*

(2) is a question about a LABEL, and he is right about it twice over. The
`Deduct from` header never asked what the rate is taken OFF - it asks where the
rate is READ FROM - and the deduction already IS taken after GM: costingRowCalc
derives `gm` as price less cost and then `contrib` as that less the deduction.
Section B is that invariant as an equality, and it has to survive this release
unchanged: /!\ **GM MOVES FOR NOBODY.** Changing where a route reads its
deduction from may change its Contribution and may not touch its GM.

(1) is two things, and they are both real holes:
  - `COSTING_DEF_FIELDS` carried every SCALAR of a route and not its own
    cost-out, so a restored route came back without the rates it was
    configured with.
  - a route could only ever carry the five TRADE lines. A marketplace does not
    pay cash discount, damages or co-op - its cost-out is fees - so there was
    no way to itemise Amazon at all. `dedSrc: 'lines'` is that, and
    section C is the gap it must read as before any line is named.

/!\ AND SECTION E IS THE TRAP THE DEFAULTS CREATED. `terms` is an OBJECT, so a
shallow copy of a route hands the restored row the DEFAULT's own object - and
the first rate typed into it rewrites the default it was restored from.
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
    fn_flat("costingDefaults"),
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
function chewyAllowanceStack() { return null; }
function chan(key, over) {
  const c = costingChannels().find(c2 => c2.key === key);
  return Object.assign(c, over || {});
}
"""

print("\n" + "=" * 70)
print("  v12.93  the deduct SOURCE is named, and a route can carry its own lines")
print("=" * 70)

# ===========================================================================
print("\nA. The source is a registry, declared once")
# ===========================================================================
eq("A1  COSTING_DED_SRC is declared exactly once", js.count("const COSTING_DED_SRC = {"), 1)
src = const_block("COSTING_DED_SRC", "};")
for k in ("terms", "own", "lines", "chewy"):
    ok(re.search(r"\b" + k + r":\s*'", src) is not None, "A1b it declares `%s`" % k)
# /!\ THE LONGHAND SPELLINGS ARE GONE, not left beside it. They were the reason
# a fourth value could not be added without finding all four of them.
ok("(c.dedSrc === 'chewy' || c.dedSrc === 'own')" not in js,
   "A2  /!\\ the loader's two longhand validators are GONE")
ok("t === 'terms' || t === 'own' || t === 'chewy'" not in js,
   "A2b and so is costingDefEdit's")
# v12.96 - ONE load pass over a saved route, for the live set and for the
# defaults, so the validator is called in one place rather than two.
eq("A2c costingDedSrcOk is the one validator, and one load pass calls it",
   js.count("costingDedSrcOk("), 2)
eq("A2d and it is declared once", js.count("function costingDedSrcOk("), 1)
eq("A2e and both stores load through that one pass", js.count("costingChanLoad)"), 2)
# /!\\ AND THE REGISTRY IS NOT RENDERED ANYWHERE. Jason, five times: "the deduct
# should be fees and deductions and SHOULD ALWAYS DEDUCT FROM GM $." He never
# asked for a source picker - it was mine, and two releases went on renaming
# its label instead of deleting it. What a route's rate is read from is a fact
# about that route's own state, so costingDedSrcOf DERIVES it.
eq("A3  /!\\ THE SOURCE DROPDOWN IS GONE FROM BOTH SURFACES",
   js.count("Object.keys(COSTING_DED_SRC).map("), 0)
# v12.102 - /!\ THE ONE SURVIVOR IS A LIST ENTRY, NOT A CONTROL.
# COSTING_INHERIT names dedSrc because the Chewy marker has to come down from
# the default with the rest of the route; nothing ASSIGNS it, which is what
# v12.96 removed and what this pins.
eq("A3b and no control writes the field either", js.count("'dedSrc'"), 1)
eq("A3c and the survivor is the inheritance list",
   js.count("'dedSrc', 'lines'"), 1)
# /!\ AN ASSIGNMENT, NOT A COMPARISON. `dedSrc ===` is how costingDedSrcOf
# reads the Chewy marker and how v12.96's own comment describes the predicate
# it deleted; neither writes the field.
eq("A3d nothing assigns it",
   js.count("dedSrc =") - js.count("dedSrc ==="), 0)
eq("A3c the source is derived, in one place", js.count("function costingDedSrcOf("), 1)

# --- the label he asked about ------------------------------------------------
ok("th('Deduct from')" not in js and "'Deduct from'" not in js,
   "A4  /!\\ the `Deduct from` HEADER IS GONE")
# v12.96 - the column is named for what it HOLDS, which is what he called it:
# "the deduct should be fees and deductions". One label, both tables.
eq("A4b /!\\ THE COLUMN IS `Fees & deductions`, ON BOTH TABLES",
   js.count("th('Fees &amp; deductions'"), 2)
ok("th('Deduct %'" not in js and "'Deduct % source'" not in js
   and "'Deduct % from'" not in js and "'Deduct from'" not in js,
   "A4e and every earlier spelling of the header is gone")
eq("A4c and the words survive nowhere in the file", js.count("Deduct %"), 0)
# /!\\ AND IT ALWAYS COMES OFF GM $. That is the sentence he repeated five
# times, and it is the one thing the column may never stop saying.
ok("GM $/u less the fees and deductions on this row" in js,
   "A4d Contribution says it is GM less this row's fees and deductions")
ok("deducted before margin" not in js,
   "A5  /!\\ AND THE TOOLTIP NO LONGER SAYS `before margin`")
ok("taken off GM $/u to reach Contribution $/u" in js,
   "A5b it names the two measures the deduction sits between")

# ===========================================================================
print("\nB. /!\\ A ROUTE'S OWN FEE LINES - and GM moves for nobody")
# ===========================================================================
B = run_node(os.path.join(SP, "_v1293_b.js"), DOM + CORE + """
const out = {};
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '9.99',
                                   'cst-fg': '2.08' }));
const inp = costingInputs();
const grab = r => ({ price: r.price, ded: r.ded.pct, flat: r.ded.flat,
                     origin: r.ded.origin, dedDol: r.dedDol,
                     gm: r.gm, gmPct: r.gmPct, contrib: r.contrib,
                     contribPct: r.contribPct, gaps: r.gaps });
// Amazon as it ships: one typed 15% referral fee and nothing itemised.
out.typed = grab(costingRowCalc(chan('amazon'), inp));
// the same route put on its OWN cost-out: a % referral fee and a flat FBA fee
// v12.96 - /!\ ITEMISING REPLACES THE SINGLE NUMBER, which is why
// costingChanLineAdd and costingChanLinePreset clear `dedPct`: a typed rate
// beats every derivation, so Amazon's seeded 15% would otherwise keep winning
// over the fee lines the operator has just named.
const amz = chan('amazon', { dedPct: null,
  lines: [{ key: 'line_1', label: 'Referral fee' },
          { key: 'line_2', label: 'FBA fulfilment' }],
  terms: { line_1: { v: 15, basis: 'pct' }, line_2: { v: 3.22, basis: 'unit' } } });
out.lines = grab(costingRowCalc(amz, inp));
out.stack = costingChanStack(amz).map(l => [l.label, l.basis, l.v, l.mine, l.own]);
// /!\ AND A TRADE ROUTE IS UNTOUCHED BY ANY OF IT.
out.pet = grab(costingRowCalc(chan('pet_specialty'), inp));
console.log(JSON.stringify(out));
""")

near("B1  our price on a marketplace is the MSRP", B["lines"]["price"], 9.99)
near("B1b the referral fee lands as a PERCENTAGE", B["lines"]["ded"], 15.0)
near("B1c and the FBA fee as a FLAT cent amount", B["lines"]["flat"], 3.22)
near("B1d so the deduction is $0.15 x 9.99 plus $3.22", B["lines"]["dedDol"], 4.7185)
near("B1e contribution $/u", B["lines"]["contrib"], 3.1915)
near("B1f contribution %", B["lines"]["contribPct"], 31.95, 0.01)
eq("B1g the stack is the route's own two lines, named",
   [r[0] for r in B["stack"]], ["Referral fee", "FBA fulfilment"])
eq("B1h both bases survive the round trip",
   [r[1] for r in B["stack"]], ["pct", "unit"])
ok(all(r[3] for r in B["stack"]), "B1i and both are marked `mine` - nothing stands behind them")

# /!\ THE GUARANTEE. A fee is a SELLING EXPENSE, so it may move Contribution
# and may not touch the gross margin - which is the whole of v12.92 holding
# through a release that changes where the fee comes from.
near("B2  /!\\ GM $/u is IDENTICAL on both sources",
     B["lines"]["gm"] - B["typed"]["gm"], 0.0, 1e-12)
near("B2b and so is GM %", B["lines"]["gmPct"] - B["typed"]["gmPct"], 0.0, 1e-12)
ok(abs(B["lines"]["contrib"] - B["typed"]["contrib"]) > 1.0,
   "B2c while Contribution $/u MOVED, which is what a fee does")
near("B3  gm less contribution IS the deduction, to the cent",
     B["lines"]["gm"] - B["lines"]["contrib"] - B["lines"]["dedDol"], 0.0, 1e-12)
# v12.127 - /!\ A ROUTE WITH NO BASE RATE CHARGES ITS LINES AND SAYS SO.
# The old wording named a SOURCE the route was on; the lines are an addition
# now, so the sentence counts them.
eq("B4  the cell says where the rate came from",
   B["lines"]["origin"], "2 named lines on this route")
eq("B4b and the typed one still says its own",
   B["typed"]["origin"], "a rate typed on this row")
# a trade route is priced exactly as it was
near("B5  pet specialty is untouched by any of it", B["pet"]["ded"], 11.0)
near("B5b and still returns its own GM", B["pet"]["gmPct"], 47.95, 0.01)

# ===========================================================================
print("\nC. /!\\ NO LINES YET IS A GAP, NOT A ZERO")
# ===========================================================================
C = run_node(os.path.join(SP, "_v1293_c.js"), DOM + CORE + """
const out = {};
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '9.99',
                                   'cst-fg': '2.08' }));
const inp = costingInputs();
const grab = r => ({ ded: r.ded.pct, origin: r.ded.origin, gaps: r.gaps,
                     gm: r.gm, gmPct: r.gmPct, contrib: r.contrib,
                     contribPct: r.contribPct, maxCost: r.maxCost });
out.none   = grab(costingRowCalc(chan('amazon', { dedPct: null, lines: [] }), inp));
out.absent = grab(costingRowCalc(chan('shopify', { dedPct: null }), inp));
out.junk   = grab(costingRowCalc(chan('shopify', { dedPct: null,
                                   lines: [null, 3, { label: 'no key' }] }), inp));
// one real line with NO rate typed is not the same thing: the line exists.
out.unrated = grab(costingRowCalc(chan('amazon', { dedPct: null,
  lines: [{ key: 'line_1', label: 'Referral fee' }], terms: {} }), inp));
// /!\ AND A WHOLESALE ROUTE IN THE SAME STATE IS NOT A GAP: the standard
// cost-out IS what a trade route pays, and that rate is a measured one.
out.trade = grab(costingRowCalc(chan('pet_specialty', { dedPct: null }), inp));
console.log(JSON.stringify(out));
""")

for k, lbl in (("none", "an empty list"), ("absent", "no `lines` key at all"),
               ("junk", "a list of unusable entries")):
    ok(C[k]["ded"] is None, "C1  %s gaps the deduction rather than reading 0" % lbl)
    ok("fees and deductions" in C[k]["gaps"],
       "C1b %s puts it on the row's gap list, under the column's own name" % lbl)
    ok(C[k]["gm"] is None and C[k]["gmPct"] is None
       and C[k]["contrib"] is None and C[k]["contribPct"] is None,
       "C1c %s leaves all FOUR margin fields null" % lbl)
    # v12.110 - /!\ AND THE CEILING SURVIVES THE GAP, DELIBERATELY. Target %
    # is a GROSS MARGIN target now, so Max cost is our price less the target
    # and the fee rate is not in it - a figure we do know, reported rather
    # than withheld (RULES.md #11, read the other way round). The four margin
    # fields above are still null, which is the gap itself.
    ok(C[k]["maxCost"] is not None,
       "C1d and the GM ceiling is still quoted, because no fee is in it")
eq("C2  and the gap names itself",
   C["none"]["origin"], "no fee rate on this route yet")
# /!\\ AND THE GAP IS THE MARKETPLACE'S, NOT EVERY ROUTE'S. Amazon pays no cash
# discount, damages or co-op, so falling through to card 3 would charge it 11%
# of a stack it is not on - an invented figure sitting in the column beside
# measured ones. A trade route in the same state reads the standard, because
# for a trade route that IS the rate.
near("C2b a wholesale route with no rate of its own reads the standard",
     C["trade"]["ded"], 11)
eq("C2c and says which", C["trade"]["origin"], "the standard cost-out set in the channel defaults")
# /!\ A NAMED LINE WITH NO RATE IS NOT THE SAME GAP. The route HAS a cost-out;
# that one line charges nothing yet, which is what a blank box means everywhere
# else on this tab.
near("C3  /!\\ a named line with no rate charges 0, and the row still prices",
     C["unrated"]["ded"], 0.0)
eq("C3b so it is NOT on the gap list", C["unrated"]["gaps"], [])
near("C3c and with nothing deducted the two measures are EQUAL",
     C["unrated"]["gm"] - C["unrated"]["contrib"], 0.0, 1e-12)

# ===========================================================================
print("\nD. /!\\ THE STANDARD STACK IS BYTE-IDENTICAL - the pre-v12.93 one proves it")
# ===========================================================================
# The old costingChanStack, lifted as it was written before this release.
OLD = """
function oldChanStack(ch) {
  return COSTING_TERM_LINES.map(l => {
    const o = (ch && ch.terms && typeof ch.terms === 'object') ? ch.terms[l.key] : null;
    const own = !!(o && typeof o === 'object');
    const n = own ? Number(o.v) : null;
    return {
      key: l.key, label: l.label, own: own,
      basis: own ? (COSTING_TERM_BASES[o.basis] ? o.basis : COSTING_TERM_BASIS_DEFAULT)
                 : costingTermBasis(l.key),
      v: own ? (isFinite(n) ? n : null) : costingNum('cst-term-' + l.key),
    };
  });
}
"""
D = run_node(os.path.join(SP, "_v1293_d.js"), DOM + CORE + OLD + """
const out = { same: [], rows: [] };
setVals(Object.assign({}, TERMS, { 'cst-product': '', 'cst-msrp': '9.99',
                                   'cst-fg': '2.08' }));
const cases = [
  {},                                                        // no override
  { terms: { coop: { v: 7, basis: 'pct' } } },               // one, as a %
  { terms: { coop: { v: 0.1, basis: 'unit' } } },            // one, flat
  { terms: { coop: { v: 7, basis: 'nonsense' } } },          // a junk basis
  { terms: { coop: { v: 'x', basis: 'pct' } } },             // a junk rate
  { terms: { cash_discount: { v: 0, basis: 'pct' } } },      // a deliberate 0
  { terms: {}, lines: [] },                                  // an EMPTY list
];
const pick = r => [r.key, r.label, r.own, r.basis, r.v];
for (const over of cases) {
  const ch = Object.assign({ key: 'x', label: 'X', basis: 'wholesale',
                             dedSrc: 'terms', cogs: 'landed_cost' }, over);
  const a = costingChanStack(ch).map(pick);
  const b = oldChanStack(ch).map(pick);
  out.same.push(JSON.stringify(a) === JSON.stringify(b));
  out.rows.push(a.length);
}
console.log(JSON.stringify(out));
""")
for i, same in enumerate(D["same"]):
    ok(same, "D1.%d the shipped stack is identical to the pre-v12.93 one" % (i + 1))
eq("D2  and it is still the five standard lines", D["rows"], [5] * 7)
# /!\ CASE 7 IS THE PREDICATE. An EMPTY list is not a cost-out, so the route
# reads the STANDARD - the heading and the stack cannot disagree.
ok(D["same"][6], "D3  /!\\ an empty `lines` array on a trade route changes nothing")
stk = fn_flat("costingChanStack")
eq("D3b costingChanLines is the one predicate, and the stack asks it",
   stk.count("costingChanLines(ch)"), 1)
ok("return ok.length ? ok : null;" in fn_flat("costingChanLines"),
   "D3c and the list ITSELF is that predicate now, not a stored mode")

# /!\ WHICH IS WHY THE LOAD PASS DROPS A LEFTOVER ARRAY. A v12.93 dropdown
# could put a route on its own lines and then back on the standard, leaving the
# array behind - and having lines is now what being ON them means, so it would
# silently start charging them. One pass on load, so no saved set changes what
# it deducts.
D7 = run_node(os.path.join(SP, "_v1293_d7.js"), DOM + CORE
    + fn_flat("costingChanLoad") + """
const out = {};
const stray = { key: 'two_step', label: 'Two-step', basis: 'wholesale',
                dedSrc: 'terms', targetPct: 40, cogs: 'landed_cost',
                lines: [{ key: 'line_1', label: 'Stray' }],
                terms: { line_1: { v: 9, basis: 'pct' } } };
out.dropped = !('lines' in costingChanLoad(stray));
out.untouched = Array.isArray(stray.lines);
out.kept = (costingChanLoad(Object.assign({}, stray, { dedSrc: 'lines' })).lines || []).length;
console.log(JSON.stringify(out));
""")
# v12.103 - /!\ AND THE DROP IS GONE, BECAUSE IT DELETED REAL DATA.
# Nothing has ever set dedSrc to 'lines' (A3d), so the condition was true
# for every route that had ever been itemised - and the load pass deleted his
# Amazon fee lines off BOTH stores on every read. The LIST is the predicate,
# which is v12.96's own rule (D3c).
ok(not D7["dropped"], "D4  /!\\ a saved list SURVIVES the load, whatever dedSrc says")
ok(D7["untouched"], "D4b and the saved object itself is not mutated")
eq("D4c as does one whose saved source really was its lines", D7["kept"], 1)
eq("D4d and the load pass does not consult the list at all",
   fn_flat("costingChanLoad").count("o.lines"), 0)

# v12.104 - /!\ THE TWO REMOVALS ARE NOT THE SAME ACT, so only one asks.
# Jason: "when i have a product loaded, i don't need this message to appear
# when removing a channel." With a product loaded the x sets offBy[mid] -
# one product, one route - and v12.100 put `restore it` on the table a line
# below. With none it splices the shared set for everyone signed in.
rm = fn_flat("costingChanRemove")
eq("D5  /!\\ hiding a route on ONE product does not ask", rm.count("confirm("), 1)
ok("No product is loaded" in rm,
   "D5b and the confirm that survives is the company-wide removal")
ok("offBy[mid] = 1" in rm and "chans.splice(i, 1)" in rm,
   "D5c both branches are still there - this changed the asking, not the act")

# ===========================================================================
print("\nE. /!\\ A RESTORED ROUTE MUST NOT SHARE THE DEFAULT'S OBJECTS")
# ===========================================================================
E = run_node(os.path.join(SP, "_v1293_e.js"), DOM + CORE + """
const out = {};
const def = { key: 'pet_specialty', label: 'Pet specialty retail', basis: 'wholesale',
              retailPct: 60, dedSrc: 'terms', targetPct: 40, cogs: 'landed_cost',
              terms: { coop: { v: 7, basis: 'pct' } },
              lines: [{ key: 'line_1', label: 'Keep' }] };
const live = costingChanClone(def);
out.carried = JSON.parse(JSON.stringify(live.terms)).coop.v;
out.linesCarried = live.lines[0].label;
out.sharesTerms = live.terms === def.terms;
out.sharesLine0 = live.lines[0] === def.lines[0];
out.sharesLines = live.lines === def.lines;
// the edit that used to reach back into the default
live.terms.coop.v = 9;
live.lines[0].label = 'Renamed';
out.afterEdit = { live: live.terms.coop.v, def: def.terms.coop.v,
                  liveLabel: live.lines[0].label, defLabel: def.lines[0].label };
// /!\ AND THE SEED CONSTANT IS NOT MUTABLE THROUGH THE SCOPED EDITOR.
out.seedHasTerms = COSTING_CHANNEL_SEED.some(c => c.terms || c.lines);
console.log(JSON.stringify(out));
""")
near("E1  the clone CARRIES the default's rates", E["carried"], 7.0)
eq("E1b and its own line list", E["linesCarried"], "Keep")
ok(not E["sharesTerms"], "E2  /!\\ it does NOT share the terms object")
ok(not E["sharesLines"] and not E["sharesLine0"],
   "E2b nor the lines array, nor any line in it")
eq("E3  /!\\ so a rate typed on the restored route leaves the default alone",
   [E["afterEdit"]["live"], E["afterEdit"]["def"]], [9, 7])
eq("E3b and so does renaming one of its lines",
   [E["afterEdit"]["liveLabel"], E["afterEdit"]["defLabel"]], ["Renamed", "Keep"])
ok(not E["seedHasTerms"], "E4  the built-in seven carry no stack to share")

# --- the census: no shallow route copy may survive anywhere -----------------
eq("E5  /!\\ EVERY ROUTE COPY IN THE FILE GOES THROUGH THE CLONER",
   js.count(".map(c => Object.assign({}, c))"), 0)
# v12.102 - /!\ SIX, BECAUSE A RESET NO LONGER COPIES THE DEFAULTS AT ALL.
# It clears every override, and the set reads the defaults from there - which
# is what the confirm has always said it does.
eq("E5b all six of them", js.count(".map(costingChanClone)"), 6)
eq("E5b2 and the reset carries nothing instead",
   js.count(".map(costingChanBare)"), 1)
eq("E5c and the only shallow copy left is inside the cloner itself",
   js.count("Object.assign({}, c)"), 1)
ok("const seed = costingChanBare(defs[mine]);" in js
   and "costingChanClone(defs[mine])" not in js,
   "E5d the restore path carries no copy of the default at all")

# ===========================================================================
print("\nF. ONE stack editor over TWO stores (hard rule #1)")
# ===========================================================================
eq("F1  there is ONE stack renderer", js.count("function costingChanTermsHtml("), 1)
eq("F1b card 4 asks it for the live store", js.count("costingChanTermsHtml(ch, 'live')"), 1)
eq("F1c and the defaults panel for its own", js.count("costingChanTermsHtml(ch, 'def')"), 1)
for fn in ("costingChanScopeSet", "costingChanScopeAfter", "costingChanTermCell",
           "costingChanTermsClear", "costingChanTermsToggle", "costingChanLineAdd",
           "costingChanLineRemove", "costingChanLineLabel"):
    eq("F2  %s is declared once" % fn, js.count("function " + fn + "("), 1)
# every editor takes the scope FIRST, so a call that forgot it cannot type into
# the wrong store - it would fail to find the channel instead.
for fn in ("costingChanTermsClear", "costingChanTermsToggle", "costingChanLineAdd"):
    ok(re.search(r"function " + fn + r"\(scope, chKey", js) is not None,
       "F2b %s takes the scope first" % fn)
eq("F3  and all six store-writers resolve through the one helper",
   len(re.findall(r"costingChanScopeSet\(scope\)\.find", js)), 6)
# /!\ THE FORK. costingDefaults() hands back the SEED CONSTANT until something
# is saved, so an editor that mutated what it returned would rewrite the
# built-in seven in place, for everyone, permanently.
scopeset = fn_flat("costingChanScopeSet")
ok("_costingDefaults = COSTING_CHANNEL_SEED.map(costingChanClone)" in scopeset,
   "F4  /!\\ the def scope FORKS the seed before handing it over")
ok("if (scope !== 'def') return costingChannels();" in scopeset,
   "F4b and the live scope is the live set, untouched")
# the open row is keyed by scope, or the two panels would fight over one row
ok("_costingChanOpen === 'live:' + ch.key" in js and "_costingChanOpen === 'def:' + ch.key" in js,
   "F5  the open row is keyed by scope AND key")
eq("F5b and the toggle writes that same key",
   js.count("const k = (scope === 'def' ? 'def:' : 'live:') + chKey;"), 1)

# ===========================================================================
print("\nG. The table the panel spans, and the cell the caret lives in")
# ===========================================================================
# v12.121 - /!\ FIFTEEN. `Retailer %` split into the margin we ASSUME
# and the one our price actually makes, which are two different facts and
# so two columns (rule 3a). The count is read off the declaration rather
# than typed twice here.
CHAN_COLS = int(re.search(r"const COSTING_CHAN_COLS = ([0-9]+);", js).group(1))
eq("G1  the channel table declares its column count once",
   js.count("const COSTING_CHAN_COLS = %d;" % CHAN_COLS), 1)
# v12.129 - /!\ MSRP AND MAP ARE THE REFERENCE PRICES THE ROW IS
# DERIVED FROM, so they sit left of the retailer margins that are taken
# off them. 15 -> 17, and G2/G3 require the header and the body to have
# moved with it rather than the constant alone.
eq("G1c and it is 17 since v12.129", CHAN_COLS, 17)
eq("G1b and the defaults panel its own", js.count("const COSTING_DEF_COLS  = 7;"), 1)
# /!\ ANCHORED INSIDE costingRenderRows, because the Unit cost card one panel
# up builds its header the same way and would be counted instead.
rrh = fn_flat("costingRenderRows")
rrh = rrh[rrh.index("head.innerHTML = '<tr>'"):]
rrh = rrh[:rrh.index("</tr>';")]
eq("G2  /!\\ the header really has that many cells", rrh.count("+ th("), CHAN_COLS)
rrh_cols = [m.group(1) for m in re.finditer(r"\+ th\('([^']+)'", rrh)]
eq("G1c2 MSRP and MAP are columns 3 and 4",
   rrh_cols[2:4], ["MSRP", "MAP"])
dfl = fn_flat("costingDefaultsHtml")
eq("G2b and so does the defaults header", dfl.count("+ th("), 7)
# /!\ SCOPED TO THE PANEL. Six other tables in the app legitimately span 12.
ok('colspan="12"' not in fn_flat("costingChanTermsHtml"),
   "G3  /!\\ v12.92's STALE colspan=12 IS GONE - the table grew to 14 and it had not")
ok("colspan=\"' + (sc === 'def' ? COSTING_DEF_COLS : COSTING_CHAN_COLS) + '\"" in js,
   "G3b the panel spans whichever table it is in")
# v12.96 - /!\ ONE CONTROL ON EVERY ROUTE, AND IT IS THE ROW'S OWN RATE BOX.
# `numIn` already writes retailer %, distrib % and target % through
# costingChanEdit; a second writer for this one number is how two readings of
# it drift apart (hard rule #1).
rr = fn_flat("costingRenderRows")
ro = fn_flat("costingRenderOut")
# v12.101 - /!\ AND ON AN ITEMISED ROUTE THE LINES **ARE** THE RATE, so the
# box is dead and says why (RULES.md #10). A live box sitting over an
# itemisation is what let a typed number shadow the lines the panel was
# showing - v12.96's own Still open list, left standing four releases.
# /!\ AND A LOCKED BOX CARRIES NO VALUE. `ch.dedPct` stays on the route -
# every marketplace seeds it - so rendering it would show a figure the row is
# NOT charging beside a placeholder that is.
# v12.102 - /!\ AND A BOX SHOWS WHAT THE ROUTE ITSELF CARRIES, NEVER WHAT IT
# INHERITED. An inherited figure rendered as the VALUE would read as typed on
# this row, and clearing it would delete a key the route has not got - so the
# figure would come straight back. It is the placeholder.
eq("G4  /!\\ the cell is the shared rate box, and it shows only this route's own",
   rr.count("const dedCell = numIn('dedPct', own('dedPct'), false, '', caret);"), 1)
eq("G4i the two accessors are declared once each",
   rr.count("const own = f =>") + rr.count("const inh = f =>"), 2)
eq("G4j and every rate box on the row goes through them",
   rr.count("own('retailPct')") + rr.count("own('distPct')")
   + rr.count("own('targetPct')") + rr.count("own('dedPct')"), 4)
# v12.127 - /!\ AND THE BOX IS NOT LOCKED AT ALL ANY MORE. v12.101 disabled
# it because a typed rate SHADOWED the lines; they sum now, so there is
# nothing to shadow and a dead control would be disabled for a conflict that
# no longer exists. Jason, 2026-12-09: "lines i add should be on top of the
# standard deduction line".
eq("G4e the row's rate box carries no lock",
   rr.count("myLines"), 0)
ok("numIn('dedPct', own('dedPct'), false, '', caret)" in rr,
   "G4e2 and it is plainly live rather than a dead ternary")
# /!\ ONE SPELLING OVER BOTH HOSTS. The row pass puts the reason on the input
# it builds; costingRenderOut writes over that title on every paint, so a
# second spelling would be one sentence drifting between two renders.
eq("G4f the lock reason is gone with the lock, not left standing",
   js.count("COSTING_DED_LOCKED"), 0)
ok("COSTING_DED_LOCKED" not in rr,
   "G4f2 and the row pass does not spell one of its own")
# /!\ AND IT SURVIVES THE PAINT THAT OWNS THIS TITLE. Without this the box
# reported why it was dead for exactly one render - the v12.79 two-renders
# trap, one control over.
ok("del.disabled" not in ro,
   "G4g and costingRenderOut no longer paints a lock reason")
# /!\ AND THE DEFAULTS PANEL LOCKS THE SAME BOX THE SAME WAY (hard rule #1).
# `lock` is a REASON, not a flag, so it cannot be disabled without one.
dfh = fn_flat("costingDefaultsHtml")
ok("lk" not in dfh and "num(ch, 'dedPct', 58, null, lph)" in dfh,
   "G4h the defaults box is live too, one concept one treatment")
# v12.102 - /!\ AND IT SAYS WHAT IT IS CHARGING. Jason: "i've set fees for
# amazon, but they don't show under the default deductions rollup." v12.101
# blanked this box and gave it no placeholder, so an itemised default reported
# its rate nowhere on the row.
# /!\ AND IT STILL SAYS WHAT A BLANK BOX WILL CHARGE. Jason, 2026-12-07:
# "i've set fees for amazon, but they don't show under the default deductions
# rollup." It is the WHOLE derived rate now, base and lines together.
ok("const ld = costingDedPct(ch);" in dfh,
   "G4h3 and the default's placeholder is the whole derived rate")
ok("ld.flat > 0 ? " in dfh,
   "G4h4 with a flat line in the stack reading as a GAP, not a rate")
ok("(lock ? ' disabled title=" in dfh and "((lock || ch[f] == null) ? '' : ch[f])" in dfh,
   "G4h2 and num can still not be disabled without a reason")
eq("G4b and no output cell renders it", rr.count("dedpct"), 0)
# v12.102 - two: the box's id, and the accessor that decides whether the
# figure is this route's own. One WRITER, which is what this protects.
eq("G4c and nothing else in the row writes the field", rr.count("'dedPct'"), 2)
eq("G4c2 and there is still exactly one writer of it",
   rr.count("costingChanEdit(") >= 1 and rr.count("numIn('dedPct'") == 1, True)
# /!\ AND costingRenderOut WRITES THE BOX'S PLACEHOLDER, NOT ITS VALUE, so a
# route on the standard cost-out SHOWS 11.00 while staying blank - which is
# what lets clearing it mean "go back" rather than "deduct nothing" (v12.84).
ok("del.placeholder = " in ro and "del.value" not in ro,
   "G4d the derived figure is the placeholder and never the value")
eq("G5  the caret is built once", rr.count("const caret = "), 1)
eq("G5b and is handed to numIn as the cell's trailing content, never into the input", rr.count("+ (extra || '') + '</td>'"), 1)
# /!\ AND THE COLUMN SITS WHERE THE SUBTRACTION HAPPENS. Jason asked twice what
# the deduction comes off; the column ORDER is the answer now - GM $/u, GM %,
# what comes off, what is left.
body = rr[rr.index("return '<tr>'"):]
for a, b in (("'gmpct'", "dedCell"), ("dedCell", "'contrib'")):
    ok(body.index(a) < body.index(b), "G6  %s comes before %s in the row" % (a, b))
ok(rrh.index("th('GM %'") < rrh.index("th('Fees &amp; deductions'")
   < rrh.index("th('Contribution $/u'"),
   "G6b and the header agrees, between the GM pair and the Contribution pair")

# ===========================================================================
print("\nH. The release says which release it is")
# ===========================================================================
md = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
want = re.search(r"current version \*\*(v\d+\.\d+)\*\*", md).group(1)
ok(want + " · " in s, "H1  the version chip agrees with CLAUDE.md (%s)" % want)
ok(("## " + want + " -") in md, "H1b and that version has an entry")

print("\n" + "-" * 70)
print("  %d passed, %d failed" % (passed, failed))
print("-" * 70)
sys.exit(1 if failed else 0)
