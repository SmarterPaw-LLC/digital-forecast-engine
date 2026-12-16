#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.86 / v12.87 / v12.88 - adding a route back, the export's format and
sections, and the defaults a restore draws on.

Three releases, one surface, and the guarantee that ties them together is in
section D: /!\ EDITING A DEFAULT MUST NOT MOVE THE LIVE TABLE. The defaults
are where a restore draws FROM; the channel table is what is on the card. If
one moved the other, Settings would be a second way to edit card 4 - one
concept on two surfaces, which is the divergence hard rule #1 exists to stop.

/!\ AND SECTION C IS THE OTHER ONE: with every section picked, the CSV this
release writes is the file v12.86 wrote, line for line, apart from the BOM
that was the whole point. A split that quietly drops a row is worse than no
split at all.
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


s = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js = max(re.findall(r"<script[^>]*>([\s\S]*?)</script>", s), key=len)
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index(NL + "}", i) + 2]


def run_node(stem, body):
    path = os.path.join(SP, "_v1288_%s.js" % stem)
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# /!\ ONE LIFT FOR TEN SUITES (RULES.md #24). A helper the shipped
# costing calc starts calling is one line in _costingcore.py now, not
# one edit per harness - which is what v12.96 and v12.98 each cost.
from _costingcore import SPINE, const_block

CORE = (chr(10)).join([
    SPINE,
    fn_flat("esc2"),
    "let _costingDefTimer = null; let _costingChanAddOpen = false;",
    "let _costingLastRows = [];",
    "function costingSaveSoon() {} function costingRenderOut() {}",
    "function costingRenderRows() {} function costingDefSaveSoon() {}",
    "function renderCostingDefaults() {}",
    "function getSB() { return Promise.reject(new Error('offline')); }",
    # v12.102 - COSTING_DEF_FIELDS and costingDefaults are on the spine now,
    # because COSTING_INHERIT is derived from the one and the resolver reads
    # the other. Lifting them again is a duplicate declaration.

    fn_flat("costingChanMissing"),
    fn_flat("costingChanAdd"),
    fn_flat("costingChanAddRender"),
    fn_flat("costingChanRestore"),
    fn_flat("costingChanRestoreAll"),
    fn_flat("costingChanAddPreset"),
    fn_flat("costingChanAddCustom"),
    fn_flat("costingChanRemove"),
    fn_flat("costingChanReset"),
    fn_flat("costingDefEdit"),
    fn_flat("costingDefReset"),
])


DOM = r"""
const EL = {};
function mk() { return { _v: '', innerHTML: '', value: '', style: {}, title: '',
  querySelectorAll: () => [], appendChild(){}, }; }
global.document = {
  getElementById: id => EL[id] || null,
  createElement: () => mk(),
  body: { appendChild(){}, removeChild(){} },
};
global.confirm = () => global.CONFIRM !== false;
global.prompt = () => global.PROMPT || '';
global.alert = m => { global.ALERT = m; };
global.setTimeout = (f) => 0;
global.clearTimeout = () => {};
"""

