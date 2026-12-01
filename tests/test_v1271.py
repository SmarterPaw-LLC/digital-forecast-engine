#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.71 - the trend headers name the comparison, and Vel vs stops offering
settings that mute the column.

- **Jason:** *"you need to read all the controls on a page when you make an
  update. the VEL VS drop down used to control the Vel Trend Dimension (and it
  still does) but the column header is still based on the VELOCITY drop-down.
  the VEL VS probably doesn't make sense to keep now, right?"*

He is right about the header. On the question: it DOES make sense, but only in
the settings that do not overlap. The two controls are a LENGTH and an OFFSET,
and a trend is the ratio of two windows of that length, `offset` days apart:

    current  ages [0, win)        prior  ages [offset, offset + win)

/!\ SO WHEN offset < win THE TWO WINDOWS SHARE DATA. At the settings in his
screenshot - 60d window, "30d ago" - they share 30 of 60 days, so every reading
in that column was about half its true size. The warning has been in the
control's tooltip since v9.86, which is not enough.

Section B is the load-bearing one: it computes the shared days from the real
offset resolver rather than asserting them.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

BS   = chr(92)
MDOT = chr(0x00B7)
ARR  = chr(0x2190)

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
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


DOM = """
let store = {}, els = {};
globalThis.localStorage = { getItem: k => (k in store ? store[k] : null),
                            setItem: (k, v) => { store[k] = String(v); } };
globalThis.document = { getElementById: id => els[id] || null };
function mkSel(id, values, value) {
  const options = values.map(v => ({ value: v, disabled: false, title: '' }));
  return { id, options, value, tagName: 'SELECT' };
}
function fresh(win, cmp) {
  store = { velCmpMode: cmp, fVelocityWindow: String(win) };
  els = {
    'fVelocityWindow': { value: String(win) },
    'ip-vel-cmp': mkSel('ip-vel-cmp', ['prior','30','90','365'], cmp),
    'fc-vel-cmp': mkSel('fc-vel-cmp', ['prior','30','90','365'], cmp),
  };
}
function snapshot(id) {
  const el = els[id];
  return { value: el.value,
           disabled: el.options.filter(o => o.disabled).map(o => o.value),
           titles: Object.fromEntries(el.options.map(o => [o.value, o.title])) };
}
"""

CORE = "\n".join([
    fn_flat("ipVelWindowDays"), fn_flat("ipVelCompareMode"),
    fn_flat("ipVelCmpOverlaps"), fn_flat("ipVelCmpShort"),
    fn_flat("syncVelCmpOptions"), fn_flat("ipVelCompareOffset"),
])

# ══════════════════════════════════════════════════════════════════════
print("\nA. The overlap rule")
# ══════════════════════════════════════════════════════════════════════
A = run_node(os.path.join(SP, "_v1271_a.js"), "\n".join([
    DOM, CORE,
    """const WINS = [30, 60, 90, 120], MODES = ['prior','30','90','365'];
       const out = { overlaps: {}, offsets: {}, short: {} };
       for (const w of WINS) {
         out.overlaps[w] = MODES.filter(m => ipVelCmpOverlaps(m, w));
         fresh(w, 'prior');
         out.offsets[w] = Object.fromEntries(MODES.map(m => {
           store.velCmpMode = m; return [m, ipVelCompareOffset(w)];
         }));
       }
       for (const m of MODES) { fresh(60, m); out.short[m] = ipVelCmpShort(); }
       console.log(JSON.stringify(out));""",
]))

eq("A1  at a 30d window nothing overlaps", A["overlaps"]["30"], [])
eq("A1b at 60d, '30d ago' does", A["overlaps"]["60"], ["30"])
eq("A1c at 90d, still just '30d ago'", A["overlaps"]["90"], ["30"])
eq("A1d at 120d, both 30 and 90", A["overlaps"]["120"], ["30", "90"])
# /!\ 'prior' IS offset == win EXACTLY, so it is the one always-valid setting.
ok(all("prior" not in v for v in A["overlaps"].values()),
   "A2  /!\\ 'prior' never overlaps, at any window")
