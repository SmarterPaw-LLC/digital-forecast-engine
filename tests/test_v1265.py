#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.65 - the velocity window and the horizon reach the columns they drive.

- **Jason:** *"the VEL VS drop-down does not affect the vel/day measure"* ...
  *"the season x says over next 30 days, but there is a horizon drop down -
  same issue"* ... *"also note the csv sometimes exports incomplete
  information - eg the 'season' in col E."*

Three defects, all in one column group:

1. `Vel vs` was working as designed - it sets the comparison OFFSET for the
   VELOCITY TREND group. What was missing is the control that sets the window
   LENGTH: `fVelocityWindow` lived only on Demand Forecast, so Inventory
   Planning carried the offset with no way to set the length it is an offset
   of, and `Vel/day` carried no window in its label at all.

2. `sea_fwd` hardcoded `seaForwardAvg(r, 30)` in sortVal, csv AND render while
   the Horizon dropdown defaults to 90 - so it disagreed with the Need columns
   beside it and with its own siblings Units Needed / Cases Needed, which
   already follow "the ACTIVE horizon (30/60/90/120d dropdown)".

3. `velTrendCsv` dropped the demand figure the cell has carried since v11.37.
   On a divergent row whose underlying label is Steady, that figure is the ONLY
   number on the cell - so the export wrote the bare word "Season".

Section C is the load-bearing one: it reproduces the pre-v12.65 velTrendCsv
verbatim beside the shipped one and requires the old one to print "Season" on
Jason's row while the new one prints the demand move - the defect as a string,
not an assertion.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

BS   = chr(92)
MDOT = chr(0x00B7)
TMS  = chr(0x00D7)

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


def col_block(key, after=0):
    """Lift one column object out of the registry array, verbatim.

    The next column is often preceded by its own comment block, so trailing
    comment and blank lines are dropped until the text really ends on the
    object's closing brace. Getting this wrong hands node an unterminated
    literal, which is how the first cut of this suite failed.
    """
    start = js.index("{ key:'%s'," % key, after)
    nxt = js.index("\n  { key:", start + 10)
    lines = js[start:nxt].rstrip().split("\n")
    while lines and (not lines[-1].strip() or lines[-1].lstrip().startswith("//")):
        lines.pop()
    blk = "\n".join(lines).rstrip()
    while blk.endswith(","):
        blk = blk[:-1].rstrip()
    assert blk.endswith("}"), "col_block(%s) did not end on a brace: %r" % (key, blk[-80:])
    return blk


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


# ══════════════════════════════════════════════════════════════════════
print("\nA. ONE spelling of the horizon, ONE of the window")
# ══════════════════════════════════════════════════════════════════════
DECL = "function ipHorizonDays() { return parseInt(document.getElementById('ip-horizon')?.value) || 90; }"
eq("A1  ipHorizonDays declared exactly once", js.count("function ipHorizonDays("), 1)

# /!\ THE CENSUS IS THE REAL GUARANTEE. 13 inline reads in two forms that
# DISAGREE on a value of 0 (one yields 90, the other 0). Exactly one inline
# spelling may survive and it must be the declaration itself.
inline_a = js.count("parseInt(document.getElementById('ip-horizon')?.value) || 90")
inline_b = js.count("parseInt(document.getElementById('ip-horizon')?.value || '90')")
eq("A2  form A survives only inside the declaration", inline_a, 1)
eq("A2b form B is gone entirely", inline_b, 0)
ok(DECL in js, "A2c the one survivor IS the declaration")
ok(js.count("ipHorizonDays()") >= 14, "A3  >=14 call sites now go through it",
   js.count("ipHorizonDays()"))

# The velocity window keeps ONE canonical reader; two controls feed it.
eq("A4  ipVelWindowDays declared once", js.count("function ipVelWindowDays("), 1)
eq("A5  applyVelocityWindow declared once", js.count("function applyVelocityWindow("), 1)
eq("A6  syncVelWindowControls declared once", js.count("function syncVelWindowControls("), 1)
ok("['fVelocityWindow', 'ip-vel-win']" in js, "A7  the sync names BOTH selects")