print("\nA. v12.86 - the routes the set is MISSING, and only those")
# ══════════════════════════════════════════════════════════════════════
A = run_node("add", DOM + CORE + r"""
const out = {};
EL['cst-chan-add'] = mk();
_costingChannels = COSTING_CHANNEL_SEED
  .filter(c => c.key !== 'pet_specialty' && c.key !== 'grocery_mass')
  .map(c => Object.assign({}, c));
_costingChannels.push({ key: 'club', label: 'Club', basis: 'wholesale', retailPct: null,
  distPct: null, dedSrc: 'terms', dedPct: null, targetPct: COSTING_TARGET_DEFAULT,
  cogs: 'landed_cost' });

out.missing = costingChanMissing().map(c => c.key);

// a restored preset lands in SEED ORDER, not on the end
costingChanAddPreset('grocery_mass');
out.afterGrocery = costingChannels().map(c => c.key);
costingChanAddPreset('pet_specialty');
out.afterPet = costingChannels().map(c => c.key);

// it comes back from the seed, whole
// v12.102 - /!\ READ WHERE THE TABLE READS. The route is spliced in carrying
// nothing but its name and READS its default for every term, so the figures
// below are unchanged and it goes on following the default rather than
// freezing a copy of it on the day it was restored.
const p = costingChannels().find(c => c.key === 'pet_specialty');
const pr = costingChannelsFor(null).find(c => c.key === 'pet_specialty');
out.restored = { retailPct: pr.retailPct, basis: pr.basis, dedSrc: pr.dedSrc,
                 targetPct: pr.targetPct, cogs: pr.cogs };
out.restoredStores = Object.keys(p).sort();
// and it is a COPY - editing the restored row may not edit the seed
p.retailPct = 1;
out.seedUntouched = COSTING_CHANNEL_SEED.find(c => c.key === 'pet_specialty').retailPct;

// a key already in the set is refused
const n = costingChannels().length;
costingChanAddPreset('chewy');
out.dupeRefused = costingChannels().length === n;
// and a key that is not a preset at all
costingChanAddPreset('nonesuch');
out.ghostRefused = costingChannels().length === n;

// a custom route goes on the end and keys itself
EL['cst-chan-add-name'] = mk();
EL['cst-chan-add-name'].value = 'Farm & Feed';
costingChanAddCustom();
const f = costingChannels()[costingChannels().length - 1];
out.custom = { key: f.key, label: f.label, basis: f.basis, targetPct: f.targetPct };
out.boxCleared = EL['cst-chan-add-name'].value === '';
// a blank name adds nothing
const n2 = costingChannels().length;
EL['cst-chan-add-name'].value = '   ';
costingChanAddCustom();
out.blankRefused = costingChannels().length === n2;
console.log(JSON.stringify(out));
""")

eq("A1  only the routes the set has not got", A["missing"], ["pet_specialty", "grocery_mass"])
# /!\ THE ORDER IS THE SEED'S, NOT THE ORDER THEY COME BACK IN. Appending
# would put a restored pet specialty under Shopify DTC.
eq("A2  a restored route lands in seed order",
   A["afterGrocery"], ["grocery_mass", "discount", "two_step", "chewy", "amazon", "shopify", "club"])
eq("A2b and the next one lands ahead of it",
   A["afterPet"], ["pet_specialty", "grocery_mass", "discount", "two_step", "chewy", "amazon", "shopify", "club"])
# /!\ AND A CUSTOM ROUTE HAS NO SEED POSITION, so it stays where it was put.
ok(A["afterPet"][-1] == "club", "A2c a custom route keeps its place at the end")
eq("A3  it comes back WHOLE, not as a label",
   A["restored"], {"retailPct": 60, "basis": "wholesale", "dedSrc": "terms",
                   "targetPct": 40, "cogs": "landed_cost"})
# /!\ A COPY, NOT THE SEED ROW ITSELF. Splicing the constant in would have the
# next edit rewrite the default for every future restore.
eq("A3b and it is a COPY - the seed is untouched", A["seedUntouched"], 60)
eq("A3c and the route itself carries nothing but its name",
   A["restoredStores"], ["key", "label"])
ok(A["dupeRefused"], "A4  a route already in the set is refused")
ok(A["ghostRefused"], "A4b and so is a key that is not a preset")
eq("A5  a custom route keys itself off its name",
   A["custom"], {"key": "farm_feed", "label": "Farm & Feed", "basis": "wholesale", "targetPct": 40})
ok(A["boxCleared"], "A5b and the box is cleared behind it")
ok(A["blankRefused"], "A5c a blank name adds nothing")

print("\nB. v12.86 - the picker is redrawn whenever the set changes")
# ══════════════════════════════════════════════════════════════════════
for fn in ("costingChanAddPreset", "costingChanAddCustom", "costingChanRemove"):
    ok("costingChanAddRender()" in fn_flat(fn),
       "B1  %s refreshes the picker" % fn)
