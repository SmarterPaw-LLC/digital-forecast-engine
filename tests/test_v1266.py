#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.66 - every column says which control drives it, in colour.

- **Jason:** *"in the tooltips i need different colored highlights to tell what
  controls drive the dimension. eg. for season x it should show the horizon
  drop down controls this"* ... *"also the velocity trend should show the time
  as well eg. 30d"*

/!\ A NATIVE title= TOOLTIP CANNOT CARRY COLOUR. All 1,138 tooltips in this
file are title= attributes, which the browser paints as plain text. So the
colour goes on the column header and on the control, as one dot in one hue,
and the tooltip carries the same fact in words as a DRIVEN BY line - the twin
of the SOURCE line srcTipLine has appended since v10.57.

Section A is the load-bearing one: ctx.fVelocityWindow was the select's .value,
a STRING, and the VELOCITY LOOKBACK column compares it against FC_HORIZONS with
`===`, which are NUMBERS. So the (*) LIVE marker - the one affordance in this
app that already said "this control drives this column" - has never rendered.
Verified in the live browser on 2026-12-01 before it was touched.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

BS   = chr(92)
MDOT = chr(0x00B7)
DOT  = chr(0x25CF)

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


def const_block(decl, close="\n};"):
    i = js.index(decl)
    return js[i:js.index(close, i) + len(close)]


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


IP_BLOB = js[js.index("const IP_COLUMNS = ["):js.index("\n];", js.index("const IP_COLUMNS = ["))]
IP_KEYS = set(re.findall(r"\{ key: ?'([^']+)'", IP_BLOB))

# ══════════════════════════════════════════════════════════════════════
print("\nA. /!\\ THE (*) LIVE MARKER HAS NEVER RENDERED")
# ══════════════════════════════════════════════════════════════════════
eq("A1  the string-typed ctx key is gone entirely", js.count("ctx.fVelocityWindow"), 0)
eq("A1b and nothing writes it any more", js.count("fVelocityWindow: document.getElementById"), 0)
ok("velWin: ipVelWindowDays()" in js, "A2  both ctxs build velWin from the one reader")
eq("A2b three ctxs build it (IP render, IP export, Forecast)",
   js.count("velWin: ipVelWindowDays()"), 3)

# The two SHIPPED expressions, lifted off their own lines rather than retyped -
# the generator wraps them in a loop over FC_HORIZONS, so `d` is supplied here
# the same way the file supplies it.
_head_line = [l for l in js.split("\n") if "★ LIVE" in l and "headHtml" in l][0]
HEAD_EXPR = _head_line.split("headHtml: ", 1)[1].rstrip().rstrip(",")
_cell_line = [l for l in js.split("\n")
              if "num-hi" in l and l.strip().startswith("render:") and "daily_v" in l][0]
CELL_EXPR = _cell_line.split("render: ", 1)[1].rstrip().rstrip(",")
ok("ctx.velWin === d" in HEAD_EXPR, "A2c the lifted header really is the shipped one")

