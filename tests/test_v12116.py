#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.116 - a query result row opens the card, and the card lists the other
rows carrying the same SP SKU.

Jason, 2026-12-09:
  "i can't click on the product (in non edit mode) to open the product card"
  "also when i have multiple rows with the same SP SKU, i need a 'variants'
   tab on the product card to show them"

/!\ BOTH QUESTIONS WERE ALREADY SPELLED IN THE FILE, more than once each -
"can this id open a card" twice and "who else carries this sp_sku" three
times - so this release declares each once and converts every copy.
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


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-2500:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


print("\n" + "=" * 70)
print("  v12.116  the row opens the card, and the card names its variants")
print("=" * 70)

# ===========================================================================
print("\nA. /!\\ TWO PREDICATES, DECLARED ONCE, AND EVERY COPY CONVERTED")
# ===========================================================================
eq("A1  one prodCardOpenable", js.count("function prodCardOpenable("), 1)
eq("A1b one prodSkuSiblings",  js.count("function prodSkuSiblings("), 1)

# /!\ THE WHOLE DEFECT CLASS, AS A COUNT. Three hand-written copies of "who
# else carries this sp_sku" is hard rule #1 in its exact shape.
eq("A2  /!\\ no copy of the sibling lookup survives",
   js.count("p.sp_sku === m.proposedSku"), 0)
eq("A2b and none of the card-openable test either",
   js.count("allProducts.some(p => p.master_id === masterId)"), 0)

ok("prodCardOpenable(masterId)" in fn_flat("pnlCardBtn"),
   "A3  the shared card button reads it")
eq("A3b and all four callers do - the three Catsy sites and the card",
   js.count("prodSkuSiblings(") - js.count("function prodSkuSiblings("), 4)

# /!\ AND THE CHEWY COST TABLE'S OWN TEST WENT WITH THEM. It asked
# `!r.notInSystem && r.master_id`, which lets a master_id with no product
# behind it through - and `openProductModal` answers that with the NEW
# PRODUCT form, not with a card.
eq("A4  /!\\ the Chewy cost row asks the same question as everything else",
   js.count("const openable = prodCardOpenable(r.master_id);"), 1)
eq("A4b its old spelling is gone", js.count("!r.notInSystem && r.master_id"), 0)

# ===========================================================================
print("\nB. /!\\ THE TWO PREDICATES, DRIVEN")
# ===========================================================================
B = run_node(os.path.join(SP, "test_v12116_b.js"), """
let allProducts = [
  { master_id:'SP-0056', sp_sku:'CF104', title:'Get Em High Silvervine Sticks', brand:'Meowijuana', active:true },
  { master_id:'SP-0530', sp_sku:'CF104', title:'Silvervine Sticks 2pk', brand:'Meowijuana', active:false },
  { master_id:'SP-0999', sp_sku:'ZZ1',   title:'Lone', brand:'Kitty Ka-Zoom', active:true },
  { master_id:'SP-1000', sp_sku:'',      title:'No sku A', brand:'Doggijuana', active:true },
  { master_id:'SP-1001', sp_sku:null,    title:'No sku B', brand:'Doggijuana', active:true },
];
%s
%s
// the pre-v12.116 collision predicate, reproduced
const oldColl = m => (m.action === 'assign_sku' || m.action === 'replace_sku')
  && allProducts.some(p => p.sp_sku === m.proposedSku && p.master_id !== m.dbProduct?.master_id);
%s
const shapes = [
  { lbl:'collides',     action:'assign_sku',   proposedSku:'CF104', dbProduct:{master_id:'SP-0999'} },
  { lbl:'its own sku',  action:'replace_sku',  proposedSku:'CF104', dbProduct:{master_id:'SP-0056'} },
  { lbl:'twice over',   action:'replace_sku',  proposedSku:'CF104', dbProduct:{master_id:'SP-0530'} },
  { lbl:'unique',       action:'assign_sku',   proposedSku:'NEW1',  dbProduct:{master_id:'SP-0999'} },
  { lbl:'noop',         action:'noop',         proposedSku:'CF104', dbProduct:{master_id:'SP-0999'} },
  { lbl:'update_image', action:'update_image', proposedSku:'CF104', dbProduct:{master_id:'SP-0999'} },
];
console.log(JSON.stringify({
  open_real:   prodCardOpenable('SP-0056'),
  open_orphan: prodCardOpenable('SP-NOPE'),
  open_blank:  prodCardOpenable(''),
  open_null:   prodCardOpenable(null),
  open_undef:  prodCardOpenable(undefined),
  sib_from56:  prodSkuSiblings('CF104','SP-0056').map(p=>p.master_id),
  sib_from530: prodSkuSiblings('CF104','SP-0530').map(p=>p.master_id),
  sib_lone:    prodSkuSiblings('ZZ1','SP-0999').map(p=>p.master_id),
  sib_blank:   prodSkuSiblings('','SP-1000').map(p=>p.master_id),
  sib_null:    prodSkuSiblings(null,'SP-1001').map(p=>p.master_id),
  sib_nokey:   prodSkuSiblings('CF104', undefined).map(p=>p.master_id),
  coll:        shapes.map(m => ({ lbl:m.lbl, old:oldColl(m), now:catsyHasCollision(m) })),
  coll_blank_old: oldColl({ action:'assign_sku', proposedSku:'', dbProduct:{master_id:'SP-0999'} }),
  coll_blank_now: catsyHasCollision({ action:'assign_sku', proposedSku:'', dbProduct:{master_id:'SP-0999'} }),
}));
""" % (fn_flat("prodCardOpenable"), fn_flat("prodSkuSiblings"), fn_flat("catsyHasCollision")))

