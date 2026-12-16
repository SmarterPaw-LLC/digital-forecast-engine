#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.117 - removing a cost line is written NOW, and a write that did not
land puts the line back.

Jason, 2026-12-09: "i keep removing FOB cost because we are pricing these to
build in house. whenever i add a new line the app adds FOB cost back"

/!\ MEASURED FIRST, ON THE LIVE DATABASE: `app_settings.costing_lines` still
carried `fob`, and the remove works perfectly in memory - driven live, remove
then add and the key stays gone. So the removal was never WRITTEN.
`costingSaveSoon` is a 900ms idle timer nothing waits on.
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


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index("\n}", i) + 2]


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-2500:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


print("\n" + "=" * 70)
print("  v12.117  a removed line stays removed, or says it did not")
print("=" * 70)

# ===========================================================================
print("\nA. /!\\ A CLICK IS A COMMITTED EDIT, NOT AN IDLE TIMER")
# ===========================================================================
# v12.162 - costingLineSetShared went with the tick Jason ruled out.
STRUCTURAL = ["costingLineSetBasis", "costingLineSetLabel",
              "costingLineLibRemove", "costingLineMove", "costingLinePush",
              "costingLineRemove", "costingLinesPreset"]
for f in STRUCTURAL:
    body = fn_flat(f)
    ok("costingLinesWrite(" in body, "A1  %s writes now" % f)
    ok("costingSaveSoon()" not in body, "A1b %s does not go through the idle timer" % f)
eq("A2  one writer for every structural change",
   js.count("function costingLinesWrite("), 1)

# /!\ AND A RATE IS COMMITTED ON CHANGE, NOT DEBOUNCED INTO THE SHARED ROW.
# This is still the v12.78 rule - one write per COMMITTED edit - and v12.162
# is what changed WHERE the write goes: the rate is this product's, so it
# rides down with the quote on the box's own onchange. A debounced write into
# app_settings would be one product's figure written over everyone else's.
rate = fn_flat("costingLineEdit")
ok("costingSaveSoon()" not in rate and "costingLinesWrite(" not in rate,
   "A3  /!\\ the rate editor queues no shared write at all")
ok("costingScenCommit()" in fn_flat("costingRenderLines"),
   "A3b and the box commits on change instead")
# v12.163 - and that commit is what reaches product_cogs, on the default only.
ok("costingQuoteSave()" in fn_flat("costingScenCommit"),
   "A3c which reaches the product on the default scenario")

