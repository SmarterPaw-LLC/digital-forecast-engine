#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.174 - the Fees-from cell counts overrides against the five it names.

- **Jason, 2026-12-21**, over a Feline Good catalog export whose Fees-from
  cell read `this route's own rates, 1 of 5 overridden`: *"what does this cell
  text mean? what is overridden?"*

Nothing was. Measured on his own saved config before touching anything:

    costing_terms   all five standard lines stored at 0, none overridden
    discount route  terms {line_1: {v:0.1, basis:'unit'}}, lines [Fulfill Out]
    shopify route   two own lines, Fullfillment $0.85 and Shipping $5.99

`costingChanDed(ch)` walks the WHOLE stack - the five standard lines PLUS the
route's own added ones - and counts `own` across all of it, while the sentence
divided that count by `COSTING_TERM_LINES.length`. So a line the route ADDED
read as an override of a line it is not one of, and `of 5` was a denominator
the numerator never came from. `costingChanStack`'s own comment says it:
*"an own-line route inherits nothing ... there is nothing for it to be an
override OF."*

/!\ AND THE FIX IS NOT A SECOND COUNT, IT IS THE ONE SPELLER. `costingDedPct`
already writes `, plus N named lines` for every other source; the terms branch
early-returned past it only because the base double-counted. Taking the own
lines out of the base lets that one clause cover all four sources - and
section F is the equality that says no figure moved: base(standard only) plus
`costingChanLineDed` (own only) IS the whole stack, to the cent, against the
pre-fix implementation lifted verbatim.

Second, smaller: `the standard cost-out above` was stale. v12.167 moved that
editor off card 3 into the channel defaults and re-pointed the route box's
tooltip, and left this origin pointing at a card it is no longer on.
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


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


sys.path.insert(0, SP)
from _costingcore import SPINE

CORE = SPINE

DOM = """
const VALS = {};
global.document = { getElementById: id => (id in VALS)
  ? { value: VALS[id], style: {}, innerHTML: '', title: '', removeAttribute() {}, options: [] }
  : null };
function setVals(o) { for (const k of Object.keys(VALS)) delete VALS[k]; Object.assign(VALS, o); }
function getCostingAllowanceDateRange() { return { from: '2026-01-01', to: '2026-12-21' }; }
function chewyAllowanceStack() { return null; }

// /!\\ JASON'S OWN SAVED SHAPE, read out of app_settings 2026-12-21: all five
// standard lines stored at 0, and the route carrying ONE added line.
function flatTerms() {
  const t = costingTerms();
  for (const k of Object.keys(t)) delete t[k];
  for (const l of COSTING_TERM_LINES) t[l.key] = { v: 0, basis: 'pct' };
}
function stdTerms() {
  const t = costingTerms();
  for (const k of Object.keys(t)) delete t[k];
  for (const l of COSTING_TERM_LINES) t[l.key] = { v: l.def, basis: 'pct' };
}
function route(over) {
  return Object.assign({ key: 'discount', label: 'Discount retailers' }, over || {});
}
const FULFILL = { lines: [{ key: 'line_1', label: 'Fulfill Out' }],
                  terms: { line_1: { v: 0.1, basis: 'unit' } } };
"""

print("\n" + "=" * 70)
print("  v12.174  the Fees-from cell counts overrides against the five it names")
print("=" * 70)

# ===========================================================================
print("\nA. The stale sentence is gone, and the live one names where the editor is")
# ===========================================================================
eq("A1  /!\\ no origin still points at a card the editor left in v12.167",
   js.count("the standard cost-out above"), 0)
eq("A2  and it names the panel that holds it",
   js.count("'the standard cost-out set in the channel defaults'"), 1)
# /!\ THE ROUTE BOX'S OWN TOOLTIP IS THE REFERENCE (hard rule #4). v12.167
# re-pointed it and this origin is converging on its words, not coining a
# second spelling of where the standard cost-out lives.
ok("Blank inherits the standard cost-out set in the channel defaults" in js,
   "A3  converging on the box tooltip v12.167 already fixed")
eq("A3b which is still there exactly once",
   js.count("Blank inherits the standard cost-out set in the channel defaults"), 1)

# ===========================================================================
print("\nB. One speller for the added lines, on every source")
# ===========================================================================
dedpct = fn_flat("costingDedPct")
dedbase = fn_flat("costingDedBase")
# /!\ THE EARLY RETURN IS WHAT MADE terms THE ONE SOURCE THAT NEVER NAMED ITS
# OWN LINES. It existed because the base double-counted; the base does not.
ok("costingDedSrcOf(ch) === 'terms'" not in dedpct,
   "B1  costingDedPct no longer skips the terms source")
ok("if (!L.n) return b;" in dedpct,
   "B1b it skips only a route with no added lines")
eq("B2  and still spells `plus N named lines` exactly once",
   dedpct.count("', plus ' + n"), 1)
eq("B2b with the one plural rule",
   dedpct.count("' named line' + (L.n === 1 ? '' : 's')"), 1)
