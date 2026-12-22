#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.176 - the SP Campaign Snapshot reads the country, the currency and the budget.

Jason, 2026-12-22, after loading eleven months by hand: "i have to manually
upload each one so please don't make me do this again."

A  the six matchers and helpers are in, the old spellings are gone
B  census - one num(), one pct(), one region resolver
C  DRIVEN - num() and pct() over the shapes a real export carries
D  DRIVEN - the country map, including the fallback
E  the delete follows the rows, not the operator's pick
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
print('A  the fixes are in')
# ════════════════════════════════════════════════════════════════════════
# /!\ THE CONVERTED COLUMN WINS. Amazon writes the marketplace's own currency
# in the bare column and USD in the `(converted)` one, so a table built off
# the bare column holds two currencies under one heading.
ok("ci('total cost (converted)', 'spend', 'cost', 'total cost', 'total spend')" in SRC,
   'A1 spend prefers converted')
ok("ci('sales (converted)', 'sales'" in SRC, 'A1b sales prefers converted')
ok("ci('cpc (converted)', 'cpc'" in SRC, 'A1c cpc prefers converted')

# /!\ AND `ci` IS AN EXACT MATCHER, which is why 'daily budget' never found a
# column called `Campaign budget amount` - the budget landed null on all
# 3,069 rows of the eleven months loaded by hand.
ok("ci('campaign budget amount (converted)', 'campaign budget amount'," in SRC,
   'A2 budget matches the real header')
ok("country:     ci('campaign country', 'country', 'marketplace')" in SRC,
   'A3 the country column is read')

# The row takes its region from the file.
ok(re.search(r"region:\s+amzCountryRegion\(col\.country >= 0 \? cells\[col\.country\] : null, region\)", SRC),
   'A4 row region from the file')
# /!\ SCOPED TO THIS PARSER. Other uploaders legitimately write `region,`
# shorthand because their files carry one marketplace each; counting the
# string file-wide would go red on correct code.
SPFN = SRC[SRC.index('async function parseAmazonSpCampaign('):]
SPFN = SPFN[:SPFN.index('\nfunction ', 100)]
eq(len(re.findall(r'^\s+region,\s*$', SPFN, re.M)), 0, 'A4b the blanket region is gone')

# The rates are percents.
ok("ctr_pct:                    col.ctr >= 0 ? pct(cells[col.ctr]) : null," in SRC, 'A5 ctr via pct()')
ok("acos_pct:                   col.acos >= 0 ? pct(cells[col.acos]) : null," in SRC, 'A5b acos via pct()')

# /!\ NOT PINNED TO THIS RELEASE'S OWN NUMBER - the chip bumps on every
# release. test_v1274 I8b holds the chip and CLAUDE.md to the SAME one.
ok(len(re.findall(r'>v12\.\d+ \u00b7 20\d\d-\d\d-\d\d<', SRC)) == 1, 'A6 one version chip')


# ════════════════════════════════════════════════════════════════════════
print('B  census')
# ════════════════════════════════════════════════════════════════════════
eq(len(re.findall(r'const AMZ_COUNTRY_REGION = \{', SRC)), 1, 'B1 one country map')
eq(len(re.findall(r'function amzCountryRegion\(', SRC)), 1, 'B1b one resolver')
# /!\ THE MAP IS DECLARED AT MODULE SCOPE, above the parser that reads it -
# a const inside the function would be rebuilt per upload and a const below
# its caller is RULES.md #24 waiting to happen.
ok(SRC.index('const AMZ_COUNTRY_REGION = {') < SRC.index('async function parseAmazonSpCampaign('),
   'B1c map declared before its reader')

# pct() lives beside num() and is used only where a rate is read.
eq(len(re.findall(r'  const pct = v => \{', SRC)), 1, 'B2 one pct()')
eq(len(re.findall(r'\.replace\(/\^\\s\*\[A-Za-z\]\{1,3\}', SRC)), 1, 'B2b one currency-prefix strip')

# /!\ AND THE SUPPRESSED BUCKET IS STILL A NULL. Amazon writes `<5%` where it
# will not state a share; reading it as 5 would be a number nobody measured.
ok('`<5%` STAYS A NULL' in SRC or '<5%` STAYS A NULL' in SRC, 'B3 the <5% rule is written down')


# ════════════════════════════════════════════════════════════════════════
print('C  DRIVEN - num() and pct()')
# ════════════════════════════════════════════════════════════════════════
# /!\ THE SHIPPED HELPERS ARE LIFTED, NEVER RE-SPELLED (RULES.md #24).
body = SRC[SRC.index('async function parseAmazonSpCampaign('):]
NUM = body[body.index('  const num = v => {'):body.index('  const intOrNull =')]

