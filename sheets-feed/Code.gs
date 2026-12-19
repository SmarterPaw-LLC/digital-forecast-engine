/**
 * SmarterPaw break-even feed -> Google Sheet
 *
 * Writes one tab per channel (Amazon, Chewy, Walmart), one row per item,
 * plus an "Ads Daily" tab of ad results by item and day across all three,
 * refreshed on a weekly trigger.
 *
 * /!\ THE SQL IS NOT IN THIS FILE. It is fetched from the published repo, so
 *     there is exactly one copy of each query and updating one is a git push.
 *     A second copy here would drift from the app's own math, which is the
 *     failure this project has hit repeatedly.
 *
 * /!\ CREDENTIALS LIVE IN SCRIPT PROPERTIES, NEVER IN A CELL. A cell is
 *     visible to everyone the Sheet is shared with, and this Sheet is meant
 *     to be shared view-only.
 *
 * Setup: see README.md.
 */

const SQL_BASE = 'https://smarterpaw-llc.github.io/digital-forecast-engine/';

const CHANNELS = [
  { tab: 'Amazon',  sql: 'query_amazon_breakeven_acos.sql' },
  { tab: 'Chewy',   sql: 'query_chewy_breakeven_acos.sql' },
  { tab: 'Walmart', sql: 'query_walmart_breakeven_acos.sql' },
];

/* Ad results by item and day, all three channels on ONE tab with a Channel
 * column. Per Blake, 2026-12-19.
 *
 * /!\ NOT A CHANNELS ENTRY. That loop is one tab per channel; this is one
 *     tab across all three, so a fourth entry there would write three
 *     identical daily tabs.
 *
 * /!\ AND NO HISTORY TAB. The other three tabs are a snapshot of today, so
 *     history is what preserves each pull. This tab IS a time series - every
 *     pull restates the same 90 days - so appending it would duplicate every
 *     row once a week. */
const DAILY = { tab: 'Ads Daily', sql: 'query_ads_daily.sql' };

/* Its own lead order, because it is a different shape. Sharing LEAD_COLUMNS
 * would drag SKU and Product Title to the front of a tab whose first columns
 * are the ones the request asked to lead with. */
const DAILY_LEAD = [
  'Date', 'Channel', 'Item ID', 'SKU', 'Product Title',
  'Ad Spend', 'Ad Sales retail', 'Ad Units',
  'Total Sales (Amazon week)', 'Sales Week Start', 'Sales Week End',
];

// /!\ ONE GRAIN PER TAB. Amazon's per-ASIN sales feed is WEEKLY, so a total
// sales column on the per-day tab was populated on 6.7% of rows and read as
// broken data. It is its own tab, where every row carries every column and
// TACOS is readable in the row. Also not a CHANNELS entry, also no History.
const WEEKLY = { tab: 'Amazon Weekly', sql: 'query_amazon_weekly.sql' };
const WEEKLY_LEAD = [
  'Week Start', 'Week End', 'ASIN', 'SKU', 'Product Title',
  'Total Sales', 'Units Sold', 'Ad Spend', 'Ad Sales retail', 'Ad Units',
  'TACOS pct',
];

/* The columns the Sheet leads with, in the order the request asked for them.
 * Anything else the query returns follows, so a new column in the SQL shows up
 * without an edit here. A name absent from a channel's query is skipped, not
 * blanked - Amazon has no "Wholesale per Each" and never will. */
const LEAD_COLUMNS = [
  'SKU', 'ASIN', 'Chewy Item', 'Walmart Item ID', 'Brand', 'Product Title',
  'Price', 'Price Basis', 'Wholesale per Each', 'COGS per Unit',
  'Non-Ad Profit', 'Break Even ACOS pct',
  'Break Even ROAS', 'Window Start', 'Window End',
];