ok(B["open_real"], "B1  a real master_id opens a card")
ok(not B["open_orphan"],
   "B1b /!\\ an orphan master_id does NOT - v12.106 measured one in amazon_storage_fees")
ok(not B["open_blank"] and not B["open_null"] and not B["open_undef"],
   "B1c and neither does a blank, a null or nothing at all")

eq("B2  CF104's other row, from SP-0056", B["sib_from56"], ["SP-0530"])
eq("B2b and from SP-0530 it is SP-0056", B["sib_from530"], ["SP-0056"])
eq("B2c a sku on one product has no siblings", B["sib_lone"], [])
# /!\ THE ONE THAT WOULD HAVE BEEN A DISASTER. Exact equality on a blank sku
# makes every unSKU'd product a variant of every other one.
eq("B3  /!\\ a blank sku has NO siblings", B["sib_blank"], [])
eq("B3b nor does a null one", B["sib_null"], [])
eq("B3c and with nothing excluded the whole set comes back",
   B["sib_nokey"], ["SP-0056", "SP-0530"])

for r in B["coll"]:
    ok(r["old"] == r["now"], "B4  catsy collision unmoved: %s" % r["lbl"],
       "old %s now %s" % (r["old"], r["now"]))
# /!\ AND THE ONE SHAPE THEY DISAGREE ON CANNOT BE REACHED. The Catsy parser
# drops a row with no SKU before a match is ever built, so the blank guard
# changes nothing that can happen.
ok(B["coll_blank_old"] and not B["coll_blank_now"],
   "B5  /!\\ the only disagreement is a blank proposed SKU")
ok("if (!proposed) continue;" in js,
   "B5b and the parser cannot produce one - it drops the row")

# ===========================================================================
print("\nC. THE QUERY RESULT ROW OPENS THE CARD")
# ===========================================================================
R = fn_flat("renderQueryRows")
ok("const midCol = cols.includes('master_id') ? 'master_id' : null;" in R,
   "C1  master_id is the only column that can name a product")
# /!\ `sp_sku` CANNOT: CF104 is on two product rows, which is the result he
# was looking at when he asked for this.
ok("row[midCol]" in R and "row['sp_sku']" not in R,
   "C1b /!\\ and sp_sku is never used to resolve one")
ok("prodCardOpenable(mid)" in R, "C2  the row asks the shared predicate")
ok("!queryEditMode" in R, "C3  the row click is off in edit mode")
eq("C4  one spelling of the tooltip",
   js.count("const QDB_OPEN_TIP = 'click to open the product card';"), 1)
ok("QDB_OPEN_TIP" in R, "C4b and the renderer reads it rather than spelling it")

# /!\ master_id CAN NEVER BE EDITABLE, which is what lets the opener and the
# cell editor share a table without fighting over the click.
E = fn_flat("computeEditableCols")
ok("if (col === pk)" in E and "/_id$/.test(col)" in E,
   "C5  /!\\ the PK and every _id column are locked, so master_id is")

