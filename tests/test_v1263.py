#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.63 - the Break-Even tab's Actual column is a TACoS, so it says TACoS.

- **Jason:** *"it says ACoS still and not TACOS for the actual"*

Measured in the shipped file rather than recalled:

    index.html  actual_tacos_pct = (sp_ad_spend + nonsp_ad_spend) / e.net_sales
                and e.net_sales is sum(se.net_sales) - TOTAL sell-through for
                the ASIN over the window, not the ad-attributed slice.
    Ads tab     TACoS = spend / amzFeeAgg(range).tot.netSales, which sums the
                SAME sku_economics.net_sales rows. Identical formula.
    Chewy BE    'Actual ACOS %' = spend / REALISED sales (direct + recurring
                autoship). ATTRIBUTED. A true ACOS, and it keeps the name.

So one label carried two measures one tab apart - and `test_v1042` asserted
the two were the same measure. This suite is the thing that stops it coming
back: section B fails the build if any Amazon Break-Even surface calls this
number ACOS again, and section D fails it if Chewy's is renamed along with it.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
q    = io.open(os.path.join(ROOT, "query_amazon_breakeven_acos.sql"),
               encoding="utf-8", newline="").read()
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


SQLBODY = js[js.index("const BREAKEVEN_SQL_BODY = `"):]
SQLBODY = SQLBODY[:SQLBODY.index("`;")]

print("\n" + "=" * 70)
print("  v12.63  spend over TOTAL sales is a TACoS, on this tab too")
print("=" * 70)

# ===========================================================================
print("\nA. the number really is spend over TOTAL sales")
# ===========================================================================
ok("sum(se.net_sales)                                     as net_sales" in SQLBODY,
   "A1  /!\\ e.net_sales is sum(se.net_sales) over the ASIN's rows in the "
   "window - TOTAL sell-through, with nothing ad-attributed in it")
ok("/ nullif(e.net_sales,0) * 100, 2)                     as actual_tacos_pct," in SQLBODY,
   "A2  ...and that is exactly what the Actual column divides by")
ok("e.sp_ad_spend + coalesce(a.nonsp_ad_spend,0)" in SQLBODY,
   "A3  the numerator is ALL Amazon ad spend - Sponsored Products plus the "
   "SB / SD / DSP / TV that bills through Amazon Ads")

# The app's own TACoS, for the same channel, on another tab.
TAC = fn_flat("adsTacosFor")
ok("amzFeeAgg(range)" in TAC and "agg.tot.netSales" in TAC,
   "A4  /!\\ THE ADS TAB'S TACoS DIVIDES BY THE SAME ROWS - amzFeeAgg sums "
   "sku_economics net_sales. Same formula, so this is a rename to a word the "
   "app already owns, not a new one (rule #3)")
ok("tile('TACoS'," in js or "label: 'TACoS %'" in js,
   "A4b ...and TACoS is the label it already carries there")

# ===========================================================================
print("\nB. NOTHING on this tab calls it ACOS any more")
# ===========================================================================
eq("B1  /!\\ the old spelling is gone from the app entirely",
   js.count("Actual ACOS pct"), 0)
eq("B1b ...and from Blake's .sql file", q.count("Actual ACOS pct"), 0)
eq("B2  the column is emitted once, under the new name",
   s.count('as "Actual TACoS pct"'), 1)
eq("B2b and the .sql file emits it once too", q.count('as "Actual TACoS pct"'), 1)
eq("B3  the internal alias follows the header", js.count("actual_tacos_pct"), 2)

CARDS = fn_flat("breakevenRenderCards")
ok("'Actual TACoS %'" in CARDS, "B4  the scorecard is labelled Actual TACoS %")
ok("'Actual ACOS %'" not in CARDS,
   "B4b ...and carries no ACOS label of its own - that one belongs to Chewy")
ok("TOTAL net sales" in CARDS,
   "B5  /!\\ the card NAMES ITS DENOMINATOR. The whole defect was a label "
   "that implied ad-attributed sales over a figure that is not")
ok("Actual TACoS') +" in CARDS,
   "B6  the Headroom card's derivation reads BE ACOS minus Actual TACoS")
ok("Actual TACoS pct > Break Even ACOS pct" in CARDS,
   "B6b and Past Break-Even compares the new column")

TIPS = js[js.index("const BREAKEVEN_COL_TIPS"):]
TIPS = TIPS[:TIPS.index("\n};") + 3]
ok("'Actual TACoS pct':" in TIPS, "B7  the column tooltip is keyed on the new name")
ok("not over ad-attributed sales" in TIPS,
   "B7b ...and says what the denominator is NOT, which is the sentence that "
   "was missing")

GRP = js[js.index("const BREAKEVEN_COL_GROUPS"):]
GRP = GRP[:GRP.index("\n];") + 3]
ok("Actual TACoS" in GRP,
   "B8  /!\\ the column picker's Advertising group matches the new name, or "
   "the column would be permanently unreachable once hidden (the v6.61 bug)")