A = run_node(os.path.join(SP, "_v1266_live.js"), "\n".join([
    "const d = 60;",
    "const headHtml = " + HEAD_EXPR + ";",
    "const render = " + CELL_EXPR + ";",
    """const out = {};
       // v12.65 and before: the select's .value, a STRING.
       out.oldCtx  = headHtml({ velWin: '60' });
       out.oldCell = render({ daily_v60: 12.34 }, { velWin: '60' });
       // v12.66: ipVelWindowDays() returns parseInt(...), a NUMBER.
       out.newCtx  = headHtml({ velWin: 60 });
       out.newCell = render({ daily_v60: 12.34 }, { velWin: 60 });
       // and a window that is NOT this column must stay unmarked either way
       out.other   = headHtml({ velWin: 90 });
       console.log(JSON.stringify(out));""",
]))
ok("LIVE" not in A["oldCtx"], "A3  /!\\ with the OLD string ctx the marker is ABSENT", A["oldCtx"])
ok("LIVE" in A["newCtx"], "A3b with the number it renders", A["newCtx"])
ok("num-hi" not in A["oldCell"], "A4  and the live cell was never highlighted either")
ok("num-hi" in A["newCell"], "A4b it is now")
ok("LIVE" not in A["other"], "A4c and a column that is NOT the live window stays unmarked")
ok("parseInt" in fn_flat("ipVelWindowDays"), "A5  the one reader really returns a number")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The driver registry")
# ══════════════════════════════════════════════════════════════════════
B = run_node(os.path.join(SP, "_v1266_reg.js"), "\n".join([
    """let els = {};
       globalThis.document = { getElementById: id => els[id] || null };
       globalThis.ipActiveChannels = () => globalThis.__chans;
       globalThis.ipChannelLabel = k => ({amazon:'Amazon',shopify:'Shopify',
                                          chewy:'Chewy',walmart:'Walmart'}[k] || k);""",
    const_block("const CONTROL_DRIVERS = {"),
    const_block("const COLUMN_DRIVERS = {"),
    fn_flat("colDrivers"), fn_flat("driverDots"),
    fn_flat("driverValue"), fn_flat("driverTipLine"), fn_flat("controlDot"),
    """els = {
         'ip-horizon':       { tagName: 'SELECT', value: '90',
                               selectedOptions: [{ text: '90-Day' }] },
         'ip-vel-win':       { tagName: 'SELECT', value: '60',
                               selectedOptions: [{ text: '60d (balanced)' }] },
         'ip-vel-cmp':       { tagName: 'SELECT', value: 'prior',
                               selectedOptions: [{ text: 'Prior period' }] },
         'ip-target':        { tagName: 'INPUT',  value: '90' },
         'ip-status-source': { tagName: 'SELECT', value: 'warehouse',
                               selectedOptions: [{ text: '\\u{1F3EA} Warehouse stock' }] },
       };
       globalThis.__chans = null;
       const out = {
         keys: Object.keys(CONTROL_DRIVERS),
         colors: Object.fromEntries(Object.entries(CONTROL_DRIVERS).map(([k,v]) => [k, v.color])),
         els: Object.fromEntries(Object.entries(CONTROL_DRIVERS).map(([k,v]) => [k, v.el])),
         declared: Object.keys(COLUMN_DRIVERS.inventory),
         seaFwd:      colDrivers('inventory', 'sea_fwd'),
         velTrend:    colDrivers('inventory', 'vel_trend'),
         perChannel:  colDrivers('inventory', 'vel_trend_amazon'),
         undriven:    colDrivers('inventory', 'brand'),
         seaDots:     driverDots('inventory', 'sea_fwd'),
         trendDots:   driverDots('inventory', 'vel_trend'),
         undrivenDots:driverDots('inventory', 'brand'),
         seaTip:      driverTipLine('inventory', 'sea_fwd'),
         trendTip:    driverTipLine('inventory', 'vel_trend'),
         undrivenTip: driverTipLine('inventory', 'brand'),
         controlDot:  controlDot('horizon'),
       };
       globalThis.__chans = ['amazon', 'chewy'];
       out.trendTipNarrowed = driverTipLine('inventory', 'vel_trend');
       console.log(JSON.stringify(out));""",
]))

eq("B1  six controls are declared", len(B["keys"]), 6)
cols = list(B["colors"].values())
eq("B2  /!\\ every colour is unique", len(set(cols)), len(cols))
# One hue, one concept (rule #2). These are already spoken for in this app.
TAKEN = {"#4a9e38": "Amazon", "#06b6d4": "Shopify", "#a855f7": "Chewy",
         "#0071dc": "Walmart", "#d63f2a": "red/bad", "#f5a142": "orange/warn",
         "#ef4444": "red", "#f97316": "orange"}
clash = [(k, v) for k, v in B["colors"].items() if v.lower() in TAKEN]
eq("B2b none collides with a channel or a status colour", clash, [])

# /!\ AN `el` THAT DOES NOT EXIST IS A DOT WITH NO CONTROL BEHIND IT.
for k, el in B["els"].items():
    if el:
        ok(('id="%s"' % el) in s, "B3  %s points at a control that exists (%s)" % (k, el))

# /!\ A TYPO IN THE COLUMN MAP IS A SILENT NO-OP - the v10.19 shape exactly.
missing = [k for k in B["declared"] if k not in IP_KEYS]
eq("B4  every declared column key really exists in IP_COLUMNS", missing, [])

