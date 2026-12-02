# QuantEdge target definition

Status: **documented from the existing README, settings and label implementation; implementation-wide verification remains open**

## Signal timestamp and information cutoff

A signal is formed after the close of NSE session **t**. Features may use information available by that NSE close only.

- Nifty and India VIX market context use the corresponding NSE session observations.
- The S&P 500 input is the latest S&P 500 close strictly earlier than the NSE session date. A same-calendar-date US close is excluded because it occurs after the NSE close.
- No future or subsequently revised information may be used to form the signal.

## Entry, holding convention and exit

- **Entry:** open of the next NSE trading session, indexed **t+1**.
- **Holding convention:** ten trading sessions, using the repository's explicit endpoint convention below.
- **Exit:** close of NSE session **t+11**.
- **Forward return:** adjusted exit close divided by adjusted entry open, minus one, where the adjusted-price factor is available; otherwise the implementation's raw-price fallback applies and must be disclosed.

For horizon setting `h = 10`, the implementation endpoint offsets are `entry = shift(-1)` and `exit = shift(-(h + 1))`. This is the existing repository convention; do not replace it with close(t+10), close(t+10) / open(t+1), or a ten-row offset.

The binary label is 1 only when the forward return is strictly greater than the configured target return (currently 5.0%); otherwise it is 0. Rows with missing or filled signal, entry or exit observations are not label-eligible.

## Required consistency

The same target convention must be used by:
- feature/label dataset construction;
- walk-forward and final-holdout evaluation;
- backtest entry and exit simulation;
- daily scoring and paper-trade maturity.

Any disagreement between these components and this specification is a blocking defect. Do not silently alter the target to make components agree.

## Source references

- `README.md`: Features and labels; Backtesting; Daily scoring and paper trading.
- `config/settings.yaml`: `labels.horizon_trading_days`, `labels.entry_price`, `labels.exit_price`, and `labels.target_return_pct`.
- `src/quantedge/labels/build_forward_labels.py`: shift offsets and filled-endpoint exclusions.
- `src/quantedge/features/build_features.py`: strict-prior S&P 500 as-of join (`allow_exact_matches=False`).

## Verification status

The README, settings and label implementation agree on next-session-open entry and close(t+11) exit for a ten-session horizon. The feature implementation uses a strictly earlier S&P 500 close. Independent tests across backtesting, scoring and paper-ledger maturity are still required before declaring the full target pipeline verified.