ok(all("365" not in v for v in A["overlaps"].values()),
   "A2b and neither does a year, since the window caps at 120d")
eq("A3  'prior' really resolves to the window length", A["offsets"]["60"]["prior"], 60)
eq("A3b and a fixed offset to itself", A["offsets"]["60"]["30"], 30)
eq("A4  the short forms", A["short"],
   {"prior": "prior", "30": "30d", "90": "90d", "365": "1y"})

# ══════════════════════════════════════════════════════════════════════
print("\nB. /!\\ HIS SETTING, AS A NUMBER")
# ══════════════════════════════════════════════════════════════════════
B = run_node(os.path.join(SP, "_v1271_b.js"), "\n".join([
    DOM, CORE,
    """// windows as half-open age ranges, exactly as ipVelWindow treats them
       function shared(win, mode) {
         fresh(win, mode);
         const off = ipVelCompareOffset(win);
         const lo = Math.max(0, off), hi = Math.min(win, off + win);
         return Math.max(0, hi - lo);
       }
       console.log(JSON.stringify({
         his:     shared(60, '30'),     // 60d window, "30d ago"
         prior60: shared(60, 'prior'),
         w120o30: shared(120, '30'),
         w30o30:  shared(30, '30'),
         year:    shared(60, '365'),
       }));""",
]))
eq("B1  /!\\ 60d window vs '30d ago' shares 30 of its 60 days", B["his"], 30)
eq("B2  'prior' shares none", B["prior60"], 0)
eq("B2b nor does a year ago", B["year"], 0)
eq("B3  120d vs '30d ago' shares 90 of 120 - three quarters", B["w120o30"], 90)
eq("B3b and at a 30d window '30d ago' IS prior, sharing none", B["w30o30"], 0)

# ══════════════════════════════════════════════════════════════════════
print("\nC. The control stops offering them")
# ══════════════════════════════════════════════════════════════════════
C = run_node(os.path.join(SP, "_v1271_c.js"), "\n".join([
    DOM, CORE,
    """const out = {};
       fresh(60, '30'); out.fellBack = syncVelCmpOptions();
       out.at60 = snapshot('ip-vel-cmp'); out.at60fc = snapshot('fc-vel-cmp');
       out.persisted = store.velCmpMode;
       fresh(30, '30'); syncVelCmpOptions(); out.at30 = snapshot('ip-vel-cmp');
       fresh(120, '90'); syncVelCmpOptions(); out.at120 = snapshot('ip-vel-cmp');
       fresh(60, 'prior'); out.noFallback = syncVelCmpOptions();
       out.priorKept = snapshot('ip-vel-cmp').value;
       console.log(JSON.stringify(out));""",
]))
eq("C1  at 60d, '30d ago' is disabled", C["at60"]["disabled"], ["30"])
ok("share 30 of their 60 days" in C["at60"]["titles"]["30"],
   "C1b /!\\ with the reason, as a number", C["at60"]["titles"]["30"])
eq("C1c and a valid option carries no warning", C["at60"]["titles"]["prior"], "")
# /!\ A LIVE SELECTION THAT BECAME INVALID FALLS BACK, AND PERSISTS.
ok(C["fellBack"], "C2  it reports that it had to move the selection")
eq("C2b and lands on the always-valid one", C["at60"]["value"], "prior")
eq("C2c persisted, so a reload does not restore the muted state",
   C["persisted"], "prior")
eq("C3  both selects follow", C["at60fc"]["value"], "prior")
eq("C4  at a 30d window nothing is disabled", C["at30"]["disabled"], [])
eq("C5  at 120d both 30 and 90 are", C["at120"]["disabled"], ["30", "90"])
ok(not C["noFallback"], "C6  a valid selection is left alone")
eq("C6b and kept", C["priorKept"], "prior")

