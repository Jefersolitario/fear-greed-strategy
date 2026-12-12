# fear-greed-strategy

Buy bitcoin when the Crypto Fear & Greed index is low. This repository holds the backtest, the paper-trading
job and the published results that the portfolio dashboard reads
([portfolio-trading-strategies](https://github.com/Jefersolitario/portfolio-trading-strategies)).

**Status: paper trading only. No real orders are sent.**

## The rules

| | Paper traded | Rule |
|---|---|---|
| `fng10_hold` | no | Buy 1,000 USD of BTC on every day the index is below 10. Never sell. |
| `fng20_below_2y_avg` | no | Buy 1,000 USD on every day the index is below 20, if the previous close was below its 730-day average. Never sell. |
| `fng20_hold` | no | Buy on every day the index is below 20. |
| `cmc_le10_sell80_binance` | yes, the portfolio | The same rule as the next line, read on CoinMarketCap's Fear and Greed index, one day late: the value of the day before decides. |
| `fng_le10_sell80_binance` | yes, monitoring only | Buy 1,000 USD on every day the index is 10 or lower. Sell everything on the first day it is at or above 80. |
| `fng_le15_sell80_binance` | yes, monitoring only | The same with 15 as the threshold. Published for comparison; dashboards keep it out of portfolio totals. |
| `fng10_sell80` | no | The same with a strict threshold: buy only when the index is below 10. |
| `fng20_mayer` | no | Buy below 20, if the previous close was more than 20% under its 200-day average. |

Only `cmc_le10_sell80_binance` (until 12 Dec 2026 `cmc_le10_sell80`, see below) is in the portfolio, since 21 Nov 2026. That day the owner moved the portfolio from
Alternative.me's index to CoinMarketCap's. A rule on another index is a different rule, so it has a new id, its own
backtest and a paper book that starts flat; `fng_le10_sell80` keeps running for comparison. The section on
CoinMarketCap's index below says what the evidence for the move is, and it is thin.

Until 18 Nov 2026 the rule in the portfolio bought strictly below 10; it was
changed to include 10 before any paper fill had happened, and it got a new id because a different rule has a
different history. The hold rules were dropped on 17 Nov 2026: their Sharpe on dollar PnL is
about 0.25 and their drawdowns are larger than their profits. They stay in the backtest table as tested variants.

Conventions, the same in the backtest and in paper trading:

- Alternative.me's value stamped day D is published around 00:00 UTC on D. The buy is filled at the **UTC close of D**.
- CoinMarketCap's daily value is, in its own words, the value at 12am UTC, and nothing says when a day's value is
  published. The rule on it therefore waits a day: the value stamped D-1 decides the trade at the UTC close of D.
- Price filters use the close of D-1 only.
- 10 bps cost per side, cash earns 0%, PnL = BTC value + sale proceeds - dollars put in.
- Prices: the UTC daily close. New days are priced on **Binance spot BTCUSDT** (the daily candle closes at 00:00 UTC),
  the venue the owner trades on (decided 12 Dec 2026; the first Binance day is the first day the scheduled job
  appends after that change reached `main`). BTCUSDT is quoted in Tether, so from the switch on a "dollar" in
  the books is a USDT. Days stored before the switch keep the close they were stored with (see *Data*). The
  published backtest is priced on Binance's daily closes; the table just below is the original one, on the stored closes.
- Paper books start flat on `paper_start` in `strategies.toml`. Backtest lots are not carried over. A book that
  moved to a new id (`formerly`) is not restarted: it keeps its paper days and positions.

## Backtest, 1 Feb 2018 to 14 Nov 2026

| Rule | Buys | PnL | Return on money in | Sharpe | Sortino | Max drawdown | Placebo p |
|---|---|---|---|---|---|---|---|
| F&G under 10, hold | 42 | +$107,780 | +257% | 0.25 | 0.36 | -$135,139 | 0.40 |
| F&G under 20, below 2-year average | 228 | +$991,848 | +435% | 0.27 | 0.39 | -$1,181,455 | 0.16 |
| F&G under 20, hold | 350 | +$1,567,975 | +448% | 0.25 | 0.36 | -$1,895,742 | 0.14 |
| F&G 10 or lower, sell all at 80 | 69 | +$41,610 | +60% | 0.75 | 1.19 | -$10,403 | n/a |
| F&G 15 or lower, sell all at 80 | 244 | +$153,811 | +63% | 0.85 | 1.36 | -$29,987 | n/a |
| F&G under 10, sell all at 80 | 42 | +$24,392 | +58% | 0.68 | 1.07 | -$7,675 | n/a |
| F&G under 20, Mayer below 0.8 | 237 | +$1,079,517 | +455% | 0.26 | 0.37 | -$1,294,473 | 0.18 |

Sharpe and Sortino are on daily dollar PnL from the first buy, times the square root of 365, zero risk-free
rate. Max drawdown is the largest peak-to-trough fall of cumulative PnL. Placebo p is the share of circular
date-shifts of the buy days that end with at least as much PnL.

### How much to believe it

- **The evidence for an edge is weak.** No hold rule beats its own date-shifted placebo at the usual 5% level
  (p 0.14 to 0.40). Buying the same number of dollars on random days did about as well.
- **One period carries the result.** About 93% of the base rule's PnL comes from lots bought in 2018 to 2020.
  Lots bought since 2024 are slightly underwater (about -$10K).
- **The price filters do not add return.** They cut the dollars at risk by about a third; return per dollar
  is unchanged (435% and 455% against 448%).
- **Sharpe on dollar PnL understates an accumulate-and-hold rule** because the position keeps growing. Per
  dollar at risk the base rule's Sharpe is 0.68.
- **The sell-at-80 Sharpe of 0.68 rests on three closed round trips,** and it is measured on dollar PnL, which
  flatters a rule that is in cash on 44% of days. Per dollar at risk its Sharpe is 0.45, below the hold rules.

Paper trading exists to find out whether any of this holds on days nobody has seen yet.

## CoinMarketCap's index, 30 Jun 2023 to 20 Nov 2026

CoinMarketCap's index starts on 29 Jun 2023, so this is all the history there is: 3.4 years and one cycle. Both
books below start flat on that day and use the rule "10 or lower, sell all at 80".

| Index | Buys | Sales | PnL | Return on money in | Sharpe | Max drawdown |
|---|---|---|---|---|---|---|
| CoinMarketCap, value of the day before | 11 | 1 | +$899 | +8.2% | 0.32 | -$3,292 |
| Alternative.me, value of the day | 35 | 0 | -$5,026 | -14.4% | -0.36 | -$13,103 |

- **The whole difference is one sale.** CoinMarketCap's index reached 80 to 82 on 24 to 27 Aug 2026 and the book was
  sold at 78,500. Alternative.me's index read 65 to 74 on those days and has peaked at 79 since its first buy here.
- **Its buys were not better.** Alternative.me's buys closed with CoinMarketCap's sale make +$4,048 (+11.6%).
- **The sell level is what is fragile.** Selling at 75 instead of 80 on Alternative.me's index makes +$7,851 (+22.4%)
  over the same days.
- **Three buy episodes and one sale are not evidence** that one index is better than the other. The published
  backtest of this rule can never be longer than the index itself.

The two indexes agree most of the time (correlation 0.90). CoinMarketCap's was at 10 or lower on 12 days,
Alternative.me's on 35, and 7 of those days are shared. Sharpe is measured from each book's first buy, as in the
table above; `research/cmc_backtest.py` reproduces the rest and reports Sharpe over the whole window instead
(0.17 and -0.25).

## The switch to Binance prices, 12 Dec 2026

The owner trades on Binance, so the books are now priced on Binance BTCUSDT instead of Coinbase BTC-USD, and the
backtest is re-priced on Binance's daily closes. Re-pricing the backtest changes published rows, so the three
published rules continue under new ids:

| Until 12 Dec 2026 | From 12 Dec 2026 | Role |
|---|---|---|
| `cmc_le10_sell80` | `cmc_le10_sell80_binance` | portfolio |
| `fng_le10_sell80` | `fng_le10_sell80_binance` | monitor |
| `fng_le15_sell80` | `fng_le15_sell80_binance` | monitor |

- **Same rules, same books.** Names, roles and `paper_start` are unchanged. The paper book does not restart: every
  paper day published under the old id is carried over unchanged (same date, PnL, capital and fills), with the
  positions bought so far, and new days are priced on Binance. The publisher checks this on every run
  (`formerly` in `strategies.toml`) and stops if a carried day differs. Up to the switch day the portfolio's paper
  PnL on the dashboard is exactly what it was.
- **The backtest rows are new.** The new ids' backtest rows, and `backtest_summary.parquet` for every variant, are
  priced on `data/binance_btcusdt_history.csv` (Binance's daily closes from 17 Aug 2017, fetched on 12 Dec 2026).
  Paper books stay priced on the stored closes in `data/inputs_snapshot.csv` and `data/live_daily.csv`.
- **The old ids are an archive.** `results/cmc_le10_sell80/`, `results/fng_le10_sell80/` and
  `results/fng_le15_sell80/` stay exactly as last published, with their Coinbase-priced days; they are no longer in
  `index.json`, the publisher never writes or deletes them, and the dashboard no longer lists them.

- **The switch day books a small price gap.** That day the position is marked on a Binance close after being marked
  on a Coinbase close the day before. On the 26 days both are known (15 Nov to 10 Dec 2026) Binance closed a median
  12 bps above Coinbase (-1 to +23 bps). On the positions of 10 Dec that is about +$21 for the portfolio rule
  (17,300 of BTC), +$11 and +$23 for the two monitoring rules (8,600 and 18,800), at most about $45.
  It is booked as PnL of the switch day: taking it out would need either a second price for an already stored day
  or a PnL that no longer equals BTC value + sale proceeds - money put in.
- **USDT is not USD.** That 12 bps median is mostly Tether's price in dollars: over those days a USDT was worth
  about 0.9988 USD.
- **The backtest on Binance closes changes almost nothing.** Same buy and sale days for every rule (the index picks
  the days; the price only sets the fill), PnL within 0.9%, Sharpe and Sortino within 0.01. Table below, as
  published until 12 Dec (stored closes) / as published now (Binance), each rule over its own backtest window;
  `research/binance/` has the scripts and the full table.

| Rule | Window | Buys | PnL | Return on money in | Sharpe | Sortino | Max drawdown |
|---|---|---|---|---|---|---|---|
| F&G under 10, hold | 2018-02-01 to 2026-11-17 | 42 / 42 | +$109,540 / +$109,248 | +260.8% / +260.1% | 0.26 / 0.25 | 0.37 / 0.37 | -$135,139 / -$134,236 |
| F&G under 20, below 2-year average | 2018-02-01 to 2026-11-17 | 231 / 231 | +$1,006,168 / +$1,001,521 | +435.6% / +433.6% | 0.28 / 0.27 | 0.40 / 0.39 | -$1,181,455 / -$1,171,419 |
| F&G under 20, hold | 2018-02-01 to 2026-11-17 | 353 / 353 | +$1,590,496 / +$1,586,379 | +450.6% / +449.4% | 0.26 / 0.26 | 0.37 / 0.37 | -$1,895,742 / -$1,883,101 |
| CMC F&G 10 or lower, sell all at 80 | 2023-06-30 to 2026-11-20 | 11 / 11 | +$899 / +$903 | +8.2% / +8.2% | 0.32 / 0.32 | 0.49 / 0.49 | -$3,292 / -$3,278 |
| F&G 10 or lower, sell all at 80 | 2018-02-01 to 2026-11-17 | 71 / 71 | +$41,950 / +$41,760 | +59.1% / +58.8% | 0.76 / 0.76 | 1.19 / 1.19 | -$10,403 / -$10,394 |
| F&G 15 or lower, sell all at 80 | 2018-02-01 to 2026-11-17 | 247 / 247 | +$154,819 / +$153,518 | +62.7% / +62.2% | 0.85 / 0.86 | 1.37 / 1.37 | -$29,987 / -$29,971 |
| F&G under 10, sell all at 80 | 2018-02-01 to 2026-11-17 | 42 / 42 | +$24,649 / +$24,501 | +58.7% / +58.3% | 0.69 / 0.69 | 1.08 / 1.08 | -$7,675 / -$7,668 |
| F&G under 20, Mayer below 0.8 | 2018-02-01 to 2026-11-17 | 237 / 237 | +$1,094,982 / +$1,089,939 | +462.0% / +459.9% | 0.26 / 0.26 | 0.38 / 0.37 | -$1,294,473 / -$1,283,541 |

The published windows run to the day before each paper start, so they are a few days longer than the table at the top
(to 14 Nov). Closes before Binance's first day (17 Aug 2017) are kept only to give the 200- and 730-day averages their
history; no fill happens before 1 Feb 2018. Daily close, Binance against the stored close, on 3,403 days from
17 Aug 2017 to 10 Dec 2026: median absolute difference 12.4 bps, 99th percentile 272 bps. The large ones are against
Coin Metrics' reference rate in 2017 and 2018 (largest: -1,080 bps on 23 Dec 2017); from 2023 the yearly median is 6 to 10 bps.

## How it runs

`.github/workflows/paper.yml` runs twice a day. It appends the last complete UTC day to
`data/live_daily.csv` (index from alternative.me, close from Binance's BTCUSDT daily candle, read from the public
market-data endpoint `data-api.binance.vision`, no key) and the
CoinMarketCap value that day was decided on to `data/cmc_live.csv`, recomputes the books and commits `results/`.
CoinMarketCap's keyless public API is used; if the repository has a secret named `CMC_API_KEY`, the keyed API is
used instead. Binance is the only price source: there is no fallback, so if it does not answer the run fails and the
next run fetches the missing closes (a daily close does not go away). A run that is late, skipped or repeated only delays the record: a day is appended only when all its
inputs are there, and never out of order. Four guards stop a run instead of quietly rewriting history:

- a fetched value that disagrees with a stored input day, for either index or the close;
- a published day whose PnL would change (`--allow-restate` overrides this on purpose);
- a paper day of a retired id (`formerly`) that its successor would carry over changed or not at all;
- a paper day that would be added after results for that day were already published without it, which is what
  happens when a rule is merged after its `paper_start`. The message says which `paper_start` to set;
- three complete days in a row that cannot be appended. The message says which input is missing.

GitHub runs schedules on a best-effort basis and switches them off in public repositories after 60 days
without repository activity. The daily commit counts as activity. If a schedule ever stops, use
*Actions → paper-trading → Run workflow*; the job catches up on every missing day.

```bash
pip install -e ".[dev]"
pytest -q                          # reproduces the audited backtest numbers (on the stored closes)
python -m fng.cli run              # recompute from stored inputs into ./results
python -m fng.cli run --fetch      # first append new complete days from the live sources
```

## Published results: the contract

Every strategy in the portfolio publishes the same files, so the dashboard needs no strategy-specific code.

```
results/
  index.json                   strategy ids, contract version, last update
  backtest_summary.parquet     one row per tested variant
  <strategy_id>/manifest.json  name, market, currency, days per year, start dates, code version, role
  <strategy_id>/daily.parquet  date, mode (backtest | paper | live), pnl, capital, n_trades
  <retired_id>/...             archive of an id another id took over from: unchanged, not in index.json
```

`pnl` is that day's PnL in the manifest currency. It is not cumulative and not a return: daily PnL is the one
form that adds up across strategies and re-bases to any date range. `capital` is the market value of open
positions at the close. The dashboard computes every statistic itself. A manifest `role` of `monitor` marks a
strategy that is published for comparison only and stays out of portfolio totals. A manifest `formerly` names the
retired id whose paper days a strategy carries over; `close_sources` says where the closes behind its days come from.

`--out` accepts any fsspec location, so the same command publishes to a bucket:
`python -m fng.cli run --fetch --out gs://<bucket>/fear-greed-strategy` (see [docs/gcs.md](docs/gcs.md)).

## Data

- `data/binance_btcusdt_history.csv`: Binance spot BTCUSDT daily closes, 17 Aug 2017 to 11 Dec 2026, from the
  public endpoint `data-api.binance.vision` (fetched from a GitHub Actions runner on 12 Dec 2026 with
  `research/binance/fetch_binance_closes.py`). Frozen. It prices the published backtest from 12 Dec 2026 on.
- `data/inputs_snapshot.csv`: the daily inputs behind the backtest until 12 Dec 2026, and the index values and
  price-filter history it still provides. Fear & Greed values are from
  [alternative.me](https://alternative.me/crypto/fear-and-greed-index/). Closes are Coin Metrics community
  reference rates to 23 May 2026 (CC BY-NC 4.0) and the Binance BTCUSDT 00:00 UTC price after that.
- `data/live_daily.csv`: days appended by the scheduled job. `close_source` says where each close is from:
  `coinbase_btcusd` (Coinbase BTC-USD daily candle) for 15 Nov 2026 to the switch, `binance_btcusdt` (Binance
  BTCUSDT daily candle) after it. Each manifest lists the same in `close_sources` for the days it publishes.
- The rows of `data/inputs_snapshot.csv` labelled `binance_btcusdt` (24 May to 14 Nov 2026) are whole-dollar prices
  that sit a median 7.5 bps below Binance's own daily candle closes (97% of days below, at most 22 bps). Where they
  came from exactly is not recorded. They are kept as they are, like every stored price.
- `data/cmc_snapshot.csv`: CoinMarketCap's daily Fear and Greed values from 29 Jun 2023 to 20 Nov 2026, downloaded
  from its keyless public API on 21 Nov 2026 with `research/fetch_cmc_fng.py`. `data/cmc_live.csv`: the values
  appended since, each one a day after its date.
- The index has 4 missing days in its own history (2018-04-14, 2018-04-15, 2018-04-16, 2024-10-26). A day without a value is a day without a signal.

## research/

The scripts behind the numbers above, kept as they were run: the original backtest, its independent
recomputation and sensitivity checks, and the cycle-indicator study. They read raw files that are not
redistributed here, so they document the work rather than run out of the box. The two CoinMarketCap scripts
(`fetch_cmc_fng.py`, `cmc_backtest.py`) do run as they are, and so does `research/binance/`:
`fetch_binance_closes.py` downloaded `data/binance_btcusdt_history.csv` from a GitHub Actions runner, and
`compare_backtest.py` compares the backtest on the stored closes with the one on Binance closes and writes the tables.
