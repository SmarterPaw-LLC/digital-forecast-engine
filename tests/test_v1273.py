#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.73 - a parent ASIN is a listing container, flagged and kept off the pages.

- **Jason:** *"Some listings flow through from amazon that are parent ASINs. i
  need a way to flag these on the product card so they don't appear anywhere on
  the pages. I also need a way to access these parent ASINs from the settings
  menu"*

Measured on the live database, 2026-12-02, from `amazon_sales_traffic` - the
only feed carrying `parent_asin`:

    28 true variation parents; 15 of them are rows in `products`
    each has 2-17 children and ZERO units all time
    ZERO rows in sku_economics / sales_weekly / amazon_ad_spend /
        fba_inventory_snapshots
    9 of the 15 were sitting in the Products page's "needs review" backlog
    6 of the 15 were active = true, so they were on the pages

/!\ THE ZERO-ROWS FACT IS WHY THIS IS NOT A SWEEP. Carrying no sales and no
inventory, they never reach the P&L, Break-Even, Units Sold or Ads pages -
those are keyed on feeds the parents are absent from. Section E pins that
scope so a later release does not quietly widen or narrow it.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

MDOT = chr(0x00B7)
LINK = chr(0x1F517)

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


# ══════════════════════════════════════════════════════════════════════
print("\nA. One predicate")
# ══════════════════════════════════════════════════════════════════════
eq("A1  prodIsParent declared once", js.count("function prodIsParent("), 1)
# /!\ THE FIELD IS NEVER TESTED INLINE. Every reader goes through the predicate,
# or the "hidden everywhere" promise drifts one surface at a time.
inline = len(re.findall(r"\.is_parent_asin\b(?!\s*[:=])", js))
through = len(re.findall(r"prodIsParent\(", js))
ok(through >= 6, "A2  the predicate has real readers", through)
ok(inline <= 4, "A2b and the raw field is only touched where it is set/read", inline)
ok("function prodSetParentAsin(" in js, "A3  one writer")

# ══════════════════════════════════════════════════════════════════════
print("\nB. Hidden on every list that shows the catalogue")
# ══════════════════════════════════════════════════════════════════════
B = run_node(os.path.join(SP, "_v1273_b.js"), "\n".join([
    fn_flat("prodIsParent"),
    # the two shipped branches, lifted off their own lines
    """const PRED = `""" + "\\n".join(
        l.replace("\\", "\\\\").replace("`", "\\`")
        for l in js[js.index("  if (prodIsParent(p) && filt !== 'parent_asin') return false;"):
                    js.index("  if (filt === 'missing_asin'")].split("\n")) + """`;
       const NR = `""" + "\\n".join(
        l.replace("\\", "\\\\").replace("`", "\\`")
        for l in js[js.index("    if (prodIsParent(p)) return false;"):
                    js.index("    if (p.master_id?.startsWith('SP-TEMP-')) return true;")].split("\n")) + """`;
       console.log(JSON.stringify({ predHasGuard: PRED.includes("filt !== 'parent_asin'"),
                                    nrHasGuard: NR.includes('prodIsParent(p)) return false') }));""",
]))
ok(B["predHasGuard"], "B1  the row filter drops a parent unless the filter asks for it")
ok(B["nrHasGuard"], "B2  and Needs Review never counts one")

# /!\ THE v12.69 PAIR: an option nothing handles is a dead control, and a mode
# no option offers is an unreachable branch.
prod_sel = s[s.index('<select id="prodFilter"'):]
prod_sel = prod_sel[:prod_sel.index("</select>")]
ok('value="parent_asin"' in prod_sel, "B3  the Products filter offers Parent ASINs")
ok("filt === 'parent_asin'" in js, "B3b and the predicate handles that value")
ok(LINK in prod_sel, "B3c the option carries the glyph the Settings card uses (rule #2)")

