# Item 2 — same-snapshot price-cache reconciliation evidence

Status: **diagnostic execution verified; data-quality acceptance not passed**

## Source run

- GitHub Actions run: [46897119357](https://github.com/vishwasgarg5/QuantEdge/actions/runs/46897119357)
- Workflow orchestration commit: `9f39901a7d8133d6da68a7e0ef379c5a22ef5151`
- Run artifact ID: `15614606112`
- Artifact files: `price_jump_reconciliation.csv`, `price_jump_reconciliation.json`

The reconciliation step ran in the daily-ingestion job immediately after cache ingestion, against the same runner's cache. The diagnostic did not write refreshed prices back to the cache; refreshed vendor history was held in memory.

## Snapshot identity

The before and after fingerprints matched exactly:

| Field | Value |
|---|---:|
| Max date | 2026-12-01 |
| Tickers | 303 |
| Rows | 1,117,422 |
| Parquet partitions | 54,722 |
| Partition-list SHA-256 | `f74eb3cc3f28fdd9aeda933956ca0204d5fe0580720f72ef228a47d05a22e0a4` |
| Partition-content SHA-256 | `fe4d87536f22c73deef9bc1ea5c61e14a28c02a02666da2fae8c64497157e67f` |

## Reconciliation results

All 128 detected jump windows have one of the four required final classifications.

| Final classification | Count |
|---|---:|
| Stale-partition mismatch | 92 |
| Dividend explained | 3 |
| Split explained | 0 |
| Unexplained | 33 |
| **Total** | **128** |

The run refetched 64 tickers. There were 95 jump rows with complete refreshed history and 33 rows with incomplete history; no explicit refetch exceptions occurred. All 33 incomplete-history rows remain **unexplained**, with evidence that refreshed history did not contain both cached jump dates. They have not been reclassified as stale or corporate-action explained.

## Interpretation and boundary

- Item 2 is verified as a same-fingerprint, before/after diagnostic with complete per-window classification and conservative treatment of failed/incomplete refreshes.
- This does **not** mean the price data is clean or accepted.
- The 33 unexplained windows are 33 / 128 = **25.78125%**.
- The separately pre-registered Item 3 acceptance rule is at most 10% unexplained after reconciliation. With 128 baseline windows, the integer maximum is 12; the observed 33 fails.
- No price acceptance or model-training authorization follows from this evidence.

The `price_reconciliation_verified` gate records that the reconciliation procedure and same-snapshot evidence have been verified. The independent `price_acceptance_rule_verified` and `row_window_quarantine_verified` gates remain false. Monthly retraining remains disabled by the remaining research gates.
