#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.68 - Date Added is ON, carries its age, and Needs Review opens newest first.

- **Jason:** *"in this products needing review, i need a date added so i can
  see what is new to address here"*

/!\ THE COLUMN ALREADY EXISTED. `date_added` has been in PROD_COLUMNS reading
`products.created_at` all along, at `default:false`. So the answer was to
switch it on - not to build a second one - and A1/A2 are what stop a future
release adding the twin.

Measured on the live database, 2026-12-01, by running the table's OWN
needs-review predicate as SQL (it returns exactly the 50 on his banner):

    50 products, created_at spanning 2026-05-20 -> 2026-11-16
    2026-06 holds 22 of them; Nov 7, Oct 7, Sep 7, Aug 5, Jul 1, May 1
    0 are inside the 14-day fresh window; 7 arrived in the last 30 days

So the list is a BACKLOG, not a new-arrivals queue, and the fresh tint will
show on nothing today. That is the honest state, and he was told it.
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


def col_block(key, nxt):
    """Lift a column object verbatim, dropping the NEXT column's comment block.

    Leaving those trailing comment lines in hands node an unterminated object
    literal, which is how the first cut of this suite failed.
    """
    a = js.index("{ key:'%s'" % key)
    lines = js[a:js.index(nxt, a)].rstrip().split("\n")
    while lines and (not lines[-1].strip() or lines[-1].lstrip().startswith("//")):
        lines.pop()
    blk = "\n".join(lines).rstrip().rstrip(",")
    assert blk.endswith("}"), "col_block(%s) ends: %r" % (key, blk[-80:])
    return blk


COL = col_block("date_added", "\n  { key:'category'")

# ══════════════════════════════════════════════════════════════════════
print("\nA. /!\\ NO SECOND COLUMN WAS BUILT")
# ══════════════════════════════════════════════════════════════════════
eq("A1  exactly one date_added column exists", js.count("key:'date_added'"), 1)
ok("p.created_at" in COL,
   "A2  and it reads products.created_at - the column that was already there")
# A column named for the same fact under a different key is the thing to catch.
for twin in ("'created_at', label", "key:'added'", "key:'date_created'"):
    ok(twin not in js, "A2b no twin column (%s)" % twin)

# One concept, one boundary (rule #8). The Bundles placeholder chip drew the
# same 14-day line inline; adding a second inline 14 here is how they drift.
eq("A3  PROD_FRESH_DAYS declared once", js.count("const PROD_FRESH_DAYS"), 1)
eq("A3b and read by both surfaces", js.count("PROD_FRESH_DAYS"), 4)
ok("days <= 14;" not in js, "A3c no inline freshness threshold survives")

# ══════════════════════════════════════════════════════════════════════
print("\nB. The column is ON, and the age is on the CELL")
# ══════════════════════════════════════════════════════════════════════
ok("default:true" in COL, "B1  it is visible by default now")
dv = js[js.index("PROD_DEFAULT_VISIBLE = ["):]
dv = dv[:dv.index("]") + 1]
ok("'date_added'" in dv, "B2  and it is in the default visible set")
ok("'walmart_item_id','date_added'" in dv, "B2b in the slot after the ID columns", dv)

B = run_node(os.path.join(SP, "_v1268_col.js"), "\n".join([
    "const PROD_FRESH_DAYS = 14;",
    fn_flat("prodAddedDays"),
    fn_flat("fmtFreshnessAgo"),
    "const COL = " + COL + ";",
    """const iso = d => new Date(Date.now() - d * 86400000).toISOString();
       const out = {};
       out.fresh   = COL.render({ created_at: iso(3) });
       out.edge    = COL.render({ created_at: iso(14) });
       out.old     = COL.render({ created_at: iso(200) });
       out.missing = COL.render({});
       out.csvOld  = COL.csv({ created_at: '2026-06-11T04:05:06.000Z' });
       out.csvNone = COL.csv({});
       out.sortOld = COL.sortVal({ created_at: '2026-06-11T04:05:06.000Z' });
       out.sortNone= COL.sortVal({});
       out.days    = [prodAddedDays({ created_at: iso(3) }),
                      prodAddedDays({}),
                      prodAddedDays({ created_at: 'not-a-date' })];
       console.log(JSON.stringify(out));""",
]))

