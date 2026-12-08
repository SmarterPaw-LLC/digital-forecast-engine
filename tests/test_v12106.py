#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v12.106 - the purge reads the registry, so it cannot freeze again.

- Jason, 2026-12-08, with the Delete + Purge dialog open:
  "check that this delete still deletes everywhere it needs to"

It did not. The dialog said it would delete "the product record AND every
child row across every table" and walked a list hand-written in v7.00 -
twelve tables - while PRODUCT_MASTER_ID_TABLES had grown to twenty-six.
Eleven real tables were missed. Measured on SP-0039 Meowi-Waui before any
of this was written:

    survives the purge      1,973 rows   amazon_storage_fees 1,068 (no FK),
                                         chewy_ad_spend 898 + chewy_catalog 1
                                         + fba_fee_preview 6 (ON DELETE SET
                                         NULL - the row stays, master_id is
                                         nulled)
    deleted, never counted  4,507 rows   amazon_sp_search_term 3,568,
                                         amazon_query_performance_asin 800,
                                         chewy_sales_weekly 91,
                                         amazon_sales_traffic 48 - all
                                         ON DELETE CASCADE, so Postgres took
                                         them and the dialog reported none

And one row in amazon_storage_fees already carries a master_id no product
has, which is the leak with its own receipt.

This is hard rule #1 in its exact shape: two lists of "every table that
carries master_id", one maintained and build-tested (v11.90), one frozen.
So the list is DERIVED now, and this suite fails the build if anybody
writes a second one.

  * A  the purge list is derived, and the v7.00 array is gone.
  * B  every registry entry declares a label or a reason not to be purged.
  * C  the derived list, driven in node.
  * D  the regression guard: the eleven tables this release adds.
  * E  the dialog counts exactly what the purge deletes.
  * F  the stale label is gone.
