#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.89 - the missing-detail list holds work that can still be done.

- **Jason, 2026-12-07:** *"i think we need to clean out the shipments from
  2023 here so they don't clog up the helper"*

Measured on the live database the same day: the ten US rows in his screenshot
now carry detail - that list was real work and he did it. What is left is the
seven CA 2023 Closed rows, 1,717 units, which can never be done because
Amazon stops serving a closed shipment's per-shipment .tsv.

So this is a DISMISSAL, not a delete. Nothing leaves fba_shipment_summaries.
The guarantee the whole release turns on is section B4: **the units figure is
over every row at every dismissal state**, because dismissing a shipment does
not give its units item detail. A number that shrank when one was dismissed
would be reporting the judgement as the data (RULES.md #11).
"""
import io, os, re, sys, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I drops it
from _brandcore import BRAND_JS

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

passed = failed = 0
BUDGET = 110


def ok(cond, label, extra=None):
    global passed, failed
    if cond:
        passed += 1; print("  ok    %s" % label)
    else:
        failed += 1
        print("  FAIL  %s%s" % (label, ("  got: %s" % extra) if extra is not None else ""))


def eq(label, got, want):
    ok(got == want, label, None if got == want else "%s want %s" % (ascii(got), ascii(want)))


def nocomment(t):
    t = re.sub(r"/\*[\s\S]*?\*/", "", t)
    return re.sub(r"^\s*//.*$", "", t, flags=re.M)


def fn_flat(name):
    i = js.index("function " + name + "(")
    if js[max(0, i - 6):i] == "async ":
        i -= 6
    return js[i:js.index("\n}", i) + 2]


def run_node(path, body):
    # /!\ THE v12.76 REGISTRY, LIFTED ONCE. shipBrandCell calls brandChipClass,
    # which passes `node --check` and throws at runtime (RULES.md #24).
    io.open(path, "w", encoding="utf-8", newline="\n").write(BRAND_JS + body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-2500:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


def vis(html):
    """What the operator reads, entities decoded, tags gone."""
    t = re.sub(r"<[^>]+>", " ", html)
    for a, b in [("&#128229;", "\U0001f4e5"), ("&#10003;", "✓"), ("&#183;", "·"),
                 ("&#9652;", "▴"), ("&#9662;", "▾"), ("&#8212;", "—"),
                 ("&#8595;", "↓"), ("&#8634;", "↺"), ("&#10005;", "✕"),
                 ("&#8594;", "→"), ("&amp;", "&")]:
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()


print("\n" + "=" * 70)
print("  v12.89  a worklist holds work that can still be done")
print("=" * 70)

# ===========================================================================
print("\nA. the store - app_settings, so there is nothing to run")
# ===========================================================================
eq("A1  one key, spelled twice: the read and the write",
   js.count("'fba_detail_dismissed'"), 2)
eq("A2  /!\\ ONE WRITER of it",
   len(re.findall(r"key:\s*'fba_detail_dismissed'", js)), 1)
ok("fba_detail_dismissed" in nocomment(fn_flat("fbaDetailDismFetch"))
   and "fba_detail_dismissed" in nocomment(fn_flat("fbaDetailDismSave")),
   "A3  the reader and the writer name the same key")
ok(".eq('key', 'fba_detail_dismissed')" in fn_flat("fbaDetailDismFetch"),
   "A4  /!\\ and the read ASKS FOR THE KEY IT READS - v12.79 shipped a "
   "migration whose query never requested its key")

F = nocomment(fn_flat("fbaDetailDismFetch"))
ok("Array.isArray(v)" in F,
   "A5  /!\\ a saved value that is not an array is refused, not spread")
ok("typeof x === 'string'" in F,
   "A6  ...and a non-string entry is dropped, so it cannot shadow a shipment id")
ok("new Set([])" in F.replace(" ", "") or "new Set(Array.isArray" in F.replace("\n", ""),
   "A7  absent reads as an EMPTY set, never undefined (v11.16)")
ok("_fbaDetailDism.ids = new Set();" in F and "_fbaDetailDism.err" in F,
   "A8  /!\\ A FAILED READ IS EMPTY, NOT STALE - an older set must not keep "
   "deciding what counts as work, and it says so")

D = nocomment(fn_flat("fbaDetailDismissed"))
ok("instanceof Set" in D,
   "A9  the reader answers with a Set whatever the store holds")

# /!\ NOTHING IN THIS RELEASE TOUCHES THE SHIPMENT'S OWN ROW. The dismissal
# is an operator judgement about a worklist, and the row is upserted wholesale
# by every list-CSV upload.
ok("detail_dismissed" not in js.replace("fba_detail_dismissed", ""),
   "A10 /!\\ NO COLUMN ON fba_shipment_summaries - zero schema changes")
mig = [f for f in os.listdir(ROOT) if f.startswith("supabase_v12_89")]
eq("A11 ...and no migration file to go with it", len(mig), 0)

# ===========================================================================
print("\nB. the real renderer, driven")
# ===========================================================================
HARNESS = (fn_flat("fbaDetailGapHtml") + "\n" + fn_flat("fbaDetailGapTip") + "\n"
           + fn_flat("fbaDetailDismissed") + "\n"
           + fn_flat("shipGroupBrand") + "\n" + fn_flat("shipBrandCell") + r"""
const allProducts = [];
function esc2(x) { return String(x == null ? '' : x)
  .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
const _fbaDetailGap = {};
const _fbaDetailGapOpen = { dz: true, shut: false };
const _fbaDetailDism = { ids: null, err: null };
const document = { getElementById: () => null };

// The seven, read off the live database 2026-12-07 - CA, Closed, 2023.
const LIVE = [
  { shipment_id:'FBA179Z6SM14', shipment_name:'FBA STA (07/31/2023)-YHM1', region:'CA',
    brand:null, status:'Closed', units_expected:149, units_located:149, sku_count:4, created_on:'2023-07-31' },
  { shipment_id:'FBA1786R71JD', shipment_name:'FBA STA (06/21/2023)-YYZ4', region:'CA',
    brand:null, status:'Closed', units_expected:168, units_located:168, sku_count:2, created_on:'2023-06-21' },
  { shipment_id:'FBA174L6CT45', shipment_name:'FBA STA (04/26/2023)-YYZ4', region:'CA',
    brand:null, status:'Closed', units_expected:100, units_located:99,  sku_count:2, created_on:'2023-04-26' },
  { shipment_id:'FBA173CRYC0V', shipment_name:'FBA STA (04/05/2023)-YYZ4', region:'CA',
    brand:null, status:'Closed', units_expected:260, units_located:260, sku_count:4, created_on:'2023-04-05' },
  { shipment_id:'FBA173082ZD8', shipment_name:'FBA STA (03/29/2023)-YYC1', region:'CA',
    brand:null, status:'Closed', units_expected:244, units_located:244, sku_count:6, created_on:'2023-03-29' },
  { shipment_id:'FBA1713ZZTC3', shipment_name:'FBA STA (02/20/2023)-YVR4', region:'CA',
    brand:null, status:'Closed', units_expected:396, units_located:396, sku_count:2, created_on:'2023-02-20' },
  { shipment_id:'FBA170ZZSJKJ', shipment_name:'FBA STA (02/14/2023)-YOW3', region:'CA',
    brand:null, status:'Closed', units_expected:400, units_located:402, sku_count:15, created_on:'2023-02-14' },
];
// one of the ten he actually pulled this week, as a live row
const FRESH = { shipment_id:'FBA1B02FGL5X', shipment_name:'FBA (12/07/2026)-MDW2', region:'US',
  brand:'Meowijuana', status:'Working', units_expected:1486, units_located:0, sku_count:15,
  created_on:'2026-12-07' };

const res  = (rows) => ({ rows: rows, err: null });
const dism = (ids) => { _fbaDetailDism.ids = new Set(ids); };
const H = (rows, dz) => fbaDetailGapHtml(res(rows), dz || 'dz');

const out = {};
dism([]);
out.noneOpen   = H(LIVE);
out.noneShut   = H(LIVE, 'shut');
out.empty      = fbaDetailGapHtml({ rows: [], err: null }, 'dz');
out.err        = fbaDetailGapHtml({ rows: [], err: 'permission denied' }, 'dz');
out.oneRow     = H([LIVE[0]]);
out.oneRowShut = H([LIVE[0]], 'shut');

dism(['FBA170ZZSJKJ']);
out.oneDismissed     = H(LIVE);
out.oneDismissedShut = H(LIVE, 'shut');

dism(LIVE.map(r => r.shipment_id));
out.allDismissed     = H(LIVE);
out.allDismissedShut = H(LIVE, 'shut');
out.mixed            = H([FRESH].concat(LIVE));
out.mixedShut        = H([FRESH].concat(LIVE), 'shut');

// a dismissed id that is not in the list must change nothing
dism(['FBA-NOT-HERE']);
out.ghost = H(LIVE);

// a failed READ shows every row as work and says so
dism([]); _fbaDetailDism.err = 'JWT expired';
out.readFailed = H(LIVE);
_fbaDetailDism.err = null;

console.log(JSON.stringify(out));
""")
B = run_node(os.path.join(SP, "_v1289_b.js"), HARNESS)

eq("B1  nothing dismissed: the head is what v12.88 drew",
   vis(B["noneShut"]), "\U0001f4e5 7 shipments need detail ▾")
eq("B2  one dismissed: the head names both",
   vis(B["oneDismissed"]).split(" Shipment ID")[0],
   "\U0001f4e5 6 shipments need detail · 1 dismissed ▴")
eq("B3  /!\\ all dismissed is NOT the `every shipment has detail` tick - those "
   "units still have no detail (v10.19)",
   vis(B["allDismissedShut"]),
   "✓ nothing left to pull · 7 dismissed ▾")

# -- B4 is the guarantee -----------------------------------------------------
units = lambda h: (re.search(r"([\d,]+) units with no item detail", vis(h)) or [None, None])[1]
eq("B4  /!\\ THE UNITS FIGURE IS OVER ALL ROWS WITH NONE DISMISSED",
   units(B["noneOpen"]), "1,717")
eq("B4a /!\\ ...UNCHANGED WITH ONE DISMISSED",
   units(B["oneDismissed"]), "1,717")
eq("B4b /!\\ ...AND UNCHANGED WITH ALL SEVEN DISMISSED. Dismissing a shipment "
   "does not give its units item detail (RULES.md #11)",
   units(B["allDismissed"]), "1,717")
eq("B4c and a live row adds to it", units(B["mixed"]), "3,203")

# -- the list itself ---------------------------------------------------------
m = vis(B["mixed"])
ok(m.index("FBA1B02FGL5X") < m.index("FBA179Z6SM14"),
   "B5  a dismissed row sorts BELOW a live one")
ok("FBA179Z6SM14" in m,
   "B5a /!\\ ...and stays VISIBLE - a row you cannot see is one you cannot "
   "put back")
eq("B5b every dismissed row is dimmed, and only those",
   B["mixed"].count('<tr style="opacity:.5">'), 7)
eq("B6  the bulk link names the LIVE count",
   (re.search(r"dismiss all (\d+)", vis(B["noneOpen"])) or [None, None])[1], "7")
eq("B6a ...and follows it down",
   (re.search(r"dismiss all (\d+)", vis(B["oneDismissed"])) or [None, None])[1], "6")
ok("dismiss all" not in vis(B["mixed"]),
   "B6b /!\\ and is NOT offered for a single live row - a bulk control for one "
   "row is a second way to do what the row's own action does")
ok("dismiss all" not in vis(B["allDismissed"]),
   "B6c nor when nothing is listed as work")
ok("dismiss all" not in vis(B["oneRow"]),
   "B6d nor on a one-row list")

eq("B7  /!\\ the empty list is BYTE-IDENTICAL to v12.88",
   vis(B["empty"]), "✓ every shipment has detail")
eq("B8  and the unreadable-gap path is untouched",
   vis(B["err"]), "detail coverage not checked")

eq("B9  a live row offers the dismiss",
   B["noneOpen"].count("fbaDetailDismSet('FBA179Z6SM14',true)"), 1)
eq("B9a a dismissed row offers the restore, and not the dismiss",
   (B["allDismissed"].count("fbaDetailDismSet('FBA179Z6SM14',false)"),
    B["allDismissed"].count("fbaDetailDismSet('FBA179Z6SM14',true)")), (1, 0))
eq("B9b every row carries exactly one action",
   len(re.findall(r"fbaDetailDismSet\('[A-Z0-9-]+',(?:true|false)\)", B["mixed"])), 8)

rows = re.findall(r"<tr[^>]*>(.*?)</tr>", B["noneOpen"], re.S)
eq("B10 the header and the body agree on the column count",
   (rows[0].count("<th"), rows[1].count("<td")), (8, 8))

ok("dismissals not read" in vis(B["readFailed"]),
   "B11 /!\\ a failed dismissal READ says so rather than passing as `none "
   "dismissed`")
eq("B11a ...and every row comes back as work, which is the recoverable "
   "direction",
   vis(B["readFailed"]).split(" Shipment ID")[0],
   "\U0001f4e5 7 shipments need detail ▴")

eq("B12 the singular reads `needs`",
   vis(B["oneRowShut"]), "\U0001f4e5 1 shipment needs detail ▾")
eq("B13 a dismissed id that is not in the list changes nothing",
   vis(B["ghost"]), vis(B["noneOpen"]))

for key, label in [("noneShut", "nothing dismissed"), ("oneDismissedShut", "one dismissed"),
                   ("allDismissedShut", "all dismissed")]:
    ok(len(vis(B[key])) <= BUDGET,
       "B14 RULES.md #1: the collapsed line stays inside %d chars (%s)" % (BUDGET, label),
       len(vis(B[key])))
foot = re.search(r"[\d,]+ units with no item detail.*$", vis(B["noneOpen"]))
ok(foot and len(foot.group(0)) <= BUDGET,
   "B14a ...and so does the footer", foot and len(foot.group(0)))

# ===========================================================================
print("\nC. the real setter, driven")
# ===========================================================================
CH = (fn_flat("fbaDetailDismissed") + "\n" + fn_flat("fbaDetailDismSet") + "\n"
      + fn_flat("fbaDetailDismAll") + r"""
const _fbaDetailGap = { res: { rows: [
  { shipment_id:'A' }, { shipment_id:'B' }, { shipment_id:'C' }] , err:null } };
const _fbaDetailDism = { ids: new Set(), err: null };
let saves = 0, logs = 0, alerts = [], repaints = 0, confirms = [], answer = true, fail = false;
function fbaDetailGapRepaint() { repaints++; }
async function fbaDetailDismSave() { saves++; if (fail) throw new Error('401 signed out'); }
async function logAudit() { logs++; }
function alert(m) { alerts.push(String(m)); }
function confirm(m) { confirms.push(String(m)); return answer; }
const snap = () => [...fbaDetailDismissed()].sort().join(',');

(async () => {
  const out = {};
  await fbaDetailDismSet('A', true);
  out.one = snap(); out.saves1 = saves; out.logs1 = logs;
  await fbaDetailDismSet('A', false);
  out.back = snap(); out.saves2 = saves;

  // /!\ ONE WRITE PER ACTION, NOT PER ROW
  saves = 0;
  await fbaDetailDismSet(['A','B','C'], true);
  out.bulk = snap(); out.bulkSaves = saves;

  // nothing to write
  saves = 0;
  await fbaDetailDismSet([], true);
  await fbaDetailDismSet(null, true);
  out.noopSaves = saves; out.noopSet = snap();

  // /!\ A REFUSAL PUTS THE SET BACK EXACTLY
  fail = true; alerts = [];
  const before = snap();
  await fbaDetailDismSet('A', false);
  out.afterRefusal = snap(); out.refusalBefore = before;
  out.alert = alerts[0] || null;
  out.optimistic = repaints;   // moved, then put back: two repaints
  fail = false;

  // the audit cannot revert a save that landed
  logs = 0;
  const realLog = logAudit;
  globalThis.logAudit = async () => { logs++; throw new Error('audit table gone'); };
  alerts = [];
  await fbaDetailDismSet('A', false);
  out.afterAuditThrow = snap(); out.auditAlerts = alerts.length;
  globalThis.logAudit = realLog;

  // fbaDetailDismAll dismisses only what is still listed as work
  _fbaDetailDism.ids = new Set(['B']);
  confirms = []; saves = 0; answer = true;
  fbaDetailDismAll();
  await new Promise(r => setTimeout(r, 0));
  out.allSet = snap(); out.allConfirm = confirms[0] || null; out.allSaves = saves;

  // a declined confirm writes nothing
  _fbaDetailDism.ids = new Set(); saves = 0; answer = false; confirms = [];
  fbaDetailDismAll();
  await new Promise(r => setTimeout(r, 0));
  out.declinedSet = snap(); out.declinedSaves = saves; out.declinedAsked = confirms.length;

  // nothing live: it refuses without asking
  _fbaDetailDism.ids = new Set(['A','B','C']); confirms = []; saves = 0; answer = true;
  fbaDetailDismAll();
  await new Promise(r => setTimeout(r, 0));
  out.noLiveAsked = confirms.length; out.noLiveSaves = saves;

  console.log(JSON.stringify(out));
})();
""")
C = run_node(os.path.join(SP, "_v1289_c.js"), CH)

eq("C1  dismissing one row writes once", (C["one"], C["saves1"]), ("A", 1))
eq("C1a ...and logs it once", C["logs1"], 1)
eq("C2  restoring it returns the set to where it started", C["back"], "")
eq("C3  /!\\ THREE ROWS ARE ONE WRITE, NOT THREE",
   (C["bulk"], C["bulkSaves"]), ("A,B,C", 1))
eq("C4  an empty or missing id list writes nothing",
   (C["noopSaves"], C["noopSet"]), (0, "A,B,C"))
eq("C5  /!\\ A REFUSED SAVE PUTS THE SET BACK EXACTLY (v10.19)",
   C["afterRefusal"], C["refusalBefore"])
ok((C["alert"] or "").startswith("Could not save the dismissal:"),
   "C5a ...and reports itself BY NAME rather than passing as saved", C["alert"])
ok(C["optimistic"] >= 2,
   "C5b the set moves first and is repainted back, so the row never sits "
   "showing a state that did not land", C["optimistic"])
eq("C6  /!\\ A FAILING AUDIT CANNOT REVERT A SAVE THAT LANDED - logging is "
   "not what decides whether the dismissal happened",
   (C["afterAuditThrow"], C["auditAlerts"]), ("B,C", 0))
eq("C7  `dismiss all` takes the LIVE rows only, in one write",
   (C["allSet"], C["allSaves"]), ("A,B,C", 1))
ok("Dismiss all 2 listed shipments?" in (C["allConfirm"] or ""),
   "C7a ...and the confirm names the count the operator can see",
   C["allConfirm"])
for word in ["stay in the list and the CSV", "Put any of them back",
             "Shared with everyone signed in"]:
    ok(word in (C["allConfirm"] or ""),
       "C7b the confirm says it is reversible and shared: %r" % word)
eq("C8  a declined confirm writes nothing",
   (C["declinedSet"], C["declinedSaves"], C["declinedAsked"]), ("", 0, 1))
eq("C9  with nothing live it refuses without even asking",
   (C["noLiveAsked"], C["noLiveSaves"]), (0, 0))

# ===========================================================================
print("\nD. the export")
# ===========================================================================
CSV = nocomment(fn_flat("downloadFbaDetailGapCSV"))
ok("'Dismissed'" in CSV,
   "D1  /!\\ the new fact rides in the file (RULES.md #12)")
ok("res.rows.map" in CSV and "live" not in CSV,
   "D2  /!\\ EVERY ROW IS EXPORTED, dismissed included - a file that dropped "
   "them would disagree with the list it was written from")
ok("'yes' : 'no'" in CSV,
   "D3  ...and says which, as yes/no rather than a blank (RULES.md #11)")
ok(CSV.index("'Dismissed'") < CSV.index("res.rows.map"),
   "D4  the column is declared in the header before the body is built")
eq("D5  the header and the row still have the same width",
   len(re.findall(r"'[A-Za-z_]+'", CSV[CSV.index("const head"):CSV.index("const body")])),
   len([x for x in re.findall(r"r\.[a-z_]+", CSV[CSV.index("const body"):])]) )
ok("csvEsc" in CSV and "promptCsvName" in CSV,
   "D6  still downloadFeeSettleCSV's own shape, not a tenth way to write a file")

# ===========================================================================
print("\nE. the upload line and the block agree (rule 3a)")
# ===========================================================================
P = nocomment(fn_flat("parseFbaShipmentSummary"))
ok("gapLive" in P and "missingDetailCount = gapLive.length" in P,
   "E1  /!\\ THE UPLOAD COUNT IS THE WORKLIST, NOT EVERY ROW")
ok("missingDetailIds = gapLive.map" in P,
   "E1a ...and so is the list of which ones")
ok("gapDism" in P and "fbaDetailDismissed()" in P,
   "E2  it reads the same dismissal set the block does")
ok("dismissedCount" in P,
   "E3  and carries the dismissed count out with the result")
U = nocomment(js[js.index("const missingLbl ="):js.index("const missingLbl =") + 2600])
ok("result.dismissedCount > 0" in U,
   "E4  /!\\ THE CLEAN-STATE TOOLTIP NAMES THE DISMISSED rather than claiming "
   "every shipment has its detail - a tick it no longer earns (v10.19)")
ok("need detail" in U and "need detail" in vis(B["noneShut"]),
   "E5  /!\\ ONE LABEL ON BOTH SURFACES. Left counting every row the toast "
   "would have read `7 need detail` while the block below it read "
   "`nothing left to pull` - the v12.51 defect, reintroduced")
ok("dismissedCount" in js[js.index("return { rows: rows.length, unitsExpected"):
                          js.index("return { rows: rows.length, unitsExpected") + 400],
   "E6  the result object declares it, so the caller is not reading undefined")

# ===========================================================================
print("\nF. the wiring")
# ===========================================================================
eq("F1  /!\\ ONE SPELLING of `repaint every open card`",
   js.count('[id^="fdg-"]'), 1)
R = nocomment(fn_flat("fbaDetailGapRepaint"))
ok("fbaDetailGapHtml(res" in R and "if (!res) return;" in R,
   "F1a and it refuses to paint before the gap has been read")
G = nocomment(fn_flat("fbaDetailGapSetBrand"))
ok("fbaDetailGapRepaint()" in G,
   "F1b the brand setter goes through it (v12.51's behaviour, one function over)")
ok("rows.splice" not in G and "filter(" not in G,
   "F1c /!\\ and the BRAND setter still drops no row - tagging a brand does "
   "not close a detail gap")

GF = nocomment(fn_flat("fbaDetailGapFetch"))
ok("await fbaDetailDismFetch();" in GF,
   "F2  /!\\ THE DISMISSALS RIDE THE SAME READ. Fetched later, the block "
   "would draw the full list once and then shrink under the operator")
ok(GF.index("await fbaDetailDismFetch();") < GF.index("exec_sql"),
   "F2a ...before the rows, so one paint has both")
ok(GF.index("await fbaDetailDismFetch();") > GF.index("if (!force"),
   "F2b ...and after the cache check, so a cached read stays one call")

for name in ["fbaDetailDismissed", "fbaDetailDismFetch", "fbaDetailDismSave",
             "fbaDetailDismSet", "fbaDetailDismAll", "fbaDetailGapRepaint"]:
    calls = js.count(name + "(") - js.count("function " + name + "(")
    ok(calls >= 1, "F3  %s has a caller (RULES.md #24)" % name, calls)

# /!\ ONE CONCEPT, ONE GLYPH - and they are the COGS alert's, not new ones.
H = fn_flat("fbaDetailGapHtml")
ok("&#10005;" in H and "&#8634;" in H,
   "F4  the dismiss and restore glyphs are declared")
cogs = js[js.index("cogsToggleDismiss('${masterId}'") - 400:
          js.index("cogsToggleDismiss('${masterId}'") + 1200]
ok("✕" in cogs or "&#10005;" in cogs or "✖" in cogs or "✘" in cogs,
   "F4a /!\\ ...and the COGS alert already used a cross for the same action "
   "(hard rule #1: reuse the pattern)")
ok("dismissed" in H and "dismissed" in cogs,
   "F4b one WORD for it too, not `archived` here and `dismissed` there "
   "(rule 3a)")

T = fn_flat("fbaDetailGapTip")
ok("Dismissed shipments are still listed and still exported" in T,
   "F5  the tooltip says what a dismissal does NOT do")
ok("exactly these rows" not in H,
   "F5a /!\\ and the drill-in link no longer claims the FBA Shipments tab "
   "shows exactly these rows, because with a dismissal it does not")

ok("shared with everyone signed in" in H.lower()
   or "Shared with everyone signed in" in fn_flat("fbaDetailDismAll"),
   "F6  the surface says the dismissals are company-wide")

# ===========================================================================
print("\nG. the release names itself")
# ===========================================================================
C_ = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8").read()
chip = re.search(r"(v\d+\.\d+)\s*·\s*(\d{4}-\d{2}-\d{2})", s)
decl = re.search(r"current version \*\*(v\d+\.\d+)\*\*", C_)
ok(chip and decl and chip.group(1) == decl.group(1),
   "G1  the chip and CLAUDE.md's header agree",
   "%s / %s" % (chip and chip.group(1), decl and decl.group(1)))
eq("G2  one chip in the file", len(re.findall(r">v\d+\.\d+ · [\d-]+<", s)), 1)
ok("## v12.89 -" in C_, "G3  the release has an entry")
ok("THE 7 ARE NOT DISMISSED YET" in C_ and "NOTHING WAS DELETED" in C_,
   "G4  /!\\ and the entry says the click is Jason's and that nothing was "
   "deleted - a Still-open line is how he is told")

print("\n" + "=" * 70)
print("  v12.89  %d passed, %d failed" % (passed, failed))
print("=" * 70)
sys.exit(1 if failed else 0)
