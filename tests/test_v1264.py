#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.64 - the Seasonality curve can be fit on ONE sales channel.

- **Jason:** *"i need to be able to select sales channel on the seasonality
  curve. eg. Amazon US"*

Measured on the live database, 2026-12-01, before any of this was written:

    229 of 385 products sell on 2+ significant channels (>=3 sales weeks),
    and ALL 12 products on sea_method='calculated' are multi-channel.
    Trailing 52wk units: amazon_us 121,592 / chewy 110,589 / shopify 37,602
    / amazon_ca 14,817 / walmart 10,030 / amazon_gb 580 / the rest 25.

So the blend was reaching every calculated curve, and Chewy - 37% of units and
1P, whose rhythm is a buyer's PO cadence rather than consumer demand - was in
all of them.

Section C is the load-bearing one: it drives the REAL computeProductSeasonality
against rows carrying two deliberately OPPOSITE seasonal shapes, and requires
(1) that an unfiltered call is byte-identical to the pre-v12.64 function and
(2) that a channel-scoped call returns that channel's shape and not the blend.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

BS   = chr(92)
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


print("\n" + "=" * 70)
print("  v12.64  the seasonality curve is fit on the channel you pick")
print("=" * 70)

# ===========================================================================
print("\nA. ONE channel vocabulary, and the known hole is written down")
# ===========================================================================
eq("A1  /!\\ THE LOCAL chanKeyOf IS GONE. It was a const inside "
   "seaRenderFitChart, so neither the picker nor the calc could reach it - "
   "the v12.51 shape, and a second copy IS the bug (hard rule #1)",
   js.count("const chanKeyOf = (ch) =>"), 0)
eq("A2  SEA_CHAN_ORDER is declared exactly once", js.count("const SEA_CHAN_ORDER"), 1)
eq("A3  so is the predicate the whole page reads", js.count("function seaChanPass("), 1)

SC = const_block("const SALES_CHANNELS = {")
sc_keys = re.findall(r"^  (\w+):\s*\{", SC, re.M)
eq("A4  /!\\ SALES_CHANNELS STAYS AT FIVE. Adding amazon_eu there would put a "
   "sixth checkbox on Units Sold and a sixth coverage line on every chart "
   "that reads it, for 580 units in the trailing 52 weeks. This pins the hole "
   "rather than widening it quietly (the v12.55 rule)",
   sc_keys, ["amazon_us", "amazon_ca", "shopify", "chewy", "walmart"])
ok("amazon_eu: { label: 'Amazon EU'" in js.replace("  ", " ").replace("   ", " ")
   or "amazon_eu: { label: 'Amazon EU'" in js,
   "A4b ...and the one extra is declared beside it, not inside it")

A = run_node(os.path.join(SP, "_v1264_a.js"), "\n".join([
    const_block("const SALES_CHANNELS = {"),
    "const SEA_CHAN_ORDER = " + re.search(r"const SEA_CHAN_ORDER = \[[^\]]*\];", js).group(0).split("= ", 1)[1],
    re.search(r"const SEA_CHAN_EXTRA = \{[^\n]*\};", js).group(0),
    fn_flat("seaChanMeta"),
    fn_flat("seaChanLabel"),
    """
const out = { meta: seaChanMeta(), all: seaChanLabel(''), us: seaChanLabel('amazon_us'),
              eu: seaChanLabel('amazon_eu'), junk: seaChanLabel('nope') };
console.log(JSON.stringify(out));
""",
]))
eq("A5  the picker's order is the overlay's order, EU in its Amazon group",
   [m["key"] for m in A["meta"]],
   ["amazon_us", "amazon_ca", "amazon_eu", "shopify", "chewy", "walmart"])
eq("A6  every key resolves a label and a colour from the shared registry",
   [m["label"] for m in A["meta"]],
   ["Amazon US", "Amazon CA", "Amazon EU", "Shopify DTC", "Chewy", "Walmart"])