ok("ago</span>" in B["fresh"], "B3  /!\\ the age is ON the cell, not only in the title")
ok("3d ago" in B["fresh"], "B3b and it is the app's own relative wording", B["fresh"][-60:])
ok("#60c8fa" in B["fresh"], "B4  a recent row is tinted")
ok("#60c8fa" in B["edge"], "B4b 14 days still counts as recent (<= not <)")
ok("#60c8fa" not in B["old"], "B4c an old one is not")

# /!\ ABSENT IS NOT A DATE (v11.16). A missing created_at must never render as
# today, or every unstamped row reads as brand new.
ok(chr(0x2014) in B["missing"], "B5  a row with no created_at renders a dash")
ok("ago" not in B["missing"], "B5b and claims no age at all")
eq("B5c prodAddedDays answers null rather than 0", B["days"][1], None)
eq("B5d and null on an unparseable stamp", B["days"][2], None)

# The CSV is Blake-facing and must not move.
eq("B6  the CSV is still the plain ISO date", B["csvOld"], "2026-06-11")
eq("B6b and blank when there is none", B["csvNone"], "")
ok(B["sortOld"] > 0 and B["sortNone"] == 0, "B7  sortVal is the timestamp, 0 when absent")

# ══════════════════════════════════════════════════════════════════════
print("\nC. /!\\ A SAVED COLUMN SET WOULD NEVER HAVE SEEN IT")
# ══════════════════════════════════════════════════════════════════════
# prodVisibleCols filters a SAVED list against the registry, so a new
# default:true key is simply absent for anyone who ever opened the picker.
# That is the v6.61 bug and the reason v10.4's migration exists.
ok("migrateProdDateAddedV1268" in js, "C1  a one-time migration exists")
ok("prodDateAddedMigratedV1268" in js, "C1b with a flag, so a later un-tick sticks")

C = run_node(os.path.join(SP, "_v1268_mig.js"), "\n".join([
    """const store = {};
       globalThis.localStorage = { getItem: k => (k in store ? store[k] : null),
                                   setItem: (k, v) => { store[k] = String(v); } };
       let prodVisibleCols = [];
       function prodSaveVisible() { localStorage.setItem('prodVisibleCols', JSON.stringify(prodVisibleCols)); }
       const MIG = """ + json.dumps(
        js[js.index("(function migrateProdDateAddedV1268()"):
           js.index("})();", js.index("(function migrateProdDateAddedV1268()")) + 5]) + """;
       const run = () => eval(MIG);
       const out = {};
       // 1. a pre-v12.68 saved set
       prodVisibleCols = ['_chk','brand','title','sp_sku','asin','walmart_item_id','category','_edit'];
       run(); out.added = prodVisibleCols.slice(); out.flag = store.prodDateAddedMigratedV1268;
       // 2. running again changes nothing
       run(); out.secondRun = prodVisibleCols.slice();
       // 3. /!\\ a DELIBERATE un-tick afterwards must not be undone
       prodVisibleCols = prodVisibleCols.filter(k => k !== 'date_added');
       run(); out.afterUntick = prodVisibleCols.includes('date_added');
       // 4. a set that already has it is left alone - no duplicate
       store.prodDateAddedMigratedV1268 = '';
       prodVisibleCols = ['_chk','date_added','title'];
       run(); out.noDupe = prodVisibleCols.filter(k => k === 'date_added').length;
       // 5. a saved set with no ID column still gets it, at the end
       store.prodDateAddedMigratedV1268 = '';
       prodVisibleCols = ['_chk','title'];
       run(); out.noAnchor = prodVisibleCols.slice();
       console.log(JSON.stringify(out));""",
]))
ok("date_added" in C["added"], "C2  a pre-v12.68 saved set gains it")
eq("C2b directly after the ID columns",
   C["added"][C["added"].index("date_added") - 1], "walmart_item_id")
eq("C2c and the flag is set", C["flag"], "1")
eq("C3  a second run changes nothing", C["secondRun"], C["added"])
ok(not C["afterUntick"], "C4  /!\\ a deliberate un-tick is NOT undone")
eq("C5  a set that already had it gains no duplicate", C["noDupe"], 1)
ok(C["noAnchor"][-1] == "date_added", "C6  with no ID column it lands at the end", C["noAnchor"])

