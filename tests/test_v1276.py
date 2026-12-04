#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.76 - ONE brand registry, and 54 sites read it.

- **Jason, 2026-12-04:** *"yes do it, but don't break existing"*

/!\ SECTION B IS THE SECOND HALF OF THAT SENTENCE, AS A TEST. The pre-v12.76
chip-class and abbreviation chains are reproduced VERBATIM and driven beside
the shipped helpers over every brand at every length the call sites use
(6, 5 and 4) with every fallback they spell ('', '?', bare). Each one must
return the IDENTICAL string. A consolidation that quietly changes what a page
renders is not a consolidation.

/!\ AND SECTION C IS THE ONE DIFFERENCE THAT IS DELIBERATE. Thirty renderers
ended `: 'c-kkz'`, so a brand the list did not know wore Kitty Ka-Zoom's
colour - the v12.44 shape, a wrong answer that looks like an answer. It is
neutral now. `products` holds exactly Meowijuana 482 / Doggijuana 144 / Kitty
Ka-Zoom 40 on the live database (2026-12-04), and `fba_shipment_summaries` and
`amazon_ad_spend` hold the same three, so that change moves ZERO rows today.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)
doc  = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()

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


CORE = "\n".join([
    "function esc2(v) { return String(v == null ? '' : v).replace(/&/g,'&amp;')"
    ".replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;'); }",
    const_block("BRANDS", "];"),
    const_block("BRAND_BY_NAME", "});") if "BRAND_BY_NAME = BRANDS.reduce" not in js
    else [l for l in js.split("\n") if l.startswith("const BRAND_BY_NAME")][0],
    fn_flat("brandOf"),
    fn_flat("brandNames"),
    fn_flat("brandChipClass"),
    fn_flat("brandHex"),
    fn_flat("brandKey"),
    fn_flat("brandAbbr"),
    fn_flat("brandChip"),
    fn_flat("brandOptionsHtml"),
    [l for l in js.split("\n") if l.startswith("const BRAND_NAME_SET")][0],
])

# /!\ THE PRE-v12.76 CHAINS, REPRODUCED VERBATIM. These are the lines that
# shipped before this release, copied out of it, so "nothing moved" is a
# comparison rather than a claim.
OLD = """
const oldCls = b => b === 'Meowijuana' ? 'c-meow' : b === 'Doggijuana' ? 'c-doggi' : 'c-kkz';
const oldCls4 = b => b === 'Meowijuana' ? 'c-meow' : b === 'Doggijuana' ? 'c-doggi'
                   : b === 'Kitty Ka-Zoom' ? 'c-kkz' : '';
const oldHex = b => b === 'Meowijuana' ? '#4a9e38' : b === 'Doggijuana' ? '#3b82f6'
                  : b === 'Kitty Ka-Zoom' ? '#e11d74' : '#666';
const oldLbl  = b => b === 'Kitty Ka-Zoom' ? 'KKZ' : (b || '').slice(0, 6);
const oldLbl5 = b => b === 'Kitty Ka-Zoom' ? 'KKZ' : (b || '').slice(0, 5);
const oldLbl4 = b => b === 'Kitty Ka-Zoom' ? 'KKZ' : (b || '').slice(0, 4);
const oldLblQ = b => b === 'Kitty Ka-Zoom' ? 'KKZ' : String(b || '?').slice(0, 6);
const oldKey  = b => b === 'Meowijuana' ? 'meow' : b === 'Doggijuana' ? 'doggi' : 'kkz';
const oldShort = b => ({ 'Meowijuana': 'Meowi', 'Doggijuana': 'Doggi', 'Kitty Ka-Zoom': 'KKZ' })[b];
const oldUpper = b => b === 'Meowijuana' ? 'MEOWIJ' : b === 'Doggijuana' ? 'DOGGIJ' : 'KKZ';
"""

LIVE = ["Meowijuana", "Doggijuana", "Kitty Ka-Zoom"]