PROBE = NUM + r"""
const out = {
  usd:        num('$1,234.56'),
  cad:        num('CA$2,000.50'),
  mxn:        num('MX$3,000.25'),
  aud:        num('A$99.00'),
  nzd:        num('NZ$10.00'),
  usPrefixed: num('US$5.00'),
  yen:        num('\u00a51,000'),
  plain:      num('50000'),
  zero:       num('0'),
  suppressed: num('<5%'),
  pctSign:    num('12.50%'),
  blank:      num(''),
  dash:       num('-'),
  nul:        num(null),
  pct_frac:   pct('0.7741'),
  pct_ctr:    pct('0.0061'),
  pct_signed: pct('12.50%'),
  pct_supp:   pct('<5%'),
  pct_zero:   pct('0'),
};
console.log(JSON.stringify(out));
"""
fd, path = tempfile.mkstemp(suffix='.js')
os.close(fd)
io.open(path, 'w', encoding='utf-8').write(PROBE)
try:
    R = json.loads(subprocess.check_output(['node', path], stderr=subprocess.STDOUT).decode().strip().splitlines()[-1])
finally:
    os.unlink(path)

eq(R['usd'], 1234.56, 'C1 plain USD')
eq(R['cad'], 2000.50, 'C1b CA$ prefix')
eq(R['mxn'], 3000.25, 'C1c MX$ prefix')
eq(R['aud'], 99.0, 'C1d A$ prefix')
eq(R['nzd'], 10.0, 'C1e NZ$ prefix')
eq(R['usPrefixed'], 5.0, 'C1f US$ prefix')
eq(R['yen'], 1000.0, 'C1g yen symbol')
eq(R['plain'], 50000, 'C2 a bare integer')
eq(R['zero'], 0, 'C2b a real zero survives')
# /!\ A SUPPRESSED SHARE IS NOT A 5.
eq(R['suppressed'], None, 'C3 "<5%" is a null, never 5')
eq(R['pctSign'], 12.50, 'C3b a %-signed value keeps its scale')
eq(R['blank'], None, 'C4 blank')
eq(R['dash'], None, 'C4b dash')
eq(R['nul'], None, 'C4c null')

# pct(): Amazon's fraction becomes a percent; an already-% value is left alone.
eq(R['pct_frac'], 77.41, 'C5 0.7741 -> 77.41')
eq(R['pct_ctr'], 0.61, 'C5b 0.0061 -> 0.61')
eq(R['pct_signed'], 12.50, 'C5c a %-signed value is not scaled twice')
eq(R['pct_supp'], None, 'C5d suppressed stays null')
eq(R['pct_zero'], 0, 'C5e zero stays zero')


# ════════════════════════════════════════════════════════════════════════
print('D  DRIVEN - the country map')
# ════════════════════════════════════════════════════════════════════════
MAP = SRC[SRC.index('const AMZ_COUNTRY_REGION = {'):]
MAP = MAP[:MAP.index('};') + 2]
RES = SRC[SRC.index('function amzCountryRegion('):]
RES = RES[:RES.index('\n}') + 2]

PROBE2 = MAP + '\n' + RES + r"""
console.log(JSON.stringify({
  us:   amzCountryRegion('United States', 'XX'),
  ca:   amzCountryRegion('Canada', 'XX'),
  mx:   amzCountryRegion('Mexico', 'XX'),
  au:   amzCountryRegion('Australia', 'XX'),
  jp:   amzCountryRegion('Japan', 'XX'),
  uk:   amzCountryRegion('United Kingdom', 'XX'),
  case_: amzCountryRegion('  cAnAdA  ', 'XX'),
  unknown: amzCountryRegion('Atlantis', 'XX'),
  blank:   amzCountryRegion('', 'XX'),
  nul:     amzCountryRegion(null, 'XX'),
}));
"""
fd, path = tempfile.mkstemp(suffix='.js')
os.close(fd)
io.open(path, 'w', encoding='utf-8').write(PROBE2)
try:
    M = json.loads(subprocess.check_output(['node', path], stderr=subprocess.STDOUT).decode().strip().splitlines()[-1])
finally:
    os.unlink(path)

# The five this advertiser's own export carries, measured on the files.
eq(M['us'], 'US', 'D1 United States')
eq(M['ca'], 'CA', 'D1b Canada')
eq(M['mx'], 'MX', 'D1c Mexico')
eq(M['au'], 'AU', 'D1d Australia')
eq(M['jp'], 'JP', 'D1e Japan')
eq(M['uk'], 'UK', 'D1f United Kingdom')
eq(M['case_'], 'CA', 'D2 case and padding ignored')
# /!\ AN UNKNOWN COUNTRY FALLS BACK TO THE OPERATOR'S PICK rather than being
# dropped or written as a country code nobody uses - a row filed under the
# wrong region is still visible; a row that vanished is not (RULES.md #11).
eq(M['unknown'], 'XX', 'D3 unknown falls back')
eq(M['blank'], 'XX', 'D3b blank falls back')
eq(M['nul'], 'XX', 'D3c null falls back')


