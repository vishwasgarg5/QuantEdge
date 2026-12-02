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
- `KIRLOSENG.NS` contributes 8 windows; several observations repeatedly print exactly ₹32.50, a strong stale/placeholder-price lead requiring independent bhavcopy confirmation.
- Four securities (GLENMARK, HEG, JBMA, KPIL) show large jumps on 2005-07-28 and near-reversals on 2005-07-29. This synchronized cross-security pattern is a high-priority common-source/history-adjustment lead, not proof of an exchange event.
- Three securities (ANANTRAJ, ARE&M, GMDCLTD) jump on 2006-12-18; two (CGCL, GPIL) jump on 2024-01-01. These date clusters should be checked against official corporate-action and security-identity records.
- BAJAJ-AUTO and BAJAJFINSV both jump on 2008-05-26; BAJAJFINSV also has a jump on 2008-03-14. Official Bajaj/NSE records confirm a demerger: the scheme's effective date was 20 Feb 2008, the record date was 25 Mar 2008, the ex-entitlement date was 14 Mar 2008, and the resulting BAJAJ-AUTO and BAJAJFINSV securities were listed from 26 May 2008. This is a verified corporate-action lead, but each affected price row still needs matching against official bhavcopy and the correct predecessor/successor security chain before reclassification. Sources: [Bajaj Auto's 23 May 2008 notice](https://legacy.bajajauto.com/press-release/pr_08-may-23.html), [NSE listing notice](https://nsearchives.nseindia.com/content/press/22052008.htm), [Bajaj demerger FAQ](https://www.bajajauto.com/pdf/demerger_news_bajaj%20_auto.pdf).
- INDIAMART has weekend-dated observations on 2019-10-27 (Sunday) and 2020-11-14 (Saturday). These are confirmed NSE Diwali Muhurat trading sessions, not by themselves timezone corruption. Sources: [NSE 2019 circular](https://nsearchives.nseindia.com/content/circulars/CMTR42403.pdf), [NSE 2020 circular](https://nsearchives.nseindia.com/content/circulars/CMTR46230.pdf). The prices still need to be checked against the relevant official session bhavcopies and corporate-action history.

## Method limitations found in code review

The current `reconcile_price_cache.py` final classifier checks only Yahoo `Stock Splits` and `Dividends` within a seven-calendar-day window. It does not consult an independent exchange corporate-action ledger, security-master/ISIN history, rights issues, bonus issues as a separately normalized event type, demergers, mergers, face-value changes, or successor/predecessor mappings. Therefore, “no split/dividend match” is not sufficient evidence that an event is economically unexplained.

The current classifier calls a row `stale-partition-mismatch` when either refreshed Close differs from cached Close by more than 1%. That is a useful cache discrepancy signal, but Yahoo refreshed data is not an independent exchange source. It must not be treated as authoritative proof that the cache is stale or that the refreshed value is correct.

## Required verification sequence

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