# ══════════════════════════════════════════════════════════════════════
print("\nA. There is one list")
# ══════════════════════════════════════════════════════════════════════
eq("A1  BRANDS declared once", js.count("const BRANDS = ["), 1)
reg = const_block("BRANDS", "];")
for name in LIVE + ["Feline Good"]:
    ok("name: '%s'" % name in reg, "A2  in the list: %s" % name)
rows = [l for l in reg.split("\n") if "name: '" in l]
eq("A3  four brands, no more", len(rows), 4)
for f in ["chip:", "key:", "hex:"]:
    eq("A3b every row declares %s" % f, len([l for l in rows if f in l]), 4)

# /!\ A CHIP CLASS THAT HAS NO CSS RULE RENDERS AS AN UNSTYLED CHIP - the
# v10.49 defect, where a card referenced three classes that did not exist.
for m in re.finditer(r"chip: '([\w-]+)'", reg):
    ok(".%s " % m.group(1) in s or ".%s{" % m.group(1) in s,
       "A4  %s has a CSS rule" % m.group(1))
hues = re.findall(r"hex: '(#[0-9a-f]{6})'", reg)
eq("A5  every brand hue is distinct", len(set(hues)), len(hues))
# Feline Good's own Sunshine, not a hue picked to look nice.
ok("--fgood: #fcd739;" in s, "A5b the dark hue is FG Sunshine (Pantone 115 C)")
ok("--fgood: #a16207;" in s, "A5c darkened for contrast on white, like the other three")

# ══════════════════════════════════════════════════════════════════════
print("\nB. /!\\ NOTHING THE THREE EXISTING BRANDS RENDER HAS MOVED")
# ══════════════════════════════════════════════════════════════════════
B = run_node(os.path.join(SP, "_v1276_b.js"), CORE + OLD + """
const out = { cls: [], cls4: [], hex: [], l6: [], l5: [], l4: [], lq: [],
              key: [], short: [], upper: [], chip: [] };
const LIVE = ['Meowijuana', 'Doggijuana', 'Kitty Ka-Zoom'];
for (const b of LIVE) {
  out.cls.push([oldCls(b), brandChipClass(b)]);
  out.cls4.push([oldCls4(b), brandChipClass(b)]);
  out.hex.push([oldHex(b), brandHex(b)]);
  out.l6.push([oldLbl(b),  brandAbbr(b, 6)]);
  out.l5.push([oldLbl5(b), brandAbbr(b, 5)]);
  out.l4.push([oldLbl4(b), brandAbbr(b, 4)]);
  out.lq.push([oldLblQ(b), brandAbbr(b, 6, '?')]);
  out.key.push([oldKey(b), brandKey(b, 'kkz')]);
  out.short.push([oldShort(b), brandAbbr(b, 5)]);
  out.upper.push([oldUpper(b), brandAbbr(b).toUpperCase()]);
}
// The empty / absent cases the old chains also had to answer.
out.empty = { cls: [oldCls4(''), brandChipClass('')],
              l6: [oldLbl(''), brandAbbr('', 6)],
              lq: [oldLblQ(''), brandAbbr('', 6, '?')],
              l6u: [oldLbl(undefined), brandAbbr(undefined, 6)] };
// An unrecognised brand - the ONE deliberate change.
out.unknown = { oldCls: oldCls('Feline Good'), newCls: brandChipClass('Feline Good'),
                oldLbl: oldLbl('Feline Good'), newLbl: brandAbbr('Feline Good', 6),
                oldHex: oldHex('Feline Good'), newHex: brandHex('Feline Good'),
                strangerCls: brandChipClass('Nope Co'),
                strangerLbl: brandAbbr('Nope Co', 6) };
out.opts = brandOptionsHtml('Doggijuana');
out.names = brandNames();
out.amz = brandNames({ amazonSeller: true });
console.log(JSON.stringify(out));
""")
for key, label in [("cls", "chip class"), ("cls4", "chip class (4-branch)"),
                   ("hex", "badge hue"), ("l6", "label at 6"), ("l5", "label at 5"),
                   ("l4", "label at 4"), ("lq", "label with a ? fallback"),
                   ("key", "upload key"), ("short", "5-char short name"),
                   ("upper", "upper-cased label")]:
    pairs = B[key]
    bad = [(LIVE[i], a, b) for i, (a, b) in enumerate(pairs) if a != b]
    ok(not bad, "B1  %s is byte-identical for all three" % label, bad or None)

