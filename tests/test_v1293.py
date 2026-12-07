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


REGS = "\n".join([
    re.search(r"const COSTING_TARGET_DEFAULT = \d+;", js).group(0),
    const_block("COSTING_TERM_LINES", "];"),
    const_block("COSTING_BASES", "};"),
    const_block("COSTING_DED_SRC", "};"),
    const_block("COSTING_CHANNEL_SEED", "];"),
    const_block("COSTING_COST_LABELS", "};"),
])

CORE = "\n".join([
    REGS,
    "let _costingChannels = null; let _costingTerms = null; let _costingDefaults = null;",
    fn_flat("costingDedSrcOk"), fn_flat("costingChanLines"), fn_flat("costingChanClone"),
    fn_flat("costingChanPrice"),
    fn_flat("costingChannels"), fn_flat("costingDefaults"), fn_flat("costingTerms"),
    fn_flat("costingNum"),
    const_block("COSTING_TERM_BASES", "};"),
    re.search(r"const COSTING_TERM_BASIS_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    fn_flat("costingTermVal"), fn_flat("costingTermBasis"),
    fn_flat("costingTermsFlat"), fn_flat("costingTermsPct"),
    fn_flat("costingChanStack"), fn_flat("costingChanDed"), fn_flat("costingDedPct"),
    fn_flat("costingCostFor"),
    "global.allProducts = global.allProducts || [];",
    fn_flat("prodIsParent"), fn_flat("productPickerLabel"), fn_flat("productPickerIndex"),
    fn_flat("productPickerResolve"), fn_flat("costingProductList"),
    fn_flat("costingProductSel"), fn_flat("costingInputs"),
    fn_flat("costingTargetFor"), fn_flat("costingRowCalc"),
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
eq("A2c costingDedSrcOk is the one validator, and both loaders call it",
   js.count("costingDedSrcOk("), 3)
eq("A2d and it is declared once", js.count("function costingDedSrcOk("), 1)
# the defaults picker is built FROM the registry, so it can never offer three
eq("A3  the defaults dropdown is built from the registry",
   js.count("Object.keys(COSTING_DED_SRC).map("), 2)

# --- the label he asked about ------------------------------------------------
ok("th('Deduct from')" not in js and "'Deduct from'" not in js,
   "A4  /!\\ the `Deduct from` HEADER IS GONE")
# v12.95 - `Deduct % from [its own rate]` still parsed as "deduct the % FROM
# its own rate". The label names the thing it picks, and every option reads as
# a source after it.
eq("A4b and the column names what it asks for", js.count("th('Deduct % source'"), 1)
ok("'Deduct % from'" not in js and "Deduct % from</span>" not in js,
   "A4e and the preposition form is gone from both surfaces")
# /!\ THE ONE SURVIVOR IS THIS RELEASE'S OWN COMMENT, which names the header it
# replaced. A label is quoted; a comment is not.
eq("A4c the only occurrence left is a source comment", js.count("Deduct from"), 1)
ok("the old `Deduct from` header was asking badly" in js,
   "A4d and it is that comment")
ok("deducted before margin" not in js,
   "A5  /!\\ AND THE `Deduct %` TOOLTIP NO LONGER SAYS `before margin`")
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
const amz = chan('amazon', { dedSrc: 'lines',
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
eq("B4  the cell says where the rate came from",
   B["lines"]["origin"], "this route's own cost-out, 2 lines")
eq("B4b and the typed one still says its own", B["typed"]["origin"], "typed on this row")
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
out.none   = grab(costingRowCalc(chan('amazon', { dedSrc: 'lines', lines: [] }), inp));
out.absent = grab(costingRowCalc(chan('shopify', { dedSrc: 'lines' }), inp));
out.junk   = grab(costingRowCalc(chan('shopify', { dedSrc: 'lines',
                                   lines: [null, 3, { label: 'no key' }] }), inp));
// one real line with NO rate typed is not the same thing: the line exists.
out.unrated = grab(costingRowCalc(chan('amazon', { dedSrc: 'lines',
  lines: [{ key: 'line_1', label: 'Referral fee' }], terms: {} }), inp));
console.log(JSON.stringify(out));
""")

for k, lbl in (("none", "an empty list"), ("absent", "no `lines` key at all"),
               ("junk", "a list of unusable entries")):
    ok(C[k]["ded"] is None, "C1  %s gaps the deduction rather than reading 0" % lbl)
    ok("deduction %" in C[k]["gaps"], "C1b %s puts it on the row's gap list" % lbl)
    ok(C[k]["gm"] is None and C[k]["gmPct"] is None
       and C[k]["contrib"] is None and C[k]["contribPct"] is None,
       "C1c %s leaves all FOUR margin fields null" % lbl)
    ok(C[k]["maxCost"] is None, "C1d and no Max cost is quoted off it")
eq("C2  and the gap names itself",
   C["none"]["origin"], "no cost-out lines on this route yet")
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
  { terms: {}, lines: [{ key: 'line_1', label: 'Stray' }] }, // a LEFTOVER list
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
# /!\ CASE 7 IS THE PREDICATE. A route back on the standard with a leftover
# `lines` array must read the STANDARD - the heading and the stack cannot
# disagree, because dedSrc is what decides both.
ok(D["same"][6], "D3  /!\\ a leftover `lines` array on a `terms` route changes nothing")
stk = fn_flat("costingChanStack")
eq("D3b costingChanLines is the one predicate, and the stack asks it",
   stk.count("costingChanLines(ch)"), 1)
ok("ch.dedSrc !== 'lines'" in fn_flat("costingChanLines"),
   "D3c and that predicate reads dedSrc, not the array")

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
eq("E5b all seven of them", js.count(".map(costingChanClone)"), 7)
eq("E5c and the only shallow copy left is inside the cloner itself",
   js.count("Object.assign({}, c)"), 1)
ok("const seed = costingChanClone(defs[mine]);" in js,
   "E5d the restore path deep-copies the default it restores from")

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
eq("G1  the channel table declares its column count once",
   js.count("const COSTING_CHAN_COLS = 14;"), 1)
eq("G1b and the defaults panel its own", js.count("const COSTING_DEF_COLS  = 8;"), 1)
# /!\ ANCHORED INSIDE costingRenderRows, because the Unit cost card one panel
# up builds its header the same way and would be counted instead.
rrh = fn_flat("costingRenderRows")
rrh = rrh[rrh.index("head.innerHTML = '<tr>'"):]
rrh = rrh[:rrh.index("</tr>';")]
eq("G2  /!\\ the header really has that many cells", rrh.count("+ th("), 14)
dfl = fn_flat("costingDefaultsHtml")
eq("G2b and so does the defaults header", dfl.count("+ th("), 8)
# /!\ SCOPED TO THE PANEL. Six other tables in the app legitimately span 12.
ok('colspan="12"' not in fn_flat("costingChanTermsHtml"),
   "G3  /!\\ v12.92's STALE colspan=12 IS GONE - the table grew to 14 and it had not")
ok("colspan=\"' + (sc === 'def' ? COSTING_DEF_COLS : COSTING_CHAN_COLS) + '\"" in js,
   "G3b the panel spans whichever table it is in")
# /!\ THE FIGURE IS A SPAN INSIDE THE CELL, NEVER THE CELL. costingRenderOut
# writes that id's innerHTML on every keystroke, so a caret put in the <td>
# would be erased the first time a rate moved (the v12.79 trap).
rr = fn_flat("costingRenderRows")
eq("G4  the deduct figure is addressed as a span",
   rr.count("<span id=\"cst-out-' + ch.key + '-dedpct\"></span>"), 1)
eq("G4b and no source renders it as the cell itself", rr.count("out(ch.key, 'dedpct')"), 0)
eq("G5  the caret is built once and used on every source", rr.count("const caret = "), 1)
eq("G5b every row carries it", rr.count("+ caret"), 2)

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
