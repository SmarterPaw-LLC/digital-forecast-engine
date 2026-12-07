#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.84 - a route carries its OWN rates, and a saved basis survives a reload.

/!\ SECTION A IS THE DEFECT, NOT THE FEATURE. The settings loader read every
saved rate with `Number(tm[t.key])`, and v12.81 writes `{v, basis}` - so the
object became NaN and the line fell back to the SEEDED DEFAULT. A line switched
to $/unit came back as a percentage at a rate nobody typed. A1 reproduces the
pre-v12.84 read beside the shipped one and requires them to differ on exactly
that shape and to agree on every other.

/!\ AND SECTION C IS THE PROMISE THE RELEASE RESTS ON: a route with no
override deducts what it always deducted, to the last decimal.
"""
import io, json, os, re, subprocess, sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = os.path.join(ROOT, "tests")
NL = chr(10)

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


def near(label, got, want, tol=1e-9):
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
    path = os.path.join(SP, "_v1284_%s.js" % stem)
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


CORE = NL.join([
    fn_flat("esc2"),
    re.search(r"const COSTING_TERM_BASES = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_TERM_BASIS_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_TERM_LINES = \[[\s\S]*?\n\];", js).group(0),
    re.search(r"const COSTING_TARGET_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_CHANNEL_SEED = \[[\s\S]*?\n\];", js).group(0),
    "let _costingChannels = null; let _costingTerms = null;",
    "let _costingLastRows = []; let _costingChanOpen = null;",
    "function costingSaveSoon() {} function costingRenderOut() {}",
    "function costingRenderRows() {}",
    fn_flat("costingNum"),
    re.search(r"const COSTING_DED_SRC = \{[\s\S]*?\n\};", js).group(0),
    fn_flat("costingDedSrcOk"), fn_flat("costingChanLines"),
    fn_flat("costingChanClone"),
    fn_flat("costingChanPrice"),
    fn_flat("costingChannels"),
    fn_flat("costingTerms"),
    fn_flat("costingTermVal"),
    fn_flat("costingTermBasis"),
    fn_flat("costingTermsFlat"),
    fn_flat("costingTermsPct"),
    fn_flat("costingChanStack"),
    fn_flat("costingChanDed"),
    "let _costingDefaults = null;",
    fn_flat("costingDefaults"),
    "function costingDefSaveSoon() {}",
    "function renderCostingDefaults() {}",
    fn_flat("costingChanScopeSet"),
    fn_flat("costingChanScopeAfter"),
    fn_flat("costingChanTermCell"),
    fn_flat("costingChanTermsClear"),
    fn_flat("costingChanTermsToggle"),
])

DOM = r"""
const EL = {};
function mk() {
  return { _v: '', dataset: {}, style: {}, title: '', innerHTML: '',
    get value() { return this._v; },
    set value(x) { this._v = (x === null || x === undefined) ? '' : String(x); } };
}
global.document = { getElementById: id => (EL[id] || (/^cst-/.test(id) ? (EL[id] = mk()) : null)) };
// the five standard rates, as they ship: 2 / 1 / 3 / 1 / 4 percent
function standard() {
  COSTING_TERM_LINES.forEach((l, i) => {
    document.getElementById('cst-term-' + l.key).value = [2, 1, 3, 1, 4][i];
  });
  _costingTerms = {};
  COSTING_TERM_LINES.forEach((l, i) => { _costingTerms[l.key] = [2, 1, 3, 1, 4][i]; });
}
"""

# ══════════════════════════════════════════════════════════════════════
print("A. A saved basis survives a reload")
# ══════════════════════════════════════════════════════════════════════
LOADER = re.search(r"COSTING_TERM_LINES\.forEach\(t => \{\s*//[\s\S]*?\n      \}\);", js)
ok(LOADER is not None, "A0  the loader branch is found")

A = run_node("loader", CORE + DOM + r"""
const out = {};
// /!\ THE PRE-v12.84 READ, REPRODUCED AS IT WAS WRITTEN.
function oldLoad(tm) {
  const o = {};
  COSTING_TERM_LINES.forEach(t => {
    const v = Number(tm[t.key]);
    o[t.key] = isFinite(v) ? v : t.def;
  });
  return o;
}
function newLoad(tm) {
  const o = {};
  COSTING_TERM_LINES.forEach(t => {
""" + (LOADER.group(0).split("forEach(t => {", 1)[1].rsplit("});", 1)[0]
       .replace("_costingTerms[t.key]", "o[t.key]")) + r"""
  });
  return o;
}
// a set saved by v12.81 with co-op switched to five cents a unit
const saved = { cash_discount: 2, damages: 1, coop: { v: 0.05, basis: 'unit' },
                oh_handling: 1, freight_out: 4 };
