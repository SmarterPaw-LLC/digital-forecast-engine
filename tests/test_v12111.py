#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.111 - card 3 is the standard cost-out, card 4 expands to the waterfall.

- **Jason, 2026-12-08:** *"why is 3 still appearing above 4? it should be a
  subset of the channels chosen on 4 and within those sub sections. the
  discounts and allowances shown do NOT APPLY TO CHEWY"*

/!\ SECTION B IS THE DEFECT, DRIVEN. The roll-up charged the five trade lines
at the MSRP, so one figure was quoted to every route - including Chewy, which
pays a standing allowance on a price half of it. B requires the two routes to
disagree and requires each one's itemisation to sum to ITS OWN row's figure.

/!\ AND SECTION C IS THE RULE UNDER IT: a half is itemised only where it is
MADE of lines. A route costed on `chewy_cogs` is one stored figure and Chewy's
allowance is one measured rate, so listing card 2's stack or the five trade
lines under either would itemise somebody else's cost (RULES.md #11).
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SP)
s = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()

import _costingcore as CC

NL = chr(10)
MDOT = chr(0x00B7)
passed = failed = 0


def ok(cond, label, extra=None):
    global passed, failed
    if cond:
        passed += 1; print("  ok    %s" % label)
    else:
        failed += 1
        print("  FAIL  %s%s" % (label, ("  got: %s" % str(extra)) if extra is not None else ""))


def eq(label, got, want):
    ok(got == want, label, None if got == want else "%s want %s" % (ascii(got), ascii(want)))


def near(label, got, want, tol=0.0005):
    good = got is not None and abs(got - want) <= tol
    ok(good, label, None if good else "%s want %s" % (got, want))


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index(NL + "}", i) + 2]


def const_block(name, close):
    i = js.index("const " + name + " = ")
    return js[i:js.index(NL + close, i) + len(close) + 1]


def one_line(name):
    return re.search(r"^const " + name + r"\s*=\s*[^\n]*;$", js, re.M).group(0)


