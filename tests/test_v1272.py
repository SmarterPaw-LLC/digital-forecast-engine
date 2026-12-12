#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.72 - a reorder PO that is already due stops vanishing from the schedule.

- **Jason:** *"this is pawty mix 60 days vs 30 days. how can this be correct?"*
  - the same cell reading **1,131 cases** at a 60d velocity window and **22** at
  30d.

Measured on the live database, 2026-12-01:

    SP-0055 Jar of Catnibas Catnip Pawty Mix
      velocity_calculated  v30 = 65.20/day   v60 = 48.95/day  (US)
      reorder_qty_days = 90, case_qty = 4
      no BOM parents, no Walmart sales -> blended_daily is the view figure alone

    one reorder event at the 60d rate ~= 51.6 x 90 = 4,644 units = 1,161 cases
    the cell he saw                                  = 4,524 units = 1,131 cases

So the spike IS one Amazon FBA reorder PO. `inventoryNeed(X)` is a STEP
function - the reorder loop adds an event's entire reorder_qty_days of demand
the moment X crosses its order-by day - and the weekly panel differences it.

/!\ THE DEFECT: a faster velocity empties the shelf sooner and pulls the
order-by day to at-or-before TODAY. The event is then already inside need(0),
which the first bucket subtracted, so the whole PO disappeared. That is the 22.

The invariant that catches it, and which section B drives: **the weekly column
must sum to the last cumulative value.**
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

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
    return js[i:js.index("\n}", i) + 2]


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


SHIPPED = fn_flat("getInventoryWeeklyBreakdown")

# The pre-v12.72 line, restored verbatim so the two can be driven side by side.
LEGACY = (SHIPPED
          .replace("getInventoryWeeklyBreakdown", "legacyWeeklyBreakdown")
          .replace("""    const dueAlready = startOffset <= 0;   // the bucket that contains today
    const units = isReal
      ? (dueAlready ? Math.max(0, needFn(r, endDay))
                    : Math.max(0, needFn(r, endDay) - needFn(r, startDay)))
      : 0;""",
                   "    const units = isReal ? Math.max(0, needFn(r, endDay) - needFn(r, startDay)) : 0;"))
assert "dueAlready" not in LEGACY, "the legacy copy still carries the fix"
assert "needFn(r, endDay) - needFn(r, startDay)) : 0;" in LEGACY

# ══════════════════════════════════════════════════════════════════════
print("\nA. The shape of the fix")
# ══════════════════════════════════════════════════════════════════════
ok("const dueAlready = startOffset <= 0;" in js,
   "A1  the bucket containing today is identified by its OFFSET, not its index")
ok("dueAlready ? Math.max(0, needFn(r, endDay))" in js,
   "A2  and it does not subtract need(0)")
ok("needFn(r, endDay) - needFn(r, startDay)" in js,
   "A3  every other bucket still differences, unchanged")
eq("A4  cumulative mode is untouched",
   js.count("const cumUnits = isReal ? Math.max(0, needFn(r, endDay)) : 0;"), 1)

# ══════════════════════════════════════════════════════════════════════
print("\nB. /!\\ THE PO THAT DISAPPEARED")
# ══════════════════════════════════════════════════════════════════════
B = run_node(os.path.join(SP, "_v1272_b.js"), "\n".join([
    """// A stand-in for inventoryNeed shaped exactly like the real one: a smooth
       // base draw PLUS a step of the whole PO once X crosses its order-by day.
       // SP-0055's real figures: 51.6 units/day at 60d, 67.8 at 30d,
       // reorder_qty_days = 90.
       let ORDER_DAY = 21, RATE = 51.6, PO = 4524;
       globalThis.IP_INHOUSE_ALL_CHANS = ['amazon','shopify','chewy','walmart','bundle','events'];
       globalThis.inventoryNeedChannels = (rec, X, chans) => inventoryNeed(rec, X);
       globalThis.inventoryNeed = (rec, X) =>
         Math.round(RATE * Math.max(0, X)) + (X >= ORDER_DAY ? PO : 0);""",
    SHIPPED, LEGACY,
    """const R = { master_id: 'SP-0055' };
       const sum = a => a.reduce((t, w) => t + w.units, 0);
       const out = {};
       // (1) the PO is due INSIDE the window - both builders agree
       ORDER_DAY = 21; RATE = 51.6;
       let now = getInventoryWeeklyBreakdown(R, 8), old = legacyWeeklyBreakdown(R, 8);
       out.inside = { now: now.map(w => w.units), old: old.map(w => w.units),
                      sumNow: sum(now), sumOld: sum(old),
                      cumLast: now[now.length - 1].cumUnits };
       // (2) /!\\ the faster window pulls the order-by day to BEFORE today
       ORDER_DAY = -3; RATE = 67.8;
       now = getInventoryWeeklyBreakdown(R, 8); old = legacyWeeklyBreakdown(R, 8);
       out.due = { now: now.map(w => w.units), old: old.map(w => w.units),
                   sumNow: sum(now), sumOld: sum(old),
                   cumLast: now[now.length - 1].cumUnits,
                   need0: inventoryNeed(R, 0) };
       // (3) no PO at all - the two builders must be byte-identical
       ORDER_DAY = 9999; RATE = 51.6;
       now = getInventoryWeeklyBreakdown(R, 8); old = legacyWeeklyBreakdown(R, 8);
       out.none = { now: now.map(w => w.units), old: old.map(w => w.units),
                    sumNow: sum(now), cumLast: now[now.length - 1].cumUnits };
       console.log(JSON.stringify(out));""",
]))

