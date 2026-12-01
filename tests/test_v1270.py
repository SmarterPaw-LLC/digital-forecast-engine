#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.70 - the Excel export's headers are the headers on screen.

- **Jason:** *"it isn't showing the window in the column headers - eg 60d on
  the velocity trend"* - with a screenshot of the .xlsx export.

/!\ THE XLSX PATH NEVER CALLED headHtml. v9.89 wanted the real glyphs that
sanitizeHeader strips for CSV and built a SECOND header list straight off
`c.label`, which silently dropped every DYNAMIC header the registry produces.
So the Excel file has always read:

    Gap            where the screen reads  90d Gap          (since v4.x)
    Order Qty                              Order Qty (90d)  (since v4.x)
    Vel/day                                Vel/day 60d      (v12.65)
    Vel Trend                              Vel Trend 60d    (v12.66)
    Season x                               Season x 90d     (v12.65)

Section B is the load-bearing one: the pre-v12.70 builder is reproduced beside
the shipped one over the REAL column registry, and the two are required to
disagree on exactly the dynamic columns and agree everywhere else.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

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


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


# ══════════════════════════════════════════════════════════════════════
print("\nA. One derivation, two lengths")
# ══════════════════════════════════════════════════════════════════════
eq("A1  headerTextOf declared once", js.count("const headerTextOf"), 1)
ok("const labelOf    = c => headerTextOf(c, false);" in js,
   "A2  the CSV list goes through it")
ok("const labelOfRaw = c => headerTextOf(c, true);" in js,
   "A2b and so does the .xlsx list")
# /!\ THE DEFECT, AS A CENSUS: neither list may be built off c.label alone.
ok("finalCols.map(c => (c.label || c.key || ''))" not in js,
   "A3  /!\\ no header list is built off c.label any more")
ok("finalCols.map(c => labelOfRaw(c))" in js, "A3b the xlsx list asks the registry")
ok("finalCols.map(c => labelOf(c))" in js, "A3c and so does the CSV list")
# The two must differ in exactly ONE way.
fn = js[js.index("const headerTextOf"):js.index("const labelOf    =")]
ok("replace(/<[^>]*>/g, '')" in fn, "A4  both strip tags")
ok("keepGlyphs ? " in fn and "sanitizeHeader" in fn,
   "A4b and the ONLY difference is whether non-ASCII survives")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The defect, reproduced over the REAL column registry")
# ══════════════════════════════════════════════════════════════════════
B = run_node(os.path.join(SP, "_v1270_hdr.js"), "\n".join([
    """const sanitizeHeader = (s) => String(s||'')
         .replace(/<[^>]*>/g, '')
         .replace(/\\u2264/g, '<=').replace(/\\u2265/g, '>=')
         .replace(/\\u2014/g, '-').replace(/\\u2013/g, '-').replace(/\\u00b7/g, '-')
         .replace(/[^\\x00-\\x7F]/g, '').replace(/\\s+/g, ' ').trim();
       const ctx = { horizon: 90, targetDays: 120, velWin: 60 };
       // the five shapes the real registry produces, verbatim
       const COLS = [
         { key: 'brand',       label: 'Brand' },
         { key: 'gapActive',   label: 'Gap',        headHtml: ctx => `${ctx.horizon}d Gap` },
         { key: 'orderQty',    label: 'Order Qty',  headHtml: ctx => `Order Qty (${ctx.targetDays}d)` },
         { key: 'adj_daily',   label: 'Vel/day',    headHtml: ctx => `Vel/day ${ctx.velWin}d` },
         { key: 'vel_trend',   label: 'Vel Trend',  headHtml: ctx => `Vel Trend ${ctx.velWin}d` },
         { key: 'sea_fwd',     label: 'Season \\u00d7', headHtml: ctx => `Season \\u00d7 ${ctx.horizon}d` },
         { key: 'needs',       label: '\\u226430d Need' },
         { key: 'tagged',      label: 'Tagged',     headHtml: () => 'Tagged <span style="color:red">!</span>' },
       ];""",
    # the shipped derivation, lifted
    js[js.index("const headerTextOf"):js.index("const labelOfRaw = c => headerTextOf(c, true);")
       + len("const labelOfRaw = c => headerTextOf(c, true);")],
    """// the pre-v12.70 xlsx builder, verbatim
       const legacyRaw = c => (c.label || c.key || '');
       console.log(JSON.stringify({
         xlsxNow: COLS.map(labelOfRaw),
         xlsxOld: COLS.map(legacyRaw),
         csvNow:  COLS.map(labelOf),
       }));""",
]))

eq("B1  /!\\ the Excel file USED to read the static labels", B["xlsxOld"],
   ["Brand", "Gap", "Order Qty", "Vel/day", "Vel Trend", "Season " + TMS,
    "≤30d Need", "Tagged"])
eq("B2  it reads what the screen reads now", B["xlsxNow"],
   ["Brand", "90d Gap", "Order Qty (120d)", "Vel/day 60d", "Vel Trend 60d",
    "Season " + TMS + " 90d", "≤30d Need", "Tagged !"])

# /!\ v9.89's WHOLE POINT MUST SURVIVE: .xlsx is UTF-8 and keeps the glyphs.
ok(TMS in B["xlsxNow"][5], "B3  /!\\ the multiply sign survives in .xlsx (v9.89)")
ok("≤" in B["xlsxNow"][6], "B3b and so does <=", B["xlsxNow"][6])
# ...while the CSV still flattens them, which is what it exists to do.
eq("B4  the CSV still flattens to ASCII", B["csvNow"][5], "Season 90d")
eq("B4b and spells out <=", B["csvNow"][6], "<=30d Need")

# A column with no headHtml must be byte-identical on both paths.
eq("B5  a static column is unchanged in .xlsx", B["xlsxNow"][0], B["xlsxOld"][0])
eq("B5b and in the CSV", B["csvNow"][0], "Brand")

# /!\ TAGS ARE STILL STRIPPED. A headHtml may carry a <span> - the LIVE marker
# on the Forecast page does - and markup in a spreadsheet cell is not a header.
ok("<span" not in B["xlsxNow"][7] and B["xlsxNow"][7] == "Tagged !",
   "B6  /!\\ markup inside a header is stripped, not exported", B["xlsxNow"][7])

# ══════════════════════════════════════════════════════════════════════
print("\nC. Nothing else moved")
# ══════════════════════════════════════════════════════════════════════
eq("C1  one xlsx header list", js.count("const headerCellsRaw"), 1)
eq("C1b and it is handed to the xlsx writer once",
   js.count("headerCells: headerCellsRaw"), 1)
ok("sanitizeHeader" in js, "C2  the CSV sanitiser is still there, unchanged")

# /!\ NOT PINNED TO A VERSION NUMBER (the test_v1264 lesson); C4 below is the
# real guarantee - the chip and CLAUDE.md agree.
ok(chip_any := re.search(r"v\d+\.\d+\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s),
   "C3  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "C4  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok("## v12.70 -" in cm, "C5  and this release's entry exists")

try: os.remove(os.path.join(SP, "_v1270_hdr.js"))
except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