# /!\ OR A ROUTE REMOVED WITH THE PICKER OPEN STAYS MISSING FROM THE LIST OF
# WHAT IS MISSING - a list that is wrong only while you are looking at it.
add_render = fn_flat("costingChanAddRender")
ok("if (!_costingChanAddOpen)" in add_render, "B2  and it draws nothing while shut")
ok("onchange" not in add_render, "B3  the picker holds no onchange renderer")

print("\nC. v12.87 - one model, two writers, and the BOM")
# ══════════════════════════════════════════════════════════════════════
eq("C1  one model", js.count("function costingExportModel("), 1)
eq("C1b one CSV writer", js.count("function costingWriteCsv("), 1)
eq("C1c one workbook writer", js.count("function costingWriteXlsx("), 1)
# /!\ NEITHER WRITER MAY COMPUTE ANYTHING. Two derivations of one figure agree
# only until one is edited - the v12.38 rule, the reason the Seasonality
# exporter writes from the stashed chart.
for fn in ("costingWriteCsv", "costingWriteXlsx"):
    body = fn_flat(fn)
    for calc in ("costingRowCalc", "costingLandedCalc",
                 "costingPerSizeCalc", "costingAltCalc"):
        eq("C2  %s does not re-derive %s" % (fn, calc), body.count(calc + "("), 0)
model = fn_flat("costingExportModel")
for calc in ("costingLandedCalc", "costingPerSizeCalc", "costingAltCalc"):
    ok(calc + "(" in model, "C3  the model reads %s" % calc)
# v12.161 - /!\ AND IT NO LONGER BUILDS A SECTION FOR A BLOCK THAT IS NOT ON
# THE PAGE. The strip went, so the two sections describing it went with it -
# a file carrying them would stop being the page.
eq("C3b the model does not calculate the strip that is gone",
   model.count("costingSens"), 0)

csv_w = fn_flat("costingWriteCsv")
ok("ufeff" in csv_w, "C4  the CSV is led by a BOM, or Excel mojibakes every middot")
ok("text/csv" in csv_w, "C4b and it is still a CSV")

# /!\ THE DIALOG IS BUILT FROM THE MODEL, so a section the product has not
# earned cannot be offered as a tick that writes nothing (the v10.19 shape).
dlg = fn_flat("costingExportDialog")
ok("costingExportModel()" in dlg, "C5  the dialog reads the one model")
# v12.156 - /!\ AND IT ASKS THE WRITER. The dialog spelled "sections plus
# the flat table" itself, which is costingPicked's own rule - so a model
# with no flat table (the catalog) would have been offered a tick the
# writer never reads. One reader of that rule, not two.
ok("costingPicked(" in dlg, "C5b and lists the sections the writer will write")
ok("data-sc=" in dlg, "C5b2 per scope, so one scope's ticks cannot write the other's")
ok("costingWriteCsv(" in dlg and "costingWriteXlsx(" in dlg, "C5c offering both writers")
# a pick of nothing writes nothing, rather than writing everything
ok("if (!keys.length) return;" in dlg, "C6  no sections ticked writes no file")
ok("if (pick !== 'go') return;" in dlg, "C6b and Cancel writes no file")