out.old = oldLoad(saved).coop;
out.neu = newLoad(saved).coop;

// and the totals that come of each, over the SAME stack
function totals(store) {
  _costingTerms = store;
  COSTING_TERM_LINES.forEach(l => {
    const v = costingTermVal(l.key);
    document.getElementById('cst-term-' + l.key).value = (v == null) ? '' : v;
  });
  return { pct: costingTermsPct(), flat: Number(costingTermsFlat().toFixed(4)) };
}
out.oldTot = totals(oldLoad(saved));
out.newTot = totals(newLoad(saved));

// a pre-v12.81 set is plain numbers and must read exactly as it always did
const plain = { cash_discount: 2, damages: 1, coop: 3, oh_handling: 1, freight_out: 4 };
out.plainOld = oldLoad(plain);
out.plainNew = newLoad(plain);
// and junk still falls back to the seed
out.junkNew = newLoad({ coop: 'abc' }).coop;
out.junkBasis = newLoad({ coop: { v: 0.05, basis: 'nonsense' } }).coop;
console.log(JSON.stringify(out));
""")

# /!\ THE SEEDED DEFAULT FOR co-op IS 3. The old read did not blank the line -
# it replaced the figure with one nobody typed, which is the worse failure.
eq("A1  the old read threw the basis away", A["old"], 3)
eq("A1b and the shipped one keeps it", A["neu"], {"v": 0.05, "basis": "unit"})
eq("A2  so the old totals charged 3% of price", A["oldTot"], {"pct": 11, "flat": 0})
eq("A2b and the shipped ones charge 5 cents", A["newTot"], {"pct": 8, "flat": 0.05})
eq("A3  a pre-v12.81 set is UNCHANGED", A["plainNew"], A["plainOld"])
eq("A3b and is still plain numbers",
   A["plainNew"], {"cash_discount": 2, "damages": 1, "coop": 3,
                   "oh_handling": 1, "freight_out": 4})
eq("A4  junk still falls back to the seed", A["junkNew"], 3)
eq("A4b and so does an unknown basis", A["junkBasis"], {"v": 0.05, "basis": "pct"})

# ══════════════════════════════════════════════════════════════════════
print("\nB. A route's own rates")
# ══════════════════════════════════════════════════════════════════════
B = run_node("own", CORE + DOM + r"""
const out = {};
standard();
const ch = costingChannels().find(c => c.key === 'pet_specialty');
const other = costingChannels().find(c => c.key === 'discount');
out.base = costingChanDed(ch);

// five cents a unit for co-op on THIS route only
costingChanTermCell('live', 'pet_specialty', 'coop', 'unit', '0.05');
out.own = costingChanDed(ch);
out.neighbour = costingChanDed(other);
out.stored = JSON.parse(JSON.stringify(ch.terms));

// /!\ A BLANK INHERITS AND A 0 IS DELIBERATE, and the two must never collapse.
costingChanTermCell('live', 'pet_specialty', 'damages', 'pct', '0');
out.zero = costingChanDed(ch);
out.zeroRow = costingChanStack(ch).find(r => r.key === 'damages');
costingChanTermCell('live', 'pet_specialty', 'damages', 'pct', '');
out.blank = costingChanDed(ch);
out.blankRow = costingChanStack(ch).find(r => r.key === 'damages');

// clearing drops the set rather than leaving an empty object behind
costingChanTermsClear('live', 'pet_specialty');
out.cleared = costingChanDed(ch);
out.termsGone = (ch.terms === undefined);

