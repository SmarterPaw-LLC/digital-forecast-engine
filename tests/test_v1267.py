#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.67 - a real tooltip layer, so the DRIVEN BY controls can be coloured.

- **Jason:** *"these dots are small, they are fine here, but there should color
  coding IN THE TOOLTIP to call attention to the controls"*

v12.66 said a native `title=` cannot carry colour. That is true, and it is why
this release replaces it on the Inventory Planning header row with a real
element. It is the FIRST hover tooltip in this app - every other popup here is
a click target - so it exists in exactly one place and nothing else is
converted.

Section C is the load-bearing one: the header must NEVER end up with no tooltip
at all. If the layer cannot be created the renderer falls back to `title=`,
with the DRIVEN BY line put back into the text, and that branch is driven.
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


# A stand-in DOM, small enough to read and real enough that the shipped
# functions run unmodified.
DOM = """
function mkEl(id) {
  return { id, style: {}, isConnected: true, innerHTML: '', _attrs: {},
           tagName: 'DIV', offsetWidth: 300, offsetHeight: 120,
           listeners: {},
           setAttribute(k, v) { this._attrs[k] = String(v); },
           getAttribute(k) { return (k in this._attrs) ? this._attrs[k] : null; },
           addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
           contains() { return true; },
           appendChild(c) { c.isConnected = true; return c; } };
}
let REG = {}, CREATED = [], BODY = mkEl('body');
globalThis.window = { innerWidth: 1600, innerHeight: 900,
                      addEventListener: (t, f) => { (globalThis.__win = globalThis.__win || {})[t] = f; } };
globalThis.document = {
  body: BODY,
  getElementById: id => REG[id] || null,
  createElement: () => { const e = mkEl(''); CREATED.push(e); return e; },
};
// the module-scope state the shipped functions close over
let _ipTipEl = null;
let _ipTipBound = false;
"""

ESC2 = fn_flat("esc2")

# ══════════════════════════════════════════════════════════════════════
print("\nA. The layer exists once, and cannot eat its own hover")
# ══════════════════════════════════════════════════════════════════════
eq("A1  ipTipLayer declared once", js.count("function ipTipLayer("), 1)
layer = fn_flat("ipTipLayer")
ok("pointer-events:none" in layer,
   "A2  /!\\ pointer-events:none - the layer must not steal the hover drawing it")
ok("return null" in layer, "A3  and it returns null rather than throwing")
ok("isConnected" in layer, "A3b it re-creates the element if it was torn out of the DOM")

A = run_node(os.path.join(SP, "_v1267_a.js"), "\n".join([
    DOM, ESC2,
    fn_flat("ipTipLayer"),
    """const a = ipTipLayer(), b = ipTipLayer();
       const out = { same: a === b, created: CREATED.length, id: a.id,
                     css: a.style.cssText, hidden: a.style.cssText.includes('display:none') };
       // torn out of the DOM (a theme swap, a re-mount): it must come back
       a.isConnected = false;
       const c = ipTipLayer();
       out.recreated = (c !== a) && CREATED.length === 2;
       console.log(JSON.stringify(out));""",
]))
ok(A["same"], "A4  two calls return the SAME element")
eq("A4b only one is ever created", A["created"], 1)
eq("A4c and it has the id the stylesheet would target", A["id"], "ip-tip")
ok(A["hidden"], "A5  it starts hidden")
ok(A["recreated"], "A5b but is rebuilt if it leaves the DOM")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The colour is IN the tooltip")
# ══════════════════════════════════════════════════════════════════════
B = run_node(os.path.join(SP, "_v1267_b.js"), "\n".join([
    DOM, ESC2,
    const_block("const CONTROL_DRIVERS = {"),
    const_block("const COLUMN_DRIVERS = {"),
    fn_flat("colDrivers"), fn_flat("driverValue"),
    fn_flat("ipTipHtml"),
    """globalThis.ipActiveChannels = () => null;
       globalThis.ipChannelLabel = k => k;
       REG['ip-horizon']  = { tagName: 'SELECT', value: '90', selectedOptions: [{ text: '90-Day' }] };
       REG['ip-vel-win']  = { tagName: 'SELECT', value: '60', selectedOptions: [{ text: '60d (balanced)' }] };
       REG['ip-vel-cmp']  = { tagName: 'SELECT', value: 'prior', selectedOptions: [{ text: 'Prior period' }] };
       const out = {};
       out.sea   = ipTipHtml('Average seasonal multiplier.', ['horizon']);
       out.trend = ipTipHtml('Trend over the window.', ['velwin', 'velvs', 'needby']);
       out.none  = ipTipHtml('A product fact.', []);
       out.bogus = ipTipHtml('x', ['not-a-control']);
       // /!\\ a tip carrying markup characters - several real ones hold "<="
       out.esc   = ipTipHtml('units <= 25 & "low" \\u2192 <b>bold</b>', ['horizon']);
       console.log(JSON.stringify(out));""",
]))