# ===========================================================================
print("\nB. /!\\ A WRITE THAT DID NOT LAND PUTS THE LINE BACK")
# ===========================================================================
B = run_node(os.path.join(SP, "test_v12117_b.js"), """
let _costingLines = [
  { key:'fob',     label:'FOB cost',        basis:'unit', rate:null, shared:false },
  { key:'freight', label:'Inbound freight', basis:'cbm',  rate:null, shared:true  },
  { key:'labor',   label:'Labor',           basis:'unit', rate:null, shared:false },
];
let _costingLineLib = [{ label:'Labor', basis:'unit' }];
let _costingLinesLoaded = true;
const COSTING_LINE_SEED = [{ key:'fob', label:'FOB cost', basis:'unit', rate:null, shared:false }];
let _costingLineOn = null;
function costingLineCatalog() { if (!_costingLines) _costingLines = COSTING_LINE_SEED.map(l => Object.assign({}, l)); return _costingLines; }
function costingLines() { const on = _costingLineOn; if (!on) return costingLineCatalog(); return costingLineCatalog().filter(l => on.has(l.key)); }
function costingLineOnSet() { if (!_costingLineOn) _costingLineOn = new Set(costingLineCatalog().map(l => l.key)); return _costingLineOn; }
function costingLineLib() { if (!_costingLineLib) _costingLineLib = []; return _costingLineLib; }
// v12.120 - /!\ costingLinesWrite SAVES THE PRODUCT'S QUOTE after a
// structural edit lands, so the lift needs the resolver it asks. node --check
// is clean on a cross-function reference that throws at runtime (RULES.md
// #24) - the suite caught it, not the syntax check. No product resolved here:
// these drives are about the company-wide catalog.
function costingProductSel() { return { mid: '', raw: '', unresolved: false }; }
async function costingQuoteSave() {}
let painted = 0;
function costingRenderLines() { painted++; }
function costingLineAddRender() {}
function costingLandedApply() {}
let NOTE = { style:{}, textContent:'' };
global.document = { getElementById: id => (id === 'cst-save-note' ? NOTE : null) };
console.warn = () => {};
let fail = null, saves = [];
async function costingSettingsSave() {
  if (fail) throw new Error(fail);
  saves.push(costingLines().map(l => l.key));
}
%s
%s
(async () => {
  const out = {};
  // 1. it lands
  out.landed = await costingLinesWrite(() => { costingLines().splice(0, 1); }, 'remove');
  out.afterLanded = costingLines().map(l => l.key);
  out.saves = saves.slice();
  out.noteAfterLanded = NOTE.textContent;
  // 2. it is refused - and the line comes back, now
  fail = 'permission denied for table app_settings';
  out.refused = await costingLinesWrite(() => { costingLines().splice(0, 1); }, 'remove');
  out.afterRefused = costingLines().map(l => l.key);
  out.noteAfterRefused = NOTE.textContent;
  // 2b. and so does the library
  out.refusedLib = await costingLinesWrite(() => { costingLineLib().splice(0, 1); }, 'forget');
  out.libAfterRefused = costingLineLib().map(e => e.label);
  // 3. an unread list is refused before anything is touched
  fail = null;
  _costingLinesLoaded = false;
  const n0 = saves.length, p0 = painted;
  out.unread = await costingLinesWrite(() => { costingLines().splice(0, 1); }, 'remove');
  out.afterUnread = costingLines().map(l => l.key);
  out.unreadNote = NOTE.textContent;
  out.unreadSaves = saves.length - n0;
  out.unreadPaints = painted - p0;
  console.log(JSON.stringify(out));
})();
""" % ("const COSTING_LINES_UNREAD = "
       + [l for l in js.splitlines() if l.startswith("const COSTING_LINES_UNREAD = ")][0]
         .split("= ", 1)[1],
       fn_flat("costingLinesWrite")))

ok(B["landed"], "B1  a write that lands reports so")
eq("B1b and the line is gone", B["afterLanded"], ["freight", "labor"])
eq("B1c /!\\ written ONCE, on the click, not on a timer", B["saves"], [["freight", "labor"]])
eq("B1d and a landed write draws nothing (v10.19)", B["noteAfterLanded"], "")

ok(not B["refused"], "B2  a refused write reports so")
# /!\ THE WHOLE COMPLAINT, INVERTED. A removal that fails silently and
# reappears a day later is what he reported; it comes back NOW, with a reason.
eq("B2b /!\\ and the line is BACK, immediately", B["afterRefused"], ["freight", "labor"])
ok("not saved" in B["noteAfterRefused"] and "permission denied" in B["noteAfterRefused"],
   "B2c naming the act and the reason", B["noteAfterRefused"])
eq("B2d and the library is put back too", B["libAfterRefused"], ["Labor"])

ok(not B["unread"], "B3  an edit before the stored list was read is refused")
eq("B3b and nothing is touched", B["afterUnread"], ["freight", "labor"])
eq("B3c nothing is written", B["unreadSaves"], 0)
eq("B3d and nothing is repainted", B["unreadPaints"], 0)
ok("not been read" in B["unreadNote"], "B3e the refusal says why (RULES.md #10)",
   B["unreadNote"])