eq("A7  /!\\ '' IS 'All channels', the default and the v12.63 behaviour", A["all"], "All channels")
eq("A7b an unknown key answers with itself rather than inventing a name", A["junk"], "nope")

# ===========================================================================
print("\nB. the predicate is ipCompareChannelMatches, driven")
# ===========================================================================
B = run_node(os.path.join(SP, "_v1264_b.js"), "\n".join([
    fn_flat("ipCompareChannelMatches"),
    fn_flat("seaChanPass"),
    """
const cases = [
  ['amazon_us','amazon_us'], ['amazon_ca','amazon_us'], ['amazon_gb','amazon_eu'],
  ['amazon_nl','amazon_eu'], ['amazon_us','amazon_eu'], ['chewy','chewy'],
  ['shopify','chewy'], ['weird_feed','amazon_us'], ['amazon_us',''], ['weird_feed',''],
  [null,'amazon_us'], [null,''],
];
console.log(JSON.stringify(cases.map(([row, pick]) => seaChanPass(row, pick))));
""",
]))
eq("B1  /!\\ amazon_gb AND amazon_nl ARE Amazon EU. This is the rollup the IP "
   "compare picker already owned; re-spelling it here is how two surfaces come "
   "to disagree about which rows are EU",
   B, [True, False, True, True, False, True, False, False, True, True, False, True])
eq("B2  /!\\ AN UNKNOWN CHANNEL MATCHES NO NAMED PICK (case 8) but is still in "
   "the unfiltered total (case 10) - exactly what the retired chanKeyOf did "
   "with its 'other' bucket, so nothing moved at the default",
   (B[7], B[9]), (False, True))

EU_LIST = js.count("'amazon_gb','amazon_de','amazon_fr','amazon_it','amazon_es','amazon_nl','amazon_uk'")
eq("B3  the EU marketplace list survives in ONE function (twice inside it, for "
   "amazon_all and amazon_eu) and nowhere else in the file", EU_LIST, 2)

# ===========================================================================
print("\nC. the REAL calc, driven - and the pre-v12.64 one beside it")
# ===========================================================================
SHIPPED = fn_flat("computeProductSeasonality")
# The pre-v12.64 function, reproduced by putting its one line back. If this
# substitution ever stops applying the suite fails loudly rather than
# comparing the shipped function against itself.
OLD_HDR = "  const chanPick = opts.channel || '';"
assert OLD_HDR in SHIPPED, "the v12.64 header is not where this suite thinks"
LEGACY = SHIPPED[:SHIPPED.index("  // v12.64 - opts.channel")] \
    + "  const rows = (salesData && salesData[masterId]) || [];\n" \
    + SHIPPED[SHIPPED.index("\n", SHIPPED.index("const rows = chanPick")) + 1:]
LEGACY = LEGACY.replace("function computeProductSeasonality(", "function legacyComputeSeasonality(", 1)
LEGACY = LEGACY.replace("    channelScope: chanPick || null,\n", "") \
               .replace(", channelScope: chanPick || null }", " }")
# If ANY trace of the new argument survives, the two functions below are not
# the two this suite claims to be comparing, and C1 would be meaningless.
assert "chanPick" not in LEGACY, "the legacy copy still carries the v12.64 header"
assert "const rows = (salesData && salesData[masterId]) || [];" in LEGACY