// a junk basis writes nothing at all
costingChanTermCell('live', 'pet_specialty', 'coop', 'nonsense', '9');
out.afterJunk = (ch.terms === undefined);
// and so does a channel that is not in the set
costingChanTermCell('live', 'nope', 'coop', 'unit', '9');
out.ghost = costingChannels().some(c => c.key === 'nope');
console.log(JSON.stringify(out));
""")

eq("B1  with no override the stack is the standard", B["base"], {"pct": 11, "flat": 0, "own": 0})
eq("B2  an override moves this route", B["own"], {"pct": 8, "flat": 0.05, "own": 1})
eq("B2b and NOT its neighbour", B["neighbour"], {"pct": 11, "flat": 0, "own": 0})
eq("B2c the override carries rate AND basis",
   B["stored"], {"coop": {"v": 0.05, "basis": "unit"}})
# /!\ 0 IS A DELIBERATE "no such charge" AND BLANK IS INHERIT (v12.77's rule).
eq("B3  a 0 drops damages' 1%", B["zero"]["pct"], 7)
eq("B3b and it counts as this route's own", B["zeroRow"]["own"], True)
eq("B4  blank puts the standard back", B["blank"]["pct"], 8)
eq("B4b and the line is inherited again", B["blankRow"]["own"], False)
near("B4c carrying the standard's rate", B["blankRow"]["v"], 1)
eq("B5  clearing restores the standard", B["cleared"], {"pct": 11, "flat": 0, "own": 0})
eq("B5b and leaves no empty object", B["termsGone"], True)
eq("B6  a junk basis writes nothing", B["afterJunk"], True)
eq("B6b and an unknown channel invents none", B["ghost"], False)

# ══════════════════════════════════════════════════════════════════════
print("\nC. And an un-overridden route deducts EXACTLY what it always did")
# ══════════════════════════════════════════════════════════════════════
C = run_node("same", CORE + DOM + r"""
const out = {};
standard();
// the five lines over a mixed stack, the way v12.83 allows them
_costingTerms.coop = { v: 0.07, basis: 'unit' };
document.getElementById('cst-term-coop').value = 0.07;
out.pct = costingTermsPct();
out.flat = Number(costingTermsFlat().toFixed(4));
const d = costingChanDed(costingChannels().find(c => c.key === 'two_step'));
out.chanPct = d.pct; out.chanFlat = Number(d.flat.toFixed(4)); out.own = d.own;
console.log(JSON.stringify(out));
""")

# /!\ THIS IS THE WHOLE PROMISE OF THE RELEASE, AS AN EQUALITY.
eq("C1  the route's % IS costingTermsPct", C["chanPct"], C["pct"])
eq("C1b the route's flat IS costingTermsFlat", C["chanFlat"], C["flat"])
eq("C1c and nothing reads as overridden", C["own"], 0)
eq("C2  over a mixed stack", [C["pct"], C["flat"]], [8, 0.07])

# ══════════════════════════════════════════════════════════════════════
print("\nD. Census")
# ══════════════════════════════════════════════════════════════════════
eq("D1  one merged stack", js.count("function costingChanStack("), 1)
eq("D1b one deduction", js.count("function costingChanDed("), 1)
ded = fn_flat("costingDedSrcOf") + fn_flat("costingDedPct")
# /!\ TWO CALLS, ONE DERIVATION. v12.93 added a second stacked source - a
# route's OWN cost-out lines - and it sums the stack the same way the standard
# one does, through this helper. What D2b forbids is costingDedPct doing the
# arithmetic itself, which is what would let the two sources disagree.
eq("D2  both stacked sources go through it", ded.count("costingChanDed("), 2)
# /!\ THE TERMS BRANCH MUST NOT ALSO SPELL THE TOTALS ITSELF, or a route with
# no override and a route with one would answer from two different sums.
eq("D2b and no longer sums the stack itself", ded.count("costingTermsPct("), 0)

rows = fn_flat("costingRenderRows")
# v12.96 - /!\ THE CARET SITS BESIDE THE BOX, NOT INSIDE IT. The cell is one
# editable rate now and costingRenderOut writes that id's PLACEHOLDER on every
# keystroke; a control inside the input would be unreachable, and the earlier
# output span it replaced would have been erased outright - the v12.79
# two-renders trap, one table over.
ok('''id="cst-in-' + ch.key + '-' + field''' in rows,
   "D3  every rate box on the row carries its own id")
ok("+ (extra || '') + '</td>'" in rows,
   "D3d the caret is appended outside the input, never inside it")
ok("costingChanTermsToggle(" in rows, "D3b and the caret toggles the row")

html = fn_flat("costingChanTermsHtml")
eq("D4  the editor commits on change, never on input", html.count("oninput="), 0)
ok("placeholder=" in html, "D4b the standard shows through as a placeholder")
ok("costingChanStack(ch)" in html, "D4c off the same merged stack")

chip = re.search(r"v(\d+\.\d+) " + chr(0x00B7) + r" (\d{4}-\d{2}-\d{2})", s)
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
eq("D5  the chip and CLAUDE.md agree",
   chip.group(1) if chip else None, docv.group(1) if docv else None)
ok("## v12.84 -" in doc, "D5b and this release has an entry")

print("\n%d passed, %d failed" % (passed, failed))
for stem in ("loader", "own", "same"):
    try: os.remove(os.path.join(SP, "_v1284_%s.js" % stem))
    except OSError: pass
sys.exit(1 if failed else 0)
