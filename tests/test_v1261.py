#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.61 - the card that received the upload repaints itself, at once.

- **Jason:** *"the checks here don't seem to update in real time after i
  upload new data"* ... *"for any of the uploads"*

Measured on the shipped file: of the **23** upload success paths, **nine**
with a coverage grid never touched it, and the other twelve reached it only
as the LAST step of `refreshUploadDataRanges` - 22 rollups, **13.3s** by
v11.76's own measurement, in registry order rather than starting with the
card the operator is standing on.

The status line and the `last loaded` line are set by the handler itself,
which is exactly why those two looked live while the grid underneath them did
not.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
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


def const_block(name):
    i = js.index("const %s = {" % name)
    return js[i:js.index("\n};", i) + 3]


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-2500:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


print("\n" + "=" * 70)
print("  v12.61  the card that took the upload does not wait for 21 others")
print("=" * 70)

# ===========================================================================
print("\nA. one helper, and it is keyed on the TABLE")
# ===========================================================================
eq("A1  declared exactly once", js.count("async function uploadDidLand("), 1)
H = fn_flat("uploadDidLand")
ok("dzTablesFor(id).some(src => src.table === table)" in H,
   "A2  /!\\ it resolves CARDS FROM THE TABLE - fba_inventory_snapshots backs "
   "two cards and a dzId argument would leave the sibling stale")
ok(H.index("dzRecentInvalidate(table)") < H.index("renderDzRecentUploads(id)"),
   "A3  /!\\ the rail cache is dropped BEFORE the repaint, or the rail redraws "
   "the rows from before the upload that just landed")
ok("if (!document.getElementById(id)) continue" in H,
   "A4  a card that is not in the DOM is skipped, not repainted into nothing")
ok("refreshUploadDataRanges" not in H,
   "A5  /!\\ it does NOT run the page-wide sweep - this is the one card the "
   "operator is looking at and it must not queue behind twenty-one others")

# ===========================================================================
print("\nB. the real helper, driven over the real registry")
# ===========================================================================
HARNESS = (const_block("DZ_RECENT_SOURCES") + "\n" + fn_flat("dzTablesFor") + "\n"
           + fn_flat("uploadDidLand") + r"""
let LOG = [];
let PRESENT = new Set(Object.keys(DZ_RECENT_SOURCES));   // every card on screen
let THROW_ON = null;
function dzRecentInvalidate(t) { LOG.push('invalidate:' + t); }
function renderDzRecentUploads(id) {
  LOG.push('rail:' + id);
  if (THROW_ON === id) throw new Error('boom');
}
async function renderUploadCoverage(id) { LOG.push('coverage:' + id); }
const document = { getElementById: (id) => PRESENT.has(id) ? { id } : null };

(async () => {
  const out = {};
  const run = async (tbl) => { LOG = []; await uploadDidLand(tbl); return LOG.slice(); };

  out.fbaInv   = await run('fba_inventory_snapshots');
  out.sqp      = await run('amazon_query_performance_asin');
  out.traffic  = await run('amazon_sales_traffic');
  out.trafSnap = await run('amazon_sales_traffic_snapshot');
  out.unknown  = await run('walmart_catalog');
  out.empty    = await run('');

  // A card that is not on screen is skipped.
  PRESENT = new Set(['dz-fba-inv']);
  out.oneOnScreen = await run('fba_inventory_snapshots');
  PRESENT = new Set(Object.keys(DZ_RECENT_SOURCES));

  // A throwing renderer must not take the sibling card down with it.
  THROW_ON = 'dz-fba-inv';
  out.throwing = await run('fba_inventory_snapshots');
  THROW_ON = null;

  console.log(JSON.stringify(out));
})();
""")
B = run_node(os.path.join(SP, "_v1261_b.js"), HARNESS)

eq("B1  /!\\ ONE TABLE, TWO CARDS: an FBA snapshot repaints the US card AND "
   "the EU/UK one, because both read fba_inventory_snapshots",
   B["fbaInv"],
   ["invalidate:fba_inventory_snapshots",
    "rail:dz-fba-inv", "coverage:dz-fba-inv",
    "rail:dz-fba-inv-eu", "coverage:dz-fba-inv-eu"])
eq("B2  ...and so does the SQP pair, which share one table behind view_type",
   [x for x in B["sqp"] if x.startswith("coverage:")],
   ["coverage:dz-amz-sqp-asin", "coverage:dz-amz-sqp-brand"])
eq("B3  /!\\ EITHER Sales & Traffic table finds the card - the uploader routes "
   "to one of two depending on the date range picked",
   [x for x in B["traffic"] if x.startswith("coverage:")], ["coverage:dz-sales-traffic"])
