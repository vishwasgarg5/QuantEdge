# Item 3 — primary-source acquisition log

Date: 2026-12-02  
Status: **NSE primary-file acquisition blocked; owner-approved India VIX source-trust subset recorded separately in the residual investigation**

## Scope requested

This acquisition batch covers:

- 2005-07-28 and 2005-07-29 NSE equity bhavcopies, needed for GLENMARK, HEG, JBMA and KPIL (8 security/date observations across 2 daily files).
- Historical identity evidence for the eight rows previously labelled KIRLOSENG (2007-10-25 through 2010-06-24). Official NSE listing notices now establish that these dates predate KIRLOSENG/ISIN INE146L01010 trading; 2010-06-24 belongs to the distinct KIRLOSIND/ISIN INE250A01039 identity. See `item-3-residual-investigation.md`. Daily files may still be useful to trace the predecessor series, but they must not be treated as KIRLOSENG price records.
- NSE India VIX historical rows for 2009-06-17, 2015-08-24, 2024-08-05 and 2025-04-07 (4 index observations).

## Official source routes identified

- NSE historical reports directory: https://www.nseindia.in/static/resources/historical-reports-capital-market-daily-monthly-archives
- NSE all-reports page: https://www.nseindia.in/all-reports/
- NSE security-wise historical archive: https://www.nseindia.in/report-detail/eq_security
- NSE India VIX historical page: https://www.nseindia.in/reports-indices-historical-vix
- SEBI's official source directory links security-wise historical price-volume data to NSE and BSE: https://www.sebi.gov.in/curation/equity_cash_market.html

NSE's historical reports directory explicitly lists both security-wise price-volume archives and historical India VIX. NSE's all-reports page says the old CM Bhavcopy and Common Bhavcopy formats were discontinued from 2024-07-08; the legacy CM format is therefore applicable to all equity dates in this request.

## Candidate archive URLs

Legacy NSE daily bhavcopy URL convention, independently corroborated by public downloader documentation:

`https://nsearchives.nseindia.com/content/historical/EQUITIES/{YYYY}/{MON}/cm{DD}{MON}{YYYY}bhav.csv.zip`

Exact daily files:

| Date | Candidate official archive |
|---|---|
| 2005-07-28 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2005/JUL/cm28JUL2005bhav.csv.zip |
| 2005-07-29 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2005/JUL/cm29JUL2005bhav.csv.zip |
| 2007-10-25 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2007/OCT/cm25OCT2007bhav.csv.zip |
| 2009-05-25 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2009/MAY/cm25MAY2009bhav.csv.zip |
| 2009-05-26 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2009/MAY/cm26MAY2009bhav.csv.zip |
| 2009-06-26 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2009/JUN/cm26JUN2009bhav.csv.zip |
| 2009-06-29 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2009/JUN/cm29JUN2009bhav.csv.zip |
| 2009-07-03 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2009/JUL/cm03JUL2009bhav.csv.zip |
| 2009-07-06 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2009/JUL/cm06JUL2009bhav.csv.zip |
| 2010-06-24 | https://nsearchives.nseindia.com/content/historical/EQUITIES/2010/JUN/cm24JUN2010bhav.csv.zip |

The legacy archive pattern is also documented by the public `jugaad-data` implementation and NSE data-source references. This corroborates the retrieval convention only; it does not establish that any target file exists or has been downloaded.

## India VIX retrieval route

NSE's official Historical Data - India VIX page provides a date-range query and CSV download. A documented NSE endpoint family is `/api/historicalOR/vixhistory?from=DD-MM-YYYY&to=DD-MM-YYYY`; a second NSE client documents the equivalent VIX history API route. The intended date-scoped requests are:

| Date | From | To |
|---|---|---|
| 2009-06-17 | 17-06-2009 | 17-06-2009 |
| 2015-08-24 | 24-08-2015 | 24-08-2015 |
| 2024-08-05 | 05-08-2024 | 05-08-2024 |
| 2025-04-07 | 07-04-2025 | 07-04-2025 |

Official page: https://www.nseindia.in/reports-indices-historical-vix

## Retrieval attempts and outcome

- Attempted direct HTTP GET of the NSE archive host for 2005-07-28 and 2009-05-25 using a browser user-agent and NSE all-reports referer. Both failed before HTTP response because the execution environment could not resolve `nsearchives.nseindia.com` (DNS `NameResolutionError`).
- Attempted the official archive URLs through the web retrieval interface for 2005-07-28, 2005-07-29, 2009-05-25 and 2009-06-26. The interface returned inaccessible/internal-error responses.
- Attempted date-scoped NSE India VIX API requests for all four requested dates. The web retrieval interface returned inaccessible/internal-error responses.
- Attempted the NSE historical VIX page itself; the page loaded but its interactive date-range/download control did not expose a CSV or historical rows in the available page extraction. The page currently rendered "No Records" for its default view, which is not evidence that the requested historical dates have no data.
- No NSE ZIP/CSV/API payload was acquired. No source bytes exist in the working environment; consequently no NSE source-file SHA-256 can honestly be reported. The repository owner subsequently approved the supplied India VIX source/table values as trusted for model-progress purposes; see `item-3-residual-investigation.md`. That owner approval is a separate provenance tier and does not convert those values into independently acquired NSE files.

## Required next acquisition action

Retry from a network environment with working NSE DNS and session access (or use NSE's licensed historical-data delivery). Fetch each daily file at a conservative rate, retain the original archive and extracted CSV, and record URL, UTC retrieval timestamp, HTTP status, byte size, SHA-256 for both archive and CSV. For each target equity row, preserve symbol, series, ISIN, trade date, previous close, open, high, low, close, traded quantity and trades. For India VIX, preserve date, open, high, low, close and previous close where supplied.

Do not use Yahoo, third-party mirrors, or secondary monthly summaries as substitutes for the requested official exchange records. If an official archive is unavailable, record the exact HTTP status and use an alternate exchange/issuer primary record only with an explicit source classification.

## Decision

**NSE primary-file acquisition not completed.** The owner-approved India VIX subset and KIRLOSENG point-in-time identity finding are handled in `item-3-residual-investigation.md`; the remaining equity anomalies still require evidence. The 10% unexplained-jump acceptance threshold and research gates remain unchanged. No training, PR merge or production promotion is authorized.
