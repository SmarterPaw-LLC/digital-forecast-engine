#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.112 - cost lines reorder, and a named line is kept to pick again.

- **Jason, 2026-12-08:** *"also i should be able to rearrange these"*
- **Jason, 2026-12-08:** *"also, when i add a line, it should be saved to a
  library that i can quick select from"*

/!\ SECTION B IS WHY REORDERING IS SAFE AT ALL: `costingLandedCalc` sums the
unit and size lines in ONE pass and charges every percentage line in a SECOND,
so the order of the list is presentation and never arithmetic. B3 moves a row
and requires the FG cost not to move with it - which is the assertion that
would fail if anyone ever folded those two passes together.

/!\ AND SECTION C IS THE LIBRARY'S ONE RULE: it keeps a NAME and the basis it
was last charged on, never a rate. What a supplier charges is not this file's
to remember on a product it was not quoted for (RULES.md #11).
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
        print("  FAIL  %s%s" % (label, ("  got: %s" % str(extra)) if extra is not None else ""))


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


import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# v12.117 - /!\ ONE LIFT, NOT A SECOND COPY (RULES.md #24). The line
# commit's stand-in is declared once, in _costingcore.py.
from _costingcore import LINES, COGSLN_ALONE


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


CORE = NL.join([
    const_block("COSTING_LINE_BASES", "};"),
    const_block("COSTING_UOM", "};"),
    one_line("COSTING_SIZE_UOM_DEFAULT"),
    one_line("COSTING_RUN_UOM_DEFAULT"),
    one_line("COSTING_LINE_LIB_MAX"),
    one_line("COSTING_LINE_LIB_CHIPS"),
    const_block("COSTING_LINE_SEED", "];"),
    "let _costingLines = null; let _costingLineVals = null;",
    "function costingSaveSoon() {} function costingRenderLines() {}",
    # v12.117 - a structural line edit commits through costingLinesWrite now.
    # The stand-in is _costingcore.LINES; test_v12117 drives the real one.
    LINES,
    # v12.160 - costingLandedCalc reads the established landed cost now
    # (RULES.md #24). SHIPPED, with the resolver it calls.
    COGSLN_ALONE,
    "function costingLandedApply() {} function costingRenderOut() {}",
    "function costingLineAddRender() {} function costingLineFill() {}",
    fn_flat("costingUomList"), fn_flat("costingLines"), fn_flat("costingNum"),
    fn_flat("costingSelVal"), fn_flat("costingLineRate"), fn_flat("costingGrams"),
    fn_flat("costingRunUnits"), fn_flat("costingAltLabel"), fn_flat("costingLandedCalc"),
    fn_flat("costingLineLib"), fn_flat("costingLineLibAdd"),
    fn_flat("costingLineLibForget"), fn_flat("costingLineMove"),
    fn_flat("costingLineKey"), fn_flat("costingLinePush"),
    fn_flat("costingLineSetLabel"), fn_flat("costingLineSetBasis"),
    """
let _costingLineLib = null;
const VALS = {};
global.document = { getElementById: id => (id in VALS)
  ? { value: String(VALS[id]), style: {}, dataset: {}, title: '', innerHTML: '' }
  : null };
function setVals(o) { for (const k of Object.keys(VALS)) delete VALS[k]; Object.assign(VALS, o); }
function labels() { return costingLines().map(l => l.label); }
""",
])

# ══════════════════════════════════════════════════════════════════════
print("\nA. the list can be rearranged, and the ends are dead ends")
# ══════════════════════════════════════════════════════════════════════
A = run_node("_v12112_a.js", CORE + """
const out = {};
out.start = labels();
const k = costingLines().map(l => l.key);
costingLineMove(k[1], -1); out.up = labels();
costingLineMove(k[1], 1);  out.back = labels();
costingLineMove(k[0], -1); out.offTop = labels();
costingLineMove(k[k.length - 1], 1); out.offEnd = labels();
costingLineMove('no-such-line', 1); out.unknown = labels();
// a move is one state change and the list keeps every line
costingLineMove(k[0], 1); costingLineMove(k[0], 1);
out.walked = labels();
out.count = costingLines().length;
console.log(JSON.stringify(out));
""")

eq("A1  the seed order", A["start"], ["FOB cost", "Inbound freight", "Import duty"])
eq("A2  up swaps with the line above", A["up"],
   ["Inbound freight", "FOB cost", "Import duty"])
eq("A2b and down puts it back", A["back"], A["start"])
# /!\ A CONTROL AT THE END IS A NO-OP, NOT A WRAP. Wrapping would move a line
# the length of the list on a click meant to nudge it one row.
eq("A3  up from the top does nothing", A["offTop"], A["start"])
eq("A3b down from the bottom does nothing", A["offEnd"], A["start"])
eq("A3c and an unknown key does nothing", A["unknown"], A["start"])
eq("A4  a line can be walked to the end", A["walked"],
   ["Inbound freight", "Import duty", "FOB cost"])
eq("A4b without losing one", A["count"], 3)

# ══════════════════════════════════════════════════════════════════════
print("\nB. the order is presentation. The arithmetic does not move.")
# ══════════════════════════════════════════════════════════════════════
B = run_node("_v12112_b.js", CORE + """
const out = {};
// a percentage line LAST and a percentage line FIRST must cost the same,
// because costingLandedCalc charges the goods in one pass and the pcts in
// another - the order of the rows is not the order of the sum.
_costingLines = [
  { key: 'fob', label: 'FOB', basis: 'unit', shared: false },
  { key: 'toll', label: 'Tolling', basis: 'size', shared: false },
  { key: 'duty', label: 'Duty', basis: 'pct' },
];
setVals({ 'cst-size': 2.25, 'cst-upc': 50, 'cst-cl-fob': 0.55, 'cst-cl-toll': 0.08,
          'cst-cl-duty': 7 });
out.fg0 = costingLandedCalc().fg;
out.order0 = costingLandedCalc().lines.map(o => o.label);
costingLineMove('duty', -1); costingLineMove('duty', -1);
out.order1 = costingLandedCalc().lines.map(o => o.label);
out.fg1 = costingLandedCalc().fg;
costingLineMove('fob', 1);
out.fg2 = costingLandedCalc().fg;
out.goods = costingLandedCalc().goods;
console.log(JSON.stringify(out));
""")

GOODS = 0.55 + 0.08 * 2.25
near("B1  the goods are FOB plus tolling at the size", B["goods"], GOODS)
near("B1b and duty is 7% of the goods", B["fg0"], GOODS * 1.07)
eq("B2  the percentage line moved to the front", B["order1"][0], "Duty")
# /!\ THIS IS THE ASSERTION THAT MAKES REORDERING SAFE. It fails the moment
# anyone folds the two passes of costingLandedCalc into one.
near("B3  /!\\ and the FG cost did NOT move with it", B["fg1"], B["fg0"], 1e-12)
near("B3b nor on a second move", B["fg2"], B["fg0"], 1e-12)
ok(B["order0"] != B["order1"], "B3c while the rows really did move",
   (B["order0"], B["order1"]))

# ══════════════════════════════════════════════════════════════════════
print("\nC. a named line is kept - the NAME and its basis, never a rate")
# ══════════════════════════════════════════════════════════════════════
C = run_node("_v12112_c.js", CORE + """
const out = {};
_costingLines = [];
costingLinePush('Tolling', 'size');
costingLinePush('Royalty', 'unit');
out.lib = costingLineLib().map(e => e.label + ':' + e.basis);
out.keys = costingLineLib().map(e => Object.keys(e).sort().join(','));
// /!\\ NEWEST FIRST, and a second naming of the same label folds rather than
// doubling - so renaming twice cannot leave two entries one capital apart.
costingLinePush('tolling', 'unit');
out.folded = costingLineLib().map(e => e.label + ':' + e.basis);
// a rename REPLACES the old name
const k = costingLines().find(l => l.label === 'Royalty').key;
costingLineSetBasis(k, 'cbm');
costingLineSetLabel(k, 'Royalty fee');
out.renamed = costingLineLib().map(e => e.label + ':' + e.basis);
out.oldGone = !costingLineLib().some(e => e.label === 'Royalty');
// a blank name is not a naming
costingLineLibAdd('   ', 'unit');
costingLineLibAdd(null, 'unit');
out.afterBlanks = costingLineLib().length;
// a junk basis lands on the default rather than being kept
costingLineLibAdd('Weird', 'nonsense');
out.junkBasis = costingLineLib()[0].basis;
// the cap holds
for (let i = 0; i < 80; i++) costingLineLibAdd('L' + i, 'unit');
out.capped = costingLineLib().length;
out.cap = COSTING_LINE_LIB_MAX;
console.log(JSON.stringify(out));
""")

eq("C1  a named line is kept with its basis", C["lib"],
   ["Royalty:unit", "Tolling:size"])
# /!\ NEVER A RATE. What a supplier charges is not remembered on a product it
# was not quoted for (RULES.md #11, the v12.95 `+ Marketplace fees` rule).
eq("C1b and ONLY the label and the basis", set(C["keys"]), {"basis,label"})
# v12.120 - /!\ AND THE BASIS IS NOT RE-WRITTEN BY THE SECOND NAMING.
# The catalog line is shared, so re-basing it on a repeat `+ Add` would
# change what EVERY product carrying it is charged - a `$/unit` rate read
# as `% of goods`. v12.112 had the library win because a removed line had
# left the list entirely; since v12.120 a removal takes the MEMBERSHIP and
# the line stays in the catalog, so the line it already is wins.
eq("C2  a repeat name folds, and does not re-base the shared line",
   C["folded"], ["Tolling:size", "Royalty:unit"])
eq("C3  a rename replaces the old name", C["renamed"],
   ["Royalty fee:cbm", "Tolling:size"])
ok(C["oldGone"], "C3b /!\\ the old spelling is not left to be picked again")
eq("C4  a blank name is not a naming", C["afterBlanks"], 2)
eq("C4b and a junk basis falls to the default", C["junkBasis"], "unit")
eq("C5  the library is capped", C["capped"], C["cap"])
eq("C5b at 60", C["cap"], 60)

# ══════════════════════════════════════════════════════════════════════
print("\nD. the strip: the pattern it reuses, and the control it is not")
# ══════════════════════════════════════════════════════════════════════
ADD = fn_flat("costingLineAddRender")
# /!\ NO `prompt()` - a prompt cannot offer the library it exists to pick from.
eq("D1  the add no longer prompts", fn_flat("costingLinesAdd").count("prompt("), 0)
eq("D1b it toggles the strip", fn_flat("costingLinesAdd").count("_costingLineAddOpen"), 3)
# /!\ A LIST OVER A SCREENFUL MUST BE SEARCHABLE, NEVER A <select>.
eq("D2  the strip has no dropdown", ADD.count("<select"), 0)
eq("D2b the box carries a datalist", ADD.count("list=\"cst-line-lib\""), 1)
eq("D2c holding the WHOLE library", ADD.count("free.map("), 1)
eq("D2d while the chips are its head", ADD.count("COSTING_LINE_LIB_CHIPS"), 1)
# /!\ A CHIP FOR A LINE ALREADY IN THE LIST IS AN ADD THAT DOES NOTHING.
# v12.130 - /!\ THE FILTER MOVED INTO costingLineOffer. Same guarantee,
# named where it now lives - the renderer asks, it does not decide.
OFFER = fn_flat("costingLineOffer")
ok("have.has(k)" in OFFER,
   "D3  a line already in the list is not offered")
ok("costingLines().map(l => l.label.toLowerCase())" in OFFER,
   "D3b compared folded, so a capital cannot double it")
# /!\ AND WHAT IS OFFERED IS THE CATALOG THIS PRODUCT IS NOT CARRYING.
# v12.120 made the membership per product and left this control reading
# v12.112's library, so a catalog line nobody had re-typed - FOB cost,
# Jar/bottle, Label, Out Box, Material on his own SP-0683 - was offered
# by nothing and could not be put back from this card.
ok("costingLineCatalog().forEach" in OFFER,
   "D3c the catalog is offered, not just the library")
ok("costingLineLib().forEach" in OFFER,
   "D3c2 and a name remembered after a company-wide removal still is")
eq("D3d one way in", js.count("function costingLineAddOffer("), 1)
eq("D3e and the library-only entry point is gone",
   js.count("costingLineAddFromLib"), 0)
# v12.168 - /!\ AND EVERY OFFER CAN BE FORGOTTEN, which is the inversion of
# what D3f used to pin. It read "a catalog line off this product has no
# library entry", so nothing to forget - but the CATALOG entry is the thing
# to forget, and Jason's own library is empty, so on his data not one chip
# on that strip had ever drawn an x. "how do i remove unit cost items from
# here? fulfill out is a selling cost, not a unit cost" (2026-12-16).
ok("costingLineCatForget(" in ADD,
   "D3f a catalog line can be forgotten from its chip")
ok("costingLineLibRemove(" in ADD,
   "D3f2 and a library name still is, by its own path")
eq("D3f3 one catalog forget, not two",
   js.count("function costingLineCatForget("), 1)
# /!\ AND costingLineRemove's no-product branch READS it rather than
# spelling the splice a second time.
_rm = fn_flat("costingLineRemove")
ok("costingLineCatForget(" in _rm,
   "D3f4 the row's own removal reaches the same forget")
ok("confirm(" in fn_flat("costingLineCatForget"),
   "D3f5 and it asks, because it is company-wide")
# it is `+ Add channel`'s own strip, not a second pattern (hard rule #1)
CHAN = fn_flat("costingChanAddRender")
for bit in ("display:flex;align-items:center;gap:6px;flex-wrap:wrap;",
            "background:var(--surface2);border-radius:8px"):
    ok(bit in ADD and bit in CHAN, "D4  the strip is the channel strip's shape")
eq("D5  one renderer", js.count("function costingLineAddRender("), 1)
# /!\ AND IT REPAINTS WITH THE TABLE, because adding a line removes its chip.
eq("D5b repainted by the table pass",
   fn_flat("costingRenderLines").count("costingLineAddRender()"), 1)

# ══════════════════════════════════════════════════════════════════════
print("\nE. the arrows say why they are dead, and the column fits them")
# ══════════════════════════════════════════════════════════════════════
RL = fn_flat("costingRenderLines")
eq("E1  both arrows are rendered", RL.count("costingLineMove("), 2)
# /!\ A DEAD CONTROL SAYS WHY (RULES.md #10), and is not hidden - a control
# that comes and goes as rows move makes the column jump under the pointer.
ok("This line is already first." in RL, "E2  the top row says why up is dead")
ok("This line is already last." in RL, "E2b and the bottom row why down is")
eq("E2c neither is removed from the markup", RL.count("&uarr;") + RL.count("&darr;"), 2)
ok("const first = oi === 0;" in RL and "const last = oi === r.lines.length - 1;" in RL,
   "E3  off the row's own index")

# ══════════════════════════════════════════════════════════════════════
print("\nF. it loads and it saves, in the key the loader already asks for")
# ══════════════════════════════════════════════════════════════════════
SAVE = fn_flat("costingSettingsSave")
eq("F1  the library rides inside costing_lines", SAVE.count("library: costingLineLib()"), 1)
eq("F1b and no second settings key was invented", js.count("costing_line_library"), 0)
# /!\ v12.79 SHIPPED A MIGRATION READING A KEY THE QUERY NEVER ASKED FOR.
LOAD = js[js.index("in('key', ['costing_channels'"):]
LOAD = LOAD[:LOAD.index("]);") + 3]
ok("'costing_lines'" in LOAD, "F2  costing_lines is in the loader's query")
ok("Array.isArray(cl.library)" in js, "F2b and the library is read off it")
ok("COSTING_LINE_BASES[e.basis] ? e.basis : 'unit'" in js,
   "F3  a saved junk basis is normalised on the way in")
ok(".slice(0, COSTING_LINE_MAX)" in js or ".slice(0, COSTING_LINE_LIB_MAX)" in js,
   "F3b and the cap holds on the way in too")

# ══════════════════════════════════════════════════════════════════════
print("\nG. the chip, the entry and what is left")
# ══════════════════════════════════════════════════════════════════════
chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
eq("G1  the chip and CLAUDE.md name the same release", chip.group(1), docv.group(1))
ok("## v12.112 - cost lines reorder" in doc, "G1b and this release has an entry")
# both of his asks, closed in one release
ok("i should be able to rearrange these" in doc, "G2  the reorder is quoted")
ok("quick select from" in doc, "G2b and the library")
eq("G2c neither is still on the open list",
   doc.split("## v12.111")[0].count("COST LINES CANNOT BE REORDERED"), 0)

print("\n" + "=" * 68)
print("  %d passed, %d failed" % (passed, failed))
print("=" * 68)
sys.exit(1 if failed else 0)