C = run_node(os.path.join(SP, "test_v12116_c.js"), """
%s
const QDB_OPEN_TIP = 'click to open the product card';
let queryEditMode = false;
let queryEditableCols = new Set();
let queryResults = [];
let allProducts = [
  { master_id:'SP-0056' }, { master_id:'SP-0530' }, { master_id:"SP-O'BRIEN" },
];
const HOSTS = {};
global.document = { getElementById: id => HOSTS[id] };
%s
const head = { innerHTML:'' }, body = { innerHTML:'' };
HOSTS['query-results-head'] = head; HOSTS['query-results-body'] = body;
const draw = (rows, cols, edit) => {
  queryResults = rows; queryEditMode = edit;
  queryEditableCols = new Set(cols);
  renderQueryRows();
  return body.innerHTML;
};
const PROD = [
  { master_id:'SP-0056', sp_sku:'CF104', title:'Get Em High', notes:null },
  { master_id:'SP-0530', sp_sku:'CF104', title:'2pk',          notes:"it's a 2pk" },
  { master_id:'SP-GONE', sp_sku:'CF104', title:'orphan',       notes:null },
];
const off  = draw(PROD, ['sp_sku','title','notes'], false);
const on   = draw(PROD, ['sp_sku','title','notes'], true);
const nomid= draw([{ sp_sku:'CF104', title:'x' }], ['sp_sku','title'], false);
const quote= draw([{ master_id:"SP-O'BRIEN", notes:'z' }], ['notes'], false);
const long = draw([{ master_id:'SP-0056', notes:'L'.repeat(120) }], ['notes'], false);
const count = (h, re) => (h.match(re) || []).length;
console.log(JSON.stringify({
  off_rowclicks: count(off, /<tr [^>]*onclick="openProductModal\\(/g),
  off_pointers:  count(off, /cursor:pointer/g),
  off_links:     count(off, /<a href="#"/g),
  off_orphan:    /SP-GONE/.test(off) && !new RegExp("openProductModal\\\\('SP-GONE").test(off),
  off_tip:       count(off, new RegExp(QDB_OPEN_TIP, 'g')),
  off_null:      count(off, /color:var\\(--text3\\)">null</g),
  on_rowclicks:  count(on, /<tr [^>]*onclick="openProductModal\\(/g),
  on_pointers:   count(on, /cursor:pointer/g),
  on_links:      count(on, /<a href="#"/g),
  on_celledit:   count(on, /startCellEdit\\(/g),
  nomid_links:   count(nomid, /<a href="#"/g),
  nomid_clicks:  count(nomid, /openProductModal/g),
  quote_ok:      quote.includes("openProductModal('SP-O\\\\'BRIEN')"),
  long_cut:      /L{80}\\u2026/.test(long),
}));
""" % (fn_flat("prodCardOpenable"), fn_flat("renderQueryRows")))

eq("C6  edit mode off: the two real rows carry a row click", C["off_rowclicks"], 2)
eq("C6b and the pointer that says so", C["off_pointers"], 2)
eq("C6c with the id cell a link on each", C["off_links"], 2)
ok(C["off_orphan"],
   "C6d /!\\ the orphan row renders and opens NOTHING (RULES.md #10)")
eq("C6e the tooltip is on the link and the cell, and nowhere else",
   C["off_tip"], 4)
eq("C6f and a null cell is untouched", C["off_null"], 2)

eq("C7  edit mode on: no row click", C["on_rowclicks"], 0)
eq("C7b and no pointer on the row", C["on_pointers"], 0)
# /!\ THE ID CELL STAYS LIVE IN BOTH MODES, so the affordance does not come
# and go under the pointer as the checkbox is ticked (the v12.113 rule).
eq("C7c /!\\ but the id link survives", C["on_links"], 2)
ok(C["on_celledit"] > 0, "C7d and the cell editor still has the click it owns")

eq("C8  a result with no master_id offers no link", C["nomid_links"], 0)
eq("C8b and no row click either", C["nomid_clicks"], 0)
ok(C["quote_ok"], "C9  an id carrying an apostrophe is escaped")
ok(C["long_cut"], "C9b and a long value still truncates as it did")

# ===========================================================================
print("\nD. VARIANTS: THE OTHER ROWS ON THIS SP SKU")
# ===========================================================================
ok('id="pf-variants-section"' in s and 'id="pf-variants-body"' in s,
   "D1  the section is in the markup")
ok('<div class="edit-section-title">Variants</div>' in s,
   "D1b and it is called what he called it")
# /!\ IT IS A SECTION, NOT A TAB. The card has no tab strip; the app's one tab
# pattern is the `.subtab` strip, which lives on a PAGE (hard rule #1).
body_i = s.index('<div class="edit-modal-body">')
ok(s.index('id="pf-variants-section"') - body_i < 400,
   "D2  it is the FIRST section, so it is seen before anything is edited")
