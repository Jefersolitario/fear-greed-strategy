# Pre-registration: does copying big Bitcoin whale moves make money?

Written 2026-11-29, before any signal was put next to any return. At this point only the data audit has been run
(`scripts/a0` to `a3`, logs in `logs/`): column inventories, revision counts and publication lags. No forward return,
no regression and no rule PnL has been computed.

## Question

The owner's idea: when a big address (a whale, who may own several addresses) makes a big move, copy its direction.
Start with Bitcoin.

## Data that can be reached from here

1. Coin Metrics community file `csv/btc.csv`, fork `wds33817/data`, 1,948 committed versions, last one 2025-06-19.
   Whale columns (present from the version of 2021-05-07, with back-history to 2010):
   supply held by addresses with at least 100, 1K, 10K BTC (`SplyAdrBalNtv100`, `SplyAdrBalNtv1K`, `SplyAdrBalNtv10K`)
   and by the 100 richest addresses (`SplyAdrTop100`). Audit: zero revised cells in 1,482 versions.
   Licence CC BY-NC 4.0 (research use here).
2. Open Bitcoin Metrics, `obm_spent_value_ge365d_btc_daily` (BTC spent after at least 365 days unspent), full-node
   derived, to 2026-11-24. Audit: zero revised cells in 176 versions since 2026-05-15; the newest row is a median
   4.1 days behind the commit. Licence CC BY 4.0.
3. Price: Coin Metrics `PriceUSD` (daily, fixed at the end of the UTC day) to 2026-05-23, then the closes stored in
   `Jefersolitario/fear-greed-strategy` (Binance, Coinbase) to 2026-11-28.

What this data is not: it is address-level, not entity-level. One whale with many addresses, an exchange cold wallet
and an ETF custodian are not told apart, and an internal reshuffle looks like a move. Transaction-level alerts
(Whale Alert) and entity-labelled flows are not reachable from this environment. A null here is a null for the free
address-level proxy.

## Family A: copy the balance changes of big addresses

Cohorts (5): `ge100` (>= 100 BTC), `ge1k` (>= 1K), `ge10k` (>= 10K), `band1k_10k` (ge1k minus ge10k), `top100`.

For cohort c and day D (state at the end of UTC day D):
- `share_c(D)` = cohort supply / current supply (`SplyCur`).
- `d1 = share(D) - share(D-1)`, `d7 = share(D) - share(D-7)`.
- Regression signal: robust z-score `rz = (d - median) / (1.4826 * MAD)` over the 365 days ending D-1, clipped to +-4.
- Big move (event): `|d1(D)|` above the 95th percentile of `|d1|` over the 365 days ending D-1. Direction = sign of d1.

Timing (primary): the state of day D is traded at the UTC close of D+1 (24 hours after the day ends; the public file
had it by then on about 98% of days). Forward return over h days = ln P(D+1+h) - ln P(D+1), P = close.

Tests (30 per sample): 5 cohorts x {d1, d7} x h in {1, 7, 30}.
- OLS of the forward log return on `rz`; Newey-West errors with h + 5 lags.
- Placebo p (the p-value that counts): circular shift of the signal against returns by a random offset of at least
  60 days, 2,000 draws, two-sided on |t|.
- Benjamini-Hochberg at q = 0.10 across the 30 tests, on the placebo p.
- The hypothesis is one-sided (copy = positive slope). A significant negative slope is a different idea (fade the
  whales) and is reported as a lead, never as confirmation.

Rules (15, "copy for H days", H in {1, 7, 30}, per cohort):
- Position decided at the close of D+1 = direction of the most recent big move among days D-H+1..D, else flat.
- Long/short is primary. Long/flat (shorts replaced by cash) is secondary.
- 10 bps per side on every change of position, notional 1, cash earns 0%, no leverage, no market impact.
- Reported: annual return, Sharpe (daily, sqrt 365), max drawdown, share of days in the market, number of trades,
  buy-and-hold on the same days, and a placebo p = share of 2,000 circular shifts of the position series (offset
  at least 30 days) whose Sharpe is at least as high.