def run_node(path, body):
    p = os.path.join(SP, path)
    io.open(p, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", p], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + p)
    return json.loads(r.stdout.strip().splitlines()[-1])


CORE = NL.join([
    CC.SPINE,
    const_block("COSTING_LINE_BASES", "};"),
    const_block("COSTING_UOM", "};"),
    one_line("COSTING_SIZE_UOM_DEFAULT"),
    one_line("COSTING_RUN_UOM_DEFAULT"),
    const_block("COSTING_LINE_SEED", "];"),
    "let _costingLines = null; let _costingLineVals = null;",
    fn_flat("costingUomList"), fn_flat("costingLines"), fn_flat("costingSelVal"),
    fn_flat("costingLineRate"), fn_flat("costingGrams"), fn_flat("costingRunUnits"),
    fn_flat("costingAltLabel"), fn_flat("costingLandedCalc"),
    fn_flat("costingFgManual"), fn_flat("costingWfLines"),
    """
const VALS = {}; const MANUAL = { on: false };
global.document = { getElementById: id => {
  if (id === 'cst-fg') return { value: String(VALS['cst-fg'] == null ? '' : VALS['cst-fg']),
                                dataset: MANUAL.on ? { manual: '1' } : {}, style: {} };
  return (id in VALS) ? { value: String(VALS[id]), style: {}, dataset: {},
                          title: '', innerHTML: '' } : null;
} };
function setVals(o) { for (const k of Object.keys(VALS)) delete VALS[k]; Object.assign(VALS, o); }
""",
])

# SP-0685's own figures, 2026-12-08.
PRICE_CHEWY = 25.99 * (1 - 0.53)
PRICE_PET = 25.99 * (1 - 0.55)
FG = 5.84

FIX = """
setVals({ 'cst-msrp': 25.99, 'cst-fg': %s, 'cst-size': 24, 'cst-upc': 50 });
MANUAL.on = true;
_costingTerms = { cash_discount: { v: 2, basis: 'pct' }, damages: { v: 1, basis: 'pct' },
                  coop: { v: 3, basis: 'pct' }, oh_handling: { v: 1, basis: 'pct' },
                  freight_out: { v: 4, basis: 'pct' } };
const CHEWY = { key: 'chewy', label: 'Chewy (1P)', basis: 'wholesale', retailPct: 53,
                dedSrc: 'chewy', cogs: 'chewy_cogs', target: 40 };
const PET = { key: 'pet', label: 'Pet specialty retail', basis: 'wholesale',
              retailPct: 55, cogs: 'landed_cost', target: 40 };
const INP = { mid: 'SP-0685', msrp: 25.99, fg: %s, cogsRow: null, raw: '', unresolved: false };
const take = ch => {
  const r = costingRowCalc(ch, INP);
  const k = costingWfLines(r, ch);
  return { price: r.price, unit: k.unit, sell: k.sell, total: k.total,
           gm: r.gm, gmPct: r.gmPct, contrib: r.contrib, contribPct: r.contribPct,
           dedFrom: k.dedFrom, item: k.item,
           sellLines: k.rows.filter(x => x.grp === 'sell').map(x => [x.label, x.v]),
           unitLines: k.rows.filter(x => x.grp === 'unit').map(x => [x.label, x.v]),
           sellSum: k.rows.filter(x => x.grp === 'sell' && x.v != null)
                          .reduce((a, x) => a + x.v, 0),
           closes: r.price - k.total - r.contrib };
};
""" % (FG, FG)

# ══════════════════════════════════════════════════════════════════════
print("\nA. the cards, and where the ladder lives")
# ══════════════════════════════════════════════════════════════════════
PANEL = s[s.index('id="pricing-costing-panel"'):s.index("CHEWY 1P WHOLESALE")]
# v12.119 - /!\ THREE CARDS. The standard cost-out is no longer a
# card of its own above the channels: it renders INSIDE the channel card,
# under the routes that inherit it. Jason asked for that three times.
for n, title in [(1, "Product &amp; cost"), (2, "Unit cost"),
                 (3, "Gross margin by channel")]:
    eq("A1  card %d is %s" % (n, title), PANEL.count(">%d %s %s" % (n, MDOT, title)), 1)
eq("A2  the roll-up host is gone", PANEL.count('id="cst-rollup"'), 0)
eq("A2b and the standalone rate-editor host is gone too",
   PANEL.count('id="cst-std"'), 0)

C4 = PANEL.index("3 " + MDOT + " Gross margin by channel")
# v12.167 - /!\ AND THE EDITOR HAS LEFT THE CARD ALTOGETHER. Jason,
# 2026-12-16: "it already exists under pet speciality" / "and chewy". Every
# route's drawer already draws the same five lines through
# costingChanTermsHtml, so card 3's copy was a second five-line editor over a
# table whose every drawer holds the five. The one that stays is the channel
# defaults, which is where he put them. v12.119 collapsed it INTO the card;
# this deletes it from the card, and neither host may come back.
eq("A3  the rate editor is not on the card at all",
   PANEL.count('data-cststd="live"'), 0)
eq("A3a2 and the channel defaults is its one host",
   s.count('data-cststd="def"'), 1)
ok("costingChanTermsHtml" in s,
   "A3a3 while each route's own drawer still draws the five lines")
ok(PANEL.index("cst-ladder-rows") > C4, "A3b and so does the ladder")
ok(PANEL.index("cst-ladder-add") > C4, "A3c with the box that adds a rung")
# /!\ ONE EXPORT DOOR NOW. Card 3 has nothing of its own to export.
eq("A4  card 3 carries no Export button",
   PANEL[:C4].count("costingExportDialog()"), 0)
eq("A4b card 4 does", PANEL[C4:].count("costingExportDialog()"), 1)

# /!\ A WRITER WITH NO HOST RAN FOR TWENTY-EIGHT RELEASES (found by moving the
# card, not by running it). Both halves are gone together.
eq("A5  no cst-term-total writer survives", js.count("cst-term-total"), 0)
eq("A5b nor a host for it", s.count("cst-term-total"), 0)
eq("A6  the v12.95 sum line is gone", s.count("cst-ded-sum"), 0)
eq("A6b replaced by the waterfall host", js.count("cst-wf-"), 2)

# ══════════════════════════════════════════════════════════════════════
print("\nB. the defect: one charge per ROUTE, at that route's own price")
# ══════════════════════════════════════════════════════════════════════
B = run_node("_v12111_b.js", CORE + FIX + """
const out = { chewy: take(CHEWY), pet: take(PET) };
// the figure card 3 used to quote to every route: the stack at the MSRP
out.atMsrp = 25.99 * 0.11;
console.log(JSON.stringify(out));
""")

near("B1  Chewy prices at 47% of MSRP", B["chewy"]["price"], PRICE_CHEWY)
near("B1b and pays 23% of ITS OWN price", B["chewy"]["sell"], PRICE_CHEWY * 0.23)
near("B2  pet specialty prices at 45% of MSRP", B["pet"]["price"], PRICE_PET)
near("B2b and pays the standard 11% of ITS OWN price", B["pet"]["sell"], PRICE_PET * 0.11)

# /!\ THIS IS THE COMPLAINT, AS AN INEQUALITY. "the discounts and allowances
# shown do NOT APPLY TO CHEWY" - and the card quoted one figure to both.
ok(abs(B["chewy"]["sell"] - B["pet"]["sell"]) > 1.5,
   "B3  /!\\ the two routes are charged DIFFERENT amounts",
   (B["chewy"]["sell"], B["pet"]["sell"]))
ok(abs(B["atMsrp"] - B["chewy"]["sell"]) > 0.04
   and abs(B["atMsrp"] - B["pet"]["sell"]) > 1.0,
   "B3b and the MSRP figure the card used to quote is NEITHER of them",
   (B["atMsrp"], B["chewy"]["sell"], B["pet"]["sell"]))
near("B3c which was $2.8589 on his own product", B["atMsrp"], 2.8589)

# /!\ THE ITEMISATION SUMS TO THE ROW'S OWN FIGURE, which is what makes it an
# itemisation rather than a second derivation (the v12.38 rule).
near("B4  pet: the five lines ARE the row's deduction",
     B["pet"]["sellSum"], B["pet"]["sell"], 1e-9)
near("B4b chewy: its one line is too", B["chewy"]["sellSum"], B["chewy"]["sell"], 1e-9)

# /!\ AND THE WATERFALL SUBTRACTS ACROSS ITSELF, BY CONSTRUCTION.
near("B5  pet: price - total cost IS contribution", B["pet"]["closes"], 0.0, 1e-9)
near("B5b chewy: the same", B["chewy"]["closes"], 0.0, 1e-9)
near("B5c and total cost IS unit + selling",
     B["chewy"]["unit"] + B["chewy"]["sell"], B["chewy"]["total"], 1e-9)

near("B6  chewy GM $/u", B["chewy"]["gm"], PRICE_CHEWY - FG)
near("B6b chewy GM %", B["chewy"]["gmPct"], (PRICE_CHEWY - FG) / PRICE_CHEWY * 100)
near("B6c chewy contribution $/u",
     B["chewy"]["contrib"], PRICE_CHEWY - FG - PRICE_CHEWY * 0.23)
near("B6d which is $3.5658 on his figures", B["chewy"]["contrib"], 3.5658)
near("B6e over 29.19%", B["chewy"]["contribPct"], 29.19, 0.01)

# ══════════════════════════════════════════════════════════════════════
print("\nC. a half is itemised only where it is MADE of lines")
# ══════════════════════════════════════════════════════════════════════
C = run_node("_v12111_c.js", CORE + FIX + """
const out = {};
out.chewySell = take(CHEWY).sellLines.length;
out.petSell = take(PET).sellLines.length;
// a route with a typed rate is one figure, not the standard five
const OWN = Object.assign({}, PET, { key: 'own', dedPct: 7 });
out.ownSell = take(OWN).sellLines;
out.ownFrom = take(OWN).dedFrom;
// the UNIT half: typed by hand -> one line; off the landed stack -> itemised
out.manualUnit = take(PET).unitLines;
MANUAL.on = false;
_costingLines = [{ key: 'fob', label: 'FOB', basis: 'unit', shared: false },
                 { key: 'label', label: 'Label', basis: 'unit', shared: false }];
setVals({ 'cst-msrp': 25.99, 'cst-fg': 5.31, 'cst-cl-fob': 5.24,
          'cst-cl-label': 0.07, 'cst-size': 24, 'cst-upc': 50 });
const INP2 = Object.assign({}, INP, { fg: 5.31 });
const r2 = costingRowCalc(PET, INP2);
const k2 = costingWfLines(r2, PET);
out.stackUnit = k2.rows.filter(x => x.grp === 'unit').map(x => [x.label, x.v]);
out.stackItem = k2.item;
out.stackSum = k2.rows.filter(x => x.grp === 'unit' && x.v != null)
                      .reduce((a, x) => a + x.v, 0);
out.stackUnitTot = k2.unit;
// a route costed on a stored COGS column is ONE figure, never the stack
const CH2 = Object.assign({}, CHEWY, { cogs: 'chewy_cogs' });
const INP3 = Object.assign({}, INP2, { cogsRow: { chewy_cogs: 2.90, landed_cost: 1.57 } });
const r3 = costingRowCalc(CH2, INP3);
const k3 = costingWfLines(r3, CH2);
out.colUnit = k3.rows.filter(x => x.grp === 'unit').map(x => [x.label, x.v, x.why]);
out.colItem = k3.item;
console.log(JSON.stringify(out));
""")

eq("C1  chewy's sell half is ONE named line", C["chewySell"], 1)
eq("C1b pet's is the five trade lines", C["petSell"], 5)
eq("C2  a typed rate is one line too", len(C["ownSell"]), 1)
eq("C2b and it says so", C["ownFrom"], "own")
eq("C2c /!\\ never the standard five it is not on", [l[0] for l in C["ownSell"]],
   ["Fees & deductions"])

eq("C3  an FG typed by hand is one line", len(C["manualUnit"]), 1)
eq("C3b named for where it came from", C["manualUnit"][0][0], "Unit cost")
ok(C["stackItem"] is True, "C4  an FG off the landed stack IS itemised")
eq("C4b line for line", [l[0] for l in C["stackUnit"]], ["FOB", "Label"])
near("C4c and the lines sum to the row's unit cost",
     C["stackSum"], C["stackUnitTot"], 1e-9)
near("C4d which is the $5.31 stack", C["stackUnitTot"], 5.31)

ok(C["colItem"] is False, "C5  /!\\ a stored COGS column is NOT itemised")
eq("C5b it is one line", len(C["colUnit"]), 1)
near("C5c carrying chewy_cogs, not the landed cost", C["colUnit"][0][1], 2.90)
eq("C5d and naming the column it came from",
   C["colUnit"][0][2], "product_cogs.chewy_cogs")

# ══════════════════════════════════════════════════════════════════════
print("\nD. card 3 is rate-only, and needs no price")
# ══════════════════════════════════════════════════════════════════════
STD = fn_flat("costingStdRender")
eq("D1  it reads the rate store, not a box", STD.count("costingTermVal("), 1)
eq("D1b and the basis from the registry", STD.count("costingTermBasis("), 1)
# /!\ NO PRICE ANYWHERE IN IT. That is the whole point of the card.
eq("D2  it never reads the MSRP", STD.count("cst-msrp"), 0)
eq("D2b nor the ladder's rungs", STD.count("costingLadderPrices"), 0)
eq("D2c nor a row calc", STD.count("costingRowCalc"), 0)
eq("D3  both totals come off the store",
   (STD.count("costingTermsFlat()"), STD.count("costingTermsPct()")), (1, 1))
# /!\ ONE LIVE BOX PER LINE, because costingTermsFill writes that one id.
ok("(live ? '' : 'd-') + key" in STD,
   "D4  the typed cell carries the id and the derived one does not")
ok("(live && val != null) ? esc2(val) : ''" in STD,
   "D4b /!\\ and the derived box is BLANK, not a figure at the MSRP")
ok("moves this line onto that basis" in STD,
   "D4c saying what typing there does instead")

eq("D5  the roll-up calc is gone", js.count("function costingRollupCalc("), 0)
eq("D5b and its price reader", js.count("function costingRollupPrice("), 0)
eq("D5c and its renderer", js.count("function costingRollupRender("), 0)
# v12.119 - /!\ TWO CALLERS, AND THEY ARE NAMED. The paint writes the table
# into whichever host is live; the defaults panel BUILDS its host, so it has
# to fill it once on construction or the drawer opens empty. Named rather
# than counted, because a bare number says nothing about who is calling.
STDCALL = sorted(set(
    re.findall(r"[\r\n](?:async )?function (\w+)\(", js[:m.start()])[-1]
    for m in re.finditer(r"costingStdRender\(\)", js)
    if js[max(0, m.start() - 9):m.start()] != "function "))
eq("D5d called by the paint and by the drawer that builds its own host",
   STDCALL, ["costingDefPanelRender", "costingRenderOut"])

# ══════════════════════════════════════════════════════════════════════
print("\nE. the panel is written by the paint, never by the markup pass")
# ══════════════════════════════════════════════════════════════════════
PAN = fn_flat("costingChanTermsHtml")
WF = fn_flat("costingWfHtml")
OUT = fn_flat("costingRenderOut")
# /!\ v12.95's TRAP: the row pass builds this markup BEFORE the figures exist,
# so a waterfall rendered there would quote the previous paint.
eq("E1  the markup pass carries a host and no figures", PAN.count("costingWfHtml("), 0)
eq("E1b the host", PAN.count("cst-wf-"), 1)
eq("E2  and the paint fills it", OUT.count("costingWfHtml("), 1)
eq("E2b by id", OUT.count("'cst-wf-' + ch.key"), 1)
eq("E2c and nothing else writes a waterfall", js.count("costingWfHtml("), 2)

# /!\ ONE WATERFALL RENDERER (hard rule #1) - the panel card 3 used to carry,
# moved to where its price is true rather than copied.
eq("E3  one renderer", js.count("function costingWfHtml("), 1)
eq("E3b one calc behind it", js.count("function costingWfLines("), 1)
eq("E3c and it reads the route's own row", WF.count("costingWfLines(r, ch)"), 1)
# v12.105 - the deduction sits above the line it produces
for a, b in [("'Unit cost', '', k.unit, neg", "'GM $/u'"),
             ("'Selling cost', '', k.sell, neg", "'Contribution $/u'")]:
    ok(WF.index(a) < WF.index(b),
       "E4  %s sits above %s" % (a.split("'")[1], b.strip("'")))
# /!\ AND THE MARGINS COME OFF `r`, NOT OFF A SECOND SUBTRACTION.
for f in ("r.gm", "r.gmPct", "r.contrib", "r.contribPct"):
    ok(WF.count("r ? " + f + " : null") >= 1,
       "E5  the panel reads %s off the row" % f, WF.count("r ? " + f + " : null"))
eq("E5b and derives no margin of its own",
   WF.count("k.price - k.unit") + WF.count("price - cost"), 0)
ok("r.own != null ? 'typed on this row'" in OUT,
   "E6  the panel names where the price came from (v12.98)")

# ══════════════════════════════════════════════════════════════════════
print("\nF. the export follows the cards (RULES.md #12)")
# ══════════════════════════════════════════════════════════════════════
EX = fn_flat("costingExportModel")
eq("F1  the product-level roll-up section is gone", EX.count("sect('rollup'"), 0)
eq("F1b the five rates are a section", EX.count("sect('standard'"), 1)
# v12.159 - the ladder is a TABLE now, one row per rung, so it is declared
# rather than built by `sect`. Still exactly one of it.
eq("F1c the ladder is still one", EX.count("key: 'ladder'"), 1)
eq("F1c2 and it is not also a layout section", EX.count("sect('ladder'"), 0)
ok(EX.count("costingTermVal(l.key)") >= 1,
   "F2  the rates come off the store", EX.count("costingTermVal(l.key)"))
ok(EX.count("costingTermsPct()") >= 1 and EX.count("costingTermsFlat()") >= 1,
   "F2b with both totals",
   (EX.count("costingTermsPct()"), EX.count("costingTermsFlat()")))
# /!\ AND EVERY RUNG CARRIES ALL SEVEN FIGURES THE PANEL SHOWS.
# v12.159 - as COLUMNS of the rung's own row, not as rows under its price.
for f in ("gm_per_unit", "gm_pct", "contribution_per_unit",
          "contribution_pct", "total_cost"):
    ok("'" + f + "'" in EX, "F3  the rung carries %s" % f)
# /!\ AND THE PRICE IS A COLUMN, so two rungs line up against each other -
# which is the whole of what a ladder is read for.
_lad = EX[EX.index("const LK = ["):]
ok(_lad.index("'our_price'") < _lad.index("'unit_cost'"),
   "F3a2 the rung's price leads its own row")
eq("F3a3 one row per rung", _lad.count("lad.rows.push(["), 1)
eq("F3b off the rung's own calc", EX.count("costingLadderCalc(o.price, inp, o.ch)"), 1)

# ══════════════════════════════════════════════════════════════════════
print("\nG. the chip, the entry and the open items")
# ══════════════════════════════════════════════════════════════════════
chip = re.search(r"v(\d+\.\d+) " + MDOT + r" (\d{4}-\d{2}-\d{2})", s)
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
eq("G1  the chip and CLAUDE.md name the same release",
   chip.group(1), docv.group(1))
ok("## v12.111 - card 3 is the standard cost-out" in doc,
   "G1b and this release has an entry")
# /!\ v12.108's STORY WAS CORRECTED BY JASON AND THE ENTRY SAYS SO.
ok("i recreated it" in doc, "G2  v12.108's correction is in the file")
eq("G2b and the claim it replaced is gone",
   doc.count("IT HAD SAVED. EVERY ONE OF THOSE FIVE LINES"), 0)
ok("The defect is unchanged and still real" in doc,
   "G2c while the defect it found still stands")
# the two he asked for the same day and did NOT get
# v12.112 closed both of the items this release left open, so the assertion
# is that they are CLOSED rather than listed - and that the release which
# closed them says which they were.
ok("rearrange these" in doc, "G3  the reorder ask is in the file")
ok("quick select from" in doc, "G3b and the line library")
eq("G3c neither is left on an open list",
   doc.split("## v12.110")[0].count("COST LINES CANNOT BE REORDERED"), 0)
ok("costingTotalCost` HAS NO PRODUCTION READER" in doc,
   "G3c and the function this release orphaned")

print("\n" + "=" * 68)
print("  %d passed, %d failed" % (passed, failed))
print("=" * 68)
sys.exit(1 if failed else 0)