# ===========================================================================
print("\nC. the READER follows the rename, driven")
# ===========================================================================
HARNESS = ("\n".join([fn_flat("beNum"), fn_flat("breakevenTotals")])) + r"""
const row = (k) => ({ 'Non-Ad Profit': '4.0000', 'Net Units window': '1000',
                      'Net Sales window': '10000.00', 'Actual Ad Spend window': '1000.00',
                      'Break Even ACOS pct': '40.00', [k]: '10.00' });
const out = {};
out.newKey = breakevenTotals([row('Actual TACoS pct')]);
out.oldKey = breakevenTotals([row('Actual ACOS pct')]);
// A SKU running 60% against a 40% break-even is past it.
out.past = breakevenTotals([{ 'Non-Ad Profit': '4.0000', 'Net Units window': '1000',
  'Net Sales window': '10000.00', 'Actual Ad Spend window': '6000.00',
  'Break Even ACOS pct': '40.00', 'Actual TACoS pct': '60.00' }]).past;
console.log(JSON.stringify({ newPast: out.newKey.past, oldPast: out.oldKey.past,
                             acAcos: out.newKey.acAcos, past: out.past }));
"""
C = run_node(os.path.join(SP, "_v1263_c.js"), HARNESS)
eq("C1  /!\\ the per-SKU comparison reads the NEW key - a reader left on the "
   "old one would silently stop counting anything past break-even",
   C["past"], 1)
eq("C1b ...and a row carrying only the OLD key is no longer compared at all, "
   "which is what makes C1 a real test rather than a coincidence",
   C["oldPast"], 0)
ok(abs(C["acAcos"] - 10.0) < 0.001,
   "C2  the blended figure is still Sigma ad spend over Sigma net sales",
   C["acAcos"])

# ===========================================================================
print("\nD. Chewy KEEPS ACOS, because Chewy's really is one")
# ===========================================================================
CHEWY = js[js.index("const CHEWY_BE_COLUMNS"):]
CHEWY = CHEWY[:CHEWY.index("\n];") + 3]
ok("label: 'Actual ACOS %'" in CHEWY,
   "D1  /!\\ Chewy's column is UNTOUCHED. Its denominator is realised sales - "
   "direct plus recurring autoship - which IS the ad-attributed slice, so it "
   "is an ACOS and renaming it would have been the same error mirrored")
ok("Autoship actualised" in CHEWY, "D1b ...and it names that denominator")
ok("the AD-ATTRIBUTED slice" in CHEWY,
   "D2  /!\\ and it no longer claims to be built the way Amazon Break-Even "
   "builds its own, which was the false sentence this release found")
ok("'Actual ACOS %':      'Spend / realised sales'" in js,
   "D3  the Chewy measure vocabulary still declares it (rule 3a)")

# ===========================================================================
print("\nE. Break Even ACOS is NOT renamed, and that is deliberate")
# ===========================================================================
eq("E1  /!\\ 'Break Even ACOS pct' survives in both files. It is "
   "(price - total cost) / price, a per-UNIT ceiling as a share of price, "
   "which is a genuine break-even ACOS - and it is Blake's column name",
   (s.count('as "Break Even ACOS pct"'), q.count('as "Break Even ACOS pct"')), (1, 1))
ok("'ACOS Headroom pts'" in js,
   "E2  and so does ACOS Headroom pts - Jason's call, asked and answered, so "
   "only ONE header in Blake's file changed")
ok("Break-even ACOS minus the TACoS" in CARDS,
   "E2b ...with its tooltip naming both sides honestly")

# The v10.19 drift guard owns the file-vs-embedded comparison; this is the
# narrower claim that the rename landed in both halves at once.
def outcols(text):
    return re.findall(r'as "([^"]*)"', re.sub(r"--[^\n]*", "", text))
eq("E3  the embedded SQL and the .sql file still emit the SAME columns in the "
   "SAME order", outcols(SQLBODY), outcols(q))

# ===========================================================================
print("\nF. the release names itself")
# ===========================================================================
C_ = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
chip = re.search(r"(v\d+\.\d+)\s*·\s*(\d{4}-\d{2}-\d{2})", s)
decl = re.search(r"current version \*\*(v\d+\.\d+)\*\*", C_)
ok(chip is not None and decl is not None and chip.group(1) == decl.group(1),
   "F1  the version chip and CLAUDE.md name the SAME release",
   "%s vs %s" % (chip.group(1) if chip else None, decl.group(1) if decl else None))
ok("v12.63" in C_, "F2  CLAUDE.md carries the entry")

print("\n" + "-" * 70)
print("  %d passed, %d failed" % (passed, failed))
print("-" * 70)
sys.exit(1 if failed else 0)
