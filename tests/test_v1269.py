#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.69 - one seasonal filter, and an option that EXCLUDES seasonal products.

- **Jason:** *"what does this drop down do? i need a way to filter out products
  marked as seasonal on the product card"*

Every option on that dropdown was an INCLUDE. There was no way to say
"everything except", which is what he asked for.

/!\ AND READING IT FOUND THAT THREE OF ITS FOUR COPIES WERE DEAD. v7.79 renamed
the option values ('seasonal' / 'standard' -> 'seasonal_product' /
'has_seasonality' / 'neither') and updated ONE of the four sites. The other
three - getVisibleInventory, the CSV export, and the export dialog's row
counter, whose own comment claims it "mirrors main render + export path so the
dialog's counter matches the actual export row count" - still tested the old
values. So three of the five choices narrowed the table and NOTHING else.

Live populations, 2026-12-01:

    total 666 - seasonal checkbox 62 - has seasonality 2 - limited 1
    neither 604 - not_seasonal_product 604

Section B is the load-bearing one: the dead copy is reproduced verbatim beside
the shipped predicate and the two are required to disagree.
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


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


def options_of(anchor):
    """The option VALUES of one <select>, read out of the markup."""
    blk = s[s.index(anchor):]
    blk = blk[:blk.index("</select>")]
    return re.findall(r'<option value="([^"]*)"', blk)


# ══════════════════════════════════════════════════════════════════════
print("\nA. /!\\ THREE OF THE FOUR COPIES WERE DEAD")
# ══════════════════════════════════════════════════════════════════════
eq("A1  ipSeasonalPass declared once", js.count("function ipSeasonalPass("), 1)
eq("A2  and every Inventory site goes through it",
   js.count("if (!ipSeasonalPass(r)) return false;"), 4)
# /!\ THE CENSUS IS THE GUARANTEE. A fifth copy, or a survivor, fails the build.
eq("A3  no copy of the old reader survives",
   js.count("ip-seasonal-filter')?.value"), 1)
ok("const _seasonPick" not in js, "A3b and the local it fed is gone entirely")
# The dead tests themselves.
ok("_seasonPick === 'seasonal'" not in js, "A4  the v7.78 'seasonal' test is gone")
ok("_seasonPick === 'standard'" not in js, "A4b and the v7.78 'standard' test is gone")
ok("pnlSeasonalMatches" in fn_flat("ipSeasonalPass"),
   "A5  it delegates to the predicate the P&L already used (hard rule #1)")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The defect, reproduced beside the shipped predicate")
# ══════════════════════════════════════════════════════════════════════
LEGACY = """function legacyPass(r, mode) {
  if (!mode) return true;
  const _isSeasonal = r.seasonal === true || r.seasonal_type === 'seasonal' || r.seasonal_type === 'seasonal_limited';
  const _isLimited  = r.seasonal_type === 'seasonal_limited';
  if (mode === 'seasonal' && !_isSeasonal) return false;
  if (mode === 'limited'  && !_isLimited)  return false;
  if (mode === 'standard' &&  _isSeasonal) return false;
  return true;
}"""

B = run_node(os.path.join(SP, "_v1269_b.js"), "\n".join([
    fn_flat("pnlSeasonalMatches"), LEGACY,
    """// four product shapes that between them hit every branch
       const ROWS = {
         checkboxOnly:  { seasonal: true,  seasonal_type: 'standard' },
         shapeOnly:     { seasonal: false, seasonal_type: 'seasonal' },
         limited:       { seasonal: false, seasonal_type: 'seasonal_limited' },
         plain:         { seasonal: false, seasonal_type: 'standard' },
         placeholder:   { seasonal: false, seasonal_type: 'standard', _placeholder: true },
       };
       const MODES = ['', 'seasonal_product', 'has_seasonality', 'limited', 'neither',
                      'not_seasonal_product'];
       const out = { now: {}, old: {} };
       for (const m of MODES) {
         out.now[m] = Object.keys(ROWS).filter(k => pnlSeasonalMatches(ROWS[k], m));
         out.old[m] = Object.keys(ROWS).filter(k => legacyPass(ROWS[k], m));
       }
       console.log(JSON.stringify(out));""",
]))

ALL = ["checkboxOnly", "shapeOnly", "limited", "plain", "placeholder"]
# /!\ THE DEAD COPY LET EVERYTHING THROUGH on the three renamed values.
for m in ("seasonal_product", "has_seasonality", "neither"):
    eq("B1  '%s' used to narrow NOTHING" % m, B["old"][m], ALL)
eq("B1b including the new one", B["old"]["not_seasonal_product"], ALL)
# ...and 'limited' is the one that happened to survive the rename, which is why
# only that option ever worked outside the main table.
eq("B1c 'limited' was the lone survivor", B["old"]["limited"], ["limited"])

eq("B2  it narrows now: seasonal_product", B["now"]["seasonal_product"], ["checkboxOnly"])
eq("B2b has_seasonality", B["now"]["has_seasonality"], ["shapeOnly", "limited"])
eq("B2c limited", B["now"]["limited"], ["limited"])
eq("B2d neither", B["now"]["neither"], ["plain"])
eq("B3  no filter still passes everything", B["now"][""], ALL)

# ══════════════════════════════════════════════════════════════════════
print("\nC. The option he asked for")
# ══════════════════════════════════════════════════════════════════════
eq("C1  'Exclude seasonal products' drops the checkbox rows and keeps the rest",
   B["now"]["not_seasonal_product"], ["shapeOnly", "limited", "plain"])
# /!\ IT IS NOT 'neither'. That drops the year-round products with a seasonal
# SHAPE as well; this keeps them, which is the distinction the label carries.
ok("shapeOnly" in B["now"]["not_seasonal_product"] and "shapeOnly" not in B["now"]["neither"],
   "C2  /!\\ and it is genuinely distinct from 'Neither (flat) only'")
# A synthetic row whose seasonal state is unknown is excluded from every
# non-"all" mode - unchanged, and the new mode must not become an exception.
ok("placeholder" not in B["now"]["not_seasonal_product"],
   "C3  a placeholder is still excluded (its state is unknown, not 'not seasonal')")
ok("placeholder" in B["now"][""], "C3b but present with no filter")

# ══════════════════════════════════════════════════════════════════════
print("\nD. /!\\ THE TWO DROPDOWNS AND THE PREDICATE CANNOT DRIFT AGAIN")
# ══════════════════════════════════════════════════════════════════════
ip_opts = options_of('<select id="ip-seasonal-filter"')
pnl_opts = options_of('<select id="pnl-season"')
eq("D1  the Inventory and P&L dropdowns offer the SAME values", ip_opts, pnl_opts)
ok("not_seasonal_product" in ip_opts, "D1b including the new one", ip_opts)

# This pair is what would have caught the v7.79 rename.
pred = fn_flat("pnlSeasonalMatches")
handled = set(re.findall(r"mode === '([^']+)'", pred))
offered = set(o for o in ip_opts if o)
eq("D2  /!\\ every OFFERED option is handled by the predicate", sorted(offered - handled), [])
eq("D3  /!\\ and every HANDLED mode is offered (no unreachable branch)",
   sorted(handled - offered), [])

# /!\ NOT PINNED TO A VERSION NUMBER (the test_v1264 lesson).
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "D4  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "D5  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok("## v12.69 -" in cm, "D6  and this release's own entry is still there")

for p in ("_v1269_b.js",):
    try: os.remove(os.path.join(SP, p))
    except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