# v12.159 - /!\ costingPicked ORDERS BY THE PAGE'S CARDS NOW, so the map and
# both readers are lifted beside it. SHIPPED, not stubbed (RULES.md #24) - an
# order a stand-in invented would pass here and write the file in another.
C = run_node("csv", DOM + NL.join([
    const_block("COSTING_EXPORT_CARDS", "];"),
    fn_flat("costingCardOf"),
    fn_flat("costingCardOrder"),
    fn_flat("costingPicked"),
]) + r"""
const out = {};
// the sections the model declares, as a stand-in - this section is about
// WHICH of them reach the file and in WHAT ORDER, which is costingPicked's job.
// Deliberately handed in the order the MODEL builds them, which is not the
// order the page reads them in.
const model = { sections: ['inputs','waterfall','standard','ladder','persize',
  'channels','boxes','cogs'].map(k => ({ key: k, rows: [] })) };
out.all = costingPicked(model, null).map(x => x.key);
out.two = costingPicked(model, ['waterfall', 'channels']).map(x => x.key);
out.none = costingPicked(model, []).map(x => x.key);
out.ghost = costingPicked(model, ['nonesuch']).map(x => x.key);
// a section no card names must still reach the file, at the end
const extra = { sections: model.sections.concat([{ key: 'brandnew', rows: [] }]) };
out.extra = costingPicked(extra, null).map(x => x.key);
out.cards = ['inputs','cogs','waterfall','boxes','channels','standard','brandnew']
  .map(k => k + '=' + costingCardOf(k));
console.log(JSON.stringify(out));
""")
# /!\ NO PICK AT ALL IS EVERY SECTION, because downloadCostingCSV still calls
# the writer with null and must keep writing the whole file.
#
# v12.159 - /!\ AND THE ORDER IS THE PAGE'S, NOT THE MODEL'S. `standard`,
# `ladder` and the two sensitivity blocks all belong to card 3 and the model
# builds them among card 2's, so a file in model order read as two cards
# interleaved.
eq("C7  no pick is every section, in CARD order",
   C["all"], ["inputs", "cogs", "boxes", "waterfall", "persize",
              "channels", "standard", "ladder"])
eq("C7b a pick of two is two, in card order", C["two"], ["waterfall", "channels"])
# /!\ AND AN EMPTY PICK IS EMPTY, NOT EVERYTHING. `pick || all` would have made
# "untick them all" write the whole file - the worst possible reading of it.
eq("C7c an empty pick is EMPTY, not everything", C["none"], [])
eq("C7d a key the model has not got brings nothing", C["ghost"], [])
# /!\ A SECTION NO CARD NAMES IS NOT DROPPED. It lands at the end under the
# card that says so, because a section silently absent from the export is the
# one failure nobody can see in the dialog (RULES.md #11).
eq("C7e a section no card names still reaches the file, last",
   C["extra"][-1], "brandnew")
eq("C7f and every section is still in it", len(C["extra"]), 9)
eq("C7g the map puts each section on the card it is read on", C["cards"],
   ["inputs=c1", "cogs=c1", "waterfall=c2", "boxes=c2",
    "channels=c3", "standard=c3", "brandnew=other"])

# the workbook writes real numbers, or not one cell in it can be summed
cellf = fn_flat("costingXlsxCell")
ok("c.value = Number(t)" in cellf, "C8  a numeric cell is written as a NUMBER")
ok("numFmt" in cellf, "C8b carrying the places it was quoted to")
ok("not set" in cellf, "C8c and 'not set' stays a string, never a 0 (RULES.md #11)")

