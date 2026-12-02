# QuantEdge

QuantEdge is an evidence-first quantitative research and stock-selection system for Indian equities. Its target is to rank the Nifty 500 after each NSE close and identify five stocks with the highest estimated probability of returning more than 5% over the next ten trading sessions.

## Current implementation

Milestone 1 establishes the single configuration file, raw-price ingestion, monthly Parquet partitions, conservative cleaning, partition loading and data-quality reporting. Later capabilities are deliberately not represented as complete until implemented and tested.

## Data and corporate actions

Yahoo Finance data is downloaded with `auto_adjust=False`. The stored rows retain OHLCV, Adj Close, dividends, stock splits and the calculated adjustment factor (Adj Close / Close). A periodic full-history refresh is required because historical adjusted values and corporate-action records can change. Raw Yahoo prices are not an exchange-certified record; large moves are flagged for action review.

The intended market context symbols are `^NSEI`, `^INDIAVIX` and `^GSPC`. The Nifty index calendar will define NSE sessions; missing Nifty bars must result in a clean skip, not a fabricated trading day.

## Data limitations

Historical index constituents have survivorship bias: the current Nifty 500 list does not reconstruct delisted or removed securities, and Yahoo Finance coverage is not complete or guaranteed. Historical universe results must therefore not be presented as unbiased evidence. Live paper trading is necessary to collect prospective evidence. Yahoo data quality, corporate-action adjustments, short evaluation windows and market regime changes can all affect results.

## Research integrity

No feature may use information unavailable at its signal close. The intended trade enters at the next session open and exits after ten trading sessions. Walk-forward validation, a final untouched holdout, calibration and comparisons against simple baselines are mandatory before claiming an edge. If the model does not beat baselines, reports must say so. This project is paper-trading only; it does not place live orders.

## Running tests

```bash
python -m pip install -r requirements.txt
pytest -q
```

All modelling, trading-cost, retraining, liquidity, selection and automation settings belong in `config/settings.yaml`.


## Universe and liquidity (Milestone 2)

The current Nifty 500 EQ constituent list is saved as a dated monthly snapshot with a last-known snapshot fallback. This is a prospective monthly universe, not a reconstruction of historical index membership; historical backtests must disclose survivorship bias. Large/mid/small categories are assigned separately for each date from trailing 60-session average traded value ranks, not today's market capitalization. Liquidity checks produce an exclusion audit and never delete source securities.


## Features and labels (Milestone 3)

Technical features are calculated using only data available by each NSE close. Cross-sectional percentile ranks are calculated within each date; market context includes same-session Nifty/VIX and the latest S&P 500 close strictly before the NSE session date. Forward targets enter at the next session open and use close(t+11) for the ten-session horizon. Filled rows are excluded as feature signals and filled entry/exit endpoints cannot be labeled.


## Validation and baselines (Milestone 4)

Expanding walk-forward folds split by calendar date, never by row. The embargo is at least the configured gap and at least the forward-label maturity interval (horizon + one session), so training outcomes cannot reach into validation. Four baselines are implemented: 20-session momentum, low 20-session volatility, seeded random selection and a logistic-regression pipeline whose median imputation and scaling are fitted on training rows only. Ranking reports include daily precision@5, base rates, forward returns, severe-loss share, Spearman rank correlation, and probability metrics when probabilities exist.


## Model training and calibration (Milestone 5)

The primary model is a shallow, regularized CPU LightGBM classifier. Hyperparameter candidates are sampled reproducibly from the single config file and evaluated only on expanding walk-forward folds. A candidate is marked promotion-eligible only when it wins on at least two folds; otherwise review is required. Probability calibration supports isotonic and Platt methods and is fitted only on out-of-fold predictions. The final three-year holdout is split once by date with a label-maturity embargo and must not be used for tuning. No model edge or holdout result is claimed until real historical data has been ingested and evaluated.


## Backtesting (Milestone 6)

Backtests enter at the next session open and exit at close(t+h+1), matching the supervised label definition. Round-trip costs apply brokerage on both sides, STT once, exchange charges and cap-dependent slippage on both sides. Circuit-limited opens are skipped. Each signal day uses a fixed tranche; a new tranche is skipped while all configured tranches remain active, so capital is never reused. This capacity rule is important because the t+11 exit convention can overlap one more session than a simple ten-tranche daily schedule. Benchmark runners compare equal-weight current-universe Nifty 500 constituents, the ^NSEI Nifty 50 index, and seeded random top-5 selections using the same execution engine; historical constituent survivorship bias remains.


## Daily scoring and paper trading (Milestone 7)

The daily scorer ranks only eligible, unfilled rows from the latest NSE session and emits top-5 and top-30 CSVs with calibrated probabilities. The paper ledger is idempotent and records entry at the next open and outcome at close(t+h+1), marking picks pending/open until their exit data exists. Rolling drift monitoring compares matured paper precision with a supplied baseline and checks calibration error against the configured limit. Paper tracking never places orders.


## Daily automation and dashboard

The daily GitHub Actions job runs at 17:00 Asia/Kolkata on weekdays. It updates Yahoo Finance history, backfills at most 50 previously unseen constituents per run, skips scoring when no current NSE Nifty bar exists, creates compact top-5/top-30 outputs and updates the paper ledger. Price partitions and model artifacts are stored in the Actions cache rather than committed to git. A static GitHub Pages dashboard is deployed from the daily job, and a weekly keepalive job refreshes a small marker to prevent scheduled workflows from being disabled for inactivity.

A champion model is required before daily picks can be generated. Monthly champion/challenger retraining is not yet wired into automation; the current workflow does not claim predictive edge. The first full Nifty 500 backfill may require multiple weekday runs and Yahoo Finance can throttle requests. Historical data is based on current constituents and therefore has survivorship bias.


## Daily automation and dashboard

The daily GitHub Actions job runs at 17:00 Asia/Kolkata on weekdays. It updates Yahoo Finance history, backfills at most 50 previously unseen constituents per run, skips scoring when no current NSE Nifty bar exists, creates compact top-5/top-30 outputs and updates the paper ledger. Price partitions and model artifacts are stored in the Actions cache rather than committed to git. A static GitHub Pages dashboard is deployed from the daily job, and a weekly keepalive job refreshes a small marker to prevent scheduled workflows from being disabled for inactivity.

A champion model is required before daily picks can be generated. Monthly champion/challenger retraining is not yet wired into automation; the current workflow does not claim predictive edge. The first full Nifty 500 backfill may require multiple weekday runs and Yahoo Finance can throttle requests. Historical data is based on current constituents and therefore has survivorship bias.


## Daily automation and dashboard

The daily GitHub Actions job runs at 17:00 Asia/Kolkata on weekdays. It updates Yahoo Finance history, backfills at most 50 previously unseen constituents per run, skips scoring when no current NSE Nifty bar exists, creates compact top-5/top-30 outputs and updates the paper ledger. Price partitions and model artifacts are stored in the Actions cache rather than committed to git. A static GitHub Pages dashboard is deployed from the daily job, and a weekly keepalive job refreshes a small marker to prevent scheduled workflows from being disabled for inactivity.

A champion model is required before daily picks can be generated. Monthly champion/challenger retraining is not yet wired into automation; the current workflow does not claim predictive edge. The first full Nifty 500 backfill may require multiple weekday runs and Yahoo Finance can throttle requests. Historical data is based on current constituents and therefore has survivorship bias.
