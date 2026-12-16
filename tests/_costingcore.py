#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""The Costing tab's calc spine, lifted ONCE for every suite that drives it.

Jason, 2026-12-07: *"what is it going to take to get faster development times
here. i've asked repeatedly for buiilds to not take so long"*

/!\ THIS FILE IS THE ANSWER, AND THE MEASUREMENT IS v12.96 AND v12.98. The
code change takes about fifteen minutes; re-pointing the suites takes the
rest of the day - and the re-point is never about any of their assertions.
Each suite builds its own harness by lifting shipped functions by NAME, so
when `costingDedPct` gained a call to `costingDedSrcOf`, nine suites threw
`ReferenceError` at runtime while `node --check` stayed clean (RULES.md #24);
five more needed `costingChanLoad`; and two releases later eight needed
`costingMeasuredPrice`. Twenty-two edits for three new helpers.

/!\ AND THEY WERE TWENTY-TWO COPIES OF ONE LIST. Before this module, the ten
costing suites between them carried **five different regexes** for
`const COSTING_TARGET_DEFAULT` alone, and each re-spelled the same registry
block lifts and the same `let` state. That is hard rule #1 in its exact
shape - the divergence IS the bug - reproduced inside the tests that guard
against it, which is the v10.60 lesson one directory over.

A new helper in the spine is now ONE line in ONE file:

    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from _costingcore import SPINE
    CORE = (chr(10)).join([SPINE, fn_flat("whatever this suite also drives")])

/!\ `python -I` DROPS THE SCRIPT'S OWN DIRECTORY FROM sys.path, which is why
every caller inserts it explicitly - the same line `_brandcore`'s ten callers
carry.

/!\ WHAT IS **NOT** IN HERE, DELIBERATELY:
- Every stub. `getCostingAllowanceDateRange`, `chewyAllowanceStack`, the DOM
  stand-in and each suite's fixtures are that suite's own statement of what
  it is driving, and folding them in would make one harness decide what ten
  suites measure.
- Every pre-version reproduction. `test_v1284` section A, `test_v1293`
  section D and `test_v1281` deliberately run the OLD arithmetic beside the
  shipped one; a shared module cannot hold a function that no longer exists.
- `_costingSrcNote`, `_costingLastRows` and `_costingQuoteKept`. Several
  harnesses declare those inside their own node bodies, and a `let` declared
  twice in one emitted script is a SyntaxError.
- The cost-line layer and the renderers. A suite takes the spine and adds
  what it drives, not the whole tab.
"""
import io, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_src = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
JS = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", _src), key=len)
NL = chr(10)


def fn(name):
    """A shipped function, flat, `async` included."""
    i = JS.index("function " + name + "(")
    if JS[max(0, i - 6):i] == "async ":
        i -= 6
    return JS[i:JS.index(NL + "}", i) + 2]


def const_block(name, close):
    """A multi-line `const NAME = ...` up to its own closing line."""
    i = JS.index("const " + name + " = ")
    return JS[i:JS.index(NL + close, i) + len(close) + 1]


def one_line(name):
    """A single-line `const NAME = ...;`, however it is spelled."""
    m = re.search(r"^const " + name + r"\s*=\s*[^\n]*;$", JS, re.M)
    assert m, name + " is not declared on one line"
    return m.group(0)


def fns(*names):
    return NL.join(fn(n) for n in names)


# ── the registries every costing harness needs ────────────────────────
REGS = NL.join([
    one_line("COSTING_TARGET_DEFAULT"),
    const_block("COSTING_TERM_LINES", "];"),
    const_block("COSTING_BASES", "};"),
    const_block("COSTING_CHANNEL_SEED", "];"),
    const_block("COSTING_COST_LABELS", "};"),
    const_block("COSTING_DED_SRC", "};"),
    const_block("COSTING_TERM_BASES", "};"),
    one_line("COSTING_TERM_BASIS_DEFAULT"),
    one_line("COSTING_CHEWY_FLOOR_PCT"),
    # v12.102 - the inheritance list is DERIVED from the editor's whitelist,
    # so both have to be here and in that order.
    const_block("COSTING_DEF_FIELDS",
                "                            'dedPct', 'targetPct', 'cogs'];"),
    const_block("COSTING_INHERIT", "  .concat(['dedSrc', 'lines']);"),
    # v12.159 - costingPicked orders its answer by the page's own cards, so
    # every harness that lifts a writer needs the map and both readers
    # (RULES.md #24). SHIPPED, not stubbed: an order a stand-in invented
    # would pass here and write the file in a different one.
    const_block("COSTING_EXPORT_CARDS", "];"),
])

CARDS = fns("costingCardOf", "costingCardOrder")

# v12.160 - /!\ costingLandedCalc PREPENDS THE ESTABLISHED LANDED COST now, so
# every harness that slices and RUNS the stack needs the reader and the line's
# own declaration (RULES.md #24) - five threw ReferenceError at load.
# SHIPPED, not stubbed: a stand-in returning null would pass every assertion
# here while the real one put a row in the table.
# /!\ IT READS `cogsByMaster`, which the suite's own fixture declares.
COGSLN = NL.join([
    one_line("COSTING_COGS_LINE"),
    const_block("COSTING_COGS_TIP",
                "  + 'Not in the base a % of goods line charges on.';"),
    fn("costingCogsLanded"),
    # /!\ AND THE ROW BUILDER, because costingRenderLines calls it on the
    # line the calc prepends. Three harnesses RUN that renderer.
    fn("costingCogsRowHtml"),
])

# /!\ ONE DECLARATION OF THE STATE THE SPINE ITSELF READS, AND ONLY THAT.
# These three are what every costing CORE was already declaring, in five
# different spellings of one line.
STATE = "let _costingChannels = null; let _costingTerms = null; let _costingDefaults = null;"

# ── the deduction spine: what v12.96 moved, and what went red ─────────
DED = NL.join([
    fns("costingDedSrcOk",
        "costingChanLoad",
        "costingChanLines",
        "costingChanClone",
        "costingChanPrice"),
    # v12.98 - the measured price outranks the derived one, so costingRowCalc
    # calls this. `chewyCatalogFor` is NOT lifted: costingMeasuredPrice guards
    # it with `typeof`, so a harness without it answers null and every figure
    # a suite already measured is unchanged.
    one_line("COSTING_PRICE_SRC"),
    fns("costingMoney",
        "costingMeasuredPrice",
        # v12.99 - which routes a PRODUCT goes to market through. Every
        # display and every calc reads costingChannelsFor; costingChannels
        # stays the raw set the editors need.
        "costingChanOff",
        # v12.102 - /!\ costingChannelsFor RESOLVES NOW, so the resolver, the
        # comparator it is built on and the defaults it reads come with it.
        # A harness without them throws ReferenceError while node --check
        # stays clean (RULES.md #24).
        "costingDefaults",
        "costingSameTerm",
        "costingChanResolve",
        "costingChanInherit",
        "costingChanBare",
        "costingChannelsFor",
        "costingChannels",
        "costingTerms",
        "costingNum",
        "costingTermVal",
        "costingTermBasis",
        "costingTermsFlat",
        "costingTermsPct",
        "costingChanStack",
        "costingChanDed",
        "costingDedSrcOf",
        # v12.127 - /!\ costingDedPct IS THE BASE PLUS THE ROUTE'S OWN LINES
        # now, so both halves have to come with it (RULES.md #24).
        "costingChanLineDed",
        "costingDedBase",
        "costingDedPct"),
])

# ── the product box, because costingInputs reads it (v12.78) ──────────
PICKER = NL.join([
    "global.allProducts = global.allProducts || [];",
    fns("prodIsParent",
        "productPickerLabel",
        "productPickerIndex",
        "productPickerResolve",
        "costingProductList",
        "costingProductSel",
        "costingInputs"),
])

# ── the row: one calc behind all three costing surfaces ───────────────
# v12.131 - costingBaseOf is the ONE resolver of which reference price the
# row works back from (MAP, else MSRP). Lifted beside the row calc, not
# stubbed - a stand-in would pass while the real one threw (RULES.md #24).
ROW = fns("costingBaseOf", "costingCostFor", "costingTargetFor", "costingRowCalc")

# ── the write, because costingSaveQuoteFields reads both (v12.108) ────
# /!\ SEVEN SUITES LIFT THAT WRITER AND test_v1277 DRIVES IT. v12.108 gave it
# a comparator and a normaliser and `node --check` stayed clean, so the suite
# threw ReferenceError at runtime - RULES.md #24. One edit here instead of
# seven harnesses, which is what this module is for (the v12.99 lesson).
# Both are pure and depend on nothing, so no suite's figures move.
WRITE = fns("costingSameWrite", "costingLineValsOut")

# -- the line-list commit, because a structural edit writes NOW (v12.117) ---
# /!\ THREE SUITES THREW ReferenceError the moment add / remove / move /
# rename started routing through `costingLinesWrite`, and `node --check` was
# clean - RULES.md #24 again, and one edit here instead of three harnesses.
#
# /!\ IT IS A STAND-IN, NOT THE SHIPPED FUNCTION. These suites drive what the
# MUTATION does - the FG total through a reorder, the library through a rename
# - and `test_v12117` is what drives the write, the revert and the refusal.
# It repaints the same three surfaces, in the same order, before the shipped
# one would await anything, so nothing a suite asserts afterwards moves.
# v12.120 - /!\ THE MEMBERSHIP SPLIT. costingLines() filters the CATALOG by the
# keys THIS PRODUCT carries, so every suite that lifts it now needs
# costingLineCatalog and _costingLineOn too (RULES.md #24). One edit here
# instead of eight harnesses - what this module exists for (the v12.99 lesson).
# v12.125 - /!\ costingRenderLines BUILDS ITS LABEL CELL WITH inlineEditRest
# now, so every suite that lifts the renderer needs it (RULES.md #24). It is
# a pure string builder, so it is the SHIPPED one rather than a stand-in.
REST = fn("inlineEditRest")

LINES = """let _costingLinesLoaded = true;
let _costingLineOn = null;
function costingLineCatalog() {
  if (!_costingLines) {
    _costingLines = COSTING_LINE_SEED.map(l => Object.assign({}, l));
  }
  return _costingLines;
}
function costingLines() {
  const on = _costingLineOn;
  if (!on) return costingLineCatalog();
  return costingLineCatalog().filter(l => on.has(l.key));
}
function costingLineOnSet() {
  if (!_costingLineOn) _costingLineOn = new Set(costingLineCatalog().map(l => l.key));
  return _costingLineOn;
}
async function costingLinesWrite(mutate, what) {
  if (mutate() === false) return false;
  if (typeof costingRenderLines === 'function') costingRenderLines();
  if (typeof costingLineAddRender === 'function') costingLineAddRender();
  if (typeof costingLandedApply === 'function') costingLandedApply();
  return true;
}"""

# /!\ FOR A HARNESS THAT TAKES `LINES` WITHOUT THE SPINE. costingLandedCalc
# reads the established landed cost now (v12.160), which reads the product
# box - so a line-layer suite needs the resolver and the map too, and neither
# is on the spine it did not import. SHIPPED resolver, empty map: these suites
# drive the LINES, and a product with a landed cost is test_v12160's job.
COGSLN_ALONE = NL.join([
    "let cogsByMaster = {};",
    fn("costingProductSel"),
    fn("productPickerResolve"),
    fn("costingProductList"),
    COGSLN,
])

SPINE = NL.join([REGS, STATE, DED, PICKER, COGSLN, ROW, WRITE, LINES, REST, CARDS])
