#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.108 - a write that landed is not a refusal, and a rate is a number.

- **Jason, 2026-12-08**, on his own screen:
  *"SP-0685: the quote fields did not save: product_cogs.cost_lines came back
  as {"fob":5.24,"label":0.07,"out_box":0.04,"material":0.96,"jar_bottle":
  0.04}"*

/!\ THE WRITE HAD LANDED. Read off the live database the same day, every one
of those five lines is in `product_cogs.cost_lines` on SP-0685. What refused
was the verifier, and it refused on two things that are not differences:

  1. Postgres returns a jsonb object in ITS OWN key order - shortest key
     first, then bytewise - and `JSON.stringify` is order-sensitive.
  2. `cost_lines.fob` is stored as the STRING "5.24" while its four siblings
     are numbers, because the snapshot buffer behind it holds box text and
     `product_cogs.fob_cost` arrives from PostgREST quoted.

Section A reproduces the pre-v12.108 comparator beside the shipped one and
requires them to DISAGREE on his own pair - which is the defect, pinned, and
would pass vacuously if the new one were merely looser. Section C is the
second defect: the rates that reach the column are numbers now.

/!\ AND A FALSE REFUSAL IS NOT HARMLESS. The throw lands before the local
caches are updated, so the card goes on showing the figures the database no
longer holds (D3).
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = os.path.dirname(os.path.abspath(__file__))
s = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()

NL = chr(10)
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
    return js[i:js.index(NL + "}", i) + 2]