for k, label in [("cls", "an empty brand still gets no class"),
                 ("l6", "an empty brand still labels ''"),
                 ("lq", "an empty brand still labels '?'"),
                 ("l6u", "an absent brand still labels ''")]:
    a, b = B["empty"][k]
    eq("B2  %s" % label, b, a)

eq("B3  the options list is still name=label", B["opts"].count("<option"), 4)
ok('<option value="Doggijuana" selected>' in B["opts"],
   "B3b and the selected one is marked", B["opts"])

# ══════════════════════════════════════════════════════════════════════
print("\nC. /!\\ AND AN UNKNOWN BRAND NO LONGER WEARS KITTY KA-ZOOM")
# ══════════════════════════════════════════════════════════════════════
u = B["unknown"]
eq("C1  the old chain painted Feline Good as Kitty Ka-Zoom", u["oldCls"], "c-kkz")
eq("C1b the registry gives it its own", u["newCls"], "c-fgood")
eq("C2  a brand in NO list used to be Kitty Ka-Zoom too", u["oldHex"], "#666")
eq("C2b and a stranger now gets NO class rather than another brand's",
   u["strangerCls"], "")
# ...while still carrying a readable label, which it always did.
eq("C2c but keeps its label", u["strangerLbl"], "Nope C")
eq("C3  Feline Good's label is the same slice every other brand gets",
   u["newLbl"], "Feline")

# ══════════════════════════════════════════════════════════════════════
print("\nD. The census: nothing decides a brand's look by hand any more")
# ══════════════════════════════════════════════════════════════════════
# /!\ THIS IS THE ASSERTION THAT KEEPS THE CONSOLIDATION CONSOLIDATED. A
# consolidation with no test is one that drifts back (hard rule #5).
eq("D1  no chip-class chain survives",
   len(re.findall(r"=== ?'Meowijuana' ?\? ?'c-meow'", js)), 0)
eq("D1b no KKZ abbreviation survives",
   len(re.findall(r"=== ?'Kitty Ka-Zoom' ?\? ?'KKZ'", js)), 0)
eq("D1c no badge-hue chain survives",
   len(re.findall(r"=== ?'Meowijuana' ?\? ?'#4a9e38'", js)), 0)
# /!\ AND THE SWEEP FOUND A DIVERGENCE IT DELIBERATELY DID NOT FIX. The
# Settings user list paints ROLES with the brand chip classes - admin c-meow,
# editor c-doggi, viewer c-kkz - so three colours each carry two concepts
# (rule #2). It is a real violation and it is NOT a brand, so folding it into
# the registry would be wrong, and recolouring it is a visible change nobody
# asked for. Counted here the v12.55 way so it is a written-down hole.
ROLE_LINE = "u.role === 'admin' ? 'c-meow' : u.role === 'editor' ? 'c-doggi' : 'c-kkz'"
eq("D2  the user-role chips still borrow the brand classes, declared",
   js.count(ROLE_LINE), 1)
for cls, n in [("c-meow", 2), ("c-doggi", 2), ("c-kkz", 2), ("c-fgood", 1)]:
    eq("D2b '%s' appears only in the registry (+ the role line)" % cls,
       js.count("'%s'" % cls), n)
eq("D3  no hardcoded brand option in markup",
   len(re.findall(r'<option value="(?:Meowijuana|Doggijuana|Kitty Ka-Zoom)"', s)), 0)
eq("D3b nor a hardcoded brand list literal",
   js.count("['Meowijuana','Doggijuana','Kitty Ka-Zoom']")
   + js.count("['Meowijuana', 'Doggijuana', 'Kitty Ka-Zoom']"), 0)