# Two deliberately OPPOSITE shapes over the same 104 weeks:
#   amazon_us peaks in the SUMMER (ISO weeks 26-34)
#   chewy     peaks in the WINTER (ISO weeks 46-52), on bigger volume
FIXTURE = """
const salesData = { 'SP-TEST': [] };
const allProducts = [{ master_id: 'SP-TEST', seasonal: false }];
(() => {
  const d = new Date(2024, 11, 30);   // a Monday
  for (let w = 0; w < 104; w++) {
    const ds = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    const iso = isoWeekOfYear(new Date(d));
    const summer = (iso >= 26 && iso <= 34) ? 3 : 1;
    const winter = (iso >= 46 && iso <= 52) ? 3 : 1;
    salesData['SP-TEST'].push({ week_start: ds, units_ordered: 100 * summer, channel: 'amazon_us' });
    salesData['SP-TEST'].push({ week_start: ds, units_ordered: 300 * winter, channel: 'chewy' });
    salesData['SP-TEST'].push({ week_start: ds, units_ordered: 10,            channel: 'amazon_gb' });
    d.setDate(d.getDate() + 7);
  }
})();
const mean = (c, a, b) => { let t = 0; for (let w = a; w <= b; w++) t += c[String(w)]; return t / (b - a + 1); };
"""

C = run_node(os.path.join(SP, "_v1264_c.js"), "\n".join([
    fn_flat("isoWeekOfYear"), fn_flat("parseLocalDate"),
    fn_flat("ipCompareChannelMatches"), fn_flat("seaChanPass"),
    SHIPPED, LEGACY, FIXTURE,
    """
const OPT = { stockoutFloorPct: 0, detrend: false };
const blend = computeProductSeasonality('SP-TEST', 26, OPT);
const legacy = legacyComputeSeasonality('SP-TEST', 26, OPT);
const amz   = computeProductSeasonality('SP-TEST', 26, { ...OPT, channel: 'amazon_us' });
const chwy  = computeProductSeasonality('SP-TEST', 26, { ...OPT, channel: 'chewy' });
const eu    = computeProductSeasonality('SP-TEST', 26, { ...OPT, channel: 'amazon_eu' });
const none  = computeProductSeasonality('SP-TEST', 26, { ...OPT, channel: 'walmart' });
console.log(JSON.stringify({
  identical: JSON.stringify(blend.curve) === JSON.stringify(legacy.curve),
  blendScope: blend.channelScope, amzScope: amz.channelScope,
  blendSummer: mean(blend.curve, 26, 34), blendWinter: mean(blend.curve, 46, 52),
  amzSummer:   mean(amz.curve,   26, 34), amzWinter:   mean(amz.curve,   46, 52),
  chwySummer:  mean(chwy.curve,  26, 34), chwyWinter:  mean(chwy.curve,  46, 52),
  euBaseline: eu.baseline, blendBaseline: blend.baseline,
  noneCurve: none.curve, noneScope: none.channelScope, noneWeeks: none.weeksOfData,
}));
""",
]))

ok(C["identical"],
   "C1  /!\\ AN UNFILTERED CALL IS BYTE-IDENTICAL TO THE PRE-v12.64 FUNCTION. "
   "This release may not move a single existing curve, and the pre-v12.64 "
   "function is driven beside the shipped one to prove it rather than reasoned "
   "about")
eq("C1b ...and it is the LEGACY one that carries no scope", C["blendScope"], None)
eq("C2  a scoped result NAMES its scope, which is what the status line, the "
   "Preview row and the Apply guard all read", C["amzScope"], "amazon_us")

ok(C["amzSummer"] > 1.8 and C["amzWinter"] < 0.8,
   "C3  /!\\ AMAZON US ALONE PEAKS IN SUMMER - the shape its own rows carry",
   (round(C["amzSummer"], 2), round(C["amzWinter"], 2)))
ok(C["chwyWinter"] > 1.8 and C["chwySummer"] < 0.8,
   "C4  /!\\ CHEWY ALONE PEAKS IN WINTER, the OPPOSITE shape, on 3x the volume",
   (round(C["chwySummer"], 2), round(C["chwyWinter"], 2)))
ok(C["blendSummer"] < C["amzSummer"] - 0.4 and C["blendWinter"] > C["amzWinter"] + 0.4,
   "C5  /!\\ AND THE BLEND IS NEITHER OF THEM. Chewy's weight drags Amazon's "
   "summer peak down and lifts its winter trough - which is the defect Jason "
   "is asking to be able to see past, measured rather than asserted",
   (round(C["blendSummer"], 2), round(C["blendWinter"], 2)))

