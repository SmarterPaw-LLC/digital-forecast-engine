#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.177 - AMAZON_CA is AMAZON.CA.

Jason, 2026-12-22, re-pulling October because I said its export was short:
"i told you this export would have us and canada. the uploader require a
region selector, so i had to select us"

The re-pull proved the export was never short. The missing dollars were misfiled in
`amazon_ad_spend`: adsMarketplaceToRegion matched `AMAZON.CA` with a DOT,
Amazon now writes `AMAZON_CA` with an UNDERSCORE, and the underscored spelling
fell past every branch onto `return 'US'`.

A  the separator is normalised, in ONE place
B  DRIVEN - both spellings of every marketplace, and the Country fallback
C  /!\ THE DEFAULT STILL CLAIMS AN UNKNOWN, and that is written down
"""
import io, os, re, subprocess, sys, json, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
SRC = io.open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()

_p, _f = 0, 0


def ok(cond, label, extra=''):
    global _p, _f
    if cond:
        _p += 1
    else:
        _f += 1
        print('  FAIL %s %s' % (label, extra))


def eq(got, want, label):
    ok(got == want, label, '-> got %r want %r' % (got, want))


# ════════════════════════════════════════════════════════════════════════
print('A  one normaliser, not a branch per spelling')
# ════════════════════════════════════════════════════════════════════════
ok(".trim().toUpperCase().replace(/[._-]+/g, '.');" in SRC, 'A1 separator normalised')
# /!\ ONE PLACE. A second branch per marketplace is a second place to forget
# the next time Amazon moves the spelling - which is what this release is.
eq(len(re.findall(r"replace\(/\[\._-\]\+/g, '\.'\)", SRC)), 1, 'A1b exactly one normaliser')
eq(len(re.findall(r'function adsMarketplaceToRegion\(', SRC)), 1, 'A1c one resolver')
# No underscored literal was added beside the dotted one.
eq(len(re.findall(r"'AMAZON_[A-Z_]+'", SRC)), 0, 'A2 no underscored literal added')
eq(SRC.count("if (m === 'AMAZON.CA')        return 'CA';"), 1, 'A2b the dotted literal is the one spelling')

# The two marketplaces this advertiser's own export carries and the mapper did not.
ok("if (m === 'AMAZON.COM.AU')    return 'AU';" in SRC, 'A3 AU')
ok("if (m === 'AMAZON.CO.JP')     return 'JP';" in SRC, 'A3b JP')
ok("if (c === 'australia'     || c === 'au') return 'AU';" in SRC, 'A3c AU by country')
ok("if (c === 'japan'         || c === 'jp') return 'JP';" in SRC, 'A3d JP by country')

eq(len(re.findall(r'>v12\.\d+ \u00b7 20\d\d-\d\d-\d\d<', SRC)), 1,
   'A4 exactly one version chip')


# ════════════════════════════════════════════════════════════════════════
print('B  DRIVEN - both spellings')
# ════════════════════════════════════════════════════════════════════════
# /!\ THE SHIPPED FUNCTION IS LIFTED, NEVER RE-SPELLED (RULES.md #24).
i = SRC.index('function adsMarketplaceToRegion(')
FN = SRC[i:SRC.index('\n}', i) + 2]

CASES = [
    # (marketplace, country, expected, label)
    ('AMAZON.COM',    'United States', 'US',    'B1 dotted US'),
    ('AMAZON_COM',    'United States', 'US',    'B1b underscored US'),
    ('AMAZON.CA',     'Canada',        'CA',    'B2 dotted CA'),
    # /!\ THE ROW THAT STARTED THIS - a whole month of them, filed as US.
    ('AMAZON_CA',     'United States', 'CA',    'B2b underscored CA beats the Country column'),
    ('amazon_ca',     '',              'CA',    'B2c lowercase'),
    ('  AMAZON_CA  ', '',              'CA',    'B2d padded'),
    ('AMAZON.COM.MX', '',              'MX',    'B3 dotted MX'),
    ('AMAZON_COM_MX', '',              'MX',    'B3b underscored MX'),
    ('AMAZON.CO.UK',  '',              'EU/UK', 'B4 dotted UK'),
    ('AMAZON_CO_UK',  '',              'EU/UK', 'B4b underscored UK'),
    ('AMAZON_DE',     '',              'EU/UK', 'B4c underscored DE'),
    ('AMAZON-NL',     '',              'EU/UK', 'B4d hyphenated NL'),
    ('AMAZON_COM_AU', '',              'AU',    'B5 underscored AU'),
    ('AMAZON_CO_JP',  '',              'JP',    'B5b underscored JP'),
    # Country fallback, used only where the marketplace is blank.
    ('',              'Canada',        'CA',    'B6 blank mkt falls back to Country'),
    ('',              'Australia',     'AU',    'B6b AU by country'),
    ('',              'Japan',         'JP',    'B6c JP by country'),
    ('',              'Mexico',        'MX',    'B6d MX by country'),
    ('',              'United States', 'US',    'B6e US by country'),
    ('',              '',              'US',    'B7 nothing at all defaults to US'),
    (None,            None,            'US',    'B7b nulls default to US'),
]

PROBE = FN + '\nconsole.log(JSON.stringify([' + ','.join(
    'adsMarketplaceToRegion(%s, %s)' % (json.dumps(m), json.dumps(c)) for m, c, _e, _l in CASES
) + ']));\n'

fd, path = tempfile.mkstemp(suffix='.js')
os.close(fd)
io.open(path, 'w', encoding='utf-8').write(PROBE)
try:
    GOT = json.loads(subprocess.check_output(['node', path], stderr=subprocess.STDOUT).decode().strip().splitlines()[-1])
finally:
    os.unlink(path)

for (m, c, exp, lbl), got in zip(CASES, GOT):
    eq(got, exp, lbl)


# ════════════════════════════════════════════════════════════════════════
print('C  the default still claims an unknown')
# ════════════════════════════════════════════════════════════════════════
# /!\ AND THAT IS THE TRAP THAT HID THIS FOR A MONTH. A marketplace nobody
# mapped reads as American rather than naming itself (RULES.md #11), so the
# only thing standing between a new Amazon spelling and a silently wrong
# regional total is this assertion and the reconciliation against the
# campaign snapshot. Pinned as it stands, NOT changed - every reader of
# `region` would have to handle a null first, and that is its own release.
ok("return 'US';   // safe default" in SRC, 'C1 the default is still US')
fd, path = tempfile.mkstemp(suffix='.js')
os.close(fd)
io.open(path, 'w', encoding='utf-8').write(
    FN + "\nconsole.log(JSON.stringify(adsMarketplaceToRegion('AMAZON_XX', 'Narnia')));\n")
try:
    UNK = json.loads(subprocess.check_output(['node', path], stderr=subprocess.STDOUT).decode().strip().splitlines()[-1])
finally:
    os.unlink(path)
eq(UNK, 'US', 'C2 an unmapped marketplace reads as US')


print()
print('%d passed, %d failed' % (_p, _f))
sys.exit(1 if _f else 0)
