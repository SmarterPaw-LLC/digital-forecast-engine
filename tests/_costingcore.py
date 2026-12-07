#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""The Costing tab's calc spine, lifted ONCE for every suite that drives it.

Jason, 2026-12-07: *"what is it going to take to get faster development times
here. i've asked repeatedly for buiilds to not take so long"*

/!\ THIS FILE IS THE ANSWER, AND THE MEASUREMENT IS v12.96. The code change
took about fifteen minutes; re-pointing ELEVEN suites took the rest of the
day - and the re-point was not about any of their assertions. Each suite
builds its own harness by lifting shipped functions by NAME, so when
`costingDedPct` gained a call to `costingDedSrcOf`, nine suites threw
`ReferenceError` at runtime while `node --check` stayed clean (RULES.md #24),
and five more needed `costingChanLoad`. Fourteen edits for two new helpers.

/!\ AND THEY WERE FOURTEEN COPIES OF ONE LIST. Before this module, the ten
costing suites between them carried **five different regexes** for
`const COSTING_TARGET_DEFAULT` alone, and each re-spelled the same registry
block lifts and the same `let` state. That is hard rule #1 in its exact
shape - the divergence IS the bug - reproduced inside the tests that guard
against it, which is the v10.60 lesson one directory over.

A new helper in the spine is now ONE line in ONE file:

    from _costingcore import SPINE
    CORE = "\n".join([SPINE, fn_flat("whatever this suite also drives")])

/!\ WHAT IS **NOT** IN HERE, DELIBERATELY:
- Every stub. `getCostingAllowanceDateRange`, `chewyAllowanceStack`, the DOM
  stand-in and each suite's fixtures are that suite's own statement of what
  it is driving, and folding them in would make one harness decide what ten
  suites measure.
- Every pre-version reproduction. `test_v1284` section A, `test_v1293`
  section D and `test_v1281` deliberately run the OLD arithmetic beside the
  shipped one; a shared module cannot hold a function that no longer exists.
- The cost-line layer and the renderers. `LINES` and `PICKER` are separate
  strings below so a suite takes what it drives and not the whole tab.
"""
import io, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_src = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
JS = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", _src), key=len)


def fn(name):
    """A shipped function, flat, `async` included."""
    i = JS.index("function " + name + "(")
    if JS[max(0, i - 6):i] == "async ":
        i -= 6
    return JS[i:JS.index("\n}", i) + 2]


def const_block(name, close):
    """A multi-line `const NAME = ...` up to its own closing line."""
    i = JS.index("const " + name + " = ")
    return JS[i:JS.index("\n" + close, i) + len(close) + 1]


def one_line(name):
    """A single-line `const NAME = ...;`, however it is spelled."""
    m = re.search(r"^const " + name + r"\s*=\s*[^\n]*;$", JS, re.M)
    assert m, name + " is not declared on one line"
    return m.group(0)


def fns(*names):
    return "\n".join(fn(n) for n in names)


# ── the registries every costing harness needs ────────────────────────
REGS = "\n".join([
    one_line("COSTING_TARGET_DEFAULT"),
    const_block("COSTING_TERM_LINES", "];"),
    const_block("COSTING_BASES", "};"),
    const_block("COSTING_CHANNEL_SEED", "];"),
    const_block("COSTING_COST_LABELS", "};"),
    const_block("COSTING_DED_SRC", "};"),
    const_block("COSTING_TERM_BASES", "};"),
    one_line("COSTING_TERM_BASIS_DEFAULT"),
    one_line("COSTING_CHEWY_FLOOR_PCT"),
])

# /!\ ONE DECLARATION OF THE MODULE STATE, INCLUDING THE PIECES A GIVEN SUITE
# DOES NOT READ. A `let` declared twice in one script is a SyntaxError, so the
# alternative is each suite declaring its own subset - which is how five
# spellings of this line appeared in the first place. An unread binding costs
# nothing; a suite that needs a sixth adds it here.
STATE = ("let _costingChannels = null; let _costingTerms = null;" + "\n"
         + "let _costingDefaults = null; let _costingSrcNote = '';" + "\n"
         + "let _costingLastRows = []; let _costingQuoteKept = '';")

# ── the deduction spine: what v12.96 moved, and what went red ─────────
DED = fns(
    "costingDedSrcOk",
    "costingChanLoad",
    "costingChanLines",
    "costingChanClone",
    "costingChanPrice",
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
    "costingDedPct",
)

# ── the product box, because costingInputs reads it (v12.78) ──────────
PICKER = "\n".join([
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
ROW = fns("costingCostFor", "costingTargetFor", "costingRowCalc")

SPINE = "\n".join([REGS, STATE, DED, PICKER, ROW])
