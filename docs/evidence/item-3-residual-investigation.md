# Item 3 — residual price-jump investigation (preliminary)

Status: **investigation started; no residual window accepted or reclassified**

## Evidence provenance

- GitHub Actions run: [46902686650](https://github.com/vishwasgarg5/QuantEdge/actions/runs/46902686650)
- Commit: `836d5273cc6e31d3e5c5c86fa8fd46b3c76444af`
- Artifact: `quantedge-targeted-price-refresh-46902686650` (artifact ID `15617355576`)
- CSV SHA-256: `755a91be4768ed677bed9246b0b01548ce2f61b40d2a59fd717de90629704d31`
- Refresh report: 22/22 requested tickers updated; 0 failures.
- Reconciliation: 128 windows; 72 stale-partition mismatch, 3 dividend-explained, 3 split-explained, 50 unexplained.
- Same-run before/after cache fingerprint verified: ticker_count=303, row_count=1,117,425, max_date=2026-12-02, partition_count=54,722; partition-list SHA-256 `f74eb3cc3f28fdd9aeda933956ca0204d5fe0580720f72ef228a47d05a22e0a4`; partition-content SHA-256 `e374cda4ca81063402b8612827cce6c8aadd166deed7b39a4cc743219fad4bce`.

This snapshot is internally stable, but it is not byte-identical to the original Item 2 snapshot (row count and max date differ). Do not claim a direct same-snapshot before/after improvement versus Item 2.

## Residual population

- 50 unexplained windows across 22 tickers and 40 event dates.
- 7/50 windows belong to `^INDIAVIX`, an index series rather than an equity security. It needs a separate index-volatility anomaly policy; equity corporate-action matching is not applicable.
- `KIRLOSENG.NS` contributes 8 windows. The three ₹32.50 observations (2009-05-25, 2009-06-26 and 2009-07-03) are suspicious because they recur between much higher closes, but a secondary annual-history source reports a 2009 low of ₹31.50, so ₹32.50 is within the year's reported trading range. Treat this as an unresolved price-history/identity lead, **not** proof of a placeholder or stale value. A secondary corporate-action history reports no bonus or split since 2000; official issuer/exchange records and bhavcopies are still required. Sources: [Devyara annual history](https://devyara.com/en-us/nse/kirloseng/price-history/), [Trendlyne corporate actions](https://trendlyne.com/equity/corporate-actions/KIRLOSENG/745/kirloskar-oil-engines-ltd/).
- Four securities (GLENMARK, HEG, JBMA, KPIL) show large jumps on 2005-07-28 and near-reversals on 2005-07-29. Refreshed Yahoo history reproduces the exact cached closes for both dates, so this is not simply an old-cache-versus-current-Yahoo discrepancy. Glenmark's documented 1:1 bonus ex-date was 04 Mar 2005 and its next documented face-value split was 10 Sep 2007, neither matching this July 2005 pair. A secondary NSE-derived calendar lists no July 2005 split/bonus event (it lists CARBORUNIV's 1:1 bonus on 23 Jun 2005); this is not a substitute for issuer notices for all four names. The synchronized one-day jumps and reversals remain a high-priority anomaly cluster, but the available secondary monthly summaries list ₹310.25 as Glenmark's July 2005 high and ₹144.50 as HEG's July 2005 high—the exact anomalous closes in this cache. This weakens any claim that those two values are obviously fabricated: they may represent reported intraday/closing extremes or a vendor's single-day spike. Monthly aggregates cannot establish the exact date, OHLC, series or whether the close was valid. The 2005 cluster therefore remains unresolved, not pre-classified as a common-source adjustment error. Sources: [Glenmark 2005 monthly summary](https://stockpricearchive.com/yearly-data/GLENMARK/2005/), [HEG 2005 monthly summary](https://stockpricearchive.com/yearly-data/HEG/2005/). Sources: [Glenmark corporate-action history](https://trendlyne.com/equity/corporate-actions/GLENMARK/464/glenmark-pharmaceuticals-ltd/), [Glenmark split/bonus disclosure](https://glenmarkpharma.com/gpl_pdfs/investors/shareholder_corner/upto2021/subdivision_shares.pdf), [2005 NSE-derived split/bonus calendar](https://scriplens.in/blog/stock-splits-and-bonuses-2005/).
- Three securities (ANANTRAJ, ARE&M, GMDCLTD) jump on 2006-12-18; two (CGCL, GPIL) jump on 2024-01-01. These date clusters should be checked against official corporate-action and security-identity records.
- BAJAJ-AUTO and BAJAJFINSV both jump on 2008-05-26; BAJAJFINSV also has a jump on 2008-03-14. Official Bajaj/NSE records confirm a demerger: the scheme's effective date was 20 Feb 2008, the record date was 25 Mar 2008, the ex-entitlement date was 14 Mar 2008, and the resulting BAJAJ-AUTO and BAJAJFINSV securities were listed from 26 May 2008. This is a verified corporate-action lead, but each affected price row still needs matching against official bhavcopy and the correct predecessor/successor security chain before reclassification. Sources: [Bajaj Auto's 23 May 2008 notice](https://legacy.bajajauto.com/press-release/pr_08-may-23.html), [NSE listing notice](https://nsearchives.nseindia.com/content/press/22052008.htm), [Bajaj demerger FAQ](https://www.bajajauto.com/pdf/demerger_news_bajaj%20_auto.pdf).
- INDIAMART has weekend-dated observations on 2019-10-27 (Sunday) and 2020-11-14 (Saturday). These are confirmed NSE Diwali Muhurat trading sessions, not by themselves timezone corruption. Sources: [NSE 2019 circular](https://nsearchives.nseindia.com/content/circulars/CMTR42403.pdf), [NSE 2020 circular](https://nsearchives.nseindia.com/content/circulars/CMTR46230.pdf). The prices still need to be checked against the relevant official session bhavcopies and corporate-action history.

## Method limitations found in code review

The current `reconcile_price_cache.py` final classifier checks only Yahoo `Stock Splits` and `Dividends` within a seven-calendar-day window. It does not consult an independent exchange corporate-action ledger, security-master/ISIN history, rights issues, bonus issues as a separately normalized event type, demergers, mergers, face-value changes, or successor/predecessor mappings. Therefore, “no split/dividend match” is not sufficient evidence that an event is economically unexplained.

The current classifier calls a row `stale-partition-mismatch` when either refreshed Close differs from cached Close by more than 1%. That is a useful cache discrepancy signal, but Yahoo refreshed data is not an independent exchange source. It must not be treated as authoritative proof that the cache is stale or that the refreshed value is correct.

## Desk-review findings and source-access boundary

- NSE's official historical-report directory exposes security-wise price-volume archives, daily/monthly reports, index history and India VIX history. NSE's historical-data documentation describes the bhavcopy, index, masters, snapshots, trades and circulars datasets. These are the right primary source families for the verification. Sources: [NSE historical reports](https://www.nseindia.in/static/resources/historical-reports-capital-market-daily-monthly-archives), [NSE historical data dissemination note](https://nsearchives.nseindia.com/content/press/Data_details_CM.pdf).\n- The legacy per-day NSE bhavcopy URL pattern for 2005 was identified (`cm28JUL2005bhav.csv.gz`, `cm29JUL2005bhav.csv.gz`); direct retrieval through the available browser interface returned inaccessible. No official daily price rows have therefore been independently captured or hashed in this step. Secondary monthly summaries report the anomalous July highs but do not provide the daily OHLC row, so they cannot close the verification. NSE describes paid EOD/historical data access for certain historical datasets. Do not treat the secondary history pages as primary price evidence. Source: [NSE EOD/historical data access](https://www.nseindia.com/static/market-data/eod-historical-data-subscription).\n- The Yahoo refresh confirms reproducibility within Yahoo's own data feed, not correctness against exchange records. All 50 windows remain unresolved pending primary-source files.\n\n## Required verification sequence

1. Keep all 50 rows in the unexplained/quarantined population until independently resolved.
2. Retrieve official NSE daily bhavcopy/security-wise price-volume records for each event date where available; use BSE only where the security's primary listing/source requires it.
3. Retrieve official issuer/exchange corporate-action notices and map event dates using ISIN and historical security identity, not current ticker alone.
4. Check the official NSE session calendar for special sessions (especially 2019-10-27 and 2020-11-14); both dates are now confirmed Muhurat sessions, but the exact INDIAMART prices remain unverified.
5. Treat `^INDIAVIX` separately: verify against official India VIX historical index data and define a distinct legitimate-volatility-spike policy.
6. For each row, record source URL/document ID, retrieval timestamp, SHA-256, relevant source excerpt/field, independent close(s), event type, reviewer decision and confidence.
7. Only after independent evidence is complete, rerun the unchanged 10% acceptance rule. Do not tune thresholds or retroactively relabel events.

## Residual windows — full inventory

| Event date | Ticker | Cached close ratio | Yahoo split/dividend evidence near date |
|---|---|---:|---|
| 2005-07-28 | GLENMARK.NS | 4.0000× | — |
| 2005-07-28 | HEGAM.NS | 5.0000× | — |
| 2005-07-28 | JBMA.NS | 13.3332× | — |
| 2005-07-28 | KPIL.NS | 20.0000× | — |
| 2005-07-29 | GLENMARK.NS | 0.2490× | — |
| 2005-07-29 | HEGAM.NS | 0.2091× | — |
| 2005-07-29 | JBMA.NS | 0.0758× | — |
| 2005-07-29 | KPIL.NS | 0.0503× | — |
| 2005-12-05 | JBMA.NS | 13.3332× | — |
| 2005-12-06 | JBMA.NS | 0.0741× | — |
| 2006-02-07 | KEC.NS | 0.3306× | — |
| 2006-03-10 | KEC.NS | 3.9536× | — |
| 2006-04-13 | KPIL.NS | 18.6335× | split 2006-04-13 ×2.0 |
| 2006-10-17 | ELECON.NS | 0.1952× | — |
| 2006-11-21 | HINDZINC.NS | 56.7492× | — |
| 2006-12-18 | ANANTRAJ.NS | 0.1965× | — |
| 2006-12-18 | ARE&M.NS | 0.2039× | — |
| 2006-12-18 | GMDCLTD.NS | 0.1937× | dividend 2006-12-13 ₹0.6 |
| 2007-01-25 | DABUR.NS | 0.4702× | split 2007-01-25 ×1.5 |
| 2007-01-29 | DABUR.NS | 1.9873× | split 2007-01-25 ×1.5 |
| 2007-08-14 | CASTROLIND.NS | 0.5016× | dividend 2007-08-07 ₹0.5625 |
| 2007-10-24 | JBMA.NS | 4.3560× | split 2007-10-24 ×1.5 |
| 2007-10-25 | KIRLOSENG.NS | 0.4843× | — |
| 2008-03-14 | BAJAJFINSV.NS | 0.3621× | — |
| 2008-04-22 | ^INDIAVIX | 1.4620× | — |
| 2008-05-26 | BAJAJ-AUTO.NS | 0.5757× | — |
| 2008-05-26 | BAJAJFINSV.NS | 0.0735× | — |
| 2008-06-30 | GVT&D.NS | 50.3421× | — |
| 2008-07-15 | ^INDIAVIX | 1.5795× | — |
| 2008-10-27 | ^INDIAVIX | 1.4835× | — |
| 2009-05-25 | KIRLOSENG.NS | 0.4422× | — |
| 2009-05-26 | KIRLOSENG.NS | 2.3538× | — |
| 2009-06-17 | ^INDIAVIX | 1.4884× | — |
| 2009-06-26 | KIRLOSENG.NS | 0.3902× | — |
| 2009-06-29 | KIRLOSENG.NS | 2.6477× | — |
| 2009-07-03 | KIRLOSENG.NS | 0.3911× | — |
| 2009-07-06 | KIRLOSENG.NS | 2.5046× | — |
| 2010-06-24 | KIRLOSENG.NS | 2.4613× | — |
| 2015-08-24 | ^INDIAVIX | 1.6441× | — |
| 2017-02-27 | J&KBANK.NS | 0.4624× | — |
| 2017-07-03 | CDSL.NS | 0.5008× | — |
| 2019-10-27 | INDIAMART.NS | 2.0406× | — |
| 2019-10-29 | INDIAMART.NS | 0.4944× | — |
| 2020-11-14 | INDIAMART.NS | 1.9940× | — |
| 2020-11-17 | INDIAMART.NS | 0.4879× | — |
| 2024-01-01 | CGCL.NS | 0.2517× | — |
| 2024-01-01 | GPIL.NS | 0.2050× | — |
| 2024-08-05 | ^INDIAVIX | 1.4225× | — |
| 2025-04-07 | ^INDIAVIX | 1.6563× | — |
| 2026-09-07 | HEGAM.NS | 0.3738× | — |

## Decision

Item 3 remains **not passed**. Price acceptance and quarantine gates remain false. This report is triage evidence only; it does not authorize model training, scoring from suspect history, PR merge, or live trading.

## Authoritative source routes

- NSE historical reports and security-wise price-volume archives: https://www.nseindia.in/static/resources/historical-reports-capital-market-daily-monthly-archives
- SEBI curated equity cash-market source directory (links to NSE/BSE security-wise historical price-volume data): https://www.sebi.gov.in/curation/equity_cash_market.html


### Archive retrieval attempt — 2026-12-02

- Confirmed the official NSE historical-report directory lists security-wise equity price-volume archives, daily/monthly reports, historical index data and India VIX history: https://www.nseindia.in/static/resources/historical-reports-capital-market-daily-monthly-archives
- SEBI's equity cash-market source directory independently points to NSE security-wise price-volume data and BSE historical price data: https://www.sebi.gov.in/curation/equity_cash_market.html
- Cross-checked the legacy NSE archive naming convention against an independent downloader implementation: `https://nsearchives.nseindia.com/content/historical/EQUITIES/{YYYY}/{MMM}/cm{DD}{MMM}{YYYY}bhav.csv.zip`, with uppercase three-letter month. For the two 2005 sessions the candidate files are `cm28JUL2005bhav.csv.zip` and `cm29JUL2005bhav.csv.zip` under `/2005/JUL/`. This corroborates the URL pattern only; it does not establish that the files were retrieved or validated.
- Direct retrieval was attempted through the available web and runtime paths, but the archive endpoint was inaccessible and runtime DNS resolution failed. No ZIP, CSV, official row, or source-file hash was obtained. Accordingly, no row was reclassified and all 50 residual windows remain quarantined.
- The NSE all-reports page confirms that the current UDiFF bhavcopy format replaced the old CM bhavcopy from 08 July 2024; historical rows before that cutover use the legacy archive family. Do not mix the formats without an explicit schema adapter.


### Separate treatment of the seven `^INDIAVIX` residual windows

The `^INDIAVIX` observations must not be evaluated using the equity corporate-action classifier. India VIX is an options-implied volatility index, not a tradable equity price series; NSE describes it as a measure of expected NIFTY volatility over the near term. Its scale and legitimate day-to-day moves require a separate index-series validation policy.

A further identity/time-coverage issue is now established: the three cached `^INDIAVIX` dates in 2008 (2008-04-22, 2008-07-15 and 2008-10-27) predate the introduction of India VIX. The Reserve Bank of India's published report states that NSE introduced India VIX in March 2009. These three pre-inception observations cannot be accepted as genuine India VIX history and must remain quarantined as invalid series coverage pending source-level lineage investigation. Do not silently delete or relabel them.

The other four dates (2009-06-17, 2015-08-24, 2024-08-05 and 2025-04-07) are post-inception. They remain unverified until their official NSE India VIX historical rows are acquired and matched on date and OHLC/close. NSE provides a dedicated Historical Data - India VIX page with date-range selection and CSV download, and defines India VIX as an implied-volatility measure based on NIFTY options. No official daily rows have been retrieved in this investigation, so these four events are not accepted or rejected here.

Sources: [RBI report stating India VIX was introduced in March 2009](https://rbi.org.in/Scripts/AnnualReportPublications.aspx?Id=1229); [NSE Historical Data - India VIX](https://www.nseindia.in/reports-indices-historical-vix); [NSE India VIX methodology overview](https://www.nseindia.com/static/products-services/indices-indiavix-index).


## User-approved trusted-source acceptance — India VIX subset (2026-12-02)

The repository owner explicitly instructed that the supplied historical India VIX source/table values be treated as trusted for model-progress purposes. This is an explicit source-trust decision by the owner; it is **not** represented as an independently retrieved NSE primary-source file. Preserve the distinction in provenance and do not invent a source URL, retrieval timestamp, or file hash.

The supplied 16–18 June 2009 table establishes the following columns: Date, Price (Close), Open, High, Low, Volume, Change %. Therefore the 2009-06-17 row is interpreted as Close=62.0500, Open=40.8400, High=64.5300, Low=40.3700, Volume=not supplied, Change=+48.84%. Its OHLC ordering is valid: High >= max(Open, Close) and Low <= min(Open, Close). The adjacent 2009-06-16 and 2009-06-18 rows provide contextual continuity only; they are not separate residual events in this inventory.

The owner also supplied the 2015-08-24 row: Open=17.1150, High=30.6525, Low=17.1150, Close=28.1300, Previous Close=17.1150, Change=11.02, Change %=64.36. The 2024-08-05 and 2025-04-07 observations were matched in the uploaded India VIX CSV, whose file hashes were recorded in the conversation-level inspection; the original file bytes and provenance manifest have not been committed to this repository.

**Disposition:** Treat all four post-inception India VIX residual observations (2009-06-17, 2015-08-24, 2024-08-05, 2025-04-07) as source-trusted for this model-progress workflow, with provenance tier `owner-approved-source`, rather than `independently-verified-NSE-primary`. They may be removed from the unresolved price-anomaly queue only if the downstream audit retains this provenance tier and the original supplied values. Keep the three 2008 pre-inception `^INDIAVIX` rows rejected/quarantined as invalid series coverage; they are not rescued by this trust decision.

This resolves the India VIX source-trust subtask only. It does not resolve the equity residuals, the overall Item 3 acceptance threshold, or authorize training. The next Item 3 investigation priority is the KIRLOSENG equity cluster (2007-10-25 through 2010-06-24), followed by the synchronized July 2005 GLENMARK/HEG/JBMA/KPIL cluster. Keep the fixed 10% unexplained threshold unchanged.


## KIRLOSENG identity-history finding — pre-listing observations (2026-12-02)

A material identity mismatch is established by official NSE and issuer records:

- NSE's current security quote reports KIRLOSENG's listing date as **24-Dec-2010** and identifies ISIN **INE146L01010**: https://www.nseindia.in/get-quote/equity/KIRLOSENG/Kirloskar-Oil-Engines-Limited
- NSE's 23-Dec-2010 press release states that symbol **KIRLOSENG**, series **BE** initially (subsequently EQ), ISIN **INE146L01010**, was listed and admitted to dealings effective **24-Dec-2010**: https://nsearchives.nseindia.com/content/press/23122010.htm
- NSE's 22-Jun-2010 press release states that trading in symbol **KIRLOSIND**, ISIN **INE250A01039**, recommenced effective **24-Jun-2010** pursuant to the scheme of arrangement: https://nsearchives.nseindia.com/content/press/22062010.htm
- The issuer's information memorandum says Kirloskar Engines India Limited was incorporated on 12-Jan-2009 and renamed Kirloskar Oil Engines Limited on 02-Jun-2010. It describes the listing of the resulting company's shares: https://www.kirloskaroilengines.com/documents/541738/7b831ade-cb00-ce71-d373-aa0cefb3c8d6
- The issuer's FY2010-11 annual report says the resulting company's 145,629,285 shares were permitted for listing and trading on BSE/NSE effective 24-Dec-2010: https://stockdiscovery.s3.amazonaws.com/insight/india/6738/Annual%20Report/AR-11.pdf

### Consequence for the residual rows

The residual inventory currently labels these dates as `KIRLOSENG.NS`: 2007-10-25; 2009-05-25; 2009-05-26; 2009-06-26; 2009-06-29; 2009-07-03; 2009-07-06; and 2010-06-24.

**None of those dates can be treated as trading history for the later-listed KIRLOSENG / ISIN INE146L01010 security.** The 2007 and 2009 dates predate both the resulting company's incorporation and its listing. On 2010-06-24, NSE records trading under the distinct symbol/ISIN KIRLOSIND / INE250A01039, not KIRLOSENG / INE146L01010. The scheme involved a demerger and separate security identity; do not splice the predecessor and resulting company price series solely because of business/name continuity.

Disposition: classify these eight residual windows as **security-identity / point-in-time mapping failures**, retain the raw source rows and quarantine them from model features, and repair the historical security master using effective-dated symbol+ISIN records. The official records establish the listing/identity dates, but they do not independently establish the correct daily price values for every row. Do not delete or rewrite the rows until the original vendor mapping and predecessor/successor lineage have been reconciled.

This is a meaningful Item 3 diagnostic resolution for the KIRLOSENG cluster, not a pass of the overall price acceptance gate. The overall 10% unexplained threshold remains unchanged. Next investigate the 28–29 July 2005 GLENMARK/HEG/JBMA/KPIL cluster against the official daily bhavcopies and point-in-time security identities.



## July 2005 synchronized-jump cluster — vendor-refetch detail (2026-12-02)

A targeted-refresh artifact from GitHub Actions run [46902686650](https://github.com/vishwasgarg5/QuantEdge/actions/runs/46902686650), on main commit `836d5273cc6e31d3e5c5c86fa8fd46b3c76444af`, provides the exact close observations used in the reconciliation. Artifact: `quantedge-targeted-price-refresh-46902686650` (artifact ID `15617355576`; ZIP digest `sha256:4573bbb9e409e262ec4f1bfac15e8e401c013269c2e0a9571602154d856a5af5`). The reconciliation CSV SHA-256 is `755a91be4768ed677bed9246b0b01548ce2f61b40d2a59fd717de90629704d31`.

| Date | Vendor ticker | Previous close | Close | Close ratio | Refetch result |
|---|---|---:|---:|---:|---|
| 2005-07-28 | GLENMARK.NS | 77.5625 | 310.25 | 4.0000x | exact close match |
| 2005-07-28 | HEGAM.NS | 28.8999996 | 144.5 | 5.0000x | exact close match |
| 2005-07-28 | JBMA.NS | 1.5012660 | 20.0166664 | 13.3332x | exact close match |
| 2005-07-28 | KPIL.NS | 2.5404999 | 50.8100014 | 20.0000x | exact close match |
| 2005-07-29 | GLENMARK.NS | 310.25 | 77.25 | 0.2490x | exact close match |
| 2005-07-29 | HEGAM.NS | 144.5 | 30.2099991 | 0.2091x | exact close match |
| 2005-07-29 | JBMA.NS | 20.0166664 | 1.5181330 | 0.07584x | exact close match |
| 2005-07-29 | KPIL.NS | 50.8100014 | 2.5543001 | 0.05027x | exact close match |

All eight targeted refreshes succeeded; cached and refreshed closes and previous closes match exactly in this vendor feed. The artifact's row-fetch timestamp status is `legacy_row_fetch_timestamp_unavailable` for these rows. The reconciliation artifact contains close-level values, not independently verified exchange OHLCV rows or point-in-time ISIN/series evidence.

**Evidence boundary:** this confirms reproducibility within the refreshed Yahoo Finance feed only. It does not prove that the 2005 exchange closes are correct, establish the original cache-ingestion time, or rule out a vendor adjustment/data-mapping defect. The official NSE daily archives for 28-Jul-2005 and 29-Jul-2005 were attempted but were inaccessible from the current retrieval environment; no ZIP/CSV bytes or source-file hashes were obtained. SEBI's curated equity-cash-market directory independently identifies NSE security-wise price-volume data as the relevant source route: https://www.sebi.gov.in/curation/equity_cash_market.html.

**Disposition unchanged:** all eight observations remain unexplained and quarantined. Do not relabel them as corporate actions, do not count this vendor refetch as primary-source verification, and do not alter the 10% acceptance threshold. Next evidence required: acquire both official daily bhavcopies (or another explicitly classified primary exchange/issuer record), extract symbol, series, ISIN, date, previous close, OHLC, quantity and trades for all four securities, hash the original archive and extracted CSV, then reconcile each row against effective-dated security identity and issuer/exchange corporate-action notices.