eq("B3b ...the snapshot table too",
   [x for x in B["trafSnap"] if x.startswith("coverage:")], ["coverage:dz-sales-traffic"])
eq("B4  a table with no card repaints nothing and throws nothing - "
   "walmart_catalog is a deliberate exclusion (v11.08)",
   [x for x in B["unknown"] if not x.startswith("invalidate")], [])
eq("B5  an empty table is a no-op, not an invalidate-everything", B["empty"], [])
eq("B6  a card that is not on screen is skipped",
   [x for x in B["oneOnScreen"] if x.startswith("coverage:")], ["coverage:dz-fba-inv"])
ok("coverage:dz-fba-inv-eu" in B["throwing"],
   "B7  /!\\ a renderer that throws does not take the sibling card with it",
   B["throwing"])

# ===========================================================================
print("\nC. EVERY upload success path, not the one that was reported")
# ===========================================================================
lines = s.split("\n")
AUDITS = [(i + 1, re.search(r"logAudit\('(upload\.[a-z0-9_]+)'", l).group(1))
          for i, l in enumerate(lines) if "logAudit('upload." in l]
eq("C1  23 upload success paths, as measured", len(AUDITS), 23)

# walmart_catalog and chewy_catalog write CURRENT-STATE tables and are in
# neither DZ_RECENT_SOURCES nor the coverage grid, so there is nothing to
# repaint. Named here so a future card for either fails this suite.
EXCLUDED = {"upload.walmart_catalog", "upload.chewy_catalog"}

missing = []
for ln, action in AUDITS:
    win = "\n".join(lines[ln - 1:min(len(lines), ln + 12)])
    if "uploadDidLand('" not in win:
        missing.append(action)
eq("C2  /!\\ the ONLY paths without a repaint are the two declared exclusions "
   "- a new uploader that forgets one fails here",
   sorted(missing), sorted(EXCLUDED))
eq("C3  21 repaint calls, one per remaining path",
   js.count("uploadDidLand('"), 21)

reg = const_block("DZ_RECENT_SOURCES")
CALLED = sorted(set(re.findall(r"uploadDidLand\('([a-z0-9_]+)'\)", js)))
bad = [t for t in CALLED if ("'%s'" % t) not in reg]
eq("C4  /!\\ every table handed to it is one the REGISTRY knows - a typo would "
   "resolve to no cards and silently do nothing (the v10.19 trap)", bad, [])
ok(len(CALLED) >= 18, "C5  ...across %d distinct tables" % len(CALLED), CALLED)

# ===========================================================================
print("\nD. the reported card, and the defect it had")
# ===========================================================================
FBA = fn_flat("handleFbaInventoryUpload")
ok("uploadDidLand('fba_inventory_snapshots')" in FBA,
   "D1  /!\\ THE REPORTED CARD: the FBA Inventory handler repaints its grid. "
   "Before v12.61 it set the status line and the `last loaded` line directly "
   "and called NOTHING that touches the coverage grid - which is exactly what "
   "he saw: two live lines over a stale grid")
ok("setSt(" in FBA and "setLast(" in FBA,
   "D2  ...and still sets both of those itself, unchanged")
ok(FBA.index("logAudit('upload.fba_inventory'") < FBA.index("uploadDidLand("),
   "D3  the repaint follows the write, never precedes it")

SWEEP = fn_flat("renderAllUploadCoverage")
ok("for (const dzId of Object.keys(DZ_RECENT_SOURCES))" in SWEEP and "await" in SWEEP,
   "D4  /!\\ the page-wide sweep is still SEQUENTIAL and in REGISTRY ORDER - "
   "which is why the card you just used could be twenty-first in line, and "
   "why the targeted repaint exists rather than a faster sweep")

# ===========================================================================
print("\nE. the release names itself")
# ===========================================================================
C_ = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
chip = re.search(r"(v\d+\.\d+)\s*·\s*(\d{4}-\d{2}-\d{2})", s)
decl = re.search(r"current version \*\*(v\d+\.\d+)\*\*", C_)
ok(chip is not None and decl is not None and chip.group(1) == decl.group(1),
   "E1  the version chip and CLAUDE.md name the SAME release",
   "%s vs %s" % (chip.group(1) if chip else None, decl.group(1) if decl else None))
ok("v12.61" in C_, "E2  CLAUDE.md carries the entry")

print("\n" + "-" * 70)
print("  %d passed, %d failed" % (passed, failed))
print("-" * 70)
sys.exit(1 if failed else 0)