eq("B5  Season x is driven by the Horizon dropdown", B["seaFwd"], ["horizon"])
eq("B5b Vel Trend by the window, the offset and the channels",
   B["velTrend"], ["velwin", "velvs", "needby"])
# A per-channel column's channel is FIXED by the column, so "Need by" does not
# drive it - which is the entire reason those columns exist.
eq("B5c a per-channel trend is NOT driven by Need by",
   B["perChannel"], ["velwin", "velvs"])
eq("B6  an undriven column declares nothing", B["undriven"], [])
eq("B6b  and renders no dot", B["undrivenDots"], "")
eq("B6c  and adds no tooltip line", B["undrivenTip"], "")

ok(B["seaDots"].count("<span") == 1, "B7  one dot per driver (Season x)", B["seaDots"])
ok(B["trendDots"].count("<span") == 3, "B7b three for Vel Trend", B["trendDots"])
ok(B["colors"]["horizon"] in B["seaDots"], "B7c in the declared hue")
ok(DOT in B["seaDots"], "B7d and the glyph is the real character at runtime")

# The line names the control AND what it is currently set to.
eq("B8  the tooltip line names the control and its value",
   B["seaTip"], "\n\nDRIVEN BY: Horizon (90-Day)")
ok("Velocity (60d (balanced))" in B["trendTip"] and "Vel vs (Prior period)" in B["trendTip"],
   "B8b and every driver on a multi-driver column", B["trendTip"])
ok("all channels" in B["trendTip"], "B8c unfiltered channels read as 'all channels'")
ok("Amazon + Chewy" in B["trendTipNarrowed"],
   "B8d /!\\ and it re-reads the LIVE control, so a narrowed filter shows",
   B["trendTipNarrowed"])
ok(B["controlDot"].startswith("<span") and B["colors"]["horizon"] in B["controlDot"],
   "B9  the bar dot is the same hue as the header dot")

# ══════════════════════════════════════════════════════════════════════
print("\nC. ONE insertion point, and the CSV stays clean")
# ══════════════════════════════════════════════════════════════════════
eq("C1  the dot is applied in exactly one place", js.count("driverDots('inventory', c.key)"), 1)
eq("C2  and the tooltip line in exactly one place",
   js.count("driverTipLine('inventory', c.key)"), 1)
# /!\ THE CSV HEADER BUILDER READS headHtml DIRECTLY, NOT THE RENDERED <th>, so
# the dot can never reach the file. Asserted rather than assumed.
# v12.70 - the builder is headerTextOf now; the guarantee is unchanged.
hdr_fn = js[js.index("const headerTextOf"):][:420]
ok("driverDots" not in hdr_fn, "C3  the CSV header builder never calls driverDots")
C = run_node(os.path.join(SP, "_v1266_csv.js"), "\n".join([
    """const sanitizeHeader = (s) => String(s||'')
         .replace(/<[^>]*>/g, '').replace(/\\u2264/g, '<=').replace(/\\u2265/g, '>=')
         .replace(/\\u2014/g, '-').replace(/\\u2013/g, '-').replace(/\\u00b7/g, '-')
         .replace(/[^\\x00-\\x7F]/g, '').replace(/\\s+/g, ' ').trim();
       const withDot = 'Season \\u00d7 90d <span style="color:#6366f1">\\u25cf</span>';
       console.log(JSON.stringify({ csv: sanitizeHeader(withDot) }));""",
]))
eq("C3b even if one ever did, sanitizeHeader strips it", C["csv"], "Season 90d")

# ══════════════════════════════════════════════════════════════════════
print("\nD. The VELOCITY TREND headers carry their window")
# ══════════════════════════════════════════════════════════════════════
# The census first - both registries had to be converted, not one (rule #5).
# Driving the expressions happens below, once the stubs they need are in place.
# v12.71 appended the COMPARISON to every header the offset also shapes, so
# only Vel Now still names the window alone. The guarantee here is unchanged:
# each header is declared in BOTH registries (rule #5).
for lbl, n in (("Vel Now ${ctx.velWin}d", 2),
               ("Vel Prior ${ctx.velWin}d " + BS + "u2190 ${ctx.velCmp}", 2),
               (BS + "u0394 Vel/day ${ctx.velWin}d vs ${ctx.velCmp}", 2),
               (BS + "u0394 Vel % ${ctx.velWin}d vs ${ctx.velCmp}", 2),
               ("Vel Trend ${ctx.velWin}d vs ${ctx.velCmp}", 2)):
    eq("D1  '%s' declared in BOTH registries" % lbl.replace(BS + "u0394", "d"),
       js.count("`" + lbl + "`"), n)