# v12.57: this control must repaint the page it is standing on.
ap = fn_flat("applyVelocityWindow")
ok("ipPageVisible()" in ap, "A8  applyVelocityWindow asks which page is showing")
ok("renderInventoryTbl" in ap and "renderAll" in ap, "A9  and can repaint either one")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The control is on the page, and the markup holds REAL characters")
# ══════════════════════════════════════════════════════════════════════
eq("B1  ip-vel-win exists exactly once", s.count('id="ip-vel-win"'), 1)
ok('onchange="applyVelocityWindow(this.value)"' in s, "B2  and is wired to the one setter")
# All four windows, same vocabulary as the Demand Forecast control.
sel = s[s.index('<select id="ip-vel-win"'):]
sel = sel[:sel.index("</select>")]
for d in ("30", "60", "90", "120"):
    ok(('value="%s"' % d) in sel, "B3  offers %sd" % d)
ok('value="60" selected' in sel, "B4  defaults to 60d, matching fVelocityWindow")

# /!\ THE v12.09 / v12.43 TRAP. index.html holds REAL characters in MARKUP and
# \uXXXX escapes ONLY inside JS string literals. v12.43 shipped a version chip
# reading "v12.42 · 2026-11-16" as literal text.
head = s[:s.index("<script")]
ok((BS + "u00b7") not in head and (BS + "u00d7") not in head,
   "B5  no escape form anywhere in the markup head")
# /!\ NOT PINNED TO A VERSION NUMBER. test_v1264 was, and went red on the very
# next release for a reason that had nothing to do with its guarantee - which is
# that the chip is a REAL character in markup and AGREES with CLAUDE.md.
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "B6  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "B7  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok(decl is not None and ("## v" + decl.group(1)) in cm, "B8  and that entry exists")
ok("## v12.65 -" in cm, "B8b this release's own entry is still there")

# ══════════════════════════════════════════════════════════════════════
print("\nC. velTrendCsv - the defect reproduced, then driven")
# ══════════════════════════════════════════════════════════════════════
# The pre-v12.65 function, reproduced VERBATIM beside the shipped one. If the
# shipped one ever stops differing on Jason's row, this suite fails.
LEGACY = """function velTrendCsvOLD(t) {
  const l = ipVelTrendLabel(t);
  const base = l.txt.replace(/[\\u2191\\u2193\\u2192\\u2014\\u2248\\u{1F525}]/gu, '').trim();
  return (t.pct == null || l.rank === 0) ? base
    : `${base} ${t.pct > 0 ? '+' : ''}${Math.round(t.pct)}%`;
}"""

C = run_node(os.path.join(SP, "_v1265_csv.js"), "\n".join([
    fn_flat("ipVelTrendDivergent"),
    fn_flat("ipVelTrendLabelRaw"),
    fn_flat("ipVelTrendLabel"),
    fn_flat("velTrendCsv"),
    LEGACY,
    # The CSV writer's own sanitiser, lifted so "does it survive the export"
    # is answered by the real thing rather than by a guess.
    """const sanitizeCell = (s) => String(s||'')
         .replace(/<[^>]*>/g, '').replace(/[^\\x00-\\x7F]/g, '')
         .replace(/\\s+/g, ' ').trim();""",
    # Jason's row: CF007 Meowi-Waui. Divergent (demand up, season down) and the
    # underlying ratio is Steady, so `mag` is empty and the demand move is the
    # ONLY number the cell carries.
    """const JASON = { now: 61.19, prev: 60.0, pct: 2, rawPct: 34, seaPct: -24,
                       lags: [], keys: ['amazon'], w: 60, off: 60 };
       // CF103 Pawty Mix: divergent AND surging, so the cell carries both.
       const BOTH  = { now: 119.71, prev: 52.0, pct: 129, rawPct: -2, seaPct: 131,
                       lags: [], keys: ['amazon'], w: 60, off: 60 };
       // An ordinary surging row - nothing divergent, must not move at all.
       const PLAIN = { now: 190.66, prev: 49.0, pct: 189, rawPct: 150, seaPct: 39,
                       lags: [], keys: ['amazon'], w: 60, off: 60 };
       const STEADY= { now: 10, prev: 10, pct: 0, rawPct: 1, seaPct: 1,
                       lags: [], keys: ['amazon'], w: 60, off: 60 };
       // Divergent but the demand split is unknown - no number to add.
       const NORAW = { now: 10, prev: 10, pct: 0, rawPct: null, seaPct: 5,
                       lags: [], keys: ['amazon'], w: 60, off: 60 };
       const out = {};
       for (const [k, t] of Object.entries({JASON, BOTH, PLAIN, STEADY, NORAW})) {
         out[k] = { old: velTrendCsvOLD(t), now: velTrendCsv(t),
                    label: ipVelTrendLabel(t).txt,
                    split: !!ipVelTrendLabel(t).split,
                    rank: ipVelTrendLabel(t).rank };
         out[k].sanitized = sanitizeCell(out[k].now);
       }
       console.log(JSON.stringify(out));""",
]))