/* /!\ ONE HISTORY TAB PER CHANNEL, FULL WIDTH. A single shared tab could
 *     only keep the columns all three channels have, which threw away most
 *     of Amazon's - and "preserve each weekly pull" means the whole pull.
 *     Each history tab is its channel's tab plus a Pull Date column. */
function historyTabName_(channel) { return channel + ' History'; }

/* /!\ NO PROSE ON A TAB. The header is the pull window and the refresh
 *     stamp, and nothing else. What a column MEANS belongs in its name; what
 *     a channel IS belongs nowhere on a data tab. */

function refreshAll() {
  const token = signIn_();
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const problems = [];

  CHANNELS.forEach(function (ch) {
    try {
      const sql = fetchSql_(ch.sql);
      const rows = runSql_(token, sql);
      writeTab_(ss, ch.tab, rows);
      appendHistory_(ss, ch.tab, rows);
    } catch (e) {
      problems.push(ch.tab + ': ' + e.message);
      markTabStale_(ss, ch.tab, e.message);
    }
  });

  try {
    writeTab_(ss, DAILY.tab, runSql_(token, fetchSql_(DAILY.sql)), DAILY_LEAD);
  } catch (e) {
    problems.push(DAILY.tab + ': ' + e.message);
    markTabStale_(ss, DAILY.tab, e.message);
  }
  try {
    writeTab_(ss, WEEKLY.tab, runSql_(token, fetchSql_(WEEKLY.sql)), WEEKLY_LEAD);
  } catch (e) {
    problems.push(WEEKLY.tab + ': ' + e.message);
    markTabStale_(ss, WEEKLY.tab, e.message);
  }

  if (problems.length) {
    throw new Error('refresh incomplete -> ' + problems.join(' | '));
  }
}

function signIn_() {
  const p = PropertiesService.getScriptProperties();
  const url = (p.getProperty('SUPABASE_URL') || '').replace(/\/+$/, '');
  const anon = p.getProperty('SUPABASE_ANON');
  const email = p.getProperty('SUPABASE_EMAIL');
  const pw = p.getProperty('SUPABASE_PASSWORD');
  if (!url || !anon || !email || !pw) {
    throw new Error('Script Properties are incomplete: need SUPABASE_URL, '
                  + 'SUPABASE_ANON, SUPABASE_EMAIL, SUPABASE_PASSWORD');
  }
  const res = UrlFetchApp.fetch(url + '/auth/v1/token?grant_type=password', {
    method: 'post',
    contentType: 'application/json',
    headers: { apikey: anon },
    payload: JSON.stringify({ email: email, password: pw }),
    muteHttpExceptions: true,
  });
  if (res.getResponseCode() !== 200) {
    throw new Error('sign-in failed (' + res.getResponseCode() + ')');
  }
  const tok = JSON.parse(res.getContentText()).access_token;
  if (!tok) throw new Error('sign-in returned no access_token');
  return tok;
}

/* /!\ exec_sql accepts SELECT / WITH only, server-enforced. The leading
 *     comment block has to come off or the statement does not start with
 *     one of them. */
function fetchSql_(name) {
  const res = UrlFetchApp.fetch(SQL_BASE + name, { muteHttpExceptions: true });
  if (res.getResponseCode() !== 200) {
    throw new Error('could not fetch ' + name + ' (' + res.getResponseCode() + ')');
  }
  const lines = res.getContentText().split('\n');
  while (lines.length && (lines[0].trim().indexOf('--') === 0 || !lines[0].trim())) {
    lines.shift();
  }
  const sql = lines.join('\n').replace(/\s*;\s*$/, '').trim();
  if (!/^(with|select)\b/i.test(sql)) {
    throw new Error(name + ' does not begin with WITH or SELECT after the header');
  }
  return sql;
}