ok("#6366f1" in B["sea"], "B1  Season x's chip is painted the Horizon hue")
ok("DRIVEN BY" in B["sea"], "B1b under a DRIVEN BY heading")
eq("B2  one chip per driver on a three-driver column",
   B["trend"].count("border-left:3px solid"), 3)
for c in ("#f59e0b", "#ec4899", "#14b8a6"):
    ok(c in B["trend"], "B2b carries %s" % c)
ok("Prior period" in B["trend"] and "60d (balanced)" in B["trend"],
   "B3  and each chip names what its control is set to")

# /!\ NO DRIVERS MEANS NO BLOCK AT ALL - not an empty heading (v11.16).
ok("DRIVEN BY" not in B["none"], "B4  an undriven column gets no DRIVEN BY block")
ok("DRIVEN BY" not in B["bogus"], "B4b and an unknown key is dropped, not drawn blank")

# /!\ THE BODY IS ESCAPED. It is read back out of a data- attribute and written
# with innerHTML; several real column tips contain "<=" already.
ok("&lt;= 25" in B["esc"] and "&lt;b&gt;bold&lt;/b&gt;" in B["esc"],
   "B5  /!\\ the tip body is escaped, so a tip cannot inject markup", B["esc"][:120])
ok("<b>bold</b>" not in B["esc"], "B5b the raw tag really did not survive")

# ══════════════════════════════════════════════════════════════════════
print("\nC. /!\\ A HEADER IS NEVER LEFT WITH NO TOOLTIP")
# ══════════════════════════════════════════════════════════════════════
hdr = js[js.index("document.getElementById('ip-colRow').innerHTML"):]
hdr = hdr[:hdr.index("}).join('');")]
ok("data-tip=" in hdr and "data-drv=" in hdr, "C1  the layer path writes data- attributes")
ok("title=" in hdr, "C2  and the fallback path still writes a title=")
ok("ipTipLayer()" in hdr, "C2b the branch is decided by whether the layer exists")
# The fallback has to put the DRIVEN BY line BACK into the text, or a browser
# that cannot build the layer loses the information entirely.
ok("driverTipLine('inventory', c.key)" in hdr,
   "C3  /!\\ the fallback re-appends the DRIVEN BY line in words")
# ...and the layer path must NOT also carry it, or it is said twice.
tiptext = hdr[hdr.index("const tipText"):hdr.index("const drv")]
ok("driverTipLine" not in tiptext,
   "C3b while the layer path does not duplicate it into the body")
ok("srcTipLine(colSrc('inventory', c.key))" in tiptext,
   "C4  and v10.57's SOURCE line is untouched on both paths")
ok("esc2(tipText)" in hdr, "C5  the data- attribute is attribute-escaped")

# ══════════════════════════════════════════════════════════════════════
print("\nD. The control itself lights up, and never stays lit")
# ══════════════════════════════════════════════════════════════════════
D = run_node(os.path.join(SP, "_v1267_d.js"), "\n".join([
    DOM, ESC2,
    const_block("const CONTROL_DRIVERS = {"),
    const_block("const COLUMN_DRIVERS = {"),
    fn_flat("colDrivers"), fn_flat("driverValue"), fn_flat("ipTipHtml"),
    fn_flat("ipTipLayer"), fn_flat("ipTipClearControls"), fn_flat("ipTipLightControls"),
    fn_flat("ipTipMove"), fn_flat("ipTipHide"), fn_flat("ipTipShow"),
    """globalThis.ipActiveChannels = () => null;
       globalThis.ipChannelLabel = k => k;
       for (const k of Object.keys(CONTROL_DRIVERS)) {
         const id = CONTROL_DRIVERS[k].el;
         if (id) REG[id] = { tagName: 'SELECT', value: '1', style: {},
                             selectedOptions: [{ text: 'x' }] };
       }
       const lit = () => Object.keys(CONTROL_DRIVERS)
         .filter(k => CONTROL_DRIVERS[k].el && REG[CONTROL_DRIVERS[k].el].style.outline);
       const th = mkEl('th');
       th.setAttribute('data-tip', 'Average seasonal multiplier.');
       th.setAttribute('data-drv', 'horizon');
       const out = {};
       ipTipShow(th, { clientX: 100, clientY: 100 });
       out.litForSeason = lit();
       out.outlineHue = REG['ip-horizon'].style.outline;
       out.visible = _ipTipEl.style.display;

       // moving to a DIFFERENT column must not leave the old one lit
       const th2 = mkEl('th');
       th2.setAttribute('data-tip', 'Trend.');
       th2.setAttribute('data-drv', 'velwin,velvs');
       ipTipShow(th2, { clientX: 120, clientY: 120 });
       out.litForTrend = lit();

       ipTipHide();
       out.litAfterHide = lit();
       out.hidden = _ipTipEl.style.display;

       // a header with nothing to say hides rather than drawing an empty box
       const th3 = mkEl('th');
       th3.setAttribute('data-tip', '');
       th3.setAttribute('data-drv', '');
       ipTipShow(th3, { clientX: 10, clientY: 10 });
       out.emptyDisplay = _ipTipEl.style.display;

       // positioning: flips rather than running off the edge, never negative
       th.setAttribute('data-drv', 'horizon');
       ipTipShow(th, { clientX: 100, clientY: 100 });
       out.normal = [_ipTipEl.style.left, _ipTipEl.style.top];
       ipTipMove({ clientX: 1590, clientY: 890 });
       out.flipped = [_ipTipEl.style.left, _ipTipEl.style.top];
       ipTipMove({ clientX: 2, clientY: 2 });
       out.clamped = [_ipTipEl.style.left, _ipTipEl.style.top];
       console.log(JSON.stringify(out));""",
]))