ok("subtab" not in s[body_i:body_i + 4000],
   "D2b /!\\ and no second spelling of the subtab strip was added to the card")

V = fn_flat("pfRenderVariants")
ok("prodSkuSiblings(p.sp_sku, p.master_id)" in V, "D3  it reads the one lookup")
ok("pnlCardBtn(sib.master_id)" in V,
   "D3b and the jump is the SHARED card button, not a second one")
ok("brandChip(" in V, "D3c and the shared brand chip")
ok("esc2(" in V, "D3d with every value escaped")

D = run_node(os.path.join(SP, "test_v12116_d.js"), """
let allProducts = [
  { master_id:'SP-0056', sp_sku:'CF104', title:'Get Em High Silvervine Sticks', brand:'Meowijuana', active:true },
  { master_id:'SP-0530', sp_sku:'CF104', title:'Silvervine Sticks 2pk', brand:'Meowijuana', active:false },
  { master_id:'SP-0777', sp_sku:'CF104', title:'Display case of 12', brand:'Kitty Ka-Zoom', active:true },
  { master_id:'SP-0999', sp_sku:'ZZ1',   title:'Lone', brand:'Meowijuana', active:true },
  { master_id:'SP-1000', sp_sku:'',      title:'No sku <b>x</b>', brand:'Meowijuana', active:true },
  { master_id:'SP-0300', sp_sku:'XY9',   title:'Pair A', brand:'Meowijuana', active:true },
  { master_id:'SP-0301', sp_sku:'XY9',   title:'Pair B', brand:'Meowijuana', active:true },
];
%s
%s
function esc2(v) {
  return String(v == null ? '' : v)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
function brandChip(name, style) { return name ? '<span class="chip">' + esc2(name) + '</span>' : ''; }
%s
const sec = { style:{ display:'' } }, bodyEl = { innerHTML:'' };
global.document = { getElementById: id => (id === 'pf-variants-section' ? sec : id === 'pf-variants-body' ? bodyEl : null) };
const shot = (p, isNew) => { pfRenderVariants(p, isNew); return { d: sec.style.display, h: bodyEl.innerHTML }; };
const two   = shot(allProducts[0], false);
const other = shot(allProducts[5], false);
const lone  = shot(allProducts[3], false);
const nosku = shot(allProducts[4], false);
const isNew = shot(allProducts[0], true);
console.log(JSON.stringify({
  two_d: two.d, two_rows: (two.h.match(/<tr /g)||[]).length,
  two_head: (two.h.match(/>([^<]*other rows?)/)||[])[1],
  two_names: /SP-0530/.test(two.h) && /SP-0777/.test(two.h) && !/SP-0056/.test(two.h.replace(/openProductModal\\('SP-0(530|777)'\\)/g,'')),
  two_btns: (two.h.match(/openProductModal\\(/g)||[]).length,
  two_state: /inactive/.test(two.h) && /active/.test(two.h),
  other_d: other.d, other_head: (other.h.match(/>([^<]*other rows?)/)||[])[1],
  lone_d: lone.d, lone_h: lone.h,
  nosku_d: nosku.d, nosku_h: nosku.h,
  isnew_d: isNew.d, isnew_h: isNew.h,
  escaped: !/<b>/.test(two.h + lone.h + nosku.h),
}));
""" % (fn_flat("prodSkuSiblings"),
       fn_flat("prodCardOpenable") + "\n" + fn_flat("pnlCardBtn"),
       fn_flat("pfRenderVariants")))

eq("D4  two siblings draw the section", D["two_d"], "block")
eq("D4b one row each", D["two_rows"], 2)
eq("D4c the head counts them", D["two_head"], "CF104 \u00b7 2 other rows")
ok(D["two_names"], "D4d naming the OTHER two and not this one")
eq("D4e each with the shared card button", D["two_btns"], 2)
ok(D["two_state"], "D4f and each says whether it is active")
eq("D5  the singular reads as one", D["other_head"], "XY9 \u00b7 1 other row")

# /!\ NOTHING IS DRAWN WHEN THERE IS NOTHING TO SAY (v10.19). A section
# reading "no variants" on nearly every product is not a section.
eq("D6  /!\\ a lone sku draws no section", D["lone_d"], "none")
eq("D6b and clears what was there", D["lone_h"], "")
eq("D7  /!\\ a blank sku draws none either", D["nosku_d"], "none")
eq("D7b nor does a brand-new product", D["isnew_d"], "none")
ok(D["escaped"], "D8  a title carrying markup is escaped")