# (1) With the order day inside the window nothing moved.
eq("B1  a PO due inside the window is unchanged", B["inside"]["now"], B["inside"]["old"])
ok(max(B["inside"]["now"]) > 4000,
   "B1b and it still lands as one week's spike, as he chose", max(B["inside"]["now"]))

# (2) The defect.
ok(B["due"]["need0"] >= 4524, "B2  an already-due PO is inside need(0)", B["due"]["need0"])
eq("B2b /!\\ the OLD builder lost it entirely",
   B["due"]["sumOld"], B["due"]["cumLast"] - B["due"]["need0"])
ok(B["due"]["sumOld"] < B["due"]["sumNow"] - 4000,
   "B2c  - over 4,000 units short", [B["due"]["sumOld"], B["due"]["sumNow"]])
# /!\ THE BUCKET CONTAINING TODAY IS FOUND BY ITS OFFSET, NOT ITS INDEX -
# which is what A1 above already requires of the APP, and what this assertion
# did not do of ITSELF. getInventoryWeeklyBreakdown buckets Sunday-to-Sunday
# and gates each bucket on `endDay > 0`, so on a SATURDAY the week-0 bucket has
# no forward day left in it, comes back 0 in BOTH builders, and the carry lands
# in the next one. Hardcoding index 0 passed Sunday-to-Friday and went red every
# Saturday on code that is correct - a date-dependent assertion, not a defect.
# Proven 2026-12-12 (a Saturday) by running this suite against v12.148's own
# index.html, where it fails identically.
_carry = next((i for i in range(len(B["due"]["now"]))
               if B["due"]["now"][i] != B["due"]["old"][i]), None)
ok(_carry is not None, "B3  the carry lands in a bucket", _carry)
ok(all(B["due"]["now"][i] == 0 and B["due"]["old"][i] == 0 for i in range(_carry or 0)),
   "B3a and every bucket before it is empty in BOTH builders",
   [B["due"]["now"][:_carry], B["due"]["old"][:_carry]])
ok(B["due"]["now"][_carry] > B["due"]["old"][_carry] + 4000,
   "B3b it is carried in the bucket containing today now",
   [_carry, B["due"]["now"][_carry], B["due"]["old"][_carry]])

# /!\ THE INVARIANT. This is the check that would have caught it.
eq("B4  /!\\ the weekly column SUMS to the last cumulative value",
   B["due"]["sumNow"], B["due"]["cumLast"])
eq("B4b and still does when the PO is due inside the window",
   B["inside"]["sumNow"], B["inside"]["cumLast"])
eq("B4c and with no PO at all", B["none"]["sumNow"], B["none"]["cumLast"])
# ...which the old one did NOT satisfy, and that is the defect in one line.
ok(B["due"]["sumOld"] != B["due"]["cumLast"],
   "B4d /!\\ the old builder broke that invariant")

# (3) Nothing moved on the ordinary path.
eq("B5  with no PO the two builders are identical", B["none"]["now"], B["none"]["old"])

# ══════════════════════════════════════════════════════════════════════
print("\nC. The release")
# ══════════════════════════════════════════════════════════════════════
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "C1  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "C2  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok("## v12.72 -" in cm, "C3  and this release's entry exists")

try: os.remove(os.path.join(SP, "_v1272_b.js"))
except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