C = run_node(os.path.join(SP, "_v1273_c.js"), "\n".join([
    fn_flat("prodIsParent"),
    """// the shipped guard, stated as the two lines it is
       function rowVisible(p, filt) {
         if (prodIsParent(p) && filt !== 'parent_asin') return false;
         if (filt === 'parent_asin' && !prodIsParent(p)) return false;
         return true;
       }
       const PARENT = { master_id: 'SP-0680', is_parent_asin: true };
       const REAL   = { master_id: 'SP-0055', is_parent_asin: false };
       const LEGACY = { master_id: 'SP-0001' };   // column absent (pre-migration)
       const out = {};
       for (const f of ['', 'needs_review', 'active', 'parent_asin']) {
         out[f || 'none'] = ['PARENT','REAL','LEGACY']
           .filter(k => rowVisible({PARENT,REAL,LEGACY}[k], f));
       }
       console.log(JSON.stringify(out));""",
]))
eq("B4  with no filter a parent is hidden and the rest show",
   C["none"], ["REAL", "LEGACY"])
eq("B4b and on any ordinary filter too", C["active"], ["REAL", "LEGACY"])
eq("B5  the Parent ASINs filter shows ONLY parents", C["parent_asin"], ["PARENT"])
# /!\ A ROW FROM BEFORE THE MIGRATION HAS NO FIELD AT ALL and must read as a
# normal product, never as a parent (v11.16: absent is not true).
ok("LEGACY" in C["none"], "B6  a row with no is_parent_asin is NOT a parent")

# ══════════════════════════════════════════════════════════════════════
print("\nC. The product card")
# ══════════════════════════════════════════════════════════════════════
ok('id="pf-parent-asin"' in s, "C1  the checkbox is on the card")
eq("C1b exactly once", s.count('id="pf-parent-asin"'), 1)
ok("document.getElementById('pf-parent-asin'); if (el) el.checked = prodIsParent(p)" in js,
   "C2  it is populated when the card opens")
ok("is_parent_asin: document.getElementById('pf-parent-asin')?.checked === true" in js,
   "C3  and written when the card saves")
# The card's tooltip has to say what it is NOT, or it reads as a second
# "inactive" - which is the whole reason it is a separate field.
card = s[s.index('id="pf-parent-asin"') - 900:s.index('id="pf-parent-asin"')]
ok("Not the same as Inactive" in card, "C4  the tooltip distinguishes it from Inactive")

D = run_node(os.path.join(SP, "_v1273_d.js"), "\n".join([
    """let RESP = {};
       globalThis.getSB = async () => ({
         from: () => ({ update: () => ({ eq: () => ({ select: async () => RESP }) }) }),
       });
       globalThis.allProducts = [{ master_id: 'SP-0680', is_parent_asin: false }];
       globalThis.logAudit = async () => {};""",
    fn_flat("prodSetParentAsin"),
    """const out = {};
       const run = async (resp) => {
         RESP = resp;
         globalThis.allProducts[0].is_parent_asin = false;
         try { await prodSetParentAsin('SP-0680', true); return 'saved'; }
         catch (e) { return 'refused: ' + e.message; }
       };
       out.ok      = await run({ data: [{ master_id: 'SP-0680', is_parent_asin: true }], error: null });
       out.cached  = globalThis.allProducts[0].is_parent_asin;
       out.noMatch = await run({ data: [], error: null });
       out.nullData= await run({ data: null, error: null });
       out.twoRows = await run({ data: [{is_parent_asin:true},{is_parent_asin:true}], error: null });
       out.wrongVal= await run({ data: [{ master_id:'SP-0680', is_parent_asin: false }], error: null });
       out.pgError = await run({ data: null, error: { message: 'permission denied' } });
       console.log(JSON.stringify(out));""",
]))
eq("C5  a real save succeeds", D["ok"], "saved")
ok(D["cached"] is True, "C5b and the in-memory catalogue follows, so the grid repaints right")
# /!\ A 204 IS NOT A SAVE (v12.60). PostgREST answers a no-match exactly as it
# answers a change, and this field decides whether a product exists at all.
ok(D["noMatch"].startswith("refused"), "C6  /!\\ a no-match is REFUSED", D["noMatch"])
ok(D["nullData"].startswith("refused"), "C6b and so is a null body")
ok(D["twoRows"].startswith("refused"), "C6c and so are two rows")
ok(D["wrongVal"].startswith("refused"), "C6d and a row that came back carrying the old value")
ok("permission denied" in D["pgError"], "C7  a real Postgres error surfaces as itself")