# ════════════════════════════════════════════════════════════════════════
print('E  the delete follows the rows')
# ════════════════════════════════════════════════════════════════════════
ok("const regionsInFile = [...new Set(rows.map(r => r.region).filter(Boolean))];" in SRC,
   'E1 the regions are collected off the rows')
ok("for (const adv of advertisersInFile) for (const rg of regionsInFile) {" in SRC,
   'E2 the delete loops both')
ok(".delete().eq('region', rg).eq('reporting_month', reportingMonth).eq('advertiser_account_name', adv)" in SRC,
   'E3 and deletes per region in the file')
# /!\ THE OLD SINGLE-REGION DELETE IS GONE, not left beside the new one.
eq(SPFN.count(".delete().eq('region', region).eq('reporting_month', reportingMonth)"), 0,
   'E4 the operator-pick delete is gone from THIS parser')
# The caller is told which regions landed, because it asked for one.
ok("return { rows: rows.length, region, regions: regionsInFile, reportingMonth, advertiserAccountName };" in SRC,
   'E5 the result names the regions')



# ════════════════════════════════════════════════════════════════════════
print('F  SP is Sponsored Products')
# ════════════════════════════════════════════════════════════════════════
# /!\ FOUND BY A QUERY RETURNING ZERO ROWS, not by a test. The export's Type
# column reads the ABBREVIATION `SP`, _amzAdProduct matched only the
# spelled-out form, and every row fell through to the slug branch and stored
# the literal `sp` - so the snapshot could not be joined to amazon_ad_spend,
# which spells the same thing out.
for pat in ["if (/^sp$/.test(t.trim()))         return 'sponsored_products';",
            "if (/^sb(v)?$/.test(t.trim()))     return 'sponsored_brands';",
            "if (/^sd$/.test(t.trim()))         return 'sponsored_display';",
            "if (/^stv$/.test(t.trim()))        return 'sponsored_tv';"]:
    ok(pat in SRC, 'F1 ' + pat.split('/')[1])

AP = SRC[SRC.index('function _amzAdProduct('):]
AP = AP[:AP.index('\n}') + 2]
PROBE3 = AP + r"""
console.log(JSON.stringify({
  sp: _amzAdProduct('SP'), sp_lc: _amzAdProduct('sp'), sp_pad: _amzAdProduct('  SP  '),
  sb: _amzAdProduct('SB'), sbv: _amzAdProduct('SBV'),
  sd: _amzAdProduct('SD'), stv: _amzAdProduct('STV'),
  spelled: _amzAdProduct('Sponsored Products'),
  brands:  _amzAdProduct('Sponsored Brands'),
  display: _amzAdProduct('Sponsored Display'),
  blank:   _amzAdProduct(''), nul: _amzAdProduct(null),
  other:   _amzAdProduct('Some New Format'),
}));
"""
fd, path = tempfile.mkstemp(suffix='.js')
os.close(fd)
io.open(path, 'w', encoding='utf-8').write(PROBE3)
try:
    A = json.loads(subprocess.check_output(['node', path], stderr=subprocess.STDOUT).decode().strip().splitlines()[-1])
finally:
    os.unlink(path)

eq(A['sp'], 'sponsored_products', 'F2 SP')
eq(A['sp_lc'], 'sponsored_products', 'F2b lowercase')
eq(A['sp_pad'], 'sponsored_products', 'F2c padded')
eq(A['sb'], 'sponsored_brands', 'F2d SB')
eq(A['sbv'], 'sponsored_brands', 'F2e SBV')
eq(A['sd'], 'sponsored_display', 'F2f SD')
eq(A['stv'], 'sponsored_tv', 'F2g STV')
# /!\ AND THE ABBREVIATIONS DID NOT EAT THE SPELLED-OUT FORMS. An unanchored
# /sp/ would claim `display` and `sponsored brands` both.
eq(A['spelled'], 'sponsored_products', 'F3 spelled-out still works')
eq(A['brands'], 'sponsored_brands', 'F3b brands not claimed by /sp/')
eq(A['display'], 'sponsored_display', 'F3c display not claimed by /sd/')
eq(A['blank'], 'sponsored_products', 'F4 blank defaults')
eq(A['nul'], 'sponsored_products', 'F4b null defaults')
eq(A['other'], 'some_new_format', 'F5 an unknown format still slugs')

print()
print('%d passed, %d failed' % (_p, _f))
sys.exit(1 if _f else 0)