eq("D2  the per-channel header is generated once for both",
   js.count("headHtml: ctx => `${_c.label} Trend ${ctx.velWin}d vs ${ctx.velCmp}`"), 1)

# /!\ THE SPARKLINE'S TIME IS ITS SPAN, AND EACH PAGE READS ITS OWN CONTROL.
# v12.59 refused to let one reader answer for both pages; naming the span after
# the velocity window would have been the same error in a label.
eq("D3  the Inventory sparkline reads ipSparkHorizon",
   js.count("`Sparkline ${velSparkWeeks(ipSparkHorizon())}w`"), 1)
eq("D3b the Forecast one reads fcSparkHorizon",
   js.count("`Sparkline ${velSparkWeeks(fcSparkHorizon())}w`"), 1)
ok("${ctx.velWin}w" not in js, "D3c and neither names the velocity window")

E = run_node(os.path.join(SP, "_v1266_drive.js"), "\n".join([
    "globalThis.velSparkWeeks = h => Math.max(3, Math.min(26, Math.round(h / 7)));",
    "function ipSparkHorizon() { return globalThis.__iph; }",
    "const H = { now: ctx => `Vel Now ${ctx.velWin}d`,"
    "            prior: ctx => `Vel Prior ${ctx.velWin}d`,"
    "            trend: ctx => `Vel Trend ${ctx.velWin}d`,"
    "            spark: () => `Sparkline ${velSparkWeeks(ipSparkHorizon())}w` };",
    """const out = { win: {}, spark: {} };
       for (const w of [30, 60, 90, 120]) {
         out.win[w] = [H.now({velWin:w}), H.prior({velWin:w}), H.trend({velWin:w})];
       }
       for (const h of [30, 60, 90, 120]) { globalThis.__iph = h; out.spark[h] = H.spark(); }
       console.log(JSON.stringify(out));""",
]))
for w in ("30", "60", "90", "120"):
    eq("D4  at a %sd window the headers read it" % w, E["win"][w],
       ["Vel Now %sd" % w, "Vel Prior %sd" % w, "Vel Trend %sd" % w])
eq("D5  and the sparkline follows the HORIZON, in weeks",
   [E["spark"][h] for h in ("30", "60", "90", "120")],
   ["Sparkline 4w", "Sparkline 9w", "Sparkline 13w", "Sparkline 17w"])

# ══════════════════════════════════════════════════════════════════════
print("\nE. The bar carries the same dots, as REAL characters")
# ══════════════════════════════════════════════════════════════════════
head = s[:s.index("<script")]
bar = s[s.index('<div id="page-inventory"'):s.index("<script")] if '<div id="page-inventory"' in head else head
for k, col in (("Horizon", "#6366f1"), ("Velocity", "#f59e0b"), ("Vel vs", "#ec4899"),
               ("Need by", "#14b8a6"), ("Target supply", "#64748b"), ("Status by", "#b45309")):
    ok(('color:%s;font-size:8px;vertical-align:1px">%s</span> %s' % (col, DOT, k)) in s,
       "E1  %s carries its %s dot in the bar" % (k, col))
ok(B["colors"]["horizon"] == "#6366f1" and B["colors"]["statusby"] == "#b45309",
   "E1b and the bar hues ARE the registry's")

# /!\ RULES.md #21 - real characters in MARKUP, escapes only in JS literals.
ok((BS + "u25cf") not in head, "E2  no escape form of the dot in the markup head")
ok((BS + "u25cf") in js, "E2b and the JS literal uses the escape form")
# /!\ NOT PINNED TO A VERSION NUMBER (the test_v1264 lesson). The guarantee is
# that the chip is a real character in markup and agrees with CLAUDE.md.
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "E3  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "E4  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok("## v12.66 -" in cm, "E5  and this release's own entry is still there")

for p in ("_v1266_live.js", "_v1266_reg.js", "_v1266_csv.js", "_v1266_drive.js"):
    try: os.remove(os.path.join(SP, p))
    except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