print("\nD. v12.88 - the defaults, and the table they do NOT move")
# ══════════════════════════════════════════════════════════════════════
D = run_node("def", DOM + CORE + r"""
const out = {};
EL['cst-chan-add'] = mk();
// nothing saved: the defaults ARE the built-in seven
out.absentIsSeven = costingDefaults() === COSTING_CHANNEL_SEED;
out.absentLen = costingDefaults().length;

_costingChannels = COSTING_CHANNEL_SEED.map(c => Object.assign({}, c));
const snap = () => costingChannels().map(c =>
  [c.key, c.retailPct, c.distPct, c.basis, c.dedSrc, c.dedPct, c.targetPct, c.cogs].join(':')).join('|');
const before = snap();

costingDefEdit('pet_specialty', 'retailPct', '66');
costingDefEdit('chewy', 'targetPct', '48');
costingDefEdit('discount', 'label', 'Club & discount');
out.tableUnmoved = snap() === before;
out.forked = costingDefaults() !== COSTING_CHANNEL_SEED;
out.seedUntouched = COSTING_CHANNEL_SEED.find(c => c.key === 'pet_specialty').retailPct;
out.defPet = costingDefaults().find(c => c.key === 'pet_specialty').retailPct;
out.defChewy = costingDefaults().find(c => c.key === 'chewy').targetPct;
out.defLabel = costingDefaults().find(c => c.key === 'discount').label;

// blank is a gap, not a zero; a 0 is deliberate
costingDefEdit('two_step', 'distPct', '');
costingDefEdit('two_step', 'retailPct', '0');
const ts = costingDefaults().find(c => c.key === 'two_step');
out.blankIsNull = ts.distPct === null;
out.zeroIsZero = ts.retailPct === 0;

// a field that is not a declared one is refused outright
costingDefEdit('chewy', 'key', 'hacked');
costingDefEdit('chewy', 'nonesuch', 'x');
out.chewyKey = costingDefaults().find(c => c.key === 'chewy') ? 'chewy' : 'GONE';
// junk in a select-backed field is refused, not stored
costingDefEdit('chewy', 'dedSrc', 'nonesuch');
costingDefEdit('chewy', 'cogs', 'nonesuch');
const cw = costingDefaults().find(c => c.key === 'chewy');
out.dedSrcKept = cw.dedSrc;
out.cogsKept = cw.cogs;
// an empty label is refused rather than stored blank
costingDefEdit('chewy', 'label', '   ');
out.labelKept = cw.label;
// v12.96 - the basis decides the deduction through costingDedSrcOf, so there
// is no stored source for the flip to carry and none for it to lose
const two = costingDefaults().find(c => c.key === 'two_step');
const twoSrc = two.dedSrc;
costingDefEdit('two_step', 'basis', 'marketplace');
out.flipped = { basis: two.basis, src: costingDedSrcOf(two), kept: two.dedSrc === twoSrc };
costingDefEdit('two_step', 'basis', 'wholesale');
out.flippedBack = { basis: two.basis, src: costingDedSrcOf(two), kept: two.dedSrc === twoSrc };
// and a Chewy route keeps its own source on either basis - it is still Chewy
costingDefEdit('chewy', 'basis', 'marketplace');
out.chewySrc = cw.dedSrc;

// THE PAYOFF: a removed route comes back at HIS number
costingChanRemove('pet_specialty');
costingChanAddPreset('pet_specialty');
// v12.102 - /!\ AND IT GOES ON READING IT. The route comes back carrying
// nothing but its name, so his 66 is not frozen into a copy on the day of the
// restore - change the default again and the row follows it. The figure this
// asserts is unchanged, which is what makes that safe.
out.backAt = costingChannelsFor(null).find(c => c.key === 'pet_specialty').retailPct;
out.backStores = ('retailPct' in costingChannels().find(c => c.key === 'pet_specialty'));

// and the card's reset draws on the defaults
costingChannels().forEach(c => { c.retailPct = 1; });
costingChanReset();
// v12.102 - a reset clears every override, so the set READS the defaults.
out.resetPet = costingChannelsFor(null).find(c => c.key === 'pet_specialty').retailPct;
out.resetChewyTgt = costingChannelsFor(null).find(c => c.key === 'chewy').targetPct;

// while the Settings reset puts the DEFAULTS back and leaves the table alone
const live = snap();
costingDefReset();
out.defsBackToSeed = costingDefaults().find(c => c.key === 'pet_specialty').retailPct;
out.tableUntouchedByDefReset = snap() === live;
console.log(JSON.stringify(out));
""")

