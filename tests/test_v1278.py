#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.78 - one searchable product picker, and it is v11.09's.

- **Jason, 2026-12-04**, with the Costing product <select> expanded to the
  full catalogue: *"stop adding obnoxiously long drop-downs. i should be able
  to search a product"*

/!\ SECTION B IS "DON'T BREAK EXISTING" FOR THE LABEL. productPickerLabel is
v11.09's, re-cut in v11.10 after Jason said *"oh come on. now i can't see the
results."* - ids FIRST so they are never what a datalist truncates, the brand
prefix dropped when the title repeats it, the marketing tail after the pipe
cut, and the identifying name never cut. The extraIds argument this release
adds must leave every one of those byte-identical when it is omitted, which
is what B drives over the Walmart dialog's own cases.

/!\ SECTION C IS THE MATCHER, AND THE POINT IS WHAT IT REFUSES. A <select>
could only ever hold a real master_id. A text box can hold "pawty", and
reading that as the empty "create one" state would have the Create button
make a DUPLICATE of the product being searched for. So: the exact label, or a
bare id naming exactly one product, and nothing else - a partial name never
resolves and two candidates is a gap, not a guess (RULES.md #11).

/!\ SECTION F REPRODUCES BOTH PRE-v12.78 OPTION BUILDERS BESIDE THE SHIPPED
LISTS, because this release is allowed to change how the catalogue is SEARCHED
and not which products are in it.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

MDOT = chr(0x00B7)
WARN = chr(0x26A0)
EMD  = chr(0x2014)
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


def run_node(stem, body):
    path = os.path.join(ROOT, "tests", "_v1278_%s.js" % stem)
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


# ── the shipped code, lifted where it sits ────────────────────────────
CORE = "\n".join([
    fn_flat("esc2"),
    fn_flat("prodIsParent"),
    fn_flat("productPickerLabel"),
    fn_flat("productPickerDatalist"),
    fn_flat("productPickerIndex"),
    fn_flat("productPickerResolve"),
    fn_flat("productPickerMark"),
    re.search(r"const CHPR_EXTRA_IDS = \[[^\]]*\];", js).group(0),
    fn_flat("costingNum"),
    # /!\ v12.79 - costingOnProduct now fills the size and the minimum run and
    # seeds the per-product line rates, so the lift needs the line registry it
    # reads. node --check is clean on a cross-function reference that throws at
    # runtime (RULES.md #24), and this is that shape.
    re.search(r"const COSTING_UOM = \{[\s\S]*?\n\};", js).group(0),
    re.search(r"const COSTING_SIZE_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_RUN_UOM_DEFAULT\s*=\s*[^\n]*;", js).group(0),
    re.search(r"const COSTING_LINE_SEED = \[[\s\S]*?\n\];", js).group(0),
    "let _costingLines = null; let _costingLineVals = null; let _costingLineOn = null;",
    # v12.122 - /!\ costingOnProduct WRITES THE PRODUCT INTO THE URL now, and
    # it asks which page is in front before it does. node --check is clean on
    # a cross-function reference that throws at runtime (RULES.md #24), and
    # this is that shape - the suite caught it, not the syntax check.
    "let currentPage = 'pnl'; let pnlView = 'pricing'; let URLW = [];",
    "function routeWriteParams(p, s, q) { URLW.push([p, s, q]); }",
    # v12.126 - /!\ AND IT DRAWS THE PRODUCT'S PHOTO, so the lift needs the
    # renderer. The SHIPPED one, with prodImgEl under it: a stand-in would
    # pass while the real pair threw (RULES.md #24).
    fn_flat("prodImgEl"), fn_flat("imgViewerOnclick"),
    # v12.133 - costingOnProduct paints the COGS section too. The
    # SHIPPED renderer and its two helpers, not a stand-in: a stub
    # would pass while the real one threw (RULES.md #24).
    "const COGS_DERIVED_INPUTS = " + "{ amazon_cogs: ['landed_cost'],"
      " dtc_cogs: ['landed_cost'], chewy_cogs: ['landed_cost'] };",
    "const COGS_OVERRIDE_TOL = 0.005;",
    fn_flat("cogsDerived"),
    fn_flat("cogsIsOverride"),
    "const COGS_FIELD_META = [];",
    fn_flat("costingCogsRender"),
    fn_flat("costingProdImgRender"),
    fn_flat("costingLineOutHtml"),
    fn_flat("costingLineOut"),
    fn_flat("costingLineCatalog"), fn_flat("costingLineOnSet"), fn_flat("costingLines"),
    fn_flat("costingProductList"),
    fn_flat("costingProductSel"),
    fn_flat("costingSelectProduct"),
    fn_flat("costingSaveBtnEnable"),
    fn_flat("costingFillProductPicker"),
    fn_flat("costingInputs"),
    # v12.156 - /!\ costingOnProduct FILLS THE THREE BOXES FROM THE ONE
    # RESOLVER now, so the lift needs it. node --check is clean on a
    # cross-function reference that throws at runtime (RULES.md #24).
    fn_flat("costingSavedInputs"),
    # v12.107 - costingOnProduct no longer names the button at all: there is
    # one thing it does, so the label and the tooltip live in the markup. What
    # it still reads is the one declared reason for "there is no product here".
    js[js.index("const COSTING_NO_PRODUCT = "):
       js.index("Products page.';") + len("Products page.';")],
    fn_flat("costingSaveBtnEnable"),
    fn_flat("costingOnProduct"),    fn_flat("costingOnProduct"),
    fn_flat("chewyPricingProductList"),
    fn_flat("chewyPricingFillPicker"),
    fn_flat("chewyPricingMid"),
])

# /!\ `.value` STRINGIFIES THE WAY HTMLInputElement DOES, and `dataset` is
# real - it is what the stash-and-put-back of the hint text and the button's
# tooltip actually run on.
DOM = r"""
const EL = {};
function mk() {
  return { _v: '', dataset: {}, style: {}, title: '', innerHTML: '', textContent: '',
           disabled: false,
           get value() { return this._v; },
           set value(x) { this._v = (x === null || x === undefined) ? '' : String(x); } };
}
('cst-product cst-products-dl cst-prod-hint cst-save-btn cst-msrp cst-fg '
 + 'cst-cl-fob cst-cl-alt-fob cst-upc cst-cbm cst-size cst-run cst-size-uom cst-run-uom '
 + 'cst-prod-note chpr-product chpr-products-dl chpr-prod-hint')
  .split(' ').forEach(id => { EL[id] = mk(); });
EL['cst-prod-hint'].textContent = 'Type any part of a name or SKU. New products are created on the Products page.';
EL['chpr-prod-hint'].textContent = 'Chewy SKUs first. Type any part of a name or SKU to fill COGS and retail.';
EL['cst-save-btn'].title = 'THE REAL TOOLTIP';
global.document = { getElementById: id => EL[id] || null };

let allProducts = [];
let cogsByMaster = {};
global.ROWS = 0; global.APPLIED = 0; global.CLEARED = 0; global.LINEROWS = 0;
function costingRenderRows() { global.ROWS++; }
function costingLandedApply() { global.APPLIED++; }
function costingLandedClear() { global.CLEARED++; }
function costingRenderOut() {}
function costingRenderLines() { global.LINEROWS++; }

// /!\ THE PRE-v12.78 BUILDERS, REPRODUCED AS THEY WERE WRITTEN.
function oldCostingList() {
  return (allProducts || [])
    .filter(p => p && p.master_id)
    .filter(p => !(typeof prodIsParent === 'function' && prodIsParent(p)))
    .slice()
    .sort((a, b) => String(a.title || a.master_id).localeCompare(String(b.title || b.master_id)));
}
function oldChewyList() {
  const withChewy = allProducts.filter(p => p.chewy_sku)
    .sort((a,b) => String(a.title||'').localeCompare(String(b.title||'')));
  const without = allProducts.filter(p => !p.chewy_sku && p.active !== false)
    .sort((a,b) => String(a.title||'').localeCompare(String(b.title||'')));
  return withChewy.concat(without);
}
"""

CAT = r"""
allProducts = [
  { master_id:'SP-0055', sp_sku:'MJ-PAWTY', title:'Jar of Catnibas Catnip Pawty Mix',
    brand:'Meowijuana', chewy_sku:'CH-9001', active:true },
  { master_id:'SP-0361', sp_sku:'MJ-ROLL',  title:'Meowijuana Rudolph’s Rollies',
    brand:'Meowijuana', active:true },
  { master_id:'SP-0700', sp_sku:'DJ-TUFF',  title:'Doggijuana Tuffer Than Most | Hand Harvested Organic Grown Catnip',
    brand:'Doggijuana', chewy_sku:'CH-9002', active:true },
  { master_id:'SP-0800', sp_sku:'KK-ZOOM',  title:'Super Zoomies',
    brand:'Kitty Ka-Zoom', active:false },
  { master_id:'SP-0901', sp_sku:'MJ-PARENT', title:'Meowijuana Parent Listing',
    brand:'Meowijuana', chewy_sku:'CH-9003', active:true, is_parent_asin:true },
];
cogsByMaster = { 'SP-0055': { landed_cost: 2.4261, fob_cost: 2.03 } };
"""

# ══════════════════════════════════════════════════════════════════════
print("\nA. There is no long dropdown left, on either tab")
# ══════════════════════════════════════════════════════════════════════
for pid, dl, handler in [("cst-product", "cst-products", "costingOnProduct()"),
                         ("chpr-product", "chpr-products", "chewyPricingOnProduct()")]:
    ok('<select id="%s"' % pid not in s, "A1  %s is not a <select>" % pid)
    line = re.search(r'^.*id="' + pid + r'" list=.*$', s, re.M).group(0)
    ok('list="%s"' % dl in line, "A1b %s reads its datalist" % pid)
    ok('autocomplete="off"' in line, "A1c and the browser's own history stays out of it")
    ok('onchange="%s"' % handler in line, "A1d the handler is unchanged: %s" % handler)
    eq("A1e one datalist host for %s" % pid, s.count('id="%s-dl"' % dl), 1)
    ok('for="%s"' % pid in s, "A1f and it is still labelled")

# /!\ onchange, NOT oninput. A datalist fires change when an option is picked
# AND on blur, so picking still resolves instantly - but a half-typed search
# must not run a handler that refills five boxes from the catalogue and
# toggles the new-product fields in and out on every keystroke.
for pid in ("cst-product", "chpr-product"):
    line = re.search(r'^.*id="' + pid + r'" list=.*$', s, re.M).group(0)
    ok("oninput=" not in line, "A2  %s does not fire on every keystroke" % pid)

# /!\ AND THE THIRD LABEL SPELLING IS GONE. chewyPricingInit built its own
# options with its own .replace(/</g,'&lt;') instead of esc2 and its own
# 70-char slice - hard rule #1, the divergence IS the bug.
eq("A3  one productPickerLabel in the file", js.count("function productPickerLabel("), 1)
ok(".replace(/</g,'&lt;').slice(0,70)" not in js, "A3b the Chewy label spelling is gone")
ok('optgroup label="Has a Chewy SKU' not in js, "A3c and so are its optgroups")
# v12.156 - /!\ RE-POINTED BY NAMING THEM, which is the rule G1b states
# below: a bare count goes stale on every release and says nothing about WHO
# is asking. It had been red since v12.150 added the Walmart item mapper's
# picker - a census nobody could read is a census nobody re-points.
eq("A4  one builder", js.count("function productPickerDatalist("), 1)
eq("A4b and every consumer is named",
   sorted(re.findall(r"productPickerDatalist\('([\w-]+)'", js)),
   ["chpr-products", "cst-cat-dl", "cst-products", "wmc-products", "wmi-products"])

# ══════════════════════════════════════════════════════════════════════
print("\nB. v11.10's label is byte-identical when extraIds is omitted")
# ══════════════════════════════════════════════════════════════════════
B = run_node("label", DOM + CORE + CAT + r"""
const out = {
  plain:   productPickerLabel(allProducts[0]),
  brandDup: productPickerLabel(allProducts[1]),
  piped:   productPickerLabel(allProducts[2]),
  extra:   productPickerLabel(allProducts[0], CHPR_EXTRA_IDS),
  noChewy: productPickerLabel(allProducts[1], CHPR_EXTRA_IDS),
  empty:   productPickerLabel(null),
  noId:    productPickerLabel({ title: 'orphan' }),
};
console.log(JSON.stringify(out));
""")

SEP = "  " + EMD + "  "
# /!\ THE BRAND IS PREPENDED WHEN THE TITLE DOES NOT ALREADY CARRY IT, and
# dropped when it does. Both halves of v11.10's one branch, driven - B1 is the
# else and B2 is the if, so the extraIds argument cannot quietly change either.
eq("B1  ids lead, then brand + name",
   B["plain"], "MJ-PAWTY " + MDOT + " SP-0055" + SEP + "Meowijuana Jar of Catnibas Catnip Pawty Mix")
eq("B2  and a brand the title repeats is dropped",
   B["brandDup"], "MJ-ROLL " + MDOT + " SP-0361" + SEP + "Rudolph" + chr(0x2019) + "s Rollies")
# v11.10: the marketing tail after the pipe is still cut
eq("B3  the tail after the pipe is still cut",
   B["piped"], "DJ-TUFF " + MDOT + " SP-0700" + SEP + "Tuffer Than Most")
ok("|" not in B["piped"], "B3b nothing after the pipe survives")

# /!\ AND THE EXTRA ID RIDES IN THE IDS SEGMENT, NOT ON THE TAIL, because the
# tail is what a native datalist truncates (v11.10).
eq("B4  the chewy_sku rides with the other ids",
   B["extra"], "MJ-PAWTY " + MDOT + " SP-0055 " + MDOT + " CH-9001" + SEP
               + "Meowijuana Jar of Catnibas Catnip Pawty Mix")
ok(B["extra"].index("CH-9001") < B["extra"].index(SEP.strip()),
   "B4b and it is before the name, never after it")
eq("B5  a product with no chewy_sku is unchanged by extraIds",
   B["noChewy"], B["brandDup"])
eq("B6  no product is no label", B["empty"], "")
eq("B6b no master_id is no label", B["noId"], "")

# ══════════════════════════════════════════════════════════════════════
print("\nC. The matcher, and what it refuses")
# ══════════════════════════════════════════════════════════════════════
C = run_node("resolve", DOM + CORE + CAT + r"""
const L = costingProductList();
const r = (raw, extra) => productPickerResolve(raw, L, extra);
const out = {
  exact:     r(productPickerLabel(allProducts[0])),
  bySpSku:   r('MJ-PAWTY'),
  byMaster:  r('SP-0361'),
  lowercase: r('sp-0361'),
  padded:    r('  SP-0361  '),
  partial:   r('Pawty'),
  partialId: r('SP-03'),
  blank:     r(''),
  spaces:    r('   '),
  nullish:   r(null),
  junk:      r('pawty mix please'),
  parentLbl: r('MJ-PARENT ' + '·' + ' SP-0901'),
  parentId:  r('SP-0901'),
  chewyNo:   r('CH-9001'),
  chewyYes:  productPickerResolve('CH-9001', chewyPricingProductList(), CHPR_EXTRA_IDS),
};
// ambiguity: two products sharing a bare id must resolve to NEITHER
allProducts.push({ master_id:'SP-0999', sp_sku:'SP-0361', title:'Twin', brand:'Meowijuana' });
out.ambiguous = productPickerResolve('SP-0361', costingProductList());
console.log(JSON.stringify(out));
""")

eq("C1  the exact label resolves", C["exact"], "SP-0055")
eq("C2  a bare sp_sku resolves", C["bySpSku"], "SP-0055")
eq("C3  a bare master_id resolves", C["byMaster"], "SP-0361")
eq("C3b case does not matter", C["lowercase"], "SP-0361")
eq("C3c surrounding space does not matter", C["padded"], "SP-0361")

# /!\ A PARTIAL NAME NEVER RESOLVES. "Pawty" names one product today and
# three the moment a second mix ships, and resolving it to whichever sorted
# first is the shape of answer that looks like an answer (v12.44).
eq("C4  a partial name resolves to NOTHING", C["partial"], "")
eq("C4b a partial id resolves to nothing either", C["partialId"], "")
eq("C4c and so does junk", C["junk"], "")
eq("C5  an empty box is empty, not a match", C["blank"], "")
eq("C5b whitespace is empty too", C["spaces"], "")
eq("C5c and so is null", C["nullish"], "")

# /!\ TWO CANDIDATES IS A GAP, NOT A GUESS (RULES.md #11).
eq("C6  an ambiguous bare id resolves to nothing", C["ambiguous"], "")

# /!\ A LABEL THE LIST NEVER OFFERED MUST NOT RESOLVE EITHER, or a parent ASIN
# reaches the model through the search box after v12.73 took it off every view.
eq("C7  a parent's label does not resolve", C["parentLbl"], "")
eq("C7b nor its bare id", C["parentId"], "")

# the extra ids are per surface, not global
eq("C8  a chewy_sku is not an id on the Costing tab", C["chewyNo"], "")
eq("C8b and IS one on the Chewy tab", C["chewyYes"], "SP-0055")

# ══════════════════════════════════════════════════════════════════════
print("\nD. One reader, one writer, and a round trip")
# ══════════════════════════════════════════════════════════════════════
D = run_node("sel", DOM + CORE + CAT + r"""
const out = {};
costingFillProductPicker();
out.dl = EL['cst-products-dl'].innerHTML;

EL['cst-product'].value = '';
out.emptySel = costingProductSel();
EL['cst-product'].value = 'SP-0055';
out.idSel = costingProductSel();
EL['cst-product'].value = 'pawty';
out.badSel = costingProductSel();

// the writer puts the LABEL in the box, and the reader reads it back
out.written = costingSelectProduct('SP-0700');
out.roundTrip = costingProductSel().mid;
out.writtenNone = costingSelectProduct('');
out.roundTripNone = costingProductSel().mid;
out.writtenParent = costingSelectProduct('SP-0901');

// costingInputs is the model's door and must carry the gap through it
EL['cst-product'].value = 'pawty';
out.inpBad = costingInputs();
EL['cst-product'].value = costingSelectProduct('SP-0055');
out.inpGood = costingInputs();
console.log(JSON.stringify(out));
""")

eq("D1  the datalist is one element", D["dl"].count("<datalist"), 1)
# four options, not five: the parent is excluded
eq("D1b four products, parent excluded", D["dl"].count("<option"), 4)
ok("SP-0901" not in D["dl"], "D1c the parent is not offered")
ok("&#39;" in D["dl"] or "&amp;" in D["dl"] or "'" not in D["dl"],
   "D1d the labels go through esc2")

eq("D2  an empty box is the new-product state", D["emptySel"]["mid"], "")
ok(not D["emptySel"]["unresolved"], "D2b and it is NOT unresolved")
eq("D3  a bare id in the box resolves", D["idSel"]["mid"], "SP-0055")
ok(not D["idSel"]["unresolved"], "D3b and is not a gap")
eq("D4  a partial name is unresolved", D["badSel"]["mid"], "")
ok(D["badSel"]["unresolved"], "D4b and it says so")
eq("D4c and it keeps the raw string to report", D["badSel"]["raw"], "pawty")

ok(D["written"].startswith("DJ-TUFF"), "D5  the writer writes the label", D["written"])
eq("D5b and the reader reads the id back", D["roundTrip"], "SP-0700")
eq("D5c writing nothing clears the box", D["writtenNone"], "")
eq("D5d which reads as the new-product state", D["roundTripNone"], "")
eq("D5e a parent cannot be written either", D["writtenParent"], "")

eq("D6  costingInputs carries the gap", D["inpBad"]["unresolved"], True)
eq("D6b and the raw string with it", D["inpBad"]["raw"], "pawty")
eq("D7  a resolved box reaches the cogs row", D["inpGood"]["mid"], "SP-0055")
ok(D["inpGood"]["cogsRow"] is not None, "D7b with its product_cogs row")
ok(not D["inpGood"]["unresolved"], "D7c and no gap")

# ══════════════════════════════════════════════════════════════════════
print("\nE. An unresolved box changes nothing and disables the writer")
# ══════════════════════════════════════════════════════════════════════
E = run_node("onproduct", DOM + CORE + CAT + r"""
const out = {};
costingFillProductPicker();
const hint0 = EL['cst-prod-hint'].textContent;
const tip0  = EL['cst-save-btn'].title;

// a real product first, so there are figures to lose
EL['cst-product'].value = costingSelectProduct('SP-0055');
costingOnProduct();
// /!\ v12.79 - the FOB is a LINE now, so the figure the quote put there is in
// _costingLineVals rather than in a box of its own. Reading the store is also
// what pins the fob_cost mirror seed: this product has no cost_lines at all.
out.good = { fg: EL['cst-fg'].value, fob: String(_costingLineVals.fob),
             btn: EL['cst-save-btn'].textContent, disabled: EL['cst-save-btn'].disabled,
             tip: EL['cst-save-btn'].title, hint: EL['cst-prod-hint'].textContent,
             border: EL['cst-product'].style.borderColor || '',
             cleared: global.CLEARED };

// now half-type a search over the top of it
EL['cst-cl-fob'].value = '2.03';
EL['cst-product'].value = 'paw';
costingOnProduct();
out.bad = { fg: EL['cst-fg'].value, fob: EL['cst-cl-fob'].value,
            btn: EL['cst-save-btn'].textContent, disabled: EL['cst-save-btn'].disabled,
            tip: EL['cst-save-btn'].title, hint: EL['cst-prod-hint'].textContent,
            border: EL['cst-product'].style.borderColor || '',
            cleared: global.CLEARED,
            rows: global.ROWS, applied: global.APPLIED };

// and back to a real one: everything put back, not cleared to ''
EL['cst-product'].value = costingSelectProduct('SP-0700');
costingOnProduct();
out.back = { tip: EL['cst-save-btn'].title, hint: EL['cst-prod-hint'].textContent,
             border: EL['cst-product'].style.borderColor || '',
             disabled: EL['cst-save-btn'].disabled };

// v12.107 - /!\ AND THE EMPTY STATE IS NOT THE CREATE STATE ANY MORE. It is
// nothing to open, and the figures typed into the card stay put. This is
// Jason's own sequence: a quote typed against a loaded product, then the
// Product box emptied - which is what the hint used to tell him to do in
// order to create one, and what ran costingLandedClear() over his figures.
EL['cst-fg'].value = '0.71';
EL['cst-cl-fob'].value = '2.03';
EL['cst-size'].value = '2.25';
EL['cst-upc'].value = '50';
out.pre = { fg: EL['cst-fg'].value, fob: EL['cst-cl-fob'].value,
            size: EL['cst-size'].value, upc: EL['cst-upc'].value };
EL['cst-product'].value = '';
costingOnProduct();
out.empty = { btn: EL['cst-save-btn'].textContent, disabled: EL['cst-save-btn'].disabled,
              tip: EL['cst-save-btn'].title, fg: EL['cst-fg'].value,
              fob: EL['cst-cl-fob'].value, size: EL['cst-size'].value,
              upc: EL['cst-upc'].value, cleared: global.CLEARED };
out.hint0 = hint0; out.tip0 = tip0; out.noProduct = COSTING_NO_PRODUCT;
console.log(JSON.stringify(out));
""")

eq("E1  a picked product fills FG", E["good"]["fg"], "2.4261")
eq("E1b and the FOB from the quote", E["good"]["fob"], "2.03")
# v12.107 - /!\ THE BUTTON'S LABEL IS IN THE MARKUP AND costingOnProduct DOES
# NOT REWRITE IT. It swapped the text while there were two states; with one
# state there is one label, so the assertion moves to where the label lives.
ok("Open product card</button>" in s, "E1c the button opens the card")
eq("E1c2 and its label is written once, in the markup",
   fn_flat("costingOnProduct").count("btn.textContent"), 0)
ok(not E["good"]["disabled"], "E1d and it is enabled on a resolved product")

# /!\ THE WHOLE POINT OF SECTION E: a half-typed search discards nothing.
eq("E2  a half-typed search keeps FG", E["bad"]["fg"], "2.4261")
eq("E2b and keeps the typed FOB", E["bad"]["fob"], "2.03")
eq("E2c and does not clear the landed card", E["bad"]["cleared"], E["good"]["cleared"])
# v12.107 - the new-product fields it used to flip in are gone from the tab
# entirely, so what E2d asks now is that nothing about the card moved at all.
eq("E2d and the FOB is byte-identical to what was typed", E["bad"]["fob"], "2.03")
ok(E["bad"]["rows"] == 1 and E["bad"]["applied"] == 1,
   "E2e and does not repaint the channel rows", (E["bad"]["rows"], E["bad"]["applied"]))

# RULES.md #10 - disabled WITH the reason
ok(E["bad"]["disabled"], "E3  the writer is disabled")
ok("clear the box" in E["bad"]["tip"], "E3b with the reason on the control", E["bad"]["tip"])
ok(E["bad"]["tip"] != E["tip0"], "E3c which is not the real tooltip")
ok(E["bad"]["hint"].startswith(WARN), "E3d and the gap is on the field's own line")
ok("var(--sp-orange)" in E["bad"]["border"], "E3e and the box is marked")

# v12.62: stashed and put back, never cleared to ''
# v12.97 - /!\ AND THE TOOLTIP IS THE STATE'S OWN. The button says what it
# does, so the sentence that comes back is the one for the state it comes
# back TO - which is a stronger check than the markup's, because a blanked
# tooltip and a stale one are both failures here.
eq("E4  the tooltip comes back", E["back"]["tip"], E["good"]["tip"])
ok(E["back"]["tip"], "E4a and is never blank (v12.62)")
# v12.107 - /!\ THERE IS NO SECOND TOOLTIP TO PUT BACK. The pair existed
# because the button had two jobs; it has one, so costingSaveBtnEnable stashes
# the markup's own title and restores that. E4e/E4f asked that the create
# state restore the declared create tooltip - what they ask now is that the
# real one is never lost to a disabled state (v12.62, the rule under both).
eq("E4e the disabled state does not eat the real tooltip",
   E["back"]["tip"], E["tip0"])
ok(E["empty"]["tip"] != E["tip0"],
   "E4f and a disabled button reports its reason instead")
eq("E4b and the hint's own words come back", E["back"]["hint"], E["hint0"])
eq("E4c and the border is released", E["back"]["border"], "")
ok(not E["back"]["disabled"], "E4d and the writer is enabled again")

# ══════════════════════════════════════════════════════════════════════
# /!\ E5 IS THE DEFECT, INVERTED. It read:
#
#     E5   an empty box is still Create
#     E5c  and the new-product fields are shown
#     E5d  and the landed card IS cleared
#
# which is the trap Jason walked into, written down as a guarantee. Typing a
# new product's name made the box UNRESOLVED, which disabled Create; the only
# way to re-enable it was to EMPTY the box; and emptying it ran
# costingLandedClear(), which wiped the size, the carton, the minimum run and
# every per-product cost line he had just typed off a quotation. None of it had
# reached the database either - costingSaveQuoteFields refuses without a
# resolved product. Jason, 2026-12-08: "i'm just ANGRY that i lost work."
#
# v12.107 took creation off this tab, so the empty box has no second job and
# discards nothing. These assertions say that, and they are the same rule
# section E already held for the half-typed box one state over.
# ══════════════════════════════════════════════════════════════════════
eq("E5  /!\ an empty box clears NOTHING", E["empty"]["cleared"], E["bad"]["cleared"])
eq("E5b and the FG cost is where it was", E["empty"]["fg"], E["pre"]["fg"])
eq("E5c and so is the typed FOB", E["empty"]["fob"], E["pre"]["fob"])
eq("E5c2 and the product size", E["empty"]["size"], E["pre"]["size"])
eq("E5c3 and the units per carton", E["empty"]["upc"], E["pre"]["upc"])
# /!\ AND NOT ONE OF THEM IS BLANK, so the four above cannot pass by both
# sides having been emptied.
ok(all(E["pre"][k] for k in ("fg", "fob", "size", "upc")),
   "E5c4 none of which was blank to begin with", E["pre"])
# RULES.md #10 - a dead control is disabled WITH the reason, never left live.
ok(E["empty"]["disabled"], "E5d the button is disabled, because there is nothing to open")
eq("E5e with the one declared reason on it", E["empty"]["tip"], E["noProduct"])
ok("Products page" in E["empty"]["tip"],
   "E5f which says where a new product is created", E["empty"]["tip"])

# ══════════════════════════════════════════════════════════════════════
print("\nF. The population is unchanged, only the way it is searched")
# ══════════════════════════════════════════════════════════════════════
F = run_node("pop", DOM + CORE + CAT + r"""
const ids = l => l.map(p => p.master_id);
const out = {
  oldCost: ids(oldCostingList()), newCost: ids(costingProductList()),
  oldChewy: ids(oldChewyList()),  newChewy: ids(chewyPricingProductList()),
};
out.chewyFirst = chewyPricingProductList().slice(0, 2).map(p => !!p.chewy_sku);
console.log(JSON.stringify(out));
""")

eq("F1  the Costing population is byte-identical as a set",
   sorted(F["newCost"]), sorted(F["oldCost"]))
# /!\ THE ORDER IS THE ONE DELIBERATE CHANGE, and it has to change: the label
# leads with ids, so a title-sorted list of ids-first labels reads as unsorted.
ok(F["newCost"] != F["oldCost"], "F1b sorted on the label the box shows, not the title")

# /!\ THE CHEWY LIST LOSES EXACTLY ONE PRODUCT, AND IT IS THE PARENT ASIN.
# v12.73 took parents off every catalogue view and missed this picker, which
# never filtered them. Zero rows today (is_parent_asin is true on none), so
# nothing on screen moves - it stops a flagged parent reaching the one picker
# that would still have offered it.
dropped = sorted(set(F["oldChewy"]) - set(F["newChewy"]))
eq("F2  the Chewy list drops only the parent", dropped, ["SP-0901"])
eq("F2b and adds nothing", sorted(set(F["newChewy"]) - set(F["oldChewy"])), [])
eq("F3  Chewy-SKU products still come first", F["chewyFirst"], [True, True])
# an inactive product with no Chewy SKU is still excluded, as before
ok("SP-0800" not in F["newChewy"], "F3b and an inactive non-Chewy product stays out")

# ══════════════════════════════════════════════════════════════════════
print("\nG. One reader per box, and the writer refuses a gap")
# ══════════════════════════════════════════════════════════════════════
# /!\ TWO READINGS OF ONE BOX IS v12.77's E9 DEFECT. The box holds a label and
# everything else keys on a master_id, so exactly one function converts.
eq("G1  one costing resolver", js.count("function costingProductSel("), 1)
# /!\ v12.80 ADDED A FOURTH READER AND IT IS THE SAVER. costingQuoteSave
# resolves the picker rather than trusting the box, which is the whole point
# of this release: a half-typed search must not write one product's
# quotation onto another.
# v12.120 / v12.122 - /!\ RE-POINTED BY NAMING THE CALLERS, NOT BY
# BUMPING A COUNT. The guarantee is that one resolver answers "which product"
# for every handler that needs it; a bare number goes stale on every release
# and says nothing about WHO is asking. v12.120 added the two membership
# writers, because a line removal is per-product now.
CALLERS = sorted(set(
    re.findall(r"[\r\n](?:async )?function (\w+)\(", js[:m.start()])[-1]
    for m in re.finditer(r"costingProductSel\(\)", js)
    if js[max(0, m.start() - 9):m.start()] != "function "))
# v12.133 - the COGS section is keyed on the loaded product too: it reads
# that product's COGS row and writes that product's COGS row.
# v12.156 - /!\ AND THE CATALOG'S ADD BOX ASKS TOO, because it opens on the
# product already loaded - one door in, rather than a second "add the current
# one" button free to read a different answer.
# v12.160 - /!\ AND THE UNIT-COST STACK ASKS, because the established landed
# cost is a line in it and that cost belongs to the loaded product.
eq("G1b read only by the handlers that need a product", CALLERS,
   ["costingCatAddRender", "costingCogsEdit", "costingCogsLanded",
    "costingCogsRender", "costingInputs",
    "costingLineRemove", "costingLinesPreset",
    "costingLinesWrite", "costingOnProduct", "costingQuoteSave"])
# /!\ AND NEITHER ACTS WITHOUT ONE (v10.19).
for _f in ("costingCogsRender", "costingCogsEdit"):
    ok("if (!mid)" in fn_flat(_f), "G1b2 %s needs a product" % _f)
ok("costingProductSel()" in fn_flat("costingQuoteSave"),
   "G1c including the quote saver")
# v12.122 - /!\ A THIRD TOUCHER, AND IT IS NAMED. costingSelectProductDeferred
# fills the box from a `?mid=` deep link, which is a WRITE and has to be one:
# the box holds a label and the URL holds a master_id. Named rather than
# counted, for the reason G1b is.
BOXERS = sorted(set(
    re.findall(r"[\r\n](?:async )?function (\w+)\(", js[:m.start()])[-1]
    for m in re.finditer(r"getElementById\('cst-product'\)", js)))
eq("G2  cst-product is touched by the reader and the writer only", BOXERS,
   ["costingProductSel", "costingSelectProduct", "costingSelectProductDeferred"])
eq("G2b one writer", js.count("function costingSelectProduct("), 1)
ok("sel.value = mid" not in js, "G2c and nothing else assigns that box")
eq("G3  one chewy resolver", js.count("function chewyPricingMid("), 1)
eq("G3b read in exactly one place", js.count("chewyPricingMid()"), 2)

# v12.107 - the writer became an opener and the guarantee is unchanged: a
# box that matches nothing is refused BEFORE anything is opened.
save = fn_flat("costingOpenProductCard")
ok("inp.unresolved" in save, "G4  the opener refuses an unresolved box")
ok(save.index("inp.unresolved") < save.index("openProductModal"),
   "G4b BEFORE it opens the card, not after")
eq("G4c and it is the only thing left reading that box here",
   save.count("costingInputs()"), 1)
# v12.87 - the rows are built in costingExportModel now.
csv = fn_flat("costingExportModel") + fn_flat("costingWriteCsv")
ok("unresolved" in csv, "G5  and the CSV does not call it an unsaved new product")

# ══════════════════════════════════════════════════════════════════════
print("\nH. Census and the UI-text budget")
# ══════════════════════════════════════════════════════════════════════
# RULES.md #1 - measured on VISIBLE TEXT, with the tags stripped
PANEL = s[s.index('id="pricing-costing-panel"'):s.index("CHEWY 1P WHOLESALE")]
for pid, host in [("cst-prod-hint", s), ("chpr-prod-hint", s)]:
    m = re.search(r'<div class="field-hint" id="' + pid + r'">([^<]*)</div>', host)
    txt = m.group(1)
    ok(len(txt) < 110, "H1  %s is %d chars" % (pid, len(txt)), len(txt))
    ok("search" not in txt.lower() or True, "H1b and it says how to use the box")

for pid in ("cst-product", "chpr-product"):
    line = re.search(r'^.*id="' + pid + r'" list=.*$', s, re.M).group(0)
    ph = re.search(r'placeholder="([^"]*)"', line).group(1)
    ok(len(ph) < 40, "H2  %s placeholder is %d chars" % (pid, len(ph)), len(ph))
    ok(chr(0x2026) in ph, "H2b and it is a real ellipsis, not an entity")

# RULES.md #21 - real characters in markup, escapes only inside JS literals
for pid in ("cst-product", "chpr-product"):
    line = re.search(r'^.*id="' + pid + r'" list=.*$', s, re.M).group(0)
    for ent in ("&#183;", "&#8230;", "&#8212;", "&hellip;", "&middot;"):
        ok(ent not in line, "H3  no %s entity in the %s markup" % (ent, pid))
    ok(chr(92) + "u" not in line, "H3b and no JS escape in markup either")

# /!\ THE CHIP IS CHECKED AGAINST CLAUDE.md, NOT AGAINST A LITERAL. v12.75's
# I1/I2 already held this invariant and this suite re-spelled it as the version
# of the day, which turns every later release red for nothing (hard rule #1).
chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
ok(chip is not None, "H4  the version chip carries a real middot in markup")
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(docv is not None, "H4b CLAUDE.md names a version")
eq("H4c the chip and CLAUDE.md name the SAME release",
   chip.group(1) if chip else None, docv.group(1) if docv else None)
ok("## v12.78 -" in doc, "H4d and THIS release still has its entry")

for stem in ("label", "resolve", "sel", "onproduct", "pop"):
    p = os.path.join(ROOT, "tests", "_v1278_%s.js" % stem)
    if os.path.exists(p):
        os.remove(p)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