"""
import io, json, os, re, subprocess, sys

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
        print("  FAIL  %s%s" % (label, ("  got: %s" % ascii(extra)) if extra is not None else ""))


def eq(label, got, want):
    ok(got == want, label, None if got == want else "%s want %s" % (ascii(got), ascii(want)))


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index("\n}", i) + 2]


def const_obj(name):
    i = js.index("const " + name + " = {")
    return js[i:js.index("\n};", i) + 3]


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-2500:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: %s" % path)
    return json.loads(r.stdout.strip().splitlines()[-1])


print("\n" + "=" * 70)
print("  v12.106  the purge reads the registry")
print("=" * 70)

REGSRC = const_obj("PRODUCT_MASTER_ID_TABLES")

# ---------------------------------------------------------------------------
print("\nA. the purge list is derived, and v7.00's array is gone")
# ---------------------------------------------------------------------------
eq("A1  /!\\ the hand-written PRODUCT_CHILD_TABLES array is deleted",
   js.count("const PRODUCT_CHILD_TABLES"), 0)
eq("A1b ...and nothing references it by that name at all",
   js.count("PRODUCT_CHILD_TABLES"), 0)

ok("function productChildTables()" in js, "A2  productChildTables() is declared")
body = fn_flat("productChildTables")
ok("PRODUCT_MASTER_ID_TABLES" in body,
   "A3  /!\\ ...and it reads the registry rather than a list of its own")

# /!\ IT HAS TO BE A FUNCTION. The registry is declared further down the same
# script, so a `const` initialised from it is a TDZ ReferenceError at load -
# clean under `node --check` and dead in the page (RULES.md #24).
ok(js.index("function productChildTables()") < js.index("const PRODUCT_MASTER_ID_TABLES"),
   "A4  /!\\ the reader sits BEFORE the registry, which is why it is lazy")
ok(re.search(r"(?:const|let|var)\s+\w+\s*=\s*Object\.entries\(PRODUCT_MASTER_ID_TABLES", js) is None,
   "A4b ...and nothing reads the registry at module scope")

# ---------------------------------------------------------------------------
print("\nB. every entry declares a label, or a reason not to be purged")
# ---------------------------------------------------------------------------
body_nc = re.sub(r"(?m)^\s*//.*$", "", REGSRC)
ENTRIES = {}
for em in re.finditer(r"(?m)^\s*([a-z0-9_]+):\s*\{\s*d:\s*'([a-z]+)'([\s\S]*?)\},\s*$", body_nc):
    ENTRIES[em.group(1)] = em.group(3)

ok(len(ENTRIES) >= 26, "B1  the registry parsed", len(ENTRIES))

neither = sorted(k for k, v in ENTRIES.items() if "label:" not in v and "purge:" not in v)
eq("B2  /!\\ every entry carries a label or a purge reason", neither, [])

both = sorted(k for k, v in ENTRIES.items() if "label:" in v and "purge:" in v)
eq("B2b ...and never both, so one entry is one decision", both, [])

# A table the purge SKIPS is the decision this suite exists to stop being
# made silently - so it has to say why, the way a merge skip does.
nowhy = sorted(k for k, v in ENTRIES.items() if "purge:" in v and "purgeWhy:" not in v)
eq("B3  /!\\ every purge skip carries its reason", nowhy, [])

eq("B4  products is the only entry the purge calls its own row",
   sorted(k for k, v in ENTRIES.items() if "purge: 'self'" in v), ["products"])
eq("B5  /!\\ and the two VIEWS are declared as views",
   sorted(k for k, v in ENTRIES.items() if "purge: 'view'" in v),
   ["velocity_calculated", "walmart_cost_per_each"])
for t in ("velocity_calculated", "walmart_cost_per_each"):
    ok("a view over" in ENTRIES[t], "B5b ...and %s says it is one" % t)

# ---------------------------------------------------------------------------
print("\nC. the derived list, driven")
# ---------------------------------------------------------------------------
drv = run_node(os.path.join(SP, "_v12106_list.js"), "\n".join([
    REGSRC,
    fn_flat("productChildTables"),
    "const L = productChildTables();",
    "console.log(JSON.stringify({",
    "  n: L.length,",
    "  tables: L.map(o => o.table),",
    "  labels: L.map(o => o.label),",
    "  nolabel: L.filter(o => !o.label || !String(o.label).trim()).map(o => o.table),",
    "  keys: Object.keys(PRODUCT_MASTER_ID_TABLES),",
    "  skipped: Object.entries(PRODUCT_MASTER_ID_TABLES).filter(([,v]) => v.purge).map(([k]) => k),",
    "}));",
]))

eq("C1  /!\\ the purge walks 23 tables, not v7.00's twelve", drv["n"], 23)
eq("C2  /!\\ it is every registry key less the declared skips",
   sorted(drv["tables"]),
   sorted(set(drv["keys"]) - set(drv["skipped"])))
eq("C3  every row carries a label", drv["nolabel"], [])
ok("products" not in drv["tables"], "C4  /!\\ the product row itself is NOT a child table")
dupes = sorted({l for l in drv["labels"] if drv["labels"].count(l) > 1})
eq("C5  one label, one table", dupes, [])
eq("C6  the three skips are products and the two views",
   sorted(drv["skipped"]), ["products", "velocity_calculated", "walmart_cost_per_each"])

# ---------------------------------------------------------------------------
print("\nD. the regression guard - the eleven this release adds")
# ---------------------------------------------------------------------------
# /!\ EACH ONE WITH THE REASON IT WAS INVISIBLE, because the three failure
# modes look nothing alike from the dialog and only one of them orphans rows.
CASCADED = [  # Postgres took them; the dialog counted none of them
    "amazon_query_performance_asin", "amazon_sales_traffic",
    "amazon_sales_traffic_snapshot", "amazon_sp_search_term",
    "chewy_sales_weekly", "pnl_action_items",
]
SET_NULL = [  # the row SURVIVED with its master_id nulled
    "chewy_ad_spend", "chewy_catalog", "fba_fee_preview", "walmart_catalog",
]
NO_FK = ["amazon_storage_fees"]  # the row survived, master_id dangling

for t in CASCADED:
    ok(t in drv["tables"], "D1  %s is purged, and now counted" % t)
for t in SET_NULL:
    ok(t in drv["tables"], "D2  /!\\ %s no longer survives with a nulled master_id" % t)
for t in NO_FK:
    ok(t in drv["tables"], "D3  /!\\ %s no longer survives with a dangling master_id" % t)

# Eleven, not thirteen: the other two misses are VIEWS, so they were never
# rows a DELETE could have addressed.
eq("D4  /!\\ and the list grew from 12 to 23", drv["n"] - 12, 11)

# ---------------------------------------------------------------------------
print("\nE. the dialog counts exactly what the purge deletes")
# ---------------------------------------------------------------------------
# One list, two walks - a count built from a different list than the delete
# is a dialog that lies about what it is about to do.
cnt = fn_flat("countProductChildren")
dele = fn_flat("deleteProduct")
ok("productChildTables()" in cnt, "E1  the count walks the derived list")
ok("productChildTables()" in dele, "E2  /!\\ ...and so does the delete")
# The CALL SITES, not the declaration or the note above the registry.
eq("E3  nothing else walks a table list of its own",
   js.count("of productChildTables()"), 2)
ok(".delete().eq('master_id', masterId)" in dele,
   "E4  the delete is still keyed on master_id")

# bom is NOT in the registry - it carries bundle_master_id and
# component_master_id, not master_id - so both paths keep their own block.
for col in ("bundle_master_id", "component_master_id"):
    ok("'bom'" in dele and col in dele, "E5  bom is still purged on %s" % col)
ok("bom" not in ENTRIES, "E5b ...and bom is correctly not in the master_id registry")

# ---------------------------------------------------------------------------
print("\nF. the stale label is gone")
# ---------------------------------------------------------------------------
# sales_weekly holds amazon_* channels only; Shopify and Chewy each have
# their own table and their own line, so naming all three on one row had the
# dialog reporting one table's rows under three channels' names (rule 3a).
ok("Shopify legacy" not in REGSRC,
   "F1  /!\\ sales_weekly no longer claims Shopify and Chewy rows")
ok("Sales rows (Amazon, all marketplaces)" in REGSRC,
   "F2  ...it names the channels it actually carries")

print("\n" + "-" * 68)
print("  %d passed, %d failed" % (passed, failed))
print("-" * 68)
sys.exit(1 if failed else 0)