ok(C["euBaseline"] < C["blendBaseline"] / 10,
   "C6  the EU rollup picks up amazon_gb and nothing else, so its baseline is "
   "a fraction of the blend", (C["euBaseline"], C["blendBaseline"]))
eq("C7  /!\\ A CHANNEL WITH NO ROWS RETURNS NO CURVE - a GAP, never a flat 1.0x "
   "that would read as a real answer (RULES.md #11)", C["noneCurve"], None)
eq("C7b ...and it still says which channel it could not answer for, so the "
   "status line can name it", C["noneScope"], "walmart")
eq("C7c ...with zero weeks, not an invented one", C["noneWeeks"], 0)

# ===========================================================================
print("\nD. the picker, driven against a stand-in DOM")
# ===========================================================================
D = run_node(os.path.join(SP, "_v1264_d.js"), "\n".join([
    const_block("const SALES_CHANNELS = {"),
    re.search(r"const SEA_CHAN_ORDER = \[[^\]]*\];", js).group(0),
    re.search(r"const SEA_CHAN_EXTRA = \{[^\n]*\};", js).group(0),
    fn_flat("seaChanMeta"), fn_flat("seaChanLabel"),
    fn_flat("ipCompareChannelMatches"), fn_flat("seaChanPass"),
    fn_flat("esc2"), fn_flat("seaChanUnitsFor"), fn_flat("seaRenderChannelPicker"),
    """
const salesData = { 'SP-TEST': [
  { week_start: '2026-01-05', units_ordered: 100, channel: 'amazon_us' },
  { week_start: '2026-01-12', units_ordered:  50, channel: 'amazon_us' },
  { week_start: '2026-01-05', units_ordered: 400, channel: 'chewy' },
  { week_start: '2026-01-05', units_ordered:   7, channel: 'amazon_gb' },
  { week_start: '2026-01-05', units_ordered:   0, channel: 'walmart' },
  { week_start: '2026-01-05', units_ordered:  12, channel: 'weird_feed' },
] };
const store = {};
globalThis.localStorage = { getItem: k => (k in store ? store[k] : null),
                            setItem: (k, v) => { store[k] = String(v); } };
const sel = { value: '', innerHTML: '' };
globalThis.document = { getElementById: (id) => (id === 'sea-channel' ? sel : null) };

const out = {};
out.units = seaChanUnitsFor('SP-TEST');
seaRenderChannelPicker('SP-TEST');
out.html = sel.innerHTML;
out.disabled = (sel.innerHTML.match(/value="(\\w+)" disabled/g) || []);
out.value = sel.value;

// A pick the product CAN answer survives a rebuild.
store.seaChannel = 'chewy';
seaRenderChannelPicker('SP-TEST');
out.keptGood = sel.value;

// A pick it CANNOT falls back to All, and the fallback is persisted.
store.seaChannel = 'walmart';
seaRenderChannelPicker('SP-TEST');
out.droppedBad = sel.value;
out.persisted = store.seaChannel;

// No product open: every channel offered, none disabled, no counts.
seaRenderChannelPicker('');
out.noProdDisabled = (sel.innerHTML.match(/disabled/g) || []).length;
out.noProdCounts = (sel.innerHTML.match(/u\\)</g) || []).length;
console.log(JSON.stringify(out));
""",
]))
eq("D1  units roll up through the SAME predicate the chart uses - amazon_gb "
   "lands in Amazon EU, and an unknown feed inflates nothing",
   D["units"], {"amazon_us": 150, "amazon_ca": 0, "amazon_eu": 7,
                "shopify": 0, "chewy": 400, "walmart": 0})