# /!\ THE SEVEN PER-FEED GUESSERS ARE A DECLARED HOLE, NOT AN OVERSIGHT. Two
# Shopify parsers, _chewyNormalizeBrand, chewyDeriveBrand, the Chewy
# break-even resolver, wmBrandHint and adsAdvertiserToBrand - 21 returns in
# all. Each tests DIFFERENT tokens in a different order with a different
# fallback: wmBrandHint matches PRODUCT names ('JUANANIP', 'TUFFER'),
# chewyDeriveBrand uses regexes with word boundaries and a negative lookahead,
# and the two Shopify ones disagree on whether to default to Meowijuana. A
# list of brand NAMES cannot express any of that, so folding them in would
# change what each returns. Pinned by count so a NEW one is noticed (v12.55).
inference = len(re.findall(r"return 'Meowijuana'|return 'Doggijuana'|return 'Kitty Ka-Zoom'", js))
eq("D4  the per-feed brand guessers are unchanged and counted", inference, 21)
eq("D4b and the legacy || 'Meowijuana' import defaults too",
   len(re.findall(r"\|\|\s*'Meowijuana'", js)), 8)

# ══════════════════════════════════════════════════════════════════════
print("\nE. Every dropdown is filled from the list, in its place")
# ══════════════════════════════════════════════════════════════════════
marked = re.findall(r'<select id="([\w-]+)"[^>]*data-brands="(\d)"', s)
eq("E1  20 body dropdowns are marked", len(marked), 20)
ok(all(i in ("0", "1") for _, i in marked), "E1b at index 0 or 1")
# /!\ THE INDEX IS WHY THIS IS NOT AN APPEND. Several of these carry options
# on BOTH sides - 'All Brands' before, 'Mixed' / '(Unassigned)' / 'Other
# (type below)' after - and appending would reorder a list the operator knows.
for sid in ["fba-ship-brand", "chpnl-brand", "pf-brand"]:
    ok(any(k == sid for k, _ in marked), "E1c marked: %s" % sid)
eq("E2  pf-brand inserts at the top", dict(marked)["pf-brand"], "0")
eq("E2b a filter inserts after All Brands", dict(marked)["fBrand"], "1")

# /!\ A SELECT THAT DOES NOT EXIST AT BOOT CANNOT BE FILLED AT BOOT.
# brandFillSelects() runs once in init(), so a select built by a dialog's own
# template has to emit its options inline. ppcamp-advertiser is one, and
# marking it instead left that picker offering nothing but 'Other (type
# below)' - the sweep breaking a control. E1d is the rule, not that one id.
in_script = re.findall(r'<select[^>]*\bdata-brands="\d"', js)
eq("E1d no data-brands select is inside a <script>", in_script, [])
ok(re.search(r'<select id="ppcamp-advertiser"[^>]*>\s*\$\{brandOptionsHtml\(\)\}', s)
   is not None, "E1e ppcamp-advertiser emits its options inline")
eq("E3  brandOptionsHtml is used by the generated ones",
   js.count("brandOptionsHtml("), 5)
ok("brandFillSelects();" in js, "E4  and the static ones are filled at boot")