# /!\ ABSENT IS THE BUILT-IN SEVEN, NOT AN EMPTY SET (v11.16). An [] here
# would empty the picker and the reset for everyone on their first load.
ok(D["absentIsSeven"], "D1  with nothing saved, the defaults ARE the seed")
eq("D1b all seven of them", D["absentLen"], 7)
# ── the guarantee the release rests on ──
ok(D["tableUnmoved"], "D2  EDITING A DEFAULT DOES NOT MOVE THE LIVE TABLE")
ok(D["forked"], "D2b the first edit forks the seven into a saved set")
eq("D2c and the constant itself is never written", D["seedUntouched"], 60)
eq("D3  the edit lands on the defaults", D["defPet"], 66)
eq("D3b on every field, not just the margin", D["defChewy"], 48)
eq("D3c including the label", D["defLabel"], "Club & discount")
# /!\ BLANK IS A GAP AND 0 IS DELIBERATE - the rule the whole tab runs on.
ok(D["blankIsNull"], "D4  a cleared rate is a GAP, not a zero (RULES.md #11)")
ok(D["zeroIsZero"], "D4b and a typed 0 is a deliberate 'no such charge'")
eq("D5  an undeclared field cannot be written", D["chewyKey"], "chewy")
eq("D5b junk in the deduction source is refused", D["dedSrcKept"], "chewy")
eq("D5c junk in the COGS field is refused", D["cogsKept"], "chewy_cogs")
eq("D5d an empty label is refused, not stored blank", D["labelKept"], "Chewy (1P)")
# v12.96 - /!\ THE DEDUCTION STILL MOVES WITH THE BASIS and the stored field is
# left alone, the same pairing costingChanEdit holds - the v12.46 defect, one
# surface over, closed off one fewer piece of state.
eq("D6  a marketplace default with no fee of its own GAPS",
   D["flipped"], {"basis": "marketplace", "src": "none", "kept": True})
eq("D6b and flipped back it reads the standard cost-out",
   D["flippedBack"], {"basis": "wholesale", "src": "terms", "kept": True})
# /!\ AND A CHEWY ROUTE KEEPS ITS OWN SOURCE ON EITHER BASIS. It is still
# Chewy, so its allowances are still the rebate invoices - the same thing
# costingChanEdit does, which is the point: one pairing, two surfaces.
eq("D6c a Chewy route keeps its own deduction source", D["chewySrc"], "chewy")
# ── the payoff ──
eq("D7  A REMOVED ROUTE COMES BACK AT HIS NUMBER, not the seed's", D["backAt"], 66)
eq("D7d and it READS that number rather than freezing a copy of it",
   D["backStores"], False)
eq("D7b and the card's reset draws on the defaults too", D["resetPet"], 66)
eq("D7c carrying every field, not just the margin", D["resetChewyTgt"], 48)
eq("D8  the Settings reset puts the DEFAULTS back", D["defsBackToSeed"], 60)
ok(D["tableUntouchedByDefReset"], "D8b and leaves the channel table alone")

print("\nE. The wiring, the census and the release")
# ══════════════════════════════════════════════════════════════════════
# /!\ THE QUERY MUST ASK FOR EVERY KEY THE LOADER READS. v12.79 shipped a
# migration reading a key the query never requested - green in the suite that
# drove the function, dead on the tab that used it.
loader = fn_flat("costingSettingsLoad")
sel = re.search(r"\.in\('key', \[([\s\S]*?)\]\)", loader).group(1)
for k in re.findall(r"byKey\.([a-z_]+)", loader):
    ok("'" + k + "'" in sel, "E1  the query asks for byKey.%s" % k)
# the one writer of the defaults key
eq("E2  one writer of costing_channel_defaults",
   js.count("key: 'costing_channel_defaults'"), 1)
# /!\ AND THE THREE RESTORE PATHS READ costingDefaults(), NOT THE CONSTANT.
# A fourth reader of the constant is how a restore starts disagreeing with the
# defaults page that claims to govern it.
# v12.100 - costingChanAddPreset is a one-line caller of costingChanRestore
# now, which is where the copy lives, so the reader list follows the state
# change rather than the button that triggers it.
for fn in ("costingChanMissing", "costingChanRestore", "costingChanReset"):
    body = fn_flat(fn)
    ok("costingDefaults()" in body, "E3  %s reads the defaults" % fn)
    eq("E3b and %s never reads the constant" % fn, body.count("COSTING_CHANNEL_SEED"), 0)
# the constant is still reachable, in exactly the places that RESTORE it
# /!\ EIGHT READS, AND EVERY ONE PUTS THE SEVEN BACK: the declaration, the
# two "nothing saved yet" fallbacks (costingChannels / costingDefaults), the
# fork on the first default edit, the Settings reset, the loader's two - an
# invalid saved set and a read that could not complete - and v12.93's scoped
# stack editor, which forks the same way costingDefEdit does because it writes
# the same store. A NINTH is a new place deciding what a route starts as.
eq("E4  the constant is read only where the seven are restored",
   js.count("COSTING_CHANNEL_SEED"), 8)