eq("D2  /!\\ A CHANNEL THE PRODUCT HAS NEVER SOLD ON IS DISABLED, not offered "
   "and then answered with an empty chart (RULES.md #10)",
   sorted(re.findall(r'value="(\w+)" disabled', D["html"])),
   ["amazon_ca", "shopify", "walmart"])
ok('(150u)' in D["html"] and '(400u)' in D["html"],
   "D2b ...and a live one carries its unit count, so the pick is informed")
ok('title="Amazon CA: no sales rows for this product."' in D["html"],
   "D3  the disabled option says WHY, on itself")
eq("D4  a pick the product can answer survives a rebuild", D["keptGood"], "chewy")
eq("D5  /!\\ ONE IT CANNOT FALLS BACK TO ALL. A control reading a channel the "
   "chart is not showing is the v12.46 defect inverted: a filter you can SEE "
   "that does not apply", D["droppedBad"], "")
eq("D5b ...and the fallback is written back, so it does not reappear on the "
   "next product", D["persisted"], "")
eq("D6  with no product open nothing is disabled - which channels exist is a "
   "fact about the catalogue, not about nothing", D["noProdDisabled"], 0)
eq("D6b ...and no unit counts are claimed", D["noProdCounts"], 0)

# ===========================================================================
print("\nE. /!\\ APPLY CONFIRMS before a one-channel shape drives every channel")
# ===========================================================================
APPLY = fn_flat("seaApplyCurve")
GUARD = APPLY[APPLY.index("  const applyScope ="):APPLY.index("  try {")]
ok("confirm(" in GUARD, "E1  the guard is a confirm, not a log line")
E = run_node(os.path.join(SP, "_v1264_e.js"), "\n".join([
    const_block("const SALES_CHANNELS = {"),
    re.search(r"const SEA_CHAN_ORDER = \[[^\]]*\];", js).group(0),
    re.search(r"const SEA_CHAN_EXTRA = \{[^\n]*\};", js).group(0),
    fn_flat("seaChanMeta"), fn_flat("seaChanLabel"),
    fn_flat("ipCompareChannelMatches"), fn_flat("seaChanPass"), fn_flat("seaChanUnitsFor"),
    "let seaCalcCache = null; let salesData = {}; let asked = [];",
    "globalThis.confirm = (m) => { asked.push(m); return globalThis.__answer; };",
    # The slice runs to `try {`, so it carries seaApplyCurve's own minWeeks
    # read. Stubbed rather than cut out: the guard has to survive sitting
    # exactly where it sits, beside the lines it was inserted among.
    "globalThis.document = { getElementById: () => ({ value: '26' }) };",
    "function guard(mid) {\n" + GUARD + "\n  return 'SAVED';\n}",
    """
salesData = { MULTI: [
  { units_ordered: 1500, channel: 'amazon_us' },
  { units_ordered: 1000, channel: 'chewy' },
  { units_ordered:  500, channel: 'shopify' },
], SOLO: [ { units_ordered: 900, channel: 'amazon_us' } ] };
const out = {};
globalThis.__answer = true;

// 1. no scope at all - the v12.63 path, which must not grow a prompt.
seaCalcCache = { channelScope: null }; asked = [];
out.blendSaved = guard('MULTI'); out.blendAsked = asked.length;

// 2. scoped, and the product sells elsewhere - ASK.
seaCalcCache = { channelScope: 'amazon_us' }; asked = [];
out.multiSaved = guard('MULTI'); out.multiAsked = asked.length; out.msg = asked[0] || '';

// 3. same, answered NO - nothing is written.
// /!\ A bare `return;` is undefined, which JSON.stringify DROPS from an
// object - so it is spelled out here rather than read as a missing key.
globalThis.__answer = false;
seaCalcCache = { channelScope: 'amazon_us' }; asked = [];
const refusedRet = guard('MULTI');
out.refused = (refusedRet === undefined) ? 'BLOCKED' : refusedRet;

// 4. scoped, but the product sells NOWHERE else - no prompt on the ordinary path.
globalThis.__answer = true;
seaCalcCache = { channelScope: 'amazon_us' }; asked = [];
out.soloSaved = guard('SOLO'); out.soloAsked = asked.length;
console.log(JSON.stringify(out));
""",
]))
eq("E2  /!\\ THE UNSCOPED PATH GROWS NO PROMPT. A prompt on the ordinary path "
   "is a prompt nobody reads (the v11.31 lesson)",
   (E["blendSaved"], E["blendAsked"]), ("SAVED", 0))
