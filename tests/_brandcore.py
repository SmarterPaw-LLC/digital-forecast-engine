#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""The v12.76 BRANDS registry and its helpers, lifted ONCE for every suite.

/!\ TEN SUITES WENT RED ON v12.76 AND EVERY ONE WAS RIGHT TO. Each drives a
function that used to decide a brand's chip, label or option list inline and
now calls `brandChipClass` / `brandAbbr` / `brandNames` / `brandOptionsHtml`.
A lifted function whose new callee is not in the harness throws at RUNTIME and
passes `node --check` - RULES.md #24 exactly - so the harnesses had to grow
the registry.

/!\ AND THEY GROW IT FROM HERE, NOT EACH FROM ITS OWN COPY. Ten pasted copies
of the same lift is the divergence this release exists to remove, reproduced
inside the tests that guard it (hard rule #1). One module, read by all ten:

    from _brandcore import BRAND_JS
    HARNESS = BRAND_JS + HARNESS
"""
import io, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_src = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
_js = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", _src), key=len)


def _fn(name):
    i = _js.index("function " + name + "(")
    return _js[i:_js.index("\n}", i) + 2]


def _const_line(name):
    return [l for l in _js.split("\n") if l.startswith("const " + name + " ")][0]


def _block(name, close):
    i = _js.index("const " + name + " = ")
    return _js[i:_js.index("\n" + close, i) + len(close) + 1]


# /!\ esc2 IS GUARDED, NOT DECLARED. Several of these harnesses define their
# own, and a second `const esc2` would be a SyntaxError in the file that
# already has one - which would turn a fixed suite into a broken one.
_ESC2 = (
    "if (typeof esc2 === 'undefined') { globalThis.esc2 = v => String(v == null ? '' : v)"
    ".replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')"
    ".replace(/\"/g,'&quot;'); }"
)

BRAND_JS = "\n".join([
    _ESC2,
    _block("BRANDS", "];"),
    _const_line("BRAND_BY_NAME"),
    _fn("brandOf"),
    _fn("brandNames"),
    _fn("brandChipClass"),
    _fn("brandHex"),
    _fn("brandKey"),
    _fn("brandAbbr"),
    _fn("brandChip"),
    _fn("brandOptionsHtml"),
    _const_line("BRAND_NAME_SET"),
]) + "\n\n"