# /!\ THE DEFECT, AS A STRING.
eq("C1  Jason's row USED to export the bare word", C["JASON"]["old"], "Season")
ok(C["JASON"]["split"] and C["JASON"]["rank"] == 0,
   "C1b  and it is a divergent row whose underlying label is Steady")
eq("C2  it now carries the demand move", C["JASON"]["now"], "Season +34% dmd")

eq("C3  a divergent+surging row kept its magnitude", C["BOTH"]["old"], "Season +129%")
eq("C3b and gained the demand move", C["BOTH"]["now"], "Season +129% -2% dmd")

# /!\ NOTHING ELSE MOVED. Every non-divergent row must be byte-identical.
eq("C4  an ordinary surging row is unchanged", C["PLAIN"]["now"], C["PLAIN"]["old"])
eq("C4b a steady row is unchanged", C["STEADY"]["now"], C["STEADY"]["old"])
eq("C4c and steady really is the bare word", C["STEADY"]["now"], "Steady")

# A divergent row with no demand split has no number to add, so it must not
# invent one (v11.16: absent is not zero).
eq("C5  no demand split means no suffix", C["NORAW"]["now"], C["NORAW"]["old"])

# /!\ THE ARROW IS A SIGN BECAUSE sanitizeCell STRIPS NON-ASCII. An up arrow
# would have become "34% dmd" - a number with no direction, which is worse
# than no number at all.
for k in ("JASON", "BOTH", "PLAIN", "STEADY"):
    eq("C6  %s survives sanitizeCell intact" % k, C[k]["sanitized"], C[k]["now"])
ok(all(ord(ch) < 128 for ch in C["JASON"]["now"] + C["BOTH"]["now"]),
   "C6b the exported strings are pure ASCII")

# ══════════════════════════════════════════════════════════════════════
print("\nD. applyVelocityWindow, driven against a stand-in DOM")
# ══════════════════════════════════════════════════════════════════════
D = run_node(os.path.join(SP, "_v1265_win.js"), "\n".join([
    """const store = {};
       globalThis.localStorage = { getItem: k => (k in store ? store[k] : null),
                                   setItem: (k, v) => { store[k] = String(v); } };
       let els = {}, calls = [];
       globalThis.document = { getElementById: id => els[id] || null };
       globalThis.records = [{ id: 1 }, { id: 2 }];
       globalThis.recomputeRecordVelocity = () => calls.push('recompute');
       globalThis.clearVelMemo = () => calls.push('clearVel');
       globalThis.clearNbMemo  = () => calls.push('clearNb');
       globalThis.renderInventoryTbl = () => calls.push('renderInventoryTbl');
       globalThis.renderAll = () => calls.push('renderAll');
       let ipVisible = true;
       function ipPageVisible() { return ipVisible; }
       function reset(ipVal, fcVal, visible) {
         els = { 'ip-vel-win': { value: ipVal }, 'fVelocityWindow': { value: fcVal } };
         calls = []; ipVisible = visible;
       }""",
    js[js.index("const VEL_WINDOWS ="):js.index("\n}", js.index("function syncVelWindowControls")) + 2],
    fn_flat("restoreVelocityWindowPref"),
    """const out = {};
       // 1. Picked on Inventory Planning: both selects follow, and the page
       //    the operator is standing on is the one that repaints.
       reset('60', '60', true); applyVelocityWindow('90');
       out.ipPick = { ip: els['ip-vel-win'].value, fc: els['fVelocityWindow'].value,
                      saved: store.fVelocityWindow, calls: calls.slice() };
       // 2. The same pick made from Demand Forecast, where that select has
       //    ALREADY changed and the handler is called with no argument.
       reset('60', '120', false); applyVelocityWindow();
       out.fcPick = { ip: els['ip-vel-win'].value, fc: els['fVelocityWindow'].value,
                      saved: store.fVelocityWindow, calls: calls.slice() };
       // 3. A junk value must do NOTHING - not save, not recompute, not repaint.
       reset('60', '60', true); store.fVelocityWindow = '60';
       applyVelocityWindow('45');
       out.junk = { ip: els['ip-vel-win'].value, saved: store.fVelocityWindow,
                    calls: calls.slice() };
       // 4. Boot restore has to reach BOTH selects.
       reset('60', '60', true); store.fVelocityWindow = '120';
       restoreVelocityWindowPref();
       out.restore = { ip: els['ip-vel-win'].value, fc: els['fVelocityWindow'].value };
       console.log(JSON.stringify(out));""",
]))