Samples:
- V (headline, owner's rule from the on-chain study): decision days whose signal was published in real time,
  2021-05-07 to 2025-06-18. The z-score warm-up uses the back-history, which the audit shows unchanged since its
  first publication.
- L (secondary): 2012-01-01 to 2025-06-18. Reproducible from the chain and never revised since 2021-05, but nobody
  can check it against a file published before 2021. Sub-periods 2012-2016, 2017-2020, 2021-2025.

Supplementary, not in the family:
- Own-node timing: traded at the close of D (zero latency, an upper bound).
- Same-day relation (signal D against the return of day D): a description, not a forecast.
- Whale signal with price controls (z-scored 7- and 30-day past returns).
- Non-overlapping periods for h = 7 and 30.

## Family B: old coins on the move (dormant whales)

Signal: `x(D)` = BTC spent after >= 365 days unspent / supply. Event: x(D) above the 95th percentile of the 365 days
ending D-1. Regression signal: robust z of ln(1e-9 + x), same window and clip.
Hypothesis: old holders moving coins is distribution, so forward returns are lower (negative slope). "Copying" means
being out of the market, or short, for H days after an event.
Tests (3): h in {1, 7, 30}, timing as in family A (close of D+1; needs an own node or a faster source).
Sensitivity: the free source's real delay (close of D+5).
Rules (3): long except flat for H days after an event, against buy-and-hold, same costs, same placebo.
Sample: 2012-01-01 to the last day with a complete forward return. Not verifiable as published before 2026-05, so
this family can give a lead at most.

## Grade, fixed now

- **Supported**: in sample V at least one family-A test survives Benjamini-Hochberg on the placebo p with a positive
  slope, the matching copy rule has a net Sharpe above zero with placebo p < 0.05, and the sign is the same in L.
- **Lead**: no survivor in V, but a survivor in L (or in family B) on the placebo p, with the same sign in V and in at
  least two of the three L sub-periods.
- **None**: anything else.

## Not tested, and why

- Exchange inflows and outflows: tested in the on-chain study of 22 Nov 2026 with real-time values, nothing found,
  and the series is restated heavily.
- The other top-10 assets: Bitcoin first, as asked. The same columns exist in the same repository for ETH, XRP, BNB,
  DOGE and ADA (not for SOL, TRX or USDT) up to 2025-06-19.

Seeds: base 20261129, one stream per test from its name.

---

# Addendum, 2026-11-29 (second part): the same test on other large coins

Written after the Bitcoin results and after the audit of the altcoin files (`scripts/d1`, `d2`; `logs/d2_audit_alts_summary.log`),
and before any altcoin signal was put next to any return. The audit used no return.

## What the audit decided

- **BNB is dropped.** Its whale columns exist in the file header but hold no value after 2019-04-22. There is nothing to test.
- **Assets tested (4): ETH, XRP, DOGE, ADA.**
- ETH: the whale columns were restated on 2024-03-28 (70% of the days published in real time now carry another value, by a
  median 17% to 41%). XRP, DOGE, ADA: zero revised cells in the whale columns across about 1,480 versions.
- Publication by the close of the next day: ETH 98.3%, DOGE 98.2%, XRP 97.0%, ADA 96.3% of days.

## Cohorts (5 per asset, scale-free so that coins can be compared)

`p001` = supply in addresses holding at least 0.001% of supply (`SplyAdrBal1in100K`), `p01` = at least 0.01% (`SplyAdrBal1in10K`),
`p1` = at least 0.1% (`SplyAdrBal1in1K`), `band` = p01 minus p1, `top100` (`SplyAdrTop100`). For Bitcoin these thresholds
would be about 200, 2,000 and 20,000 BTC, close to the cohorts of family A.

## Method

Signals, big-move definition, timing, horizons, costs, Newey-West lags, placebo and seeds: exactly as in family A.

- **V (headline), 2021-05-07 to 2025-06-18, point in time.** For every decision the signal is computed from the version of the
  file that was public then: the last commit before 00:00 UTC of D+2 whose newest complete day is D, using that version's
  own history for the 365-day window. If no such version exists the day is dropped. This matters for ETH; for the three
  never-revised coins it must reproduce the signal from the last file on every day (a check of the machinery).
- **L (secondary):** the last file, from the first day with a full window and a price to 2025-06-18. ETH's L is contaminated
  by the restatement and is not evidence.

Tests:
- Per asset: 30 (5 cohorts x {d1, d7} x h in {1, 7, 30}), so 120 in V. Benjamini-Hochberg at q = 0.10 across the 120, on placebo p.
- **Pooled (the headline, 30 tests):** statistic = mean over the four assets of the Newey-West t. Placebo = the same circular
  shift (at least 60 days) applied to all four signals at once on the common calendar, 2,000 draws, two-sided on the absolute
  mean t. Benjamini-Hochberg at q = 0.10 across the 30.

Rules:
- Per asset: the 15 long/short copy rules of family A (60 in V), long/flat as secondary.
- **Portfolio (15):** the four assets' copy rules added up, 1,000 USD notional per asset. Placebo = one common circular shift
  of the four position series. Benchmark: zero, and an equal-weight buy-and-hold of the four.
- Sensitivity: the portfolio rules at 20 bps a side.

Supplementary, not graded: the pooled tests on returns relative to Bitcoin (asset log return minus Bitcoin's over the same
window); own-node timing; the long history.

Known in advance: Ripple's escrow releases and re-locks 1% of XRP supply around the first of each month. No exclusion is
made. The share of each XRP cohort's big moves that fall on calendar days 1 to 3 is reported, and a cohort with more than
half of its events there is labelled escrow-driven.

## Grade, fixed now

- **Supported:** a pooled V test survives Benjamini-Hochberg with a positive mean t, the portfolio rule of the same cohort and
  holding period has a Sharpe above zero with placebo p < 0.05, and the slope is positive in at least 3 of the 4 assets.
- **Lead:** not supported, but a survivor in the copy direction among the 30 pooled or the 120 per-asset V tests.
- **None:** anything else.