# ══════════════════════════════════════════════════════════════════════
print("\nD. Settings is the way back")
# ══════════════════════════════════════════════════════════════════════
E = run_node(os.path.join(SP, "_v1273_e.js"), "\n".join([
    fn_flat("esc2"), fn_flat("prodIsParent"), fn_flat("parentAsinRowsHtml"),
    """const out = {};
       out.empty = parentAsinRowsHtml([]);
       const rows = [
         { master_id: 'SP-0680', asin: 'B0DJRY5QZR', title: 'PARENT ASIN - Cigar Box',
           is_parent_asin: true, children: 9 },
         { master_id: 'SP-0273', asin: 'B0FX5NKP51', title: "Sprinkle 'n' Scratch",
           is_parent_asin: false, children: 2 },
       ];
       out.html = parentAsinRowsHtml(rows);
       out.xss  = parentAsinRowsHtml([{ master_id: 'SP-1', asin: 'B0', is_parent_asin: true,
                                        title: '<img src=x onerror=alert(1)>', children: null }]);
       console.log(JSON.stringify(out));""",
]))
ok("No parent ASINs flagged" in E["empty"], "D1  an empty list says so")
ok("1 flagged" in E["html"] and "1 detected, not flagged" in E["html"],
   "D2  the header counts both populations", E["html"][:90])
# /!\ WITHOUT AN UN-FLAG THIS IS A ONE-WAY DOOR. Every other view hides a
# flagged row, so Settings is the only way back to one (RULES.md #10).
ok("parentAsinToggle('SP-0680', false)" in E["html"],
   "D3  /!\\ a flagged row can be UN-flagged from here")
ok("parentAsinToggle('SP-0273', true)" in E["html"], "D3b and a candidate flagged")
ok("9 children" in E["html"] and "2 children" in E["html"],
   "D4  the evidence is on the row")
ok("&lt;img" in E["xss"] and "<img src=x" not in E["xss"],
   "D5  a title is escaped", E["xss"][-120:])

fn = fn_flat("renderParentAsinSettings")
# /!\ A FAILED DETECTOR READ MUST NOT READ AS "none" (v10.19) - the flagged
# rows are already in memory and must still be listed.
ok("could not read the detector" in fn, "D6  a failed read says so")
ok("filter(prodIsParent)" in fn, "D6b and still lists what is flagged")
ok("!seen.has(p.master_id)" in fn,
   "D7  a hand-flagged row the detector does not know is still listed")
ok("renderParentAsinSettings();" in js, "D8  Settings loads it on open")
# v12.88 put a second call in that boot block, so the closing brace is no
# longer byte-adjacent to this one. The question is the call, not the brace.
eq("D8b from exactly one place",
   js.count("renderParentAsinSettings();") - js.count("await renderParentAsinSettings();"), 1)
ok("parentAsinCandidateSql" in js, "D9  the detector SQL is declared once")
eq("D9b and it is", js.count("function parentAsinCandidateSql("), 1)

# ══════════════════════════════════════════════════════════════════════
print("\nE. The scope is written down, not assumed")
# ══════════════════════════════════════════════════════════════════════
# /!\ Measured 2026-12-02: the 15 have ZERO rows in every sales and inventory
# feed, which is WHY the P&L / Units Sold / Break-Even / Ads pages are not
# touched. If that ever stops being true this comment is the thing to re-read.
blk = js[js.index("// v12.73 - PARENT ASINs"):js.index("function prodIsParent(")]
ok("sku_economics" in blk and "sales_weekly" in blk,
   "E1  the feeds they are absent from are named in the code")
ok("not active = false" in blk.lower() or "IT IS NOT active = false" in blk,
   "E2  and so is the reason it is not `active`")
ok("supabase_v12_73_parent_asin.sql" in os.listdir(ROOT) or
   os.path.exists(os.path.join(ROOT, "supabase_v12_73_parent_asin.sql")),
   "E3  the migration file is in the repo")

chip = re.search(r"v(\d+\.\d+)\s*" + MDOT + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "E4  the version chip carries a real middot in markup")
cm = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
decl = re.search(r"current version \*\*v(\d+\.\d+)\*\*", cm)
ok(decl is not None and chip is not None and decl.group(1) == chip.group(1),
   "E5  the chip and CLAUDE.md name the SAME release",
   "chip %s / doc %s" % (chip and chip.group(1), decl and decl.group(1)))
ok("## v12.73 -" in cm, "E6  and this release's entry exists")

for p in ("_v1273_b.js", "_v1273_c.js", "_v1273_d.js", "_v1273_e.js"):
    try: os.remove(os.path.join(SP, p))
    except OSError: pass

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
