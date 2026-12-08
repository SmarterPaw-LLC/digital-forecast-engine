#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.115 - a saved report says whether it reached the account.

Jason, 2026-12-08: "i have saved reports on here multiple times, and they
never get saved after the session"

/!\ EVERY FAILURE PATH USED TO READ AS SUCCESS. `if (!user) return;` was a
silent exit, the localStorage write was a bare `catch {}`, and a PostgREST
`.update()` that matches NO row answers 204 with no error.
"""
import io, os, re, sys, json, subprocess

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP   = os.path.dirname(os.path.abspath(__file__))
s    = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8", newline="").read()
js   = max(re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", s), key=len)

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


def run_node(path, body):
    io.open(path, "w", encoding="utf-8", newline="\n").write(body)
    r = subprocess.run(["node", path], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stdout[-2500:]); print(r.stderr[-2500:])
        raise SystemExit("node failed: " + path)
    return json.loads(r.stdout.strip().splitlines()[-1])


print("\n" + "=" * 70)
print("  v12.115  the save says whether it landed")
print("=" * 70)

# ===========================================================================
print("\nA. /!\\ ONE PERSISTER, AND THE SIX COPIES ARE GONE")
# ===========================================================================
eq("A1  one persister", js.count("async function savedViewPersist("), 1)
CALLERS = ["fcPersistSavedViews", "ipPersistSavedViews", "prodPersistSavedViews",
           "salesPersistSavedViews", "pnlGrowthPersistSavedViews", "chewyPersistViews"]
for c in CALLERS:
    body = fn_flat(c)
    ok("savedViewPersist(" in body, "A2  %s routes through it" % c)
    ok("localStorage.setItem" not in body and "from('user_profiles')" not in body,
       "A2b %s keeps no copy of its own" % c)
# /!\ THE WHOLE DEFECT CLASS, AS A COUNT. Six hand-written copies is how they
# drifted into three different bugs (hard rule #1).
eq("A3  /!\\ exactly one writer of user_profiles' saved-view columns",
   sum(js.count("update({ " + col) for col in
       ["forecast_saved_views:", "inventory_saved_views:", "products_saved_views:",
        "sales_saved_views:", "pnl_growth_saved_views:", "chewy_saved_views:"]), 0)
eq("A3b and it addresses the row by the column that exists",
   js.count(".eq('id', currentUserId)"), 0)

# ===========================================================================
print("\nB. /!\\ EVERY FAILURE PATH IS REPORTED")
# ===========================================================================
P = fn_flat("savedViewPersist")
ok("if (!user) return;" not in P, "B1  /!\\ a signed-out save is no longer a silent return")
ok("catch {}" not in P, "B1b and the localStorage write is no longer a bare catch")
ok(".select('user_id')" in P,
   "B2  /!\\ the update asks for its rows back - a PostgREST update that "
   "matches NO row answers 204 with no error")
eq("B3  one spelling of each reason",
   [js.count("const SAVED_VIEW_SIGNED_OUT ="), js.count("const SAVED_VIEW_NO_ROW =")], [1, 1])

HARNESS = r"""
const SAVED_VIEW_SIGNED_OUT = 'not signed in on this browser';
const SAVED_VIEW_NO_ROW = 'no profile row for this account';
let _savedViewSync = {};
let LS_THROW = null, VIEWS = { 'A report': { x: 1 } }, WRITTEN = null;
global.localStorage = {
  setItem(k, v) { if (LS_THROW) throw new Error(LS_THROW); WRITTEN = v; },
};
global.console = { warn() {}, log() {} };
let AUTH = { data: { user: { id: 'U1' } }, error: null };
let UPD = { data: [{ user_id: 'U1' }], error: null };
let SENT = null;
const SB = {
  auth: { getUser: async () => AUTH },
  from: () => ({ update(o) { SENT = o; return {
      eq: () => ({ select: async () => UPD }) }; } }),
};
async function getSB() { return SB; }
const SAVED_VIEW_STORES = [
  { name: 'Units Sold', col: 'sales_saved_views', ls: 'salesSavedViews',
    read: () => VIEWS, write: () => {}, persist: () => {}, repaint: () => {} },
];
"""
B = run_node(os.path.join(SP, "_v12115_a.js"), HARNESS
             + fn_flat("savedViewStore") + fn_flat("savedViewPersist") + r"""
