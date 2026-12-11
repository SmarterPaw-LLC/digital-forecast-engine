#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""v12.144 - the Campaign x Day card links the report it is of.

Jason, 2026-12-11: *"i don't have links for these reports"*, pointing at the
Walmart group - then, with Ad Center open on the saved report itself, the URL.

  * A  the link is on the Campaign x Day card and nowhere else.
  * B  it carries the drop-zone rules: a new tab, noopener, and a click that
       does NOT also open the card's file picker.
  * C  /!\ THE CENSUS. Seven of the twenty-five upload cards still carry no
       source link, and this names them - so one added quietly somewhere
       cannot leave the total wrong, and the remaining gap stays measurable.
"""
import io, os, re, sys

SRC = r'C:\Users\Jason\digital-forecast-engine\index.html'
s = io.open(SRC, encoding='utf-8').read()
body = s[:s.index('</body>')]

passed = failed = 0


def ok(cond, name, got=None):
    global passed, failed
    if cond:
        passed += 1; print('  ok    ' + name)
    else:
        failed += 1
        print('  FAIL  ' + name + ('' if got is None else '   got=' + ascii(got)))


def eq(name, got, want):
    ok(got == want, name, None if got == want else '%s want %s' % (ascii(got), ascii(want)))


# Each upload card is <div class="dz" id="dz-NAME"> ... up to the next one.
starts = [(m.start(), m.group(1)) for m in
          re.finditer(r'<div class="dz" id="dz-([a-z0-9-]+)"', body)]
ends = [p for p, _ in starts][1:] + [len(body)]
CARDS = {}
for (p, k), e in zip(starts, ends):
    blk = body[p:e]
    t = re.search(r'class="dz-title"[^>]*>(.*?)</div>', blk, re.S)
    CARDS[k] = {
        'title': re.sub(r'<[^>]+>', '', t.group(1)).strip() if t else '',
        'links': re.findall(r'<a [^>]*href="(https?://[^"]+)"', blk),
        'blk': blk,
    }

# ══════════════════════════════════════════════════════════════════════════
print('== A. the link is on the card it is the source for ==')
# ══════════════════════════════════════════════════════════════════════════
eq('A1  twenty-five upload cards', len(CARDS), 25)
C = CARDS.get('walmart-ad-camp-daily')
ok(C is not None, 'A2  the Campaign x Day card exists')
eq('A2b titled as the file it takes', C['title'], 'Walmart Ads \u2014 Campaign \u00d7 Day')
eq('A3  it carries exactly one source link', len(C['links']), 1)
eq('A3b the custom-report builder, on the advertiser the saved report is under',
   C['links'][0],
   'https://advertising.walmart.com/sp/view/report/custom/advertiser/569516')
# /!\ AND THE URL PINS AN ADVERTISER, where the Keywords sibling's does not.
# 569516 is Kitty Ka-Zoom (SmarterPaw LLC) (1p - SS), so the tooltip says
# which account it lands on rather than leaving it to be discovered.
ok('Kitty Ka-Zoom (SmarterPaw LLC) (1p - SS)' in C['blk'],
   'A4  /!\\ the tooltip names the account, because the URL pins one')
ok('Campaign x Day - 14d' in C['blk'],
   'A4b and the saved report to pick, which the URL does not open directly')

K = CARDS['walmart-ad-keyword']
eq('A5  the Keywords sibling is untouched', len(K['links']), 1)
eq('A5b still its own page',
   K['links'][0], 'https://advertising.walmart.com/sp/view/allkeywords')

# ══════════════════════════════════════════════════════════════════════════
print('\n== B. a link on a drop zone has two extra jobs ==')
# ══════════════════════════════════════════════════════════════════════════
A = re.search(r'<a [^>]*href="https://advertising\.walmart\.com/sp/view/report[^"]*"[^>]*>.*?</a>',
              C['blk'], re.S).group(0)
ok('target="_blank"' in A, 'B1  it opens a new tab, keeping the dashboard loaded')
ok('rel="noopener"' in A, 'B1b with noopener')
# /!\ THE WHOLE CARD IS A FILE PICKER. Without this the click bubbles and
# opens an Explorer dialog behind the new tab.
ok('onclick="event.stopPropagation()"' in A,
   'B2  /!\\ and the click does not also open the card\'s file picker')
ok('z-index:2' in A, 'B2b sitting above the drop-zone overlay')
# rule 3a - the label reads the same way as the sibling beside it.
# v12.145 - /!\ IT NAMES THE STEP, NOT THE PAGE. The URL opens a BLANK
# Untitled Report, and exporting that gives advertiser-level daily totals
# with no campaign column - which is exactly the file Jason got from it.
ok('\u2197 Open Ad Center \u2014 Saved reports' in A,
   'B3  labelled like the Keywords link next to it, and for the step')
ok('Click &quot;Campaign x Day - 14d&quot; in the Saved Reports rail on the right FIRST' in A,
   'B3b with the pick as the FIRST instruction, not a clause')
ok('advertiser-level daily totals with no campaign column' in A,
   'B3c and what exporting it blank gives instead')
for sty in ('rgba(96,200,250,.18)', 'var(--blue)'):
    ok(sty in A, 'B4  and styled like it (%s)' % sty)

# ══════════════════════════════════════════════════════════════════════════
print('\n== C. /!\\ THE CENSUS of cards that still have none ==')
# ══════════════════════════════════════════════════════════════════════════
missing = sorted(k for k, v in CARDS.items() if not v['links'])
eq('C1  seven cards still carry no source link', len(missing), 7)
eq('C1b and these are they', missing,
   ['chewy-actuals', 'digital-sales', 'fba-ship-summary', 'sales-chewy',
    'sales-walmart', 'shopify', 'walmart-catalog'])
# Jason, 2026-12-11: "i can't get in to walmart connect right now" - the ads
# half of what he asked for is in; the Ecom Sales URL is still owed.
ok('sales-walmart' in missing,
   'C2  /!\\ Walmart Ecom Sales is STILL ONE OF THEM - the second half of '
   'the ask. Jason, 2026-12-11: "that is through scintilla, remember? we '
   'still need to rebuild that one becasue it disappeared" - so there is no '
   'URL to point at until the report exists again')
# v12.146 - /!\ AND THE CARD NAMED THE WRONG SYSTEM. It said Retail Link /
# Luminate while the Walmart P&L tooltip two screens over said Scintilla -
# one source, two names (rule 3a), on the card someone stands in front of
# when they go looking for the export.
eq('C2b the card names Scintilla',
   body.count('Walmart Luminate Scintilla \u2192 Ecom Sales export (.csv)'), 2)
eq('C2c and its column line agrees',
   body.count('Weekly \u00b7 1P / Scintilla Cols:'), 2)
eq('C2d with no Retail Link spelling left on it',
   CARDS['sales-walmart']['blk'].count('Retail Link'), 0)

# /!\ AND THE BUTTON IS STILL SPELLED BY HAND EVERY TIME. Nineteen anchors
# in five styles and two colours before this one, twenty now. This is not
# asserted as good - it is counted so the number cannot grow unnoticed.
anchors = re.findall(r'<a [^>]*href="https?://[^"]+"[^>]*>\s*\u2197[^<]*</a>', body)
eq('C3  twenty hand-spelled source links', len(anchors), 20)
styles = set(re.search(r'style="([^"]*)"', a).group(1) for a in anchors
             if re.search(r'style="', a))
ok(len(styles) <= 5,
   'C3b in no MORE than the five spellings that were already there', len(styles))

print('\n%d passed, %d failed' % (passed, failed))
sys.exit(1 if failed else 0)