# ===========================================================================
print("\nC. /!\\ THE SEED IS NEVER WRITTEN OVER A LIST NOBODY READ")
# ===========================================================================
SAVE = fn_flat("costingSettingsSave")
ok("if (_costingLinesLoaded) {" in SAVE,
   "C1  the line list is written only once it has been read")
ok(".select('key')" in SAVE,
   "C2  /!\\ a 204 is not a save - the rows are asked for back (the v12.60 rule)")

C = run_node(os.path.join(SP, "test_v12117_c.js"), """
let _costingLinesLoaded = true, give = 'all', seen = null;
function costingChannels() { return [{ key:'chewy' }]; }
function costingTerms() { return { cash: 2 }; }
let _costingLineOn = null;
function costingLineCatalog() { return [{ key:'fob' }]; }
function costingLineOnSet() { if (!_costingLineOn) _costingLineOn = new Set(['fob']); return _costingLineOn; }
function costingLines() { const on = _costingLineOn; if (!on) return costingLineCatalog(); return costingLineCatalog().filter(l => on.has(l.key)); }
function costingLineLib() { return []; }
global.document = { getElementById: () => null };
global.getSB = async () => ({ from: () => ({
  upsert: (rows) => { seen = rows.map(r => r.key); return {
    select: () => Promise.resolve({ error: null, data:
      give === 'all'  ? rows.map(r => ({ key: r.key }))
    : give === 'none' ? []
    :                   rows.slice(1).map(r => ({ key: r.key })) }) }; } }) });
%s
(async () => {
  const out = {};
  _costingLinesLoaded = false;
  await costingSettingsSave(); out.unread = seen;
  _costingLinesLoaded = true;
  await costingSettingsSave(); out.read = seen;
  give = 'none';
  try { await costingSettingsSave(); out.zero = 'NO THROW'; } catch (e) { out.zero = e.message; }
  give = 'short';
  try { await costingSettingsSave(); out.short = 'NO THROW'; } catch (e) { out.short = e.message; }
  console.log(JSON.stringify(out));
})();
""" % fn_flat("costingSettingsSave"))

eq("C3  /!\\ unread: the line list is left out of the write",
   C["unread"], ["costing_channels", "costing_terms"])
eq("C3b read: it goes with the other two",
   C["read"], ["costing_channels", "costing_terms", "costing_lines"])
ok("0 of 3" in C["zero"], "C4  an upsert that matched NO row throws", C["zero"])
ok("2 of 3" in C["short"], "C4b and so does a short one", C["short"])

# ===========================================================================
print("\nD. /!\\ A READ THAT THREW IS NOT A READ")
# ===========================================================================
L = fn_flat("costingSettingsLoad")
head, tail = L.split("} catch (e) {", 1)
ok("_costingLinesLoaded = true;" in head,
   "D1  the flag is set inside the try")
ok("_costingLinesLoaded" not in tail,
   "D1b /!\\ and NOT after the catch - the catch leaves the built-in three in "
   "hand, and writing those over a stored list is the defect this release fixes")
eq("D2  one place sets it from the load",
   head.count("_costingLinesLoaded = true;"), 1)
# A read that SUCCEEDED and found no row is still a read: there is no stored
# list to write over.
ok("_costingLines = null" in head or "if (!_costingLines.length) _costingLines = null;" in head,
   "D3  an empty stored list still reads as none, not as a failure")

# ===========================================================================
print("\nE. THE CHIP AND THE DOC")
# ===========================================================================
doc  = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
chip = re.search(r"v(\d+\.\d+) · (\d{4}-\d{2}-\d{2})", s)
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(chip is not None, "E1  the version chip is in the markup")
eq("E2  the chip and CLAUDE.md name the same release", chip.group(1), docv.group(1))
ok("## v12.117" in doc, "E3  the release has an entry")
ok("i keep removing FOB cost" in doc, "E4  carrying his own words")

print("\n" + "=" * 70)
print("  v12.117:  %d passed, %d failed" % (passed, failed))
print("=" * 70)
sys.exit(1 if failed else 0)