eq("D1  hovering Season x lights the Horizon control", D["litForSeason"], ["horizon"])
ok("#6366f1" in D["outlineHue"], "D1b in its own hue", D["outlineHue"])
eq("D2  it is shown", D["visible"], "block")
# /!\ A MISSED mouseleave MUST NOT STRAND A LIT CONTROL.
eq("D3  /!\\ moving to another column re-lights from scratch",
   sorted(D["litForTrend"]), ["velvs", "velwin"])
eq("D4  hiding clears every outline", D["litAfterHide"], [])
eq("D4b and hides the layer", D["hidden"], "none")
eq("D5  a header with nothing to say draws nothing", D["emptyDisplay"], "none")

eq("D6  it sits below-right of the cursor by default", D["normal"], ["114px", "114px"])
ok(int(D["flipped"][0][:-2]) < 1590 and int(D["flipped"][1][:-2]) < 890,
   "D6b and flips back when it would run off the edge", D["flipped"])
ok(int(D["clamped"][0][:-2]) >= 0 and int(D["clamped"][1][:-2]) >= 0,
   "D6c never off the top-left either", D["clamped"])

# ══════════════════════════════════════════════════════════════════════
print("\nE. Bound once, on the row that survives every repaint")
# ══════════════════════════════════════════════════════════════════════
eq("E1  ipTipBind is called in exactly one place", js.count("ipTipBind();"), 1)
bind = fn_flat("ipTipBind")
ok("_ipTipBound" in bind, "E2  /!\\ guarded - 112 columns repaint, the row does not")
ok("'ip-colRow'" in bind, "E2b and it binds the stable <tr>, not each <th>")
for ev in ("mouseover", "mousemove", "mouseleave"):
    ok(("'%s'" % ev) in bind, "E3  listens for %s" % ev)
ok("window.addEventListener('scroll', ipTipHide, true)" in bind,
   "E4  /!\\ and a scroll hides it - the header is sticky, so the cursor can "
   "leave without a mouseleave")
ok("ipTipHide();      // and a repaint" in js,
   "E5  a repaint under the cursor hides it too")

E = run_node(os.path.join(SP, "_v1267_e.js"), "\n".join([
    DOM, ESC2,
    const_block("const CONTROL_DRIVERS = {"),
    const_block("const COLUMN_DRIVERS = {"),
    fn_flat("colDrivers"), fn_flat("driverValue"), fn_flat("ipTipHtml"),
    fn_flat("ipTipLayer"), fn_flat("ipTipClearControls"), fn_flat("ipTipLightControls"),
    fn_flat("ipTipMove"), fn_flat("ipTipHide"), fn_flat("ipTipShow"), fn_flat("ipTipBind"),
    """const row = mkEl('ip-colRow'); REG['ip-colRow'] = row;
       ipTipBind(); ipTipBind(); ipTipBind();
       console.log(JSON.stringify({
         mouseover: (row.listeners.mouseover || []).length,
         mousemove: (row.listeners.mousemove || []).length,
         mouseleave: (row.listeners.mouseleave || []).length,
         scroll: typeof (globalThis.__win || {}).scroll }));""",
]))
eq("E6  three binds attach ONE mouseover listener", E["mouseover"], 1)
eq("E6b one mousemove", E["mousemove"], 1)
eq("E6c one mouseleave", E["mouseleave"], 1)
eq("E6d and one window scroll hook", E["scroll"], "function")

# ══════════════════════════════════════════════════════════════════════
print("\nF. Nothing else was converted")
# ══════════════════════════════════════════════════════════════════════
# /!\ THIS IS THE FIRST HOVER TOOLTIP IN THE APP AND IT STAYS THE ONLY ONE.
# Sweeping 1,100 title= attributes is a far bigger change than was asked for.
ok(js.count("function ipTipShow(") == 1 and js.count("function ipTipHtml(") == 1,
   "F1  one layer, one renderer")
eq("F2  and it is wired to the Inventory header row alone",
   js.count("data-tip=\"${esc2(tipText)}\""), 1)
ok(s.count("title=") > 1000, "F3  every other title= is untouched", s.count("title="))

# /!\ NOT PINNED TO A VERSION NUMBER (the test_v1264 lesson). The guarantee is
# that the chip is a real character in markup and agrees with CLAUDE.md.
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "F4  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "F5  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok("## v12.67 -" in cm, "F6  and this release's own entry is still there")

for p in ("_v1267_a.js", "_v1267_b.js", "_v1267_d.js", "_v1267_e.js"):
    try: os.remove(os.path.join(SP, p))
    except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