# ══════════════════════════════════════════════════════════════════════
print("\nD. Needs Review opens NEWEST FIRST")
# ══════════════════════════════════════════════════════════════════════
D = run_node(os.path.join(SP, "_v1268_sort.js"), "\n".join([
    """const store = {};
       globalThis.localStorage = { getItem: k => (k in store ? store[k] : null),
                                   setItem: (k, v) => { store[k] = String(v); } };
       let prodSortKey = 'title', prodSortDir = 1, renders = 0;
       const sel = { value: '' };
       globalThis.document = { getElementById: id => (id === 'prodFilter' ? sel : null) };
       function renderProductsTbl() { renders++; }
       // the shipped prodSetSort, to prove the new code does NOT go through it
       """ + fn_flat("prodSetSort").replace("renderProductsTbl();", "renders++;"),
    fn_flat("filterNeedsReview"),
    """const out = {};
       filterNeedsReview();
       out.first = { filter: sel.value, key: prodSortKey, dir: prodSortDir, renders };
       // /!\\ clicking the banner twice must NOT flip to oldest-first
       filterNeedsReview();
       out.second = { key: prodSortKey, dir: prodSortDir };
       // read what was PERSISTED before the probe below moves it
       out.persisted = { k: store.prodSortKey, d: store.prodSortDir };
       // ...which is exactly what routing it through prodSetSort would do
       prodSetSort('date_added');
       out.viaSetSort = { key: prodSortKey, dir: prodSortDir };
       console.log(JSON.stringify(out));""",
]))
eq("D1  it selects the Needs Review filter", D["first"]["filter"], "needs_review")
eq("D1b and sorts on Date Added", D["first"]["key"], "date_added")
eq("D1c newest first", D["first"]["dir"], -1)
ok(D["first"]["renders"] >= 1, "D1d and repaints")
# /!\ THE WHOLE REASON IT DOES NOT CALL prodSetSort.
eq("D2  /!\\ a second click stays newest-first", D["second"], {"key": "date_added", "dir": -1})
eq("D2b while prodSetSort would have toggled it to oldest-first",
   D["viaSetSort"]["dir"], 1)
eq("D3  the choice persists", D["persisted"], {"k": "date_added", "d": "-1"})

# ══════════════════════════════════════════════════════════════════════
print("\nE. The predicate the banner counts is untouched")
# ══════════════════════════════════════════════════════════════════════
pred = js[js.index("const needsReview = (p) => {"):]
pred = pred[:pred.index("\n  };") + 5]
E = run_node(os.path.join(SP, "_v1268_pred.js"), "\n".join([
    '// v12.73 - prodRowMatchesFilters / needsReview call prodIsParent now. It is\n// a real dependency of the function under test, so the harness carries it\n// rather than the test being loosened (RULES.md #24: scope is not syntax).\nfunction prodIsParent(p) { return !!(p && p.is_parent_asin); }\n',
    pred.replace("const needsReview", "globalThis.needsReview"),
    """console.log(JSON.stringify({
         temp:      needsReview({ master_id: 'SP-TEMP-1' }),
         autoBlank: needsReview({ master_id: 'SP-1', notes: 'auto-created from sales',
                                  title: 'Unknown Product X', category_id: null }),
         autoDone:  needsReview({ master_id: 'SP-1', notes: 'auto-created from sales',
                                  title: 'Real Title', category_id: 7 }),
         normal:    needsReview({ master_id: 'SP-1', title: 'Real', category_id: 7 }) }));""",
]))
ok(E["temp"] and E["autoBlank"], "E1  placeholders and unenriched auto-creates count")
ok(not E["autoDone"] and not E["normal"], "E1b an enriched one does not")
ok("created_at" not in pred, "E2  /!\\ the count is NOT narrowed by the new column")

# /!\ NOT PINNED TO A VERSION NUMBER (the test_v1264 lesson): the guarantee is
# that the chip is a real character in markup and agrees with CLAUDE.md.
chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "E3  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "E4  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok("## v12.68 -" in cm, "E5  and this release's own entry is still there")

for p in ("_v1268_col.js", "_v1268_mig.js", "_v1268_sort.js", "_v1268_pred.js"):
    try: os.remove(os.path.join(SP, p))
    except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