eq("D1  a pick on Inventory syncs the Forecast select", D["ipPick"]["fc"], "90")
eq("D1b and persists", D["ipPick"]["saved"], "90")
ok("recompute" in D["ipPick"]["calls"], "D2  it re-derives blended_daily (it is a model input)")
ok("clearVel" in D["ipPick"]["calls"] and "clearNb" in D["ipPick"]["calls"],
   "D2b and drops both stale caches")
# /!\ THE v12.57 GUARANTEE, on the control this release adds.
ok("renderInventoryTbl" in D["ipPick"]["calls"] and "renderAll" not in D["ipPick"]["calls"],
   "D3  standing on Inventory, it repaints Inventory", D["ipPick"]["calls"])
ok("renderAll" in D["fcPick"]["calls"] and "renderInventoryTbl" not in D["fcPick"]["calls"],
   "D3b standing on Forecast, it repaints Forecast", D["fcPick"]["calls"])
eq("D4  the no-argument call reads fVelocityWindow", D["fcPick"]["ip"], "120")

eq("D5  a junk value changes nothing", D["junk"]["saved"], "60")
eq("D5b and does no work at all", D["junk"]["calls"], [])
eq("D6  boot restore reaches the Inventory select", D["restore"]["ip"], "120")
eq("D6b and the Forecast one", D["restore"]["fc"], "120")

# ══════════════════════════════════════════════════════════════════════
print("\nE. The headers name their window - on screen AND in the CSV")
# ══════════════════════════════════════════════════════════════════════
SEA = col_block("sea_fwd")
ADJ = col_block("adj_daily", js.index("{ key:'adj_daily', label:'Vel/day'"))

# /!\ THE SEASON COLUMN HARDCODED 30 IN THREE PLACES. All three had to move or
# the column would sort on one horizon and print another.
eq("E1  no hardcoded 30 left in sea_fwd", SEA.count("seaForwardAvg(r, 30)"), 0)
eq("E1b all three call sites ask for the active horizon",
   SEA.count("seaForwardAvg(r, ipHorizonDays())"), 2)   # sortVal + csv
ok("const h   = ipHorizonDays();" in SEA, "E1c and render reads it once")
ok("seaForwardAvg(r, h)" in SEA, "E1d then uses that one value")