function runSql_(token, sql) {
  const p = PropertiesService.getScriptProperties();
  const url = (p.getProperty('SUPABASE_URL') || '').replace(/\/+$/, '');
  const res = UrlFetchApp.fetch(url + '/rest/v1/rpc/exec_sql', {
    method: 'post',
    contentType: 'application/json',
    headers: { apikey: p.getProperty('SUPABASE_ANON'),
               Authorization: 'Bearer ' + token },
    payload: JSON.stringify({ query: sql }),
    muteHttpExceptions: true,
  });
  if (res.getResponseCode() !== 200) {
    throw new Error('query failed (' + res.getResponseCode() + ') '
                  + res.getContentText().slice(0, 300));
  }
  const rows = JSON.parse(res.getContentText());
  if (!Array.isArray(rows)) throw new Error('query did not return rows');
  return rows;
}

function orderedKeys_(rows, leadList) {
  const present = Object.keys(rows[0]);
  const lead = (leadList || LEAD_COLUMNS).filter(function (k) { return present.indexOf(k) > -1; });
  const rest = present.filter(function (k) { return lead.indexOf(k) < 0; });
  return lead.concat(rest);
}

function writeTab_(ss, tab, rows, leadList) {
  const sh = ss.getSheetByName(tab) || ss.insertSheet(tab);
  /* /!\ clear() DOES NOT REMOVE A FILTER, and createFilter() throws on a
   *     sheet that already has one - so the first run succeeded and every
   *     run after it failed. Take the old filter off before rewriting. */
  const oldFilter = sh.getFilter();
  if (oldFilter) oldFilter.remove();
  sh.clear();
  sh.clearNotes();

  const stamp = Utilities.formatDate(new Date(),
    ss.getSpreadsheetTimeZone(), "yyyy-MM-dd HH:mm z");

  if (!rows.length) {
    sh.getRange(1, 1).setValue('No rows returned - refreshed ' + stamp);
    return;
  }

  const keys = orderedKeys_(rows, leadList);
  /* /!\ THE SPAN ACROSS EVERY ROW, NEVER ROW 1's OWN WINDOW. Each item
   *     carries the window ITS data covers, so the first row - whichever
   *     the sort happens to put there - was being printed as if it were
   *     the tab's. Chewy read "to 2026-11-09" off one product while the
   *     feed ran to 2026-12-13. */
  /* /!\ AND A TAB WITH NO Window COLUMNS SPANS ITS OWN Date. The daily tab
   *     carries one date per row and no window pair, so reading only the
   *     window pair printed a bare " to " over 6,500 dated rows. */
  const hasWindow = ('Window Start' in rows[0]) || ('Window End' in rows[0]);
  const loKey = hasWindow ? 'Window Start' : 'Date';
  const hiKey = hasWindow ? 'Window End' : 'Date';
  let wStart = '', wEnd = '';
  rows.forEach(function (r) {
    const a = r[loKey] ? String(r[loKey]).slice(0, 10) : '';
    const b = r[hiKey] ? String(r[hiKey]).slice(0, 10) : '';
    if (a && (!wStart || a < wStart)) wStart = a;
    if (b && (!wEnd || b > wEnd)) wEnd = b;
  });
  const window = wStart + ' to ' + wEnd;

  sh.getRange(1, 1).setValue(
    'Window ' + window + '  \u00b7  refreshed ' + stamp);
  sh.getRange(1, 1).setFontWeight('bold');

  const header = 2;
  sh.getRange(header, 1, 1, keys.length).setValues([keys]).setFontWeight('bold');

  const body = rows.map(function (r) {
    return keys.map(function (k) {
      const v = r[k];
      return (v === null || v === undefined) ? '' : v;
    });
  });
  sh.getRange(header + 1, 1, body.length, keys.length).setValues(body);

  sh.setFrozenRows(header);
  sh.getRange(header, 1, 1, keys.length).createFilter();
  for (var c = 1; c <= Math.min(keys.length, 8); c++) sh.autoResizeColumn(c);
}