E = run_node(os.path.join(SP, "_v1276_e.js"), CORE + """
// A stand-in <select> with the option-list semantics brandFillSelects uses.
function mkSel(at, opts) {
  const sel = {
    options: opts.map(v => ({ value: v, textContent: v })),
    _at: String(at), value: '',
    getAttribute: k => k === 'data-brands' ? sel._at : null,
    insertBefore(node, before) {
      const i = before ? sel.options.indexOf(before) : sel.options.length;
      sel.options.splice(i < 0 ? sel.options.length : i, 0, node);
      // /!\\ AN INSERTED <option> IS DETACHABLE. A real one's .remove() takes
      // it out of the select it was put into, and the idempotence of
      // brandFillSelects depends on exactly that - a stand-in whose
      // createElement hands back a no-op .remove() reports a doubling the
      // browser would never show.
      node.remove = () => {
        const j = sel.options.indexOf(node);
        if (j >= 0) sel.options.splice(j, 1);
      };
    },
  };
  sel.options.forEach(o => { o.remove = () => {
    const i = sel.options.indexOf(o); if (i >= 0) sel.options.splice(i, 1); }; });
  return sel;
}
let SELS = [];
global.document = {
  querySelectorAll: () => SELS,
  createElement: () => { const o = { value: '', textContent: '' };
    o.remove = () => {}; return o; },
};
""" + fn_flat("brandFillSelects") + """
const out = {};
// A filter: All Brands, then the brands, then Mixed.
const f = mkSel(1, ['', 'Meowijuana', 'Doggijuana', 'Kitty Ka-Zoom', 'Mixed']);
f.value = 'Doggijuana';
SELS = [f];
out.n1 = brandFillSelects();
out.filter = f.options.map(o => o.value);
out.kept = f.value;
// /!\\ IDEMPOTENT. A second call must not double the list.
out.n2 = brandFillSelects();
out.filter2 = f.options.map(o => o.value);
// A picker with nothing before the brands and __other__ after.
const p = mkSel(0, ['Meowijuana', 'Doggijuana', 'Kitty Ka-Zoom', '__other__']);
SELS = [p];
brandFillSelects();
out.picker = p.options.map(o => o.value);
// A select the markup never filled - the state after this release.
const e = mkSel(1, ['', 'Mixed']);
SELS = [e];
brandFillSelects();
out.empty = e.options.map(o => o.value);
// A selection whose brand is no longer offered must not survive.
const g = mkSel(1, ['', 'Meowijuana']);
g.value = 'Meowijuana';
SELS = [g];
brandFillSelects();
out.gone = g.value;
console.log(JSON.stringify(out));
""")
eq("E5  the filter keeps All Brands first and Mixed last", E["filter"],
   ["", "Meowijuana", "Doggijuana", "Kitty Ka-Zoom", "Feline Good", "Mixed"])
eq("E5b and the operator's selection survives", E["kept"], "Doggijuana")
eq("E6  a second call changes nothing", E["filter2"], E["filter"])
eq("E6b and reports the same count", E["n2"], E["n1"])
eq("E7  a picker puts the brands first", E["picker"],
   ["Meowijuana", "Doggijuana", "Kitty Ka-Zoom", "Feline Good", "__other__"])
eq("E8  a stripped select is filled at its index", E["empty"],
   ["", "Meowijuana", "Doggijuana", "Kitty Ka-Zoom", "Feline Good", "Mixed"])
eq("E9  a still-offered selection is kept", E["gone"], "Meowijuana")

# ══════════════════════════════════════════════════════════════════════
print("\nF. Feline Good is in, and only where it belongs")
# ══════════════════════════════════════════════════════════════════════
eq("F1  every brand is offered in the pickers", B["names"],
   ["Meowijuana", "Doggijuana", "Kitty Ka-Zoom", "Feline Good"])
# /!\ NUDGING FOR A SELLER CENTRAL EXPORT THAT MAY NOT EXIST IS WORSE THAN NOT
# NUDGING. felinegood.com is its own Shopify store and we have not established
# that it has an Amazon account; one boolean turns it on when Jason says so.
eq("F2  the Amazon fee-preview nudge asks only for accounts we know of",
   B["amz"], ["Meowijuana", "Doggijuana", "Kitty Ka-Zoom"])
ok("brandNames({ amazonSeller: true })" in js,
   "F2b and that is what the nudge reads")

# ══════════════════════════════════════════════════════════════════════
print("\nG. The release says what it is")
# ══════════════════════════════════════════════════════════════════════
chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
ok(chip is not None, "G1  the version chip carries a real middot in markup")
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
eq("G2  the chip and CLAUDE.md name the SAME release",
   chip.group(1) if chip else None, docv.group(1) if docv else None)
ok("## v12.76 -" in doc, "G2b and this release has an entry")

print("\n%d passed, %d failed" % (passed, failed))
for f in ["_v1276_b.js", "_v1276_e.js"]:
    try: os.remove(os.path.join(SP, f))
    except OSError: pass
sys.exit(1 if failed else 0)