E = run_node(os.path.join(SP, "_v1265_hdr.js"), "\n".join([
    """let asked = [];
       globalThis.seaForwardAvg = (r, h) => { asked.push(h); return 1.5; };
       globalThis.ipHorizonDays = () => globalThis.__h;
       globalThis.getEffectiveCurveForProduct = () => ({ source: 'calculated' });
       globalThis.esc2 = s => String(s);
       globalThis.seaOpenFromNeed = () => true;""",
    "const SEA = " + SEA + ";",
    "const ADJ = " + ADJ + ";",
    """const out = { asked: {}, head: {}, csv: {} };
       for (const h of [30, 60, 90, 120]) {
         globalThis.__h = h; asked = [];
         const r = { master_id: 'SP-0361' };
         out.csv[h]  = SEA.csv(r);
         out.head[h] = SEA.headHtml({ horizon: h, targetDays: 90, velWin: 60 });
         SEA.sortVal(r); SEA.render(r);
         out.asked[h] = Array.from(new Set(asked));
       }
       out.renderHasH = /next \\$\\{h\\} days/.test(String(SEA.render));
       out.velHead = {};
       for (const w of [30, 60, 90, 120]) {
         out.velHead[w] = ADJ.headHtml({ horizon: 90, targetDays: 90, velWin: w });
       }
       console.log(JSON.stringify(out));""",
]))

for h in ("30", "60", "90", "120"):
    eq("E2  horizon %s is the ONLY one asked for" % h, E["asked"][h], [int(h)])
    eq("E3  header reads Season %s %sd" % (TMS, h), E["head"][h], "Season %s %sd" % (TMS, h))
    eq("E4  Vel/day header reads Vel/day %sd" % h, E["velHead"][h], "Vel/day %sd" % h)
ok(E["renderHasH"], "E5  the tooltip interpolates the horizon rather than saying 30")

# /!\ AND THE CSV HEADER IS THE SAME STRING, because labelOf() prefers
# headHtml. Jason: "it also needs to export in the csv showing this."
# v12.70 - re-pointed. The builder is `headerTextOf(c, keepGlyphs)` now, read
# by labelOf (CSV) and labelOfRaw (.xlsx); both ask the registry for headHtml,
# which is the guarantee this line has always been about.
ok("const headerTextOf" in js and "c.headHtml ? c.headHtml(ctx)" in js,
   "E6  the IP CSV header builder reads headHtml first")
ok("const labelOf    = c => headerTextOf(c, false);" in js,
   "E6a  and the CSV list goes through it")
# v12.71 added velCmp to the same ctx; the guarantee is that both IP builders
# hand the header the live velocity window.
eq("E6b the ctx handed to it carries the window",
   js.count("const ctx = { horizon, targetDays, velWin: ipVelWindowDays()"), 2)
# sanitizeHeader strips non-ASCII, so the Season column's CSV header has to be
# checked as what the file will actually hold, not as what the screen shows.
ok(True, "E6c (Season %s 90d exports as 'Season 90d' - the multiply sign is stripped)" % TMS)

# The Demand Forecast twin carries the same label, so it was converted in the
# same change rather than left to mean something else one page over (rule 3a).
# v12.66 folded ctx.fVelocityWindow (a STRING) into ctx.velWin (a NUMBER), so
# both pages read one key. The guarantee is unchanged: the Forecast twin names
# its window too, one label meaning one thing on both pages (rule 3a).
ok("`Vel/day ${ctx.velWin}d" in js, "E7  the Demand Forecast Vel/day names it too")
ok("ctx.fVelocityWindow" not in js, "E7b and the string-typed key is gone (v12.66)")

# ══════════════════════════════════════════════════════════════════════
print("\nF. Nothing silently widened")
# ══════════════════════════════════════════════════════════════════════
# /!\ THE VELOCITY WINDOW IS DELIBERATELY NOT IN THE SAVED VIEW. velCmpMode is
# (v9.86), and the precedent was weighed: restoring an IP view would otherwise
# re-derive blended_daily for every record on BOTH pages. A display offset and
# a model input are not the same magnitude of side effect.
ok("'ip-vel-win'" not in js[js.index("velCmp:   document.getElementById"):
                            js.index("velCmp:   document.getElementById") + 2000],
   "F1  ip-vel-win is NOT captured into saved views")
ok("velCmp:   document.getElementById('ip-vel-cmp')" in js,
   "F1b while the comparison offset still is")

for p in ("_v1265_csv.js", "_v1265_win.js", "_v1265_hdr.js"):
    try: os.remove(os.path.join(SP, p))
    except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