/* Appends this pull to the History tab, one row per item, stamped with the
 * pull date.
 *
 * /!\ RE-RUNNING ON THE SAME DAY REPLACES THAT DAY'S ROWS rather than adding
 *     a second copy. Hitting "Refresh now" three times on a Friday must not
 *     put three Fridays in the log.
 *
 * /!\ AND A FAILED CHANNEL APPENDS NOTHING. refreshAll only reaches here once
 *     writeTab_ has succeeded, so the log cannot carry a week the tabs never
 *     showed. */
function appendHistory_(ss, channel, rows) {
  if (!rows || !rows.length) return;

  const tz = ss.getSpreadsheetTimeZone();
  const pullDate = Utilities.formatDate(new Date(), tz, 'yyyy-MM-dd');
  const name = historyTabName_(channel);
  const keys = ['Pull Date'].concat(orderedKeys_(rows));

  let sh = ss.getSheetByName(name);
  if (!sh) {
    sh = ss.insertSheet(name);
    sh.getRange(1, 1, 1, keys.length).setValues([keys]).setFontWeight('bold');
    sh.setFrozenRows(1);
  }

  /* /!\ EVERYTHING IS MAPPED BY COLUMN NAME, NEVER BY POSITION. A query that
   *     gains a column later would otherwise shift every stored row's values
   *     one cell across and the log would read as corrupt with no error.
   *     The stored header wins where it exists; new names are appended. */
  const lastRow = sh.getLastRow();
  const lastCol = Math.max(sh.getLastColumn(), 1);
  const stored = lastRow >= 1
    ? sh.getRange(1, 1, 1, lastCol).getValues()[0].filter(function (h) { return h !== ''; })
    : [];
  const header = stored.slice();
  keys.forEach(function (k) { if (header.indexOf(k) < 0) header.push(k); });

  // Existing rows, re-read by name, minus anything already logged today.
  let kept = [];
  if (lastRow > 1) {
    const all = sh.getRange(2, 1, lastRow - 1, lastCol).getValues();
    all.forEach(function (row) {
      const asObj = {};
      stored.forEach(function (h, i) { asObj[h] = row[i]; });
      const d = asObj['Pull Date'] instanceof Date
        ? Utilities.formatDate(asObj['Pull Date'], tz, 'yyyy-MM-dd')
        : String(asObj['Pull Date'] || '');
      if (d === '' ) return;
      if (d === pullDate) return;
      kept.push(header.map(function (h) {
        const v = asObj[h];
        return (v === null || v === undefined) ? '' : v;
      }));
    });
  }

  const added = rows.map(function (r) {
    return header.map(function (h) {
      if (h === 'Pull Date') return pullDate;
      const v = r[h];
      return (v === null || v === undefined) ? '' : v;
    });
  });

  const out = kept.concat(added);
  sh.clear();
  sh.getRange(1, 1, 1, header.length).setValues([header]).setFontWeight('bold');
  if (out.length) sh.getRange(2, 1, out.length, header.length).setValues(out);
  sh.setFrozenRows(1);
}

function markTabStale_(ss, tab, msg) {
  const sh = ss.getSheetByName(tab);
  if (!sh) return;
  sh.getRange(1, 1).setValue(
    sh.getRange(1, 1).getValue()
    + '  |  STALE - last refresh failed: ' + msg);
  sh.getRange(1, 1).setFontColor('#d63f2a');
}

/* Run once from the editor. Replaces any existing trigger rather than
 * stacking a second one.
 *
 * /!\ FRIDAY 06:00, because the analyst reads this Friday evening. Early
 *     enough that a failed refresh can be noticed and re-run by hand before
 *     anyone opens it, rather than landing an hour before it is read. */
function installWeeklyTrigger() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'refreshAll') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('refreshAll')
    .timeBased().onWeekDay(ScriptApp.WeekDay.FRIDAY).atHour(6).create();
}

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Break-even')
    .addItem('Refresh now', 'refreshAll')
    .addToUi();
}
