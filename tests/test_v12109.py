#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.109 - a product size can be a COUNT.

- **Jason, 2026-12-08:** *"on product size i need a count (ct) eg the
  silvervine pouch is a 24 ct"* - SP-0685, the product he is costing today.

/!\ `ct` AND `ea` ARE TWO MEASURES, NOT ONE SPELLED TWICE (rule 3a). `ea` is
the unit itself, which has no countable fill; `ct` is how many pieces are IN
the unit. They share an arithmetic - neither converts to a weight - and not a
meaning, which is what section A pins.

/!\ AND SECTION C IS WHY IT IS WORTH HAVING AT ALL: a `$/size` line on a 24
ct pouch is a rate per PIECE, exactly as it is a rate per ounce on an oz one.
Tolling at 8c a stick costs $1.92 a pouch, and the card could not say that
before today.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = os.path.dirname(os.path.abspath(__file__))
s = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()

NL = chr(10)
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
    return js[i:js.index(NL + "}", i) + 2]


def const_block(name, close):
    i = js.index("const " + name + " = ")
    return js[i:js.index(NL + close, i) + len(close) + 1]


def one_line(name):
    return re.search(r"^const " + name + r"\s*=\s*[^\n]*;$", js, re.M).group(0)


def run_node(path, body):
    p = os.path.join(SP, path)
    io.open(p, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", p], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + p)
    return json.loads(r.stdout.strip().splitlines()[-1])


import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _costingcore import COGSLN_ALONE

CORE = NL.join([
    const_block("COSTING_LINE_BASES", "};"),
    const_block("COSTING_UOM", "};"),
    one_line("COSTING_SIZE_UOM_DEFAULT"),
    one_line("COSTING_RUN_UOM_DEFAULT"),
    const_block("COSTING_LINE_SEED", "];"),
    "let _costingLines = null; let _costingLineVals = null; let _costingLineOn = null;",
    fn_flat("costingUomList"), fn_flat("costingLineCatalog"), fn_flat("costingLineOnSet"), fn_flat("costingLines"), fn_flat("costingNum"),
    fn_flat("costingSelVal"), fn_flat("costingLineRate"), fn_flat("costingGrams"),
    # v12.160 - costingLandedCalc reads the established landed cost now, so
    # the reader, its declaration and the row builder come with it
    # (RULES.md #24). SHIPPED, in one block beside the resolver it calls.
    COGSLN_ALONE,
    fn_flat("costingRunUnits"), fn_flat("costingAltLabel"), fn_flat("costingLandedCalc"),
    """
const VALS = {};
global.document = { getElementById: id => (id in VALS)
  ? { value: String(VALS[id]), style: {}, dataset: {}, title: '', innerHTML: '' }
  : null };
function setVals(o) { for (const k of Object.keys(VALS)) delete VALS[k]; Object.assign(VALS, o); }
""",
])

# ══════════════════════════════════════════════════════════════════════
print("\nA. ct is declared, and it is not ea")
# ══════════════════════════════════════════════════════════════════════
A = run_node("_v12109_a.js", CORE + """
const out = {};
out.list = costingUomList();
out.labels = out.list.map(k => COSTING_UOM[k].label);
out.weightless = out.list.filter(k => COSTING_UOM[k].g == null);
out.ctG = COSTING_UOM.ct.g;
out.selOk = (() => { setVals({ 'u': 'ct' }); return costingSelVal('u', 'oz'); })();
out.selJunk = (() => { setVals({ 'u': 'sticks' }); return costingSelVal('u', 'oz'); })();
out.grams = costingGrams(24, 'ct');
out.gramsOz = costingGrams(2.25, 'oz');
console.log(JSON.stringify(out));
""")

ok("ct" in A["list"], "A1  ct is on the list the selects are built from")
eq("A1b and the list is six units", len(A["list"]), 6)
# /!\ ONE LABEL, ONE MEASURE (rule 3a). ea and ct are both counts and are not
# the same count, so they may never render as the same word.
eq("A2  every unit's label is distinct", len(set(A["labels"])), 6)
ok("ct" in A["labels"] and "ea" in A["labels"], "A2b and both counts are offered")
eq("A3  a count has no weight", A["ctG"], None)
eq("A3b which is the pair ea belongs to", sorted(A["weightless"]), ["ct", "ea"])
eq("A4  costingGrams refuses to weigh a count", A["grams"], None)
near("A4b while an ounce still weighs", A["gramsOz"], 63.786)
eq("A5  the selects accept it", A["selOk"], "ct")
eq("A5b and still refuse a unit that is not declared", A["selJunk"], "oz")

# ══════════════════════════════════════════════════════════════════════
print("\nB. What one run makes, in pieces")
# ══════════════════════════════════════════════════════════════════════
B = run_node("_v12109_b.js", CORE + """
const run = (q, ru, sz, su) => {
  setVals({ 'cst-run': q, 'cst-size': sz, 'cst-run-uom': ru, 'cst-size-uom': su });
  return costingRunUnits();
};
const out = {
  // 24,000 sticks quoted against a 24 ct pouch is 1,000 pouches
  ctCt:  run(24000, 'ct', 24, 'ct'),
  // /!\\ AND A WEIGHT AGAINST A COUNT IS A GAP, not a guess (RULES.md #11)
  lbCt:  run(4000, 'lb', 24, 'ct'),
  eaCt:  run(4000, 'ea', 24, 'ct'),
  ctOz:  run(4000, 'ct', 2.25, 'oz'),
  // the workbook's own pairing is untouched
  lbOz:  run(4000, 'lb', 2.25, 'oz'),
  lbOz2: run(10000, 'lb', 2.25, 'oz'),
};
console.log(JSON.stringify(out));
""")

near("B1  24,000 ct against a 24 ct pouch makes 1,000", B["ctCt"], 1000)
eq("B2  /!\\ pounds against a count is a GAP", B["lbCt"], None)
eq("B2b and so is each against a count", B["eaCt"], None)
eq("B2c and a count against a weight", B["ctOz"], None)
# /!\ THE WORKBOOK'S OWN FIGURES MAY NOT MOVE (v12.79 B, rows 72-73).
near("B3  Loving Pets' 4,000 lb run still makes 28,444 bags", B["lbOz"], 28444, 1)
near("B3b and KC Treats' 10,000 lb run 71,111", B["lbOz2"], 71111, 1)

# ══════════════════════════════════════════════════════════════════════
print("\nC. A $/size line on a ct product is a rate per PIECE")
# ══════════════════════════════════════════════════════════════════════
C = run_node("_v12109_c.js", CORE + """
// one $/unit line and one $/size line, which is the cat-treat shape
_costingLines = [{ key: 'fob', label: 'FOB cost', basis: 'unit' },
                 { key: 'tolling', label: 'Tolling', basis: 'size' }];
const calc = (sz, su) => {
  setVals({ 'cst-size': sz, 'cst-size-uom': su, 'cst-cl-fob': '1.00',
            'cst-cl-tolling': '0.08' });
  const r = costingLandedCalc();
  return { fg: r.fg, size: r.size, uom: r.sizeUom, gaps: r.gaps,
           tolling: (r.lines.find(l => l.key === 'tolling') || {}).v };
};
const out = { ct: calc(24, 'ct'), oz: calc(2.25, 'oz'), none: calc('', 'ct') };
console.log(JSON.stringify(out));
""")

near("C1  tolling at 8c a stick costs $1.92 on a 24 ct pouch", C["ct"]["tolling"], 1.92)
near("C1b so the FG is $2.92", C["ct"]["fg"], 2.92)
eq("C1c and the size carries the unit it was entered in", C["ct"]["uom"], "ct")
eq("C1d with no gap", C["ct"]["gaps"], [])
# /!\ THE oz PATH IS UNCHANGED, which is the check that this release added a
# unit rather than moving one.
near("C2  the same line on a 2.25 oz bag still costs $0.18", C["oz"]["tolling"], 0.18)
near("C2b and the FG is $1.18", C["oz"]["fg"], 1.18)
# /!\ A $/size LINE WITH NO SIZE NAMES THE SIZE, NOT THE LINE (v12.79).
ok(C["none"]["gaps"], "C3  a ct line with no size entered is still a gap",
   C["none"]["gaps"])

# ══════════════════════════════════════════════════════════════════════
print("\nD. The chip and the handoff name the same release")
# ══════════════════════════════════════════════════════════════════════
chip = re.search(r"v(\d+)\.(\d+)\s*" + re.escape(MDOT) + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "D1  the version chip carries a real middot in markup")
dm = re.search(r"current version \*\*v(\d+)\.(\d+)\*\*", doc)
ok(chip and dm and chip.group(1, 2) == dm.group(1, 2),
   "D1b the chip and CLAUDE.md name the SAME release",
   str((chip.group(0) if chip else None, dm.group(0) if dm else None)))
ok("## v12.109" in doc, "D1c and this release has an entry")
# one registry of units, read by the selects and the resolver alike
eq("D2  one unit registry", js.count("const COSTING_UOM = "), 1)
eq("D2b one list builder", js.count("function costingUomList("), 1)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