eq("E3  a one-channel curve on a multi-channel product ASKS, exactly once",
   (E["multiSaved"], E["multiAsked"]), ("SAVED", 1))
ok("Amazon US" in E["msg"] and "Chewy 1,000u" in E["msg"] and "Shopify DTC 500u" in E["msg"],
   "E4  /!\\ AND IT NAMES THE CHANNELS IT IS ABOUT TO SPEAK FOR, with their "
   "units - a warning that does not say what is at stake is not a warning",
   E["msg"])
ok("50%" in E["msg"],
   "E4b ...and the share those channels carry, which is the number that "
   "decides it", E["msg"])
eq("E5  /!\\ NO IS A REFUSAL, NOT A DELAY. The guard returns out of "
   "seaApplyCurve and nothing reaches seaUpdateChecked", E["refused"], "BLOCKED")
eq("E6  a product that sells ONLY on the fitted channel is not interrogated - "
   "there is no other channel to be wrong about",
   (E["soloSaved"], E["soloAsked"]), ("SAVED", 0))
ok(APPLY.index("const applyScope") < APPLY.index("seaUpdateChecked"),
   "E7  /!\\ THE GUARD RUNS BEFORE THE WRITE. A confirm after the row has "
   "moved is theatre")

# ===========================================================================
print("\nF. the export, which this page did not have")
# ===========================================================================
# v12.139 - the routing left the if/else for EXPORT_VIEWS, the registry the
# top-bar button looks the active view up in. Same guarantee, re-pointed on
# to where it lives: the pattern ties the KEY to its exporter on one line, so
# an entry cannot be pointed at another view's writer.
ok(bool(re.search(r"'forecast/seasonality':[^\n]*downloadSeasonalityCSV\(\)", js)),
   "F1  /!\\ THE TOP-BAR BUTTON USED TO WRITE THE DEMAND FORECAST TABLE here - "
   "another page's rows under this page's button (RULES.md #10, #12)")
eq("F2  one exporter", js.count("function downloadSeasonalityCSV("), 1)

F = run_node(os.path.join(SP, "_v1264_f.js"), "\n".join([
    const_block("const SALES_CHANNELS = {"),
    re.search(r"const SEA_CHAN_ORDER = \[[^\]]*\];", js).group(0),
    re.search(r"const SEA_CHAN_EXTRA = \{[^\n]*\};", js).group(0),
    fn_flat("seaChanMeta"), fn_flat("seaChanLabel"),
    "let _seaLastChart = null; const captured = {};",
    fn_flat("downloadSeasonalityCSV"),
    """
globalThis.Blob = function (parts) { captured.text = parts.join(''); };
globalThis.URL = { createObjectURL: () => 'blob:x', revokeObjectURL: () => {} };
const anchor = {};
globalThis.document = { createElement: () => anchor,
                        body: { appendChild(){}, removeChild(){} } };
anchor.click = () => {};
globalThis.alert = (m) => { captured.alert = m; };
globalThis.setTimeout = () => {};

const out = {};
// Nothing drawn yet: it refuses rather than writing an empty file.
_seaLastChart = null;
downloadSeasonalityCSV();
out.emptyAlert = !!captured.alert; out.emptyWrote = !!captured.text;

_seaLastChart = {
  mid: 'SP-0361', product: 'Rollies', channel: 'amazon_us',
  labels: ['9/28/25', '10/5/25', '10/12/25'],
  lastActual: '2025-10-05',
  series: [
    { label: 'Actual units/wk \\u00b7 Amazon US', data: [10, 20, null] },
    { label: 'Projected (next 120d)',             data: [null, null, 31] },
  ],
  curve: { '1': 0.8, '2': 1.2 },
};
downloadSeasonalityCSV();
out.text = captured.text;
out.file = anchor.download;
console.log(JSON.stringify(out));
""",
]))
eq("F3  /!\\ NOTHING DRAWN MEANS NOTHING WRITTEN. An empty CSV that looks like "
   "an export is worse than a refusal", (F["emptyAlert"], F["emptyWrote"]), (True, False))