# ===========================================================================
print("\nE. /!\\ A SWITCH FROM INSIDE THE CARD CANNOT EAT UNSAVED WORK")
# ===========================================================================
O = fn_flat("openProductModal")
ok("if (!pfConfirmLeave()) return;" in O,
   "E1  the guard is the first thing openProductModal does")
ok("_pfClean = pfFormSnapshot();" in O,
   "E1b and the filled form is what counts as clean")
ok("scrollTop = 0" in O,
   "E2  a switched-to card opens at the top of the form")
ok("_pfClean = '';" in fn_flat("closeProductModal"),
   "E3  and the snapshot goes with the card")
eq("E4  one spelling of the warning",
   js.count("const PF_LEAVE_WARN = "), 1)
ok("confirm(PF_LEAVE_WARN)" in fn_flat("pfConfirmLeave"),
   "E4b and the guard reads it")

E_ = run_node(os.path.join(SP, "test_v12116_e.js"), """
const FIELDS = [
  { id:'pf-title', type:'text', value:'Get Em High' },
  { id:'pf-notes', type:'text', value:'' },
  { id:'pf-active', type:'checkbox', checked:true },
  { id:'pf-top-product', type:'checkbox', checked:false },
  { id:'pf-image-file', type:'file', value:'' },
];
let OPEN = true;
const host = {
  classList: { contains: c => c === 'open' && OPEN },
  querySelectorAll: () => FIELDS,
};
global.document = { getElementById: id => (id === 'productOverlay' ? host : null) };
let asked = 0, answer = false;
global.confirm = () => { asked++; return answer; };
let _pfClean = '';
%s
%s
%s
%s
_pfClean = pfFormSnapshot();
const out = { clean: pfConfirmLeave(), askedClean: asked };
// the star is NOT unsaved work - its own writer saved it on the click
FIELDS[3].checked = true;
out.star = pfConfirmLeave(); out.askedStar = asked;
// a typed field IS
FIELDS[1].value = 'typed but not saved';
out.dirtyRefused = pfConfirmLeave(); out.askedDirty = asked;
answer = true;
out.dirtyAllowed = pfConfirmLeave(); out.askedTwice = asked;
// a ticked checkbox is a change too
const before = asked;
FIELDS[1].value = ''; FIELDS[2].checked = false;
pfConfirmLeave();
out.boxAsked = asked - before;
// and a shut card is never asked about
FIELDS[1].value = 'still typed'; OPEN = false;
out.shut = pfConfirmLeave(); out.askedShut = asked;
console.log(JSON.stringify(out));
""" % ("const PF_SNAP_SKIP = new Set(['pf-top-product']);",
       [l for l in js.splitlines() if l.startswith("const PF_LEAVE_WARN = ")][0],
       fn_flat("pfFormSnapshot"), fn_flat("pfConfirmLeave")))

ok(E_["clean"] and E_["askedClean"] == 0,
   "E5  /!\\ a freshly filled card asks NOTHING (v10.19)")
ok(E_["star"] and E_["askedStar"] == 0,
   "E5b /!\\ nor does the star, which saves itself on the click")
ok(not E_["dirtyRefused"] and E_["askedDirty"] == 1,
   "E6  a typed field asks once, and No refuses the switch")
ok(E_["dirtyAllowed"] and E_["askedTwice"] == 2,
   "E6b and Yes allows it")
eq("E6c a ticked box is a change too", E_["boxAsked"], 1)
ok(E_["shut"] and E_["askedShut"] == 3,
   "E7  /!\\ a shut card is never asked about - the other eight callers of "
   "openProductModal run with the overlay closed")

# ===========================================================================
print("\nF. THE CHIP AND THE DOC")
# ===========================================================================
doc  = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
chip = re.search(r"v(\d+\.\d+) · (\d{4}-\d{2}-\d{2})", s)
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(chip is not None, "F1  the version chip is in the markup")
eq("F2  the chip and CLAUDE.md name the same release", chip.group(1), docv.group(1))
ok("## v12.116" in doc, "F3  the release has an entry")
ok("to open the product card" in doc, "F4  carrying his own words")
ok("same SP SKU" in doc, "F4b both of them")

print("\n" + "=" * 70)
print("  v12.116:  %d passed, %d failed" % (passed, failed))
print("=" * 70)
sys.exit(1 if failed else 0)