# /!\ THE BASE IS THE FIVE. Counting the route's own lines against
# COSTING_TERM_LINES.length is the defect this release exists for.
ok("costingChanDed(ch, r => !r.mine)" in dedbase,
   "B3  the terms base weighs the five standard lines only")
eq("B3b and `of 5` still divides by the five it names",
   dedbase.count("COSTING_TERM_LINES.length + ' overridden'"), 1)
# v12.127's census, unmoved: two stacked sources, one summer.
ded = (fn_flat("costingDedSrcOf") + dedbase
       + fn_flat("costingChanLineDed") + dedpct)
eq("B4  /!\\ still TWO calls and one derivation (test_v1284 D2)",
   ded.count("costingChanDed("), 2)
eq("B4b and the terms branch still sums nothing itself",
   ded.count("costingTermsPct("), 0)

# ===========================================================================
print("\nC. /!\\ HIS OWN ROUTE: nothing is overridden, and the cell says so")
# ===========================================================================
C = run_node(os.path.join(SP, "_v12174_c.js"), DOM + CORE + r"""
const out = {};
flatTerms();
out.his = costingDedPct(route(FULFILL));
out.hisBase = costingDedBase(route(FULFILL));
out.src = costingDedSrcOf(route(FULFILL));
// the same route with no added line at all
out.bare = costingDedPct(route());
// two added lines, his Shopify shape
out.two = costingDedPct(route({
  lines: [{ key: 'line_1', label: 'Fullfillment' }, { key: 'line_2', label: 'Shipping' }],
  terms: { line_1: { v: 0.85, basis: 'unit' }, line_2: { v: 5.99, basis: 'unit' } } }));
console.log(JSON.stringify(out));
""")

eq("C1  it is on the standard cost-out", C["src"], "terms")
eq("C2  /!\\ and NOTHING reads as overridden", C["hisBase"]["origin"],
   "the standard cost-out set in the channel defaults")
eq("C2b the added line is named instead of counted", C["his"]["origin"],
   "the standard cost-out set in the channel defaults, plus 1 named line")
ok("overridden" not in C["his"]["origin"],
   "C2c /!\\ the word he asked about is gone from a route that overrides nothing",
   C["his"]["origin"])
near("C3  and it still charges the $0.10", C["his"]["flat"], 0.1)
near("C3b with no percentage behind it", C["his"]["pct"], 0)
eq("C4  a route with no added line names the standard alone", C["bare"]["origin"],
   "the standard cost-out set in the channel defaults")
eq("C5  two added lines pluralise", C["two"]["origin"],
   "the standard cost-out set in the channel defaults, plus 2 named lines")
near("C5b and both are charged", C["two"]["flat"], 6.84)

# ===========================================================================
print("\nD. A real override of one of the five still reads as one")
# ===========================================================================
D = run_node(os.path.join(SP, "_v12174_d.js"), DOM + CORE + r"""
const out = {};
stdTerms();
// one of the FIVE typed on this route
out.one = costingDedPct(route({ terms: { coop: { v: 7, basis: 'pct' } } }));
// /!\ A 0 TYPED ON PURPOSE IS AN OVERRIDE (v12.77's rule), so it counts.
out.zero = costingDedPct(route({ terms: { coop: { v: 0, basis: 'pct' } } }));
// two of the five
out.two = costingDedPct(route({ terms: { coop: { v: 7, basis: 'pct' },
                                         damages: { v: 2, basis: 'pct' } } }));
// /!\ AND BOTH HALVES AT ONCE - an override of one of the five AND an added
// line - which is the shape that proves the two counts never mix again.
out.both = costingDedPct(route({
  lines: [{ key: 'line_1', label: 'Fulfill Out' }],
  terms: { coop: { v: 7, basis: 'pct' }, line_1: { v: 0.1, basis: 'unit' } } }));
console.log(JSON.stringify(out));
""")

eq("D1  one of the five reads 1 of 5", D["one"]["origin"],
   "this route's own rates, 1 of 5 overridden")
near("D1b and the stack moves with it", D["one"]["pct"], 15)
eq("D2  a deliberate 0 is still an override", D["zero"]["origin"],
   "this route's own rates, 1 of 5 overridden")
near("D2b charging nothing for that line", D["zero"]["pct"], 8)
eq("D3  two of the five read 2 of 5", D["two"]["origin"],
   "this route's own rates, 2 of 5 overridden")
eq("D4  /!\\ an override AND an added line are counted apart", D["both"]["origin"],
   "this route's own rates, 1 of 5 overridden, plus 1 named line")
near("D4b with both charged", D["both"]["pct"], 15)
near("D4c and the added line in the flat half", D["both"]["flat"], 0.1)

# ===========================================================================
print("\nE. The other three sources are untouched")
# ===========================================================================
E = run_node(os.path.join(SP, "_v12174_e.js"), DOM + CORE + r"""
const out = {};
stdTerms();
out.own = costingDedPct(route({ dedPct: 15 }));
out.ownPlus = costingDedPct(route({ dedPct: 15,
  lines: [{ key: 'line_1', label: 'FBA fee' }],
  terms: { line_1: { v: 0.1, basis: 'unit' } } }));
out.none = costingDedPct(route({ basis: 'marketplace' }));
out.lines = costingDedPct(route({ basis: 'marketplace',
  lines: [{ key: 'line_1', label: 'Referral' }, { key: 'line_2', label: 'FBA' }],
  terms: { line_1: { v: 15, basis: 'pct' }, line_2: { v: 3.2, basis: 'unit' } } }));
console.log(JSON.stringify(out));
""")