ok("Fit on: Amazon US" in F["text"],
   "F4  /!\\ THE FILE NAMES ITS CHANNEL. A seasonality export that does not say "
   "which channel it describes is not auditable", F["text"][:200])
ok("last actual week: 2025-10-05" in F["text"],
   "F4b ...and where history stops, so the 17 projected weeks cannot be read "
   "as data")
ok("Actual units/wk " + MDOT + " Amazon US" in F["text"],
   "F5  the columns are the chart's OWN band labels, carried through rather "
   "than re-derived (the v12.38 rule)")
ok("9/28/25,10," in F["text"] and "10/12/25,,31" in F["text"],
   "F5b /!\\ A NULL BUCKET WRITES BLANK, never a zero. Actual stops at the "
   "last real week and Projected starts after it; a 0 in either gap would "
   "read as a week that sold nothing (RULES.md #11)",
   [l for l in F["text"].split("\n") if l.startswith(("9/", "10/"))])
ok("W1,0.8" in F["text"] and "W2,1.2" in F["text"],
   "F6  the curve that produced the fit rides in the same file")
eq("F7  the filename carries the SKU, the channel and the date",
   F["file"], "smarterpaw-seasonality-SP-0361-amazon_us-" +
   __import__("datetime").datetime.utcnow().strftime("%Y-%m-%d") + ".csv")

# ===========================================================================
print("\nG. the page itself, and the escapes")
# ===========================================================================
eq("G1  the FIT ON control exists exactly once", s.count('id="sea-channel"'), 1)
ok('onchange="seaOnChannelChange()"' in s, "G1b ...and is wired")
ok(s.index('id="sea-channel"') < s.index('id="sea-calc-btn"'),
   "G2  it sits BEFORE Preview calc, because it governs what Preview calc "
   "fits on - the consequential half, beside the control that saves")
ok("seaRenderChannelPicker(prodKey ? prodKey.split('_')[0] : '')" in js,
   "G3  renderSeasonality rebuilds it per product")

ok((BS + "u00b7") in js,
   "G4  /!\\ THE MIDDOT IS THE ESCAPE FORM INSIDE JS STRING LITERALS "
   "(RULES.md #21, the trap that shipped a literal chip in v12.42)")
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*(\d{4}-\d{2}-\d{2})", s)
# /!\ RE-POINTED IN v12.65. This was pinned to the literal "12.64", so it went
# red on the next release for a reason that has nothing to do with what it
# guards. The guarantee is that the chip is a REAL character in markup and that
# it AGREES with CLAUDE.md - neither of which needs a hardcoded number.
ok(chip is not None,
   "G5  ...and the version chip is a REAL character in markup",
   chip.group(0) if chip else None)
C_ = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", C_)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "G6  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok(decl is not None and ("## v" + decl.group(1)) in C_,
   "G7  CLAUDE.md carries that release's entry")

for f in ("_v1264_a.js", "_v1264_b.js", "_v1264_c.js", "_v1264_d.js", "_v1264_e.js", "_v1264_f.js"):
    try: os.remove(os.path.join(SP, f))
    except OSError: pass

print("\n" + "-" * 70)
print("  %d passed, %d failed" % (passed, failed))
print("-" * 70)
sys.exit(1 if failed else 0)