# ══════════════════════════════════════════════════════════════════════
print("\nD. The programmatic path is guarded too")
# ══════════════════════════════════════════════════════════════════════
guard = fn_flat("setVelCmpMode")
ok("ipVelCmpOverlaps" in guard,
   "D1  /!\\ setVelCmpMode refuses an overlapping offset")
ok("v = 'prior'" in guard, "D1b by falling back to the always-valid one")
ok("syncVelCmpOptions" in fn_flat("syncVelCmpControls"),
   "D2  and a saved-view restore re-applies the rule")
ok("syncVelCmpOptions" in fn_flat("applyVelocityWindow"),
   "D3  a longer window rebuilds the offer before anything recomputes")

# ══════════════════════════════════════════════════════════════════════
print("\nE. The headers name BOTH controls - and only where both apply")
# ══════════════════════════════════════════════════════════════════════
eq("E1  ctx carries the comparison in all three builders",
   js.count("velCmp: ipVelCmpShort()"), 3)

E = run_node(os.path.join(SP, "_v1271_e.js"), "\n".join([
    "const H = {",
    "  now:     ctx => `Vel Now ${ctx.velWin}d`,",
    "  prior:   ctx => `Vel Prior ${ctx.velWin}d " + BS + "u2190 ${ctx.velCmp}`,",
    "  delta:   ctx => `" + BS + "u0394 Vel/day ${ctx.velWin}d vs ${ctx.velCmp}`,",
    "  trend:   ctx => `Vel Trend ${ctx.velWin}d vs ${ctx.velCmp}`,",
    "};",
    """const out = {};
       for (const [w, c] of [[60,'prior'],[30,'90d'],[120,'1y']]) {
         out[w] = Object.fromEntries(Object.entries(H).map(([k, f]) =>
           [k, f({ velWin: w, velCmp: c })]));
       }
       console.log(JSON.stringify(out));""",
]))
eq("E2  at 60d vs prior", E["60"]["trend"], "Vel Trend 60d vs prior")
eq("E2b at 30d vs 90d", E["30"]["delta"], "Δ Vel/day 30d vs 90d")
eq("E2c at 120d vs a year", E["120"]["prior"], "Vel Prior 120d " + ARR + " 1y")

# /!\ Vel Now IS DELIBERATELY UNCHANGED. It is the current window only; the
# offset does not touch it, and naming the comparison there would be the same
# error one column over.
eq("E3  /!\\ Vel Now names the window only", E["60"]["now"], "Vel Now 60d")
ok("`Vel Now ${ctx.velWin}d`" in js, "E3b and the shipped header agrees")
ok("Vel Now ${ctx.velWin}d vs" not in js, "E3c no comparison was added to it")
# The sparkline follows the HORIZON (v12.59), not either of these.
ok("`Sparkline ${velSparkWeeks(ipSparkHorizon())}w`" in js,
   "E4  and the sparkline still follows the Horizon control")

for lbl in ("Vel Prior ${ctx.velWin}d " + BS + "u2190 ${ctx.velCmp}",
            BS + "u0394 Vel/day ${ctx.velWin}d vs ${ctx.velCmp}",
            BS + "u0394 Vel % ${ctx.velWin}d vs ${ctx.velCmp}",
            "Vel Trend ${ctx.velWin}d vs ${ctx.velCmp}"):
    eq("E5  '%s' in BOTH registries" % lbl.split("$")[0].strip(),
       js.count("`" + lbl + "`"), 2)
eq("E5b and the per-channel header, generated once",
   js.count("`${_c.label} Trend ${ctx.velWin}d vs ${ctx.velCmp}`"), 1)

# /!\ NOT PINNED TO A VERSION NUMBER (the test_v1264 lesson); E7 below is the
# guarantee - the chip and CLAUDE.md agree.
ok(re.search(r"v\d+\.\d+\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s),
   "E6  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "E7  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok("## v12.71 -" in cm, "E8  and this release's entry exists")

for p in ("_v1271_a.js", "_v1271_b.js", "_v1271_c.js", "_v1271_e.js"):
    try: os.remove(os.path.join(SP, p))
    except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