eq("E1  a typed rate still names the row", E["own"]["origin"],
   "a rate typed on this row")
eq("E1b and its added lines still ride on top", E["ownPlus"]["origin"],
   "a rate typed on this row, plus 1 named line")
near("E1c without losing the typed rate", E["ownPlus"]["pct"], 15)
near("E1d or the line", E["ownPlus"]["flat"], 0.1)
eq("E2  a marketplace with no lines is still a gap", E["none"]["origin"],
   "no fee rate on this route yet")
ok(E["none"]["pct"] is None, "E2b and claims no rate", E["none"]["pct"])
eq("E3  lines alone still read as the route's own", E["lines"]["origin"],
   "2 named lines on this route")
near("E3b charging both", E["lines"]["pct"], 15)
near("E3c and the flat half", E["lines"]["flat"], 3.2)

# ===========================================================================
print("\nF. /!\\ AND NOT ONE FIGURE MOVED - the pre-fix code proves it")
# ===========================================================================
# The v12.173 pair, lifted verbatim as it was written before this release.
OLD = r"""
function OLD_costingDedPct(ch) {
  const b = OLD_costingDedBase(ch);
  if (!ch) return b;
  const L = costingChanLineDed(ch);
  if (!L.n || costingDedSrcOf(ch) === 'terms') return b;
  const n = L.n + ' named line' + (L.n === 1 ? '' : 's');
  if (b.pct == null) return { pct: L.pct, flat: L.flat, origin: n + ' on this route' };
  return { pct: b.pct + L.pct, flat: (b.flat || 0) + L.flat,
           origin: b.origin + ', plus ' + n };
}
function OLD_costingDedBase(ch) {
  if (!ch) return { pct: null, origin: '' };
  const src = costingDedSrcOf(ch);
  if (src === 'own') return { pct: Number(ch.dedPct), flat: 0, origin: 'x' };
  if (src === 'none') return { pct: null, flat: 0, origin: 'x' };
  if (src === 'terms') { const d = costingChanDed(ch); return { pct: d.pct, flat: d.flat, origin: 'x' }; }
  return { pct: COSTING_CHEWY_FLOOR_PCT, origin: 'x' };
}
"""

F = run_node(os.path.join(SP, "_v12174_f.js"), DOM + CORE + OLD + r"""
const out = { rows: [] };
const SHAPES = [
  ['his flat terms + 1 line', 'flat', FULFILL],
  ['bare', 'flat', {}],
  ['standard, no override', 'std', {}],
  ['standard + 1 line', 'std', FULFILL],
  ['one of five', 'std', { terms: { coop: { v: 7, basis: 'pct' } } }],
  ['a deliberate 0', 'std', { terms: { coop: { v: 0, basis: 'pct' } } }],
  ['both halves', 'std', { lines: [{ key: 'line_1', label: 'F' }],
     terms: { coop: { v: 7, basis: 'pct' }, line_1: { v: 0.1, basis: 'unit' } } }],
  ['a unit-basis override', 'std', { terms: { coop: { v: 0.05, basis: 'unit' } } }],
  ['an unrated added line', 'std', { lines: [{ key: 'line_1', label: 'F' }] }],
  ['typed rate', 'std', { dedPct: 15 }],
  ['typed rate + line', 'std', Object.assign({ dedPct: 15 }, FULFILL)],
  ['marketplace, no lines', 'std', { basis: 'marketplace' }],
  ['marketplace lines', 'std', { basis: 'marketplace',
     lines: [{ key: 'line_1', label: 'R' }], terms: { line_1: { v: 15, basis: 'pct' } } }],
];
const r4 = v => (v == null) ? null : Number(Number(v).toFixed(6));
for (const [name, terms, over] of SHAPES) {
  if (terms === 'flat') flatTerms(); else stdTerms();
  const now = costingDedPct(route(JSON.parse(JSON.stringify(over))));
  const was = OLD_costingDedPct(route(JSON.parse(JSON.stringify(over))));
  out.rows.push({ name: name,
                  nowPct: r4(now.pct), wasPct: r4(was.pct),
                  nowFlat: r4(now.flat), wasFlat: r4(was.flat) });
}
console.log(JSON.stringify(out));
""")

eq("F0  every shape driven", len(F["rows"]), 13)
for r in F["rows"]:
    eq("F  %-26s %% unchanged" % r["name"], r["nowPct"], r["wasPct"])
    eq("F  %-26s $ unchanged" % r["name"], r["nowFlat"], r["wasFlat"])

print("\n" + "-" * 70)
print("  %d passed, %d failed" % (passed, failed))
print("-" * 70)
sys.exit(1 if failed else 0)