def run_node(path, body):
    p = os.path.join(SP, path)
    io.open(p, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", p], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        raise SystemExit("node failed: " + p)
    return json.loads(r.stdout.strip().splitlines()[-1])


SAME = fn_flat("costingSameWrite")
OUT = fn_flat("costingLineValsOut")

# /!\ THE PRE-v12.108 COMPARATOR, LIFTED OUT OF THE SHIPPED FUNCTION RATHER
# THAN RETYPED FROM MEMORY - it is v12.79's two lines, exactly as they stood.
OLD = """
function oldSame(got, want) {
  return (typeof want === 'number')
    ? Number(got) === Number(want)
    : JSON.stringify(got) === JSON.stringify(want);
}
"""

# /!\ HIS OWN ROW. `sent` is the order costingSaveQuoteFields builds - the
# line list's - with fob quoted the way the snapshot buffer holds it.
# `back` is what Postgres returned, in jsonb's own order, all five numeric.
HIS = """
const sent = { fob: '5.24', label: 0.07, material: 0.96, jar_bottle: 0.04, out_box: 0.04 };
const back = { fob: 5.24, label: 0.07, out_box: 0.04, material: 0.96, jar_bottle: 0.04 };
"""

# ══════════════════════════════════════════════════════════════════════
print("\nA. /!\\ SP-0685's OWN PAIR, AND THE COMPARATOR THAT REFUSED IT")
# ══════════════════════════════════════════════════════════════════════
A = run_node("_v12108_a.js", SAME + OLD + HIS + """
const out = {};
out.shipped = costingSameWrite(back, sent);
out.old = oldSame(back, sent);
// the two halves of the disagreement, told apart
out.orderOnly = costingSameWrite(
  { a: 1, b: 2, c: 3 }, { c: 3, a: 1, b: 2 });
out.orderOnlyOld = oldSame({ a: 1, b: 2, c: 3 }, { c: 3, a: 1, b: 2 });
out.quotedOnly = costingSameWrite({ fob: 5.24 }, { fob: '5.24' });
out.quotedOnlyOld = oldSame({ fob: 5.24 }, { fob: '5.24' });
console.log(JSON.stringify(out));
""")

ok(A["shipped"], "A1  /!\\ his write verifies")
ok(not A["old"], "A1b and the comparator that shipped refused it")
ok(A["orderOnly"], "A2  a jsonb object's key order is not a difference")
ok(not A["orderOnlyOld"], "A2b which is half of why it refused")
ok(A["quotedOnly"], "A3  nor is a numeric returned unquoted")
ok(not A["quotedOnlyOld"], "A3b which is the other half")

# ══════════════════════════════════════════════════════════════════════
print("\nB. A REAL difference is still a refusal")
# ══════════════════════════════════════════════════════════════════════
B = run_node("_v12108_b.js", SAME + HIS + """
const out = {};
const d = o => Object.assign({}, back, o);
out.changed = costingSameWrite(d({ label: 0.08 }), sent);
out.dropped = (() => { const o = d({}); delete o.out_box; return costingSameWrite(o, sent); })();
out.extra   = costingSameWrite(d({ surprise: 1 }), sent);
out.nulled  = costingSameWrite(d({ fob: null }), sent);
out.notObj  = costingSameWrite(null, sent);
out.scalar  = costingSameWrite('5.24', sent);
// a scalar column: PostgREST sends a numeric as a string, which must verify
out.numStr  = costingSameWrite('1.11', 1.11);
out.numBad  = costingSameWrite('1.12', 1.11);
// text and null columns
out.text    = costingSameWrite('oz', 'oz');
out.textBad = costingSameWrite('lb', 'oz');
out.nullBoth = costingSameWrite(null, null);
out.nullGot  = costingSameWrite(null, 'oz');
// /!\\ AN ARRAY'S ORDER IS PART OF ITS VALUE, an object's is not.
out.arrSame = costingSameWrite([1, 2, 3], [1, 2, 3]);
out.arrOrder = costingSameWrite([1, 3, 2], [1, 2, 3]);
out.arrVsObj = costingSameWrite({ 0: 1, 1: 2 }, [1, 2]);
// nested, because cost_lines may gain structure
out.nested = costingSameWrite({ a: { v: 3, basis: 'unit' } }, { a: { basis: 'unit', v: '3' } });
out.nestedBad = costingSameWrite({ a: { v: 3, basis: 'pct' } }, { a: { basis: 'unit', v: 3 } });
console.log(JSON.stringify(out));
""")

ok(not B["changed"], "B1  a changed value refuses")
ok(not B["dropped"], "B1b a missing key refuses")
ok(not B["extra"], "B1c an extra key refuses")
ok(not B["nulled"], "B1d a nulled value refuses")
ok(not B["notObj"], "B1e and so does nothing at all")
ok(not B["scalar"], "B1f or a scalar where an object was sent")
ok(B["numStr"], "B2  /!\\ a numeric column returned as a string verifies")
ok(not B["numBad"], "B2b and a different figure does not")
ok(B["text"], "B3  a text column verifies by value")
ok(not B["textBad"], "B3b and a different one does not")
ok(B["nullBoth"], "B4  null for null verifies")
ok(not B["nullGot"], "B4b null for a figure does not")
ok(B["arrSame"], "B5  an array verifies positionally")
ok(not B["arrOrder"], "B5b /!\\ so its ORDER is a difference, unlike an object's")
ok(not B["arrVsObj"], "B5c and an array is not its index map")
ok(B["nested"], "B6  a nested object verifies by key, not by order")
ok(not B["nestedBad"], "B6b and a nested difference still refuses")

# ══════════════════════════════════════════════════════════════════════
print("\nC. A rate reaching cost_lines is a NUMBER")
# ══════════════════════════════════════════════════════════════════════
C = run_node("_v12108_c.js", OUT + """
const out = {};
// /!\\ THE SHAPE THAT PRODUCED SP-0685: box text and a quoted fob_cost in the
// snapshot buffer, real numbers from costingLineRate on top.
out.his = costingLineValsOut({ fob: '5.24', label: 0.07, material: 0.96,
                               jar_bottle: 0.04, out_box: 0.04 });
out.types = Object.keys(out.his).map(k => typeof out.his[k]);
// /!\\ A 0 IS A DELIBERATE "no such charge" AND IS KEPT (the v12.77 rule).
out.zero = costingLineValsOut({ a: 0, b: '0', c: '0.00' });
// blanks and junk are not rates
out.gaps = costingLineValsOut({ a: '', b: null, c: undefined, d: 'abc', e: NaN });
out.neg = costingLineValsOut({ a: '-1.5' });
out.alt = costingLineValsOut({ fob: '5.24', fob__alt: '4.80' });
out.empty = costingLineValsOut({});
out.nothing = costingLineValsOut(null);
console.log(JSON.stringify(out));
""")

eq("C1  his five lines come out as five", len(C["his"]), 5)
eq("C1b the quoted one is a number now", C["his"]["fob"], 5.24)
eq("C1c and every one of them is", C["types"], ["number"] * 5)
eq("C2  a 0 is a deliberate charge of nothing and is kept", C["zero"],
   {"a": 0, "b": 0, "c": 0})
# v12.120 - /!\ AN EXPLICIT null IS NOT A BLANK. It is the record that
# this line is ON this product with no rate yet, which is what makes the
# line list per-product at all. The four that really are not rates - an
# empty box, an absent key, junk and NaN - are still dropped, which is the
# guarantee this assertion was written for.
eq("C3  a blank is not a rate",
   {k: v for k, v in C["gaps"].items() if v is not None}, {})
eq("C3b but an explicit null is the membership and is kept",
   sorted(C["gaps"]), ["b"])
eq("C4  a negative rate is still a rate", C["neg"], {"a": -1.5})
eq("C5  an alternate supplier's line keeps its own key", C["alt"],
   {"fob": 5.24, "fob__alt": 4.8})
eq("C6  an empty map stays empty", C["empty"], {})
eq("C6b and no map at all is an empty one", C["nothing"], {})

# ══════════════════════════════════════════════════════════════════════
print("\nD. One comparator, one normaliser, and the writer reads both")
# ══════════════════════════════════════════════════════════════════════
eq("D1  one comparator", js.count("function costingSameWrite("), 1)
eq("D1b and the JSON.stringify compare is gone",
   js.count("JSON.stringify(got) === JSON.stringify(want)"), 0)
eq("D1c nor is there a Number() compare left standing beside it",
   js.count("? Number(got) === Number(want)"), 0)
eq("D2  one normaliser", js.count("function costingLineValsOut("), 1)

quote_fn = fn_flat("costingSaveQuoteFields")
ok("costingSameWrite(got, want)" in quote_fn,
   "D2b the write verifier is the one comparator")
ok("costingLineValsOut(" in quote_fn,
   "D2c and the payload goes through the one normaliser")
# /!\ fob_cost IS A DECLARED MIRROR OF THE `fob` LINE (v12.79). It comes off
# lineVals, which is already numeric, so the mirror and the map agree on type.
ok("cogs.fob_cost = lineVals.fob;" in quote_fn,
   "D2d and the fob_cost mirror still comes off the numeric side")

# /!\ A FALSE REFUSAL IS NOT HARMLESS: the throw lands BEFORE the local caches
# are updated, which is why the card kept showing figures the database no
# longer held. That ordering is correct for a REAL failure and is pinned so
# nobody moves the cache update in front of the verify.
i_wrote = quote_fn.index("if (Object.keys(cogs).length) await wrote('product_cogs', cogs);")
i_cache = quote_fn.index("Object.assign(cogsByMaster[mid], cogs);")
ok(i_wrote < i_cache, "D3  the caches are updated only after the write verifies")

# /!\ THE SNAPSHOT BUFFER IS DELIBERATELY NOT COERCED. It writes text back
# into a box the operator is editing (v12.80), so normalising there would
# rewrite what they typed - the v12.74 two-renders rule, one buffer over.
lines_fn = fn_flat("costingRenderLines")
ok("keep[pair[1] + pair[0]] = el.value;" in lines_fn,
   "D4  the restore buffer still carries the box's own text")
eq("D4b and does not normalise it", lines_fn.count("costingLineValsOut("), 0)

# ══════════════════════════════════════════════════════════════════════
print("\nE. The chip and the handoff name the same release")
# ══════════════════════════════════════════════════════════════════════
chip = re.search(r"v(\d+)\.(\d+)\s*" + re.escape(MDOT) + r"\s*\d{4}-\d{2}-\d{2}</span>", s)
ok(chip is not None, "E1  the version chip carries a real middot in markup")
dm = re.search(r"current version \*\*v(\d+)\.(\d+)\*\*", doc)
ok(chip and dm and chip.group(1, 2) == dm.group(1, 2),
   "E1b the chip and CLAUDE.md name the SAME release",
   str((chip.group(0) if chip else None, dm.group(0) if dm else None)))
ok("## v12.108" in doc, "E1c and this release has an entry")

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