for holder in ("costingChannels", "costingDefaults", "costingDefEdit",
               "costingDefReset", "costingSettingsLoad", "costingChanScopeSet"):
    ok("COSTING_CHANNEL_SEED" in fn_flat(holder),
       "E4b %s is one of them" % holder)

# the Settings section exists and is rendered when Settings opens
ok('id="set-cstdef"' in s, "E5  the Settings section has a host")
ok("renderCostingDefaults" in s[s.index("renderParentAsinSettings();"):][:400],
   "E5b and Settings renders it on open")
ok("costingSettingsLoad()" in s[s.index("renderParentAsinSettings();"):][:400],
   "E5c after awaiting the saved set, or it paints the seven and never repaints")
# /!\ THE RENDERER WRITES THE DEFAULTS AND NOTHING ELSE.
rend = fn_flat("renderCostingDefaults")
eq("E6  the defaults table never repaints the live one", rend.count("costingRenderRows"), 0)
eq("E6b nor reprices it", rend.count("costingRenderOut"), 0)
edit = fn_flat("costingDefEdit")
eq("E6c and neither does the editor", edit.count("costingRenderRows") + edit.count("costingRenderOut"), 0)
# /!\ A FAILED SAVE SAYS SO BY NAME (v10.19) rather than reading as saved.
ok("not saved" in fn_flat("costingDefSaveSoon"), "E7  a refused save reports itself")

# the two resets are told apart by what they say
ok("not touched" in fn_flat("costingDefReset"),
   "E8  the Settings reset says the table is not touched")
ok("Settings" in fn_flat("costingChanReset"),
   "E8b and the card's reset says where the defaults live")

# RULES.md #1 - no sentence in a tick label.
# v12.159 - /!\ AND IT IS EVERY LABEL, NOT THE ONE SECTION THAT HAD ONE.
# This pinned `Every route, flat`, which v12.159 folded into `channels` - so
# the guarantee was about a section rather than about the dialog. Every tick
# the dialog can draw is walked now: the section labels AND the card labels,
# each a name and none of them a sentence.
# /!\ SCOPED TO THE TWO MODEL BUILDERS. A bare search over the file is the
# v10.53 wrong-haystack trap - every view label in the app says `label:`.
_models = fn_flat("costingExportModel") + fn_flat("costingCatalogModel")
sec_lbls = re.findall(r"label: '([^']{1,120})'", _models)
ok(len(sec_lbls) >= 5, "E9  the model declares its tick labels", len(sec_lbls))
for L in sec_lbls:
    ok(len(L) < 40 and not L.endswith('.'),
       "E9b a tick label is a name, not a sentence: " + L[:46])
card_lbls = re.findall(r"label: '([^']+)',\s*\n?\s*secs:", js)
ok(len(card_lbls) == 5, "E9c five cards are declared", card_lbls)
for L in card_lbls:
    ok(len(L) < 40 and not L.endswith('.'),
       "E9d a card label is a name, not a sentence: " + L[:46])
# /!\ AND THE SECTION TITLE IS NOT THE TICK LABEL. `title` is the file's own
# comment line and may be a sentence; `label` is what a human ticks.
# v12.162 - /!\ AND THE COMMENT IS THE CARD'S OWN HEADING. Jason: "the gross
# margin by channel looks nothing like the app". `Every route to market` was
# this file's own phrase for a table card 3 calls `3 . Gross margin by
# channel`, so a reader had to work out that the two were one thing (rule 3a).
ok(js.count("title: 'Gross margin by channel'") == 1,
   "E9e the channel table's file comment is the card's own heading")

MDOT = chr(0x00B7)
chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
ok(chip is not None, "E10 the version chip carries a real middot in markup")
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
eq("E10b the chip and CLAUDE.md name the SAME release", chip.group(1), docv.group(1))
for v in ("12.86", "12.87", "12.88"):
    ok("## v" + v + " -" in doc, "E11 v%s has an entry" % v)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
