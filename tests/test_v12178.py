#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.178 - a parent ASIN can be marked before it is a product.

Jason, 2026-12-28, on an ASIN the Sales & Traffic uploader stored unlinked:
"i believe it is a parent ASIN but since the uploader doesn't create it, i
can't mark it as so"

Section B LIFTS THE SHIPPED renderer and the shipped id minter and RUNS them
in node (RULES.md #24) rather than re-spelling what they should do - a
stand-in would pass every assertion while the real one rendered the wrong
button.

/!\ EVERY PROBE VALUE IS SYNTHETIC. This repo is served publicly (RULES.md
#16), so no real ASIN, product title or row count appears in this file.
"""
import io, os, re, json, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = io.open(os.path.join(ROOT, 'index.html'), encoding='utf-8', errors='replace').read()

_p, _f = [0], []


def ok(cond, label):
    if cond:
        _p[0] += 1
    else:
        _f.append(label)


def body_of(name):
    """The source of one function, brace-balanced from its declaration."""
    m = re.search(r'\n(?:async\s+)?function\s+' + re.escape(name) + r'\s*\(', SRC)
    assert m, 'no such function: ' + name
    i = SRC.index('{', m.end() - 1)
    d, j = 0, i
    while j < len(SRC):
        if SRC[j] == '{':
            d += 1
        elif SRC[j] == '}':
            d -= 1
            if d == 0:
                return SRC[i:j + 1]
        j += 1
    raise AssertionError('unbalanced: ' + name)


# ══ A. the fixes are in the file ════════════════════════════════════════
SQL = body_of('parentAsinCandidateSql')

ok('left join products' in SQL, 'A1 the detector LEFT JOINs products')
ok('join products p on p.asin = par.a' in SQL and
   'from products p join par' not in SQL, 'A1b the inner join is gone')
ok(re.search(r'where\s+coalesce\(own\.units,\s*0\)\s*=\s*0', SQL),
   'A2 the units rail the comment has always promised is in the SQL')
ok('coalesce(p.title, own.title)' in SQL,
   'A3 a candidate with no product row still gets a title, off the feed')
ok('(p.master_id is null) desc' in SQL,
   'A4 the rows that need an action sort first')
ok('count(distinct asin) as children' in SQL,
   'A5 children are counted in the CTE, not by a correlated subquery')

ROWS = body_of('parentAsinRowsHtml')
ok('parentAsinCreate(' in ROWS, 'A6 the unlinked row offers the create')
ok('no product row' in ROWS, 'A6b and says it has none')
ok(re.search(r"const nolink = rows\.filter\(r => !r\.master_id\)\.length", ROWS),
   'A7 the three states are counted apart')
ok("'detected, not flagged'" in ROWS or 'detected, not flagged' in ROWS,
   'A7b the old two states are still named')

# /!\ THE TITLE IS PASSED, NEVER SCRAPED BACK OFF THE DOM.
ok(re.search(r"parentAsinCreate\('\$\{esc2\(r\.asin \|\| ''\)\}', '\$\{esc2\(r\.title \|\| ''\)\}'\)", ROWS),
   'A8 the renderer hands the writer both values')
CREATE = body_of('parentAsinCreate')
ok('querySelector' not in CREATE and 'getElementById' not in CREATE,
   'A8b and the writer reads no DOM to find them again')

# ══ B. the create's own guarantees ══════════════════════════════════════
ok(re.search(r'is_parent_asin:\s*true', CREATE) and
   re.search(r'active:\s*false', CREATE), 'B1 flagged and inactive')
_ins = CREATE.index('.insert(')
ok('is_parent_asin: true' in CREATE[_ins:_ins + 400],
   'B1b /!\\ IN THE FIRST WRITE, not a second one that can fail')
ok(CREATE.count('.insert(') == 1, 'B2 one insert')
ok(".select('master_id').eq('asin'" in CREATE,
   'B3 the duplicate is re-asked at the moment of writing, not read off the cache')
ok(CREATE.index(".select('master_id').eq('asin'") < _ins,
   'B3b and asked BEFORE the insert')
ok('did not come back flagged' in CREATE,
   'B4 the row is read back - a 204 is not a save (v12.60)')
ok("logAudit('product.create_parent_asin'" in CREATE, 'B5 it is audited')
ok('prodNextMasterId()' in CREATE, 'B6 it mints through the one minter')

# ══ C. one id minter, and the bulk importers left alone ═════════════════
ok(len(re.findall(r'\nfunction prodNextMasterId\s*\(', SRC)) == 1,
   'C1 one declaration')
ok('generateNextId' not in SRC, 'C2 saveProduct\'s own closure is gone')
ok(len(re.findall(r'\bprodNextMasterId\(\)', SRC)) == 3,
   'C3 the declaration plus exactly two callers')
MINT = body_of('prodNextMasterId')
ok('SP-TEMP-' in MINT, 'C4 a TEMP id is never the max')
# /!\ THE THREE BULK IMPORTERS ARE A DIFFERENT SHAPE and must NOT be folded in:
# each walks a batch and needs a running counter.
ok(len(re.findall(r'\+\+maxId|maxId \+ productRows\.length', SRC)) == 3,
   'C5 the three batch counters are untouched')
ok('a RUNNING counter' in SRC, 'C5b and the file says why they stay')

# ══ D. DRIVEN - the shipped renderer and minter, run in node ════════════
HARNESS = r'''
const esc2 = s => String(s == null ? '' : s)
  .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
function prodIsParent(p) { return !!(p && p.is_parent_asin); }
let allProducts = [];
__ROWS__
__MINT__
const out = {};

const rows = [
  { master_id: null,      asin: 'B0EXAMPLE1', title: 'Feed Title One', active: null,  is_parent_asin: null,  children: 6 },
  { master_id: 'SP-9001', asin: 'B0EXAMPLE2', title: 'Flagged One',    active: false, is_parent_asin: true,  children: 4 },
  { master_id: 'SP-9002', asin: 'B0EXAMPLE3', title: 'Unflagged One',  active: true,  is_parent_asin: false, children: 2 },
];
const h = parentAsinRowsHtml(rows);
out.head = (h.match(/>([^<]*flagged[^<]*)</) || [])[1] || '';
out.createBtns = (h.match(/parentAsinCreate\(/g) || []).length;
out.toggleBtns = (h.match(/parentAsinToggle\(/g) || []).length;
out.noProductRow = (h.match(/>no product row</g) || []).length;
out.noProductRowTip = /title="[^"]*no product row[^"]*"/.test(h);
out.createArgs = (h.match(/parentAsinCreate\('([^']*)', '([^']*)'\)/) || []).slice(1);
out.feedTitleShown = h.includes('Feed Title One');

// a candidate with no title at all still renders
const h2 = parentAsinRowsHtml([{ master_id: null, asin: 'B0EXAMPLE4', title: null, children: 3 }]);
out.noTitleOk = h2.includes('B0EXAMPLE4') && h2.includes('parentAsinCreate');
out.noTitleHead = (h2.match(/>([^<]*flagged[^<]*)</) || [])[1] || '';

// the empty state is unchanged
out.empty = parentAsinRowsHtml([]).includes('No parent ASINs flagged');

// and a list with nothing unlinked reads exactly as it did before
const h3 = parentAsinRowsHtml([{ master_id: 'SP-9001', asin: 'B0EXAMPLE2', title: 'X', is_parent_asin: true, children: 2 }]);
out.legacyHead = (h3.match(/>([^<]*flagged[^<]*)</) || [])[1] || '';

// the minter
allProducts = [{ master_id: 'SP-0687' }, { master_id: 'SP-TEMP-B0EXAMPLE9' }, { master_id: 'KK207' }];
out.mint = prodNextMasterId();
allProducts = [];
out.mintEmpty = prodNextMasterId();
console.log(JSON.stringify(out));
'''

js = (HARNESS.replace('__ROWS__', 'function parentAsinRowsHtml(rows) ' + ROWS)
             .replace('__MINT__', 'function prodNextMasterId() ' + MINT))
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as fh:
    fh.write(js)
    tmp = fh.name
try:
    r = subprocess.run(['node', tmp], capture_output=True, text=True,
                       encoding='utf-8', timeout=60)
    D = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {}
    if r.returncode != 0:
        _f.append('D0 node failed: ' + (r.stderr or '')[:300])
finally:
    os.unlink(tmp)

if D:
    ok(D['head'] == '1 flagged \u00b7 1 detected, not flagged \u00b7 1 with no product row',
       'D1 the head names all three states, got: ' + D['head'])
    ok(D['createBtns'] == 1, 'D2 one create button')
    ok(D['toggleBtns'] == 2, 'D2b and the two linked rows keep their toggle')
    ok(D['noProductRow'] == 1, 'D3 the unlinked row says it has no product row')
    ok(D['noProductRowTip'], 'D3b and the cell carries its reason on hover')
    ok(D['createArgs'] == ['B0EXAMPLE1', 'Feed Title One'],
       'D4 the create is handed the ASIN and the feed title')
    ok(D['feedTitleShown'], 'D4b and the feed title renders')
    ok(D['noTitleOk'], 'D5 a candidate with no title at all is still actionable')
    ok(D['noTitleHead'] == '0 flagged \u00b7 0 detected, not flagged \u00b7 1 with no product row',
       'D5b and counts as one, got: ' + D['noTitleHead'])
    ok(D['empty'], 'D6 the empty state is unchanged')
    # /!\ A LIST WITH NOTHING UNLINKED MUST READ AS IT DID BEFORE v12.178.
    ok(D['legacyHead'] == '1 flagged \u00b7 0 detected, not flagged',
       'D7 no third clause when nothing is unlinked, got: ' + D['legacyHead'])
    ok(D['mint'] == 'SP-0688', 'D8 the minter skips TEMP and non-SP ids, got: ' + str(D.get('mint')))
    ok(D['mintEmpty'] == 'SP-0001', 'D8b and an empty catalog starts at 0001')

# ══ E. the live chip is not pinned to this release ══════════════════════
ok(len(re.findall(r'>v12\.\d+ \u00b7 20\d\d-\d\d-\d\d<', SRC)) == 1,
   'E1 exactly one version chip')

print('%d passed, %d failed' % (_p[0], len(_f)))
for x in _f:
    print('  FAIL ' + x)
raise SystemExit(1 if _f else 0)