(async () => {
  const out = {};
  const call = async () => JSON.parse(JSON.stringify(await savedViewPersist('sales_saved_views')));
  out.happy = await call();
  out.sent = SENT;
  AUTH = { data: { user: null }, error: { message: 'Auth session missing!' } };
  out.signedOut = await call();
  AUTH = { data: { user: null }, error: null };
  out.noUser = await call();
  AUTH = { data: { user: { id: 'U1' } }, error: null };
  UPD = { data: [], error: null };
  out.noRow = await call();
  UPD = { data: null, error: { message: 'permission denied for table user_profiles' } };
  out.denied = await call();
  UPD = { data: [{ user_id: 'U1' }], error: null };
  LS_THROW = 'QuotaExceededError';
  out.quota = await call();
  LS_THROW = null;
  out.unknown = JSON.parse(JSON.stringify(await savedViewPersist('nope')));
  console.log = () => {};
  process.stdout.write(JSON.stringify(out) + '\n');
})();
""")
eq("B4  the happy path reports BOTH halves landed",
   [B["happy"]["local"], B["happy"]["remote"], B["happy"]["why"]], [True, True, ""])
eq("B4b and it sends the views under the store's own column",
   list(B["sent"].keys()), ["sales_saved_views"])
eq("B5  /!\\ a signed-out save is local-only, carrying the auth reason",
   [B["signedOut"]["local"], B["signedOut"]["remote"], B["signedOut"]["why"]],
   [True, False, "Auth session missing!"])
eq("B5b and no user with no error still names itself",
   B["noUser"]["why"], "not signed in on this browser")
eq("B6  /!\\ AN UPDATE THAT MATCHED NO ROW IS A FAILURE, not a 204 success",
   [B["noRow"]["remote"], B["noRow"]["why"]], [False, "no profile row for this account"])
eq("B7  a refused write carries Postgres's own message",
   [B["denied"]["remote"], B["denied"]["why"]],
   [False, "permission denied for table user_profiles"])
eq("B8  /!\\ a full localStorage is reported too, not swallowed",
   [B["quota"]["local"], B["quota"]["why"]], [False, "QuotaExceededError"])
ok(B["quota"]["remote"] is True,
   "B8b and the remote half still ran - one broken half is not both")
eq("B9  an unknown store answers rather than throwing",
   [B["unknown"]["local"], B["unknown"]["remote"]], [False, False])

# ===========================================================================
print("\nC. THE REFUSAL IS ON THE SURFACE THE OPERATOR IS LOOKING AT")
# ===========================================================================
C = run_node(os.path.join(SP, "_v12115_b.js"), "let _savedViewSync = {};\n"
             + fn_flat("savedViewSyncHtml") + r"""
const set = r => { _savedViewSync.c = r; return savedViewSyncHtml('c'); };
console.log(JSON.stringify({
  landed: set({ local: true, remote: true, why: '' }),
  never:  savedViewSyncHtml('never-persisted'),
  local:  set({ local: true, remote: false, why: 'Auth session missing!' }),
  dead:   set({ local: false, remote: false, why: 'QuotaExceededError' }),
  esc:    set({ local: true, remote: false, why: '<b>&x</b>' }),
}));
""")
eq("C1  /!\\ a landed write draws NOTHING - a note that is always there is "
   "not a note", C["landed"], "")
eq("C1b and so does a store nobody has saved to yet", C["never"], "")
ok("saved on this browser only" in C["local"] and "Auth session missing!" in C["local"],
   "C2  a local-only save says so, and says why")
ok("not saved" in C["dead"] and "browser" not in C["dead"],
   "C3  /!\\ and a save that reached NEITHER half does not claim the browser has it")
ok("&lt;b&gt;&amp;x&lt;/b&gt;" in C["esc"] and "<b>" not in C["esc"],
   "C4  the reason is escaped - it is a server message, not our markup")

for host in ['onclick="salesSaveCurrentAsView()"', 'onclick="ipSaveCurrentAsView()"',
             'onclick="fcSaveCurrentAsView()"', 'onclick="prodSaveCurrentAsView()"',
             'onclick="pnlGrowthSaveCurrentAsView()"']:
    line = [l for l in js.split("\n") if host in l]
    ok(len(line) == 1 and "savedViewSyncHtml(" in line[0],
       "C5  %s reports beside its own save button" % host.split('"')[1])
eq("C5b /!\\ and every surface that saves has one - no popup is missed (rule #5)",
   js.count("savedViewSyncHtml('"), 5)

# ===========================================================================
print("\nD. THE REGISTRY IS THE WHOLE SET NOW")
# ===========================================================================
reg = js[js.index("const SAVED_VIEW_STORES = ["):]
reg = reg[:reg.index("\n];")]
cols = re.findall(r"col: '([a-z_]+)'", reg)
eq("D1  six stores, Chewy included", sorted(cols),
   ["chewy_saved_views", "forecast_saved_views", "inventory_saved_views",
    "pnl_growth_saved_views", "products_saved_views", "sales_saved_views"])
eq("D1b every one declares its localStorage key",
   len(re.findall(r"ls: '", reg)), 6)
ok("loadSavedViewStore('chewy_saved_views')" in js,
   "D2  /!\\ and Chewy has a loader at last - it was written and never read")
ok("localStorage.getItem('chewySavedViews')" in js,
   "D2b and it reads its own cache, so a view survives a reload")

# ===========================================================================
print("\nE. THE CHIP AND THE DOC")
# ===========================================================================
doc = io.open(os.path.join(ROOT, "CLAUDE.md"), encoding="utf-8", newline="").read()
chip = re.search(r"v(\d+\.\d+) · (\d{4}-\d{2}-\d{2})", s)
docv = re.search(r"current version \*\*v(\d+\.\d+)\*\*", doc)
ok(chip is not None, "E1  the version chip is in the markup")
eq("E2  the chip and CLAUDE.md name the same release", chip.group(1), docv.group(1))
ok("## v12.115" in doc, "E3  the release has an entry")
ok("never get saved after the session" in doc, "E4  carrying his own words")

print("\n" + "=" * 70)
print("  v12.115:  %d passed, %d failed" % (passed, failed))
print("=" * 70)
sys.exit(1 if failed else 0)
