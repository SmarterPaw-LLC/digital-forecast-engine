/**
 * SmarterPaw break-even feed -> Google Sheet
 *
 * Writes one tab per channel (Amazon, Chewy, Walmart), one row per item,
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

/* The columns the Sheet leads with, in the order the request asked for them.
 * Anything else the query returns follows, so a new column in the SQL shows up
 * without an edit here. A name absent from a channel's query is skipped, not
 * blanked - Amazon has no "Wholesale per Each" and never will. */
const LEAD_COLUMNS = [
  'SKU', 'ASIN', 'Chewy Item', 'Walmart Item ID', 'Brand', 'Product Title',
  'Price', 'Price Basis', 'Wholesale per Each', 'COGS per Unit',
  'Non-Ad Profit', 'Break Even ACOS pct', 'Break Even ACOS pct invoice',
  'Break Even ROAS', 'Window Start', 'Window End',
];

/* Stated once, on the tab header. A caveat true of every row is not a
 * per-row column. */
const CHANNEL_NOTE = {
  Amazon: 'Amazon is 3P: we are the seller, so Price is our own revenue and '
        + 'break-even needs no second basis.',
  Chewy: 'Chewy is 1P. Break Even ACOS pct is on the RETAIL shelf price, to '
       + 'compare against what Chewy Ads reports. The invoice column is the '
       + 'same margin over what Chewy actually pays us. Standing allowance is '
       + 'deducted before COGS.',
  Walmart: 'Walmart is 1P. Break Even ACOS pct is on the RETAIL shelf price, '
         + 'to compare against what Walmart Connect reports. The invoice '
         + 'column is the same margin over what Walmart pays us. WALMART '
         + 'ALLOWANCES ARE NOT DEDUCTED, so Non-Ad Profit reads high.',
};

function refreshAll() {
  const token = signIn_();
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const problems = [];

  CHANNELS.forEach(function (ch) {
    try {
      const sql = fetchSql_(ch.sql);
      const rows = runSql_(token, sql);
      writeTab_(ss, ch.tab, rows, ch.sql);
    } catch (e) {
      problems.push(ch.tab + ': ' + e.message);
      markTabStale_(ss, ch.tab, e.message);
    }
  });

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

function orderedKeys_(rows) {
  const present = Object.keys(rows[0]);
  const lead = LEAD_COLUMNS.filter(function (k) { return present.indexOf(k) > -1; });
  const rest = present.filter(function (k) { return lead.indexOf(k) < 0; });
  return lead.concat(rest);
}

function writeTab_(ss, tab, rows, sqlName) {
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
    sh.getRange(1, 1).setValue(tab + ' - no rows returned - refreshed ' + stamp);
    return;
  }

  const keys = orderedKeys_(rows);
  const window = (rows[0]['Window Start'] || '') + ' to ' + (rows[0]['Window End'] || '');

  sh.getRange(1, 1).setValue(
    tab + ' break-even - ' + rows.length + ' items - window ' + window
    + ' - refreshed ' + stamp);
  sh.getRange(1, 1).setFontWeight('bold');
  sh.getRange(2, 1).setValue(CHANNEL_NOTE[tab] || '');
  sh.getRange(2, 1).setFontColor('#666666');
  sh.getRange(3, 1).setValue('source: ' + sqlName);
  sh.getRange(3, 1).setFontColor('#999999');

  const header = 4;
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
