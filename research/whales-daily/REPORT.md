# Copying big whale moves (Bitcoin, then ETH, XRP, DOGE, ADA): literature and backtest

**Status (29 Nov 2026; updated the same day with four more coins, a review of the resolution, a minute-level test and a filter search):** finished. Verdict: **no edge at any horizon tested, from 10 seconds to 30 days, with or without filters. Evidence grade: none.** The filter search (section 15) removed the exchanges' own transfers using each alert's real transaction, tested the block clock, and searched about 3,000 filter combinations on 2023-24. Five rules were locked in writing and tested once on 2025-26: all five failed, including a stablecoin rule with a Sharpe of 2.8 in the search period and -1.2 in the test. Section 16 (same day) looks at the two exchange hacks in the sample: the on-chain footprint was public 30 to 60 minutes before Bitcoin fell 2% to 5%, but the copy rule read both the wrong way. That is an event alarm resting on two cases, not a tested strategy, and it narrows the verdict to the systematic trade. No strategy was built and nothing was added to the dashboard. No independent reviewer has run on this study; the session that ran it recomputed key numbers with separate code.

**Three versions of the idea, all tested.**
- **Slow (sections 1 to 12):** daily balance changes of big addresses, traded 24 to 48 hours after the transfer, held 1 to 30 days. No edge on Bitcoin, ETH, XRP, DOGE or ADA.
- **Fast (sections 13 and 14):** the owner objected that the market reacts within minutes, and the review agreed that daily data cannot test that. The fast version was then run on every Whale Alert Bitcoin alert since 2023 with 1-second prices. Copying an alert earns less than half a basis point over the next 1 to 15 minutes against a cost of 14, and the market is no more active after an alert than just before it.
- **Filtered (section 15):** the owner then asked to discard transfers inside one entity, to use the blockchain clock and to keep digging. Over half of the alerts are exchange housekeeping, the price does not react at the block, and none of five rules locked on 2023-24 held on 2025-26.

**The idea tested.** When a big address (a whale, who may own several addresses) makes a big move, copy its direction. Bitcoin first (sections 1 to 11), then the other large coins the data allows (section 12).

**Where the files are.** Branch `claude/research-whale-alerts` of `Jefersolitario/fear-greed-strategy`: `research/whales-daily/` (the daily study: scripts, pre-registration, results) and `research/whale-alerts/` (the minute-level study: pre-specification, collectors, workflow outputs, analysis, report).

Research only. No orders, no keys.

## 1. Verdict

**Copying the direction of big-address moves did not make money on Bitcoin, in either sample, at 1, 7 or 30 days.**

- In the window where every value can be checked against what was published at the time (2021-05 to 2025-06), 0 of 30 tests survive false-discovery control. Four are nominally significant where chance gives about two, and three of those four point the wrong way (whales accumulate, price falls).
- In the long history (2012 to 2025-06), 0 of 30 tests are nominally significant.
- The 15 copy rules, long/short after 10 bps a side: median Sharpe 0.09 in the checked window and -0.10 in the long history. The best one (Sharpe 0.84) has Sharpe -0.21 in the long history. The owner's target is a Sharpe of 1 or more.
- "Dormant whales waking up means sell" is backwards in the data: old coins moving was followed by higher returns in 2012 to 2020 and by nothing since 2021. Getting out after such days lost to buy-and-hold.
- **Four more coins, same answer (section 12).** On ETH, XRP, DOGE and ADA, 0 of 30 pooled tests are even nominally significant and 0 of 120 per-coin tests survive false-discovery control. The four-coin copy portfolio has a median Sharpe of 0.12 after costs. One long-only variant reaches 1.06, but random timing produces a best-of-30 that good 12.5% of the time, and the same rule shows no timing skill on the same coins before 2021 and loses on Bitcoin. BNB could not be tested: its whale columns are empty after April 2019.

What this does and does not cover:
- It covers the free, daily, **address-level** proxy: how much supply sits in addresses of at least 100, 1K or 10K BTC and in the 100 richest addresses.
- It does **not** cover entity-level whales (addresses clustered into owners, exchanges removed), nor intraday reactions to individual transfers. Neither is reachable from this environment. The owner's point that one whale owns several addresses is exactly what this data cannot handle (section 6).
- Power: the long history would have caught an effect worth a Sharpe of about 0.8 with 80% probability; the checked window only one worth about 1.5 (section 7). So an edge of the size the owner is looking for should have shown in the long history.

## 2. What others have found

Published work, summarised from abstracts and summaries; not re-checked.

| Source | What it tested | Result |
|---|---|---|
| [Presto Research, Jan 2025](https://www.okx.com/en-us/learn/prestoresearch-datafocus01092025) | Large deposits to Binance (from 20M USD for BTC and ETH, 8M for SOL), 2021 to 2024, drawdown over the next 1 and 6 hours | R-squared 0.002 to 0.054 across 12 scenarios. Their conclusion: not usable as a trade signal. |
| [QuantInsti project, 2026](https://blog.quantinsti.com/does-whale-activity-predict-bitcoin-a-pre-registered-machine-learning-test-epat-project/) | Pre-registered machine-learning test of next-day BTC direction with whale and on-chain features, Nov 2020 to May 2026, 0.15% a side | Not confirmed. Out-of-sample AUC 0.49 to 0.53; locked strategy Sharpe -1.37 on the test period. Its data is network-level, not wallet-labelled. |
| [Philadelphia Fed WP 26-42, Sept 2026](https://www.philadelphiafed.org/the-economy/banking-and-financial-markets/how-do-large-sophisticated-cryptocurrency-trades-impact-broader-defi-market-dynamics) | Whale Alert signals matched to BTC and ETH transactions, Dec 2017 to Dec 2025 | Small wallets trade in the whale's direction within minutes, and BTC volatility rises for about 24 hours. The summary reports no return or profit for followers. |
| [Sak, 2026](https://dergipark.org.tr/tr/download/article-file/5483714) | Days with net inflow above 50 BTC into the 100 largest non-custodial wallets, 2018 to Mar 2025 | Higher returns after such days (+0.79% at 7 days, +2.44% at 28); a long-only rule with Sharpe 0.56 to 0.60. Weakness: the wallets are picked from a snapshot taken at the end of the sample, and the effect is weaker in 2022 to 2025. |
| Magner and Sanhueza, Finance Research Letters 2025 ([listed here](https://whale-alert.io/research.html)) | Whale Alert exchange transfers and the 15 largest coins | Spillover mainly 6 and 24 hours after a transfer. About co-movement, not about a tradeable direction. |
| [Herremans and Low, 2022](https://arxiv.org/pdf/2211.08281) | Whale Alert tweets and exchange data | They help forecast volatility spikes, not direction. |
| [BIS Working Paper 1049](https://www.bis.org/publ/work1049.pdf) | Holdings by size of holder around price falls | Holders of 1,000 BTC or more were selling while small holders bought before steep falls. A description after the fact, not a trading test. |

Read together: large transfers are followed by more volatility and by small traders herding. The two tests with proper out-of-sample discipline find no directional edge. The one paper with a positive directional result chooses its whales with hindsight.

The on-chain study of 22 Nov 2026 in this project already found nothing in exchange inflows and outflows once first-published values are used, and showed that today's flow history is rewritten.

## 3. Data and audit

| Item | Finding |
|---|---|
| Whale holdings | Coin Metrics community file `csv/btc.csv`, fork `wds33817/data`: supply in addresses of at least 100, 1K and 10K BTC, and in the 100 richest addresses. Daily, 2010 to 2025-06-18. Published from 2021-05-07; dropped from the free file after 2025-06. Licence CC BY-NC 4.0. |
| Revisions | 1,482 committed versions compared cell by cell with the last one (7.8 million cells per column): **zero changes** in the four cohort columns, including the back-history to 2010. |
| Publication delay | A day's values appeared a median 13.4 hours after the day ended, 99th percentile 41.8 hours. 1,480 of 1,505 days (98.3%) were public by the close of the next day. |
| Old coins moving | Open Bitcoin Metrics, BTC spent after at least 365 days unspent, full-node derived, 2009 to 2026-11-24. 176 versions since 2026-05-15, zero changes. The newest row is a median 4.1 days behind the commit. Licence CC BY 4.0. |
| Price | Coin Metrics daily close to 2026-05-23, then the closes stored in `Jefersolitario/fear-greed-strategy` (Binance, Coinbase) to 2026-11-28. |
| Same files, exchange flows | 220 of 1,514 real-time days already revised by 2025-06. Not used. |
| Not reachable | Transaction-level alerts (Whale Alert), entity-labelled balances (Glassnode, CryptoQuant, Arkham, Nansen), any exchange or node API. Only GitHub can be reached from this environment. |

Because the cohort series are a deterministic function of the chain and were never revised, the long history is reproducible. It still cannot be checked against a file published before 2021, so by the rule of the on-chain study it is secondary.

## 4. Method (fixed in `PREREG.md` before any return was computed)

- **Cohorts (5):** at least 100 BTC, at least 1K, at least 10K, the 1K to 10K band, the 100 richest addresses.
- **Signal:** change in the cohort's share of supply over 1 and 7 days, as a robust z-score (median and MAD of the previous 365 days, clipped at 4).
- **Big move:** a 1-day change larger in size than 95% of the previous 365 days. Its sign is the direction. In 2021 to 2025 that means roughly 14,000 BTC or more in a day for the 1K cohort, about 18 events a year per cohort.
- **Timing:** the state at the end of day D is traded at the close of D+1.
- **Tests (30 per sample):** regression of the next 1, 7 and 30 days' return on the signal, Newey-West errors; the p-value that counts is a placebo (the signal shifted in time by at least 60 days, 2,000 times); Benjamini-Hochberg at 10% across the 30.
- **Copy rules (15):** take the direction of the latest big move and hold 1, 7 or 30 days; long/short is primary, long/flat secondary; 10 bps a side, 1,000 USD constant notional; placebo by shifting the positions in time.
- **Samples:** V = 2021-05-07 to 2025-06-18, published in real time (headline). L = 2012 to 2025-06-18 (secondary).
- **Second family, old coins moving:** days when the BTC spent after at least a year unspent is in the top 5% of the previous year. Hypothesis: distribution, so be flat or short afterwards. 3 tests, 3 rules, 2012 to 2026-11.
- **Grade rule:** "supported" needs a survivor in V with a positive slope, a profitable rule with placebo p below 0.05, and the same sign in L. "Lead" needs a survivor in L or in the second family with the same sign in the recent period and in two of three sub-periods.

The placebo test was checked on simulated data before use: it rejects 3.5% to 8.5% of true nulls at a nominal 5% and finds a planted effect of 0.25% a day in 69% (V size) to 100% (L size) of runs.

## 5. Results

### 5.1 Regressions, family A (copy the balance changes)

| | V, 2021-05 to 2025-06 | L, 2012 to 2025-06 |
|---|---|---|
| Daily observations | 1,480 | 4,918 |
| Tests | 30 | 30 |
| Placebo p below 0.05 | 4 (the placebo itself produces 1.9 with \|t\| above 1.96) | 0 |
| ...of which in the copy direction | 1 | 0 |
| Benjamini-Hochberg survivors | 0 (smallest q 0.15) | 0 (smallest q 0.86) |
| Slopes in the copy direction | 16 of 30 | 11 of 30 |
| Median t | +0.16 | -0.43 |

The four nominal hits in V are one pattern seen four times, at 30 days:
- addresses of at least 10K BTC growing was followed by lower returns (-0.69% per sd, t -2.63, p 0.005; 7-day change t -2.56), and the same for the 100 richest (t -2.17);
- the 1K to 10K band growing was followed by higher returns (t +2.30, p 0.049). The band is the 1K cohort minus the 10K cohort, so this is the mirror of the first line: the two signals correlate -0.79, and 38 of 69 big moves of the 10K cohort are a big move of the band in the opposite direction on the same day.
- It comes from 2021-05 to 2023-05 only (t -2.7 and -3.9 for the 10K cohort) and is absent in 2023-06 to 2025-06 (t -0.4, -0.2) and in the long history (t +0.1). Addresses of this size are mostly exchange and custodian cold wallets, so this is the "coins leaving exchanges" story for one cycle, and it says fade, not copy.

With 7- and 30-day momentum as controls nothing changes (5 of 30 and 2 of 30 with \|t\| above 1.96); the signals are almost unrelated to past returns (median R-squared 1.5% in V, 0.1% in L).

### 5.2 Copy rules, long/short, after costs (Sharpe)

| Cohort | Hold | V | L |
|---|---|---|---|
| at least 100 BTC | 1 / 7 / 30 days | 0.19 / 0.43 / 0.21 | 0.06 / 0.29 / 0.35 |
| at least 1K | 1 / 7 / 30 | 0.08 / 0.18 / 0.01 | -0.37 / -0.22 / -0.36 |
| at least 10K | 1 / 7 / 30 | -0.03 / -0.47 / -0.88 | 0.26 / 0.44 / 0.30 |
| 1K to 10K band | 1 / 7 / 30 | -0.11 / **0.84** / 0.47 | -0.62 / -0.21 / 0.09 |
| 100 richest | 1 / 7 / 30 | 0.09 / 0.18 / -0.67 | -0.13 / -0.10 / -0.24 |
| Buy-and-hold, same days | | 0.54 | 1.34 |

- V: Sharpe above zero in 10 of 15, median 0.09; 1 of 15 with placebo p below 0.05 (chance 0.75); 1 above buy-and-hold.
- L: above zero in 7 of 15, median -0.10; 2 with placebo p below 0.05 (the 10K cohort at 1 and 7 days), and both are negative in V; none above buy-and-hold.
- The sign of the Sharpe agrees between V and L for 6 of 15 rules. Only the 100 BTC cohort is positive in both at every holding period, at 0.06 to 0.43, with placebo p 0.18 to 0.42: not distinguishable from trading the same number of days at random.
- Best rule: 1K to 10K band, hold 7 days, V: +29% a year on notional, max drawdown -365 USD per 1,000, 106 trades, placebo p 0.030. It is the best of 15, it is the mirror pattern of 5.1, and its Sharpe in L is -0.21.
- Long/flat: V 7 of 15 above zero, median -0.13, none with placebo p below 0.05. L 14 of 15 above zero (it is long-only in a rising market), median 0.63, none better than its placebo, none above buy-and-hold.

Event study, mean return after big up-moves minus after big down-moves (`results/event_study.csv`):
- V at 7 days: in the copy direction for 4 of 5 cohorts (+0.7 to +3.5 points; the 10K cohort -2.7), but the largest t is 1.66 on about 75 events.
- V at 30 days: against copying for 3 of 5 cohorts (1K, 10K, 100 richest).
- L at 7 days: in the copy direction for 2 of 5, largest \|t\| 0.8.

### 5.3 Old coins on the move (dormant whales)

| | 1 day | 7 days | 30 days |
|---|---|---|---|
| Slope per 1 sd, 2012 to 2026-11 | +0.11% | +1.03% | +2.82% |
| t / placebo p | 2.14 / 0.070 | 4.10 / 0.0015 | 3.42 / 0.014 |
| t by period: 2012-16 / 2017-20 / 2021-25 / 2026 | 1.6 / 2.2 / -0.6 / -0.5 | 2.6 / 3.4 / 0.5 / -0.3 | 2.0 / 3.5 / -0.2 / 0.5 |

- All three pass false-discovery control, **with the opposite sign to the hypothesis**: more old coins moving was followed by higher returns, not lower.
- It is not only momentum (t 3.86 at 7 days with momentum controls), but it is entirely before 2021. From 2021 to 2026: +0.13% at 7 days, t 0.6.
- The copy rule as stated loses. Flat for 7 days after an event: Sharpe 0.76 against 1.22 for buy-and-hold, and worse than 95% of random timings. Short after an event: -47% a year at 7 days, -83% at 30.
- With the free source's real delay of four days the picture is the same (t 3.4 / 4.2 / 3.1).
- Post hoc, not a test: the reverse rule (long for 7 or 30 days after an event) has Sharpe 0.43 and 0.36 in 2021 to 2026 against 0.50 for buy-and-hold. Nothing to trade.

Under the grade rule this is not a lead: the sign is the opposite of the idea, and it fails the recent-period check.

**Grade: none.**

## 6. Why the address-level proxy is weak

- The biggest one-day moves are not trades. The 1K cohort moved by 153,504 BTC on 2014-03-15 and by 77,277 BTC on 2022-02-01; the 10K cohort lost 206,556 BTC on 2014-03-07. Moves of that size are wallet reorganisations. (The March 2014 dates fit the Mt. Gox wallet movements and 1 Feb 2022 fits the transfer of the seized Bitfinex-hack coins. That attribution is from memory and was not verified in this study.)
- A typical day in 2021 to 2025: the 1K cohort changes by a median 3,156 BTC; the 95th percentile is 14,099 BTC.
- An exchange splitting or merging cold wallets, a custodian moving coins for an ETF and a real buyer look the same. Removing that noise needs addresses clustered into entities and labelled, which only paid vendors provide, and their histories are recomputed when labels change. Glassnode says so itself and sells point-in-time versions for that reason (see the on-chain study).

## 7. What the tests could see

Smallest effect detectable with 80% power at a nominal 5%, before any multiple-testing penalty (1K cohort, 1-day change):
- V: 0.19% a day per sd of signal, a daily correlation of 0.079, worth a Sharpe of about 1.5 for a linear timing rule; 0.53% over 7 days; 1.8% over 30.
- L: 0.14% a day, correlation 0.042, a Sharpe of about 0.8; 0.38% over 7 days; 0.94% over 30.

So V alone cannot rule out a moderate edge. L can rule out one of the size the owner wants, provided the pre-2021 data is accepted.

## 8. Not tested, and what could not be verified

- Entity-level whales and anything intraday. The one question the literature leaves partly open is the first minutes after an individual large transfer; Presto found nothing at 1 and 6 hours for Binance deposits.
- Large coins without data. ETH, XRP, DOGE and ADA are now tested (section 12). SOL, TRX and USDT have no whale columns in this source, and BNB's are empty after 2019-04-22 (an earlier version of this document listed BNB as testable; that was wrong).
- Could not verify: values before 2021-05 against anything published then; that a commit time is the moment of public visibility; the fork against upstream after 2022-06 (the on-chain study checked eight forks on the same hash chain); the price splice on 2026-05-24, where no overlap between the two sources exists (it touches only the last six months of the old-coins family).
- Licence: the Coin Metrics file is non-commercial.

## 9. Checks

- Six key numbers recomputed from the raw CSV files with pandas and statsmodels, sharing no code with the pipeline: three regressions (slope, t, n), two rules (Sharpe, PnL, drawdown, days) and buy-and-hold. All match to four decimals (`results/independent_check.txt`).
- A second run of the test and rule scripts gives byte-identical result files.
- Order of work in the local git history: `522d676` audit and pre-registration; `13454cc` and `f25e6ff` scripts; `3e4fe6c` first run on returns; `e3eeba1` diagnostics and checks.
- One change after the pre-registration and before the first run: the rule placebo shifts the trading costs together with the positions instead of charging them on one day.
- The mirror pattern in 5.1, the event study in 5.2, the momentum controls and the reverse rule in 5.3, and sections 6 and 7 are post-hoc diagnostics. They explain results and add no test.

## 10. Files (in the study folder)

- `PREREG.md`, `REPORT.md` (this document); `scripts/a0` to `a3` (version index and audits), `b1` (panels), `b2` (regressions), `b3` (rules), `b4` (summary), `c1` (diagnostics), `c2` (independent check), `stats.py`, `config.py`; `tests/test_stats.py`.
- `results/tests.csv`, `rules.csv`, `rule_curves.parquet`, `tests_price_controls.csv`, `event_study.csv`, `summary.txt`, `diagnostics.txt`, `independent_check.txt`.
- `data/audit/` (header inventory, version-against-final comparison, first-published values), `data/panel_A.parquet`, `panel_B.parquet`, `price.parquet`; `logs/`.

## 11. Next step

Close the daily, address-level line, for Bitcoin and for the four other coins. More backtesting of this data will not change the answer. Two things would be new information:

1. **A recorder instead of a backtest**, for the part free history cannot answer: log individual large transfers with their timestamps as they happen and measure the price in the following minutes, the way the weekend recorder works. It needs a data source this environment cannot reach, so it would run from one of the owner's repositories.
2. **Untested idea, flagged only:** on Hyperliquid every account's positions are public, so there "copy the whale" has an unambiguous direction and timestamp without guessing who owns which address. Nothing about it was checked here, and choosing accounts from a leaderboard is selection with hindsight unless the choice is made before the test period.

The one rule worth a second look (section 12.4) cannot be followed forward: the source stopped publishing these columns in June 2025.

## 12. Extension: ETH, XRP, DOGE and ADA

Run on 29 Nov 2026 after the Bitcoin result, at the owner's request. The plan is the addendum in `PREREG.md`, committed (`fc9a9d2`) after the audit of the files and before any altcoin return was computed.

### 12.1 Audit and what it changed

| Coin | Whale columns | Published by the close of the next day |
|---|---|---|
| ETH | **Restated on 2024-03-28.** 70% of the days published in real time now carry another value, by a median 17% (smallest cohort) to 41% (100 richest). | 1,478 of 1,505 days (98.2%) |
| XRP | Zero revised cells in 1,476 versions. | 1,456 (96.7%) |
| DOGE | Zero revised cells in 1,482 versions. | 1,478 (98.2%) |
| ADA | Zero revised cells in 1,484 versions. | 1,443 (95.9%) |
| BNB | **No data.** The columns are in the header but empty after 2019-04-22. Dropped. | n/a |

- Because of ETH, every signal in the checked window is computed from the version of the file that was public at the decision (the last commit before the close of D+1), using that version's own history. For the three never-revised coins this reproduces the last-file signal on every day (zero mismatches), which checks the machinery.
- For ETH the two differ: the real-time signal and the one from today's file correlate 0.65 to 0.94, and 58% to 85% of real-time big moves are the same big move in today's file. Here it does not change the conclusion (2 of 30 nominal either way).
- XRP's escrow schedule shows in one cohort: 32% of the big moves of the 100 richest fall on calendar days 1 to 3 (10% expected). The other XRP cohorts are at 3% to 9%. No exclusion was made, as fixed in advance.

### 12.2 Method

Identical to Bitcoin, with scale-free cohorts so coins can be compared: addresses holding at least 0.001%, 0.01% and 0.1% of supply, the band between the last two, and the 100 richest. Added for power: a pooled test (the mean of the four coins' t-statistics, with one common time-shift placebo that keeps the coins' co-movement) and a four-coin portfolio of the copy rules (1,000 USD per coin). Headline window V = 2021-05-07 to 2025-06-18.

### 12.3 Results

| | V, 2021-05 to 2025-06 | L, long history |
|---|---|---|
| Per-coin tests | 120 | 120 |
| Placebo p below 0.05 | 5 (chance 6) | 2 (chance 6) |
| ...in the copy direction | 3 | 0 |
| Benjamini-Hochberg survivors | 0 (smallest q 0.94) | 0 (smallest q 0.86) |
| Slopes in the copy direction | 57 of 120 | 36 of 120 |
| Median t | -0.05 | -0.53 |
| **Pooled tests (30)** | **0 with p below 0.05; smallest p 0.14; mean t between -0.60 and +0.77** | not run |

- The five nominal hits in V: ETH, at least 0.1% of supply, at 7 days (t 2.30) and 1 day (t 1.98); ADA, smallest cohort, at 1 day (t 2.12); and XRP, at least 0.1%, at 30 days twice, against copying (t -1.95, -1.93).
- Returns relative to Bitcoin (supplementary): 1 of 30 pooled tests nominal, 0 survivors.
- L starts 2016-07 (ETH, not evidence because of the restatement), 2014-08 (XRP), 2014-12 (DOGE), 2018-09 (ADA).

Copy rules after 10 bps a side (Sharpe):

| | Above zero | Median | Best | Placebo p below 0.05 |
|---|---|---|---|---|
| Per coin, long/short, V (60 rules) | 33 | 0.06 | 0.77 | 2 (chance 3) |
| Per coin, long/short, L (60) | 19 | -0.12 | 0.51 | 0 |
| Four-coin portfolio, long/short, V (15) | 10 | 0.12 (0.02 at 20 bps) | 0.81 | 1 |
| Four-coin portfolio, long/flat, V (15, secondary) | 13 | 0.36 (0.24 at 20 bps) | 1.06 | 2 |
| Equal-weight buy-and-hold of the four, V | | 0.32 | | |

In L no per-coin long/short rule beats its own buy-and-hold (0.78 to 1.11).

**Grade: none.** No pooled or per-coin test survives.

### 12.4 The one rule that looks good, and why it is not a finding

Long for 30 days after a big up-move of the 100 richest addresses, otherwise flat, four coins: Sharpe 1.06, +35% a year on notional, max drawdown -928 USD on 4,000, placebo p 0.005, Sharpe 1.03 at 20 bps. Its long/short version: 0.81, placebo p 0.049.

Against it:
- **It is the best of 30.** Shifting all rules together in time, the best of the 30 portfolio rules reaches a Sharpe of 1.06 or more in 12.5% of random timings (median best-of-30: 0.75). Within the 15 long/short rules, the pre-registered primary, the best (0.81) is matched in 28.5%.
- **The regressions do not show it.** Pooled mean t for the 100 richest at 30 days: -0.50 and +0.28.
- **It is not about direction.** After big *down*-moves of the 100 richest, 30-day returns were also above average in DOGE (+5.4% against -1.7% on all days) and ADA (+1.5% against -2.0%). Up minus down is positive in 2 of 4 coins.
- **No timing skill before 2021 on the same coins.** Long/flat Sharpe 0.34 (ETH), 0.51 (XRP), 0.84 (DOGE), 0.14 (ADA) against buy-and-hold 1.66, 1.20, 1.31, 1.59; placebo p 0.41 to 0.89. Long/short was negative in 3 of 4.
- **It loses on Bitcoin in the same window:** -0.29 long/flat, -0.67 long/short.

For it:
- Positive in each calendar year 2021 to 2025 (Sharpe 0.66 to 1.51), including +1,294 USD in 2022 when buy-and-hold of the four lost 2,868.
- Not one episode: Sharpe 0.90 without November and December 2024.
- Positive in all four coins (ETH 0.18, XRP 0.69, DOGE 0.83, ADA 0.81).

It is what the best of 30 tries looks like about one time in eight. It would need new data to become a lead, and the free source ended in June 2025.

### 12.5 What this adds to the Bitcoin result

Five coins, two samples, 330 pre-registered regressions on balance changes (60 for Bitcoin, 240 per coin for the other four, 30 pooled): none survives, and nominal hits are at or below chance in every family except Bitcoin's checked window (4 against about 2, three of them pointing the wrong way). The address-level proxy carries no usable directional signal at 1 to 30 days.

### 12.6 Checks

- ETH's point-in-time signal was rebuilt for 9 dates (including the days around the 2024-03-28 restatement) straight from the file versions in git, with pandas: 81 values, zero mismatches.
- Recomputed with pandas and statsmodels, sharing no code with the pipeline: two per-coin regressions, one pooled test with its four t-statistics, and the best portfolio rule in both modes (Sharpe, annual return, drawdown). All match to four decimals (`results/alts_independent_check.txt`).
- A second run of the test and rule scripts gives byte-identical result files.
- Order of work: `fc9a9d2` audit and addendum; then panels and scripts; then the first run on returns; then diagnostics.
- Sections 12.4 and the hindsight contrast in 12.1 are post-hoc diagnostics.

### 12.7 Files added

`scripts/d1` and `d2` (audit), `d3` (point-in-time panels), `d4` (tests), `d5` (rules and portfolio), `d6` (summary), `d7` (diagnostics), `d8` (independent check), `config_alts.py`; `results/alts_tests.csv`, `alts_pooled.csv`, `alts_rules.csv`, `alts_portfolio_rules.csv`, `alts_portfolio_curves.parquet`, `alts_summary.txt`, `alts_diagnostics.txt`, `alts_independent_check.txt`; `data/audit_alts/`, `data/alts/`.

## 13. Review: was this the right resolution? (29 Nov 2026)

The owner's challenge: the market responds quickly to these moves, so is a daily backtest the right resolution, and what does the whale tracker on X show?

**Answer: no. For a fast effect the study used the wrong resolution, the wrong object and the wrong holding period.** Everything in sections 1 to 12 stands as a test of the slow version. It says nothing about the first minutes after a transfer. Everything in this section is post hoc.

### 13.1 How late the daily rule was

- The signal is the net change of a cohort's balance over a whole UTC day. A transfer at 09:00 is first visible when the day ends, 15 hours later.
- The public file had that day's value a median 13.4 hours after the day ended.
- The rule traded at the close of the next day. So the trade came **24 to 48 hours after the transfer** (36 on average), and then held for 1 to 30 days.
- A net daily change is also not a transfer. A deposit and a withdrawal on the same day cancel, the direction of each transfer is lost, and there is no exchange label, so "sent to an exchange" and "taken off an exchange" cannot be told apart.

### 13.2 What the study's own data says about timing

For each of the 25 coin-cohort pairs (5 coins, 5 cohorts), the 1-day balance change of day D against the return of day D (same day), D+1 (zero latency), D+2 (what the study traded) and D+3:

| Return of | \|t\| above 1.96, V | Mean \|t\|, V | \|t\| above 1.96, L | Mean \|t\|, L |
|---|---|---|---|---|
| the same day | **5 of 25** | **1.29** | **6 of 25** | **1.26** |
| the next day | 4 | 0.82 | 0 | 0.47 |
| the day the study traded | 2 | 0.76 | 1 | 0.73 |
| one day later | 1 | 0.71 | 3 | 0.82 |

Pure noise gives a mean \|t\| of 0.80 and, by the time-shift placebo, 1.3 hits in 25 (95th percentile 3).

- **Only the same day stands out.** By the day the rule traded, the relation is indistinguishable from noise. This is the owner's point, seen in the study's own numbers.
- **The same-day sign depends on who the whale is.** Bitcoin, checked window: addresses of at least 100 BTC gain coins on up days (t +3.6); addresses of at least 10K BTC and the 100 richest gain coins on *down* days (t -2.4, -2.5), which is what exchange wallets filling during a sell-off look like. XRP's 100 richest: -3.3. Across the 25 pairs the sign is in the copy direction for 16 (V) and 12 (L).
- Copying a big move on the same day would have shown +52 bps per event on average in V (15 of 25 pairs positive) and +23 in L (13 of 25), against -14 to +18 on the later days. This is **not** a tradeable number: daily data cannot say whether the transfer came before the price move or after it. That ordering is exactly what a minute-level test measures.

### 13.3 The whale tracker

- **X could not be opened.** The owner's Chrome was not connected to this session and X refuses automated reading. Whale Alert's own Telegram channel carries the same alerts and can be read; its public preview shows the time of each alert to the minute, but no dates.
- **Correction (same day): the Telegram mirror is live.** The first version of this section said it had been stale since 27 Oct. That was wrong: the web reader used for this review returned an old snapshot of the page. Read from GitHub's servers a few hours later, the channel's newest alert was from 29 Nov. The snapshot itself was genuine. Its dates had been reconstructed (counting midnights, a quiet weekend on 24 and 25 Oct, prices matching the daily closes), and all 44 Bitcoin alerts in it match the full history collected later: same date, minute, amount and USD value.
- **Sample read:** 100 consecutive messages, 22 Oct 15:00 to 27 Oct 00:10 UTC. 44 are Bitcoin alerts: 62,522 BTC, 5.09 billion USD; 22 on the Friday, 13 on the Monday, none over the weekend.

| Kind | Alerts | BTC | Counterparty |
|---|---|---|---|
| To an exchange (the "sell" reading) | 17 | 18,891 | Coinbase Institutional 8, Coinbase 6, Binance 3 |
| From an exchange (the "buy" reading) | 17 | 15,042 | Coinbase Institutional 14, OKX 2, Coinbase 1 |
| Unknown wallet to unknown wallet (no direction) | 10 | 28,589 | none |

- **Most alerts carry no usable direction.** 46% of the volume is unknown to unknown. Of the 34 labelled alerts, 22 are Coinbase Institutional, which is Coinbase's custody and prime arm: those wallets hold client coins, so a transfer need not be a sale or a purchase (this reading is general knowledge, not checked here). They arrive in identical repeated lots (four of 633 BTC within 16 minutes, three of 645, three of 628). The tracker has the same entity problem as the address data, at higher speed.

### 13.4 First look at the right resolution (small sample, descriptive)

The Bitcoin-shocks study in `fear-greed-strategy` stored every second since 2023 in which Bitcoin moved 0.4% or more within 60 seconds (Binance 1-second closes). Against the 44 dated alerts:

| Window after the alert | Alerts followed by a fast move | Expected by chance |
|---|---|---|
| 5 minutes | 0 of 44 | 0.2 |
| 15 minutes | 0 of 44 | 0.5 |
| 60 minutes | 0 of 44 | 1.9 |

- Five fast-move episodes happened in those days; none came within an hour after an alert, and one alert came 60 minutes after one.
- So alerts worth 5 billion USD did not produce a visible jump within the hour. That rules out only a **large, fast** response in one quiet week. A drift of 5 to 30 bps, which is what would have to pay for costs, cannot be seen with this file.
- The prices stamped in the alerts themselves give a crude drift: after transfers to an exchange -11 bps at 30 to 90 minutes (12 alerts, standard error about 11) and -24 at 2 to 6 hours; after transfers from an exchange +5 (4 alerts) and -16. The whole market was sliding from 81,900 to 80,300, each stamp is uncertain by 1 to 8 bps, and the difference between the two groups is -8 bps with a t of about -0.7. Nothing can be concluded.
- Times are taken as UTC. The dates are reconstructed, not read.

### 13.5 The test that would answer it

**Run the same day with the owner's go-ahead; results in section 14.** As written before the run:

Not possible from this environment: it reaches only GitHub. It needs the route the Bitcoin-shocks study used (a research branch and a workflow in the owner's repository, public data only).

- **Events:** every Whale Alert Bitcoin alert since 2023 with its post time to the second, and the block time of the transaction. Three clocks matter: the transaction reaching the network, its confirmation, and the alert. A follower trades on the third; anyone watching the chain directly has the first.
- **Prices:** Binance 1-second closes from 10 minutes before to 24 hours after each alert.
- **Measures:** return in the copy direction (to an exchange = sell, from an exchange = buy) at 10 seconds, 1, 5, 15 and 60 minutes, 4 and 24 hours from the alert; the same from the block time; and the move in the 10 minutes *before* the alert, which shows whether the alert is already late.
- **Controls:** random times matched on hour of day and recent volatility; inference by day, since alerts cluster.
- **Cuts fixed in advance:** to and from exchanges; with and without Coinbase Institutional; size buckets; unlabelled transfers as a no-direction control.
- **Bar to clear:** about 14 bps a round trip for a taker on Bitcoin perpetuals (5 bps fee and 2 bps half-spread a side, the convention of the Bitcoin-shocks study), entering a few seconds after the alert.
- **Also from the shocks file:** whether fast moves follow alerts more often than chance, on all alerts since 2023 instead of 44.

### 13.6 What stands and what changes

- Stands: the audit, the point-in-time construction, the checks, and the negative for the slow version (0 of 330 pre-registered tests).
- Changes: the headline. The study answered "does copying daily whale balance changes over days pay?" The owner asked "does copying whale moves pay?", and the fast half of that question was open when this review was written. Section 14 answers it.
- Files: `scripts/e1_latency_ladder.py`, `scripts/f1_tracker_sample.py`, `results/latency_ladder.txt`, `results/tracker_sample.txt`, `data/tracker/whale_alert_btc_sample.csv` (the 44 alerts as transcribed).

## 14. The minute-level test: copying Whale Alert on Bitcoin, 2023 to 2026 (29 Nov 2026)

Run with the owner's go-ahead on a research branch of `fear-greed-strategy`, by the route of the Bitcoin-shocks study: a workflow on GitHub's servers reads public pages and public market data and commits compact outputs. Full report: `research/whale-alerts/REPORT.md` on that branch.

**Verdict: no. Evidence grade: none.** The market does not respond to a Whale Alert Bitcoin alert in a way a follower can trade.

### 14.1 What was fixed before the data

`PRESPEC.md`, committed before any alert or price was collected. The owner's choices: Whale Alert; both sides (coins to an exchange = short, coins off an exchange = long, wallet-to-wallet ignored); Binance perpetuals at taker cost, **14 bps a round trip**; Bitcoin only.

- **Alerts:** Whale Alert's public Telegram channel, post times to the second. X cannot be read by a program; whether a post appears on both in the same second is not verified.
- **Prices:** Binance spot BTCUSDT: every 1-minute bar, and 1-second bars from 10 minutes before to 10 minutes after each alert.
- **Entry:** the first minute boundary after the post (primary), and 5 seconds after the post (second clock).
- **Placebo:** every alert moved by the same whole number of days, all 120 shifts within 60 days, keeping time of day, direction and clustering.
- **Split:** selection before 2025, evaluation after.

### 14.2 Data

- 37,303 channel messages since 2023-01-01; **10,536 Bitcoin alerts** from 3 Jan 2023 to 29 Nov 2026.
- **6,814 directional alerts** on 1,102 days, worth 713 billion USD: 3,178 to an exchange, 3,636 from one. 3,722 carry no direction.
- Coinbase Institutional is a party to 36% of the directional alerts. Median size 66 million USD.
- 1-second prices for every alert; block times for a random 2,500. No request was refused.

### 14.3 Results

Copy-signed return of all directional alerts, before costs:

| Hold | Mean (bps) | t by day | Placebo p | 2023-24 | 2025-26 |
|---|---|---|---|---|---|
| 1 min | +0.07 | 0.78 | 0.44 | +0.32 | -0.06 |
| 5 min | +0.46 | 1.78 | 0.041 | +1.14 | +0.08 |
| 15 min | +0.35 | 0.85 | 0.35 | +1.48 | -0.27 |
| 60 min | -0.25 | -0.31 | 0.71 | -0.89 | +0.11 |
| 4 hours | -0.88 | -0.52 | 0.58 | -1.98 | -0.27 |
| 24 hours | -0.81 | -0.23 | 0.82 | -2.88 | +0.33 |

- **No horizon survives false-discovery control** (smallest q 0.25), and the largest mean is 3% of the cost.
- **The first seconds:** from 5 seconds after the post, +0.04 bps at 10 seconds, +0.08 at one minute, +0.58 at five. Between the post and 5 seconds later: -0.01.
- **Nothing changes at the alert.** Mean absolute move in the 60 seconds before the post 5.02 bps, in the 60 seconds after 5.02; over five minutes 11.6 and 11.5. A move of 0.4% within a minute precedes 4.0% of alerts within five minutes and follows 3.7%.
- **Every tradeable cell loses.** All 15 pre-specified cells (all alerts, without Coinbase Institutional, large alerts, deposits only, withdrawals only; holds of 5, 15 and 60 minutes) lose 9 to 20 bps a trade after costs in 2023-24 and 13 to 15 in 2025-26. The cell chosen on 2023-24 loses 14.7 bps a trade in 2025-26.
- **One real, tiny and fading effect.** After coins go to an exchange the price falls 1.45 bps in five minutes (placebo p 0.008). By year: +1.1, +5.4, +1.3, -0.4 bps for 2023 to 2026. After withdrawals the sign is wrong at every horizon.
- **Size does not help.** Top 10% of alerts: -0.15 bps at five minutes. Top 1% (69 alerts): +1.4, t 1.0. Post hoc.
- **The alert is late and the pre-move goes the other way.** The post comes a median 142 seconds after its block (80% between 75 and 250 seconds). In the ten minutes before the post the price moved 1.0 bp against the copy direction (t -3.0): coins go to exchanges into small strength and leave into small weakness.
- **Alerts arrive at busy times, they do not cause them.** Moves after alerts are 16% to 19% larger than at the same clock time on other days, but no larger than in the minutes just before the alert, and a fast move that follows an alert is in the copy direction 50% to 54% of the time.

### 14.4 How sure

- Power: on simulated data a planted drift of 2 bps over five minutes was found in 100% of runs, so an effect big enough to pay 14 bps could not have been missed.
- The placebo rejects 4% to 9% of true nulls at a nominal 5% (slightly liberal, which works against a null result).
- 6,812 trades per horizon; a single trade is noise: at 15 minutes 24.2% gain more than 14 bps and 23.5% lose more than 14.

### 14.5 What it does not show

- Fills: bar prices on spot, not order-book prices on the perpetual.
- X's own timing. If X is ahead of Telegram, the minutes before the post show nothing to gain there.
- Other coins, other trackers, and accounts that name a known trader. Only Whale Alert on Bitcoin was tested.

### 14.6 Checks and deviations

- Three deviations, all recorded before any price was read: exchange names compared on letters and digits only; the placebo enumerates its 120 shifts; the median size comes from the selection period.
- Six family rows, one cell, the pre-alert mean and two second-clock windows recomputed with pandas: all match to four decimals. A second run gives identical tables.
- Order of work in the branch: pre-specification and collectors `be1e8cd`; probe; analysis script and calibration `f6b3603`; data `fd6dd67`; results `6986511`.
- Exchanges missing from the fixed list (Coinbene, HashKey, FixedFloat, Paxful) appear in 30 of 10,536 alerts; no sensitivity run was made.

### 14.7 Where this leaves the idea

Copying whales from public alerts is closed for Bitcoin: no edge from 10 seconds to 30 days, on address balances or on Whale Alert. What is still untested is narrower: other coins at minute level, and accounts with a track record (for example public positions on Hyperliquid), where the question is skill of a named trader and not the size of a transfer.

## 15. Filter search: same-entity transfers removed, the blockchain clock, stablecoin alerts (29 Nov 2026)

**Verdict: no rule survives. About 3,000 filter combinations were searched on 2023-24, five rules were locked in writing, and all five failed the one test on 2025-26. Evidence grade: none.**

The owner asked for three things after section 14: filter the alerts to remove false positives, discard transfers between addresses of the same entity, and use the blockchain itself because it is faster. The owner also asked not to stop until alpha was found. The search stopped at the test of the locked rules. Searching further on 2025-26 would only produce a rule fitted to those two years.

### 15.1 How it was run

- **Split in time.** Search on alerts before 2025-01-01 only, as freely as needed. No return after that date was computed for a new filter until the rules were locked (`DISCOVERY.md`, written before the blockchain data was collected). The search scripts drop every later alert before any return is joined.
- **Lock.** Five rules with exact definitions, the grade and the expectations in `LOCKED.md`, committed (`9ee89a0`) before the evaluation (`ea086c8`). The evaluation script refuses to run unless that file is committed and the rule code is unchanged.
- **Grade.** PASS = net mean above zero after 14 bps a round trip, t of at least 2.6, and the day-shift placebo agrees (share at most 0.05). SUPPORTED = the same with t of at least 1.65.
- **Best-of-family placebo in the search.** The best filter of a family was compared with the best of the same family when all alerts are moved by whole days.

### 15.2 Data added

| Item | What was collected |
|---|---|
| Transactions | The real Bitcoin transaction of every Bitcoin message that carries a hash: 10,670, from two public block explorers. Inputs, outputs, addresses, fee, block time. 6,764 of the 6,814 directional alerts have one. |
| Coin age | For those 6,764: the block time of the transaction that created the largest input. |
| Prices at the block | 1-second prices from 5 minutes before to 15 minutes after each block time. |
| Other messages | 6,153 messages that are not transfers: 2,083 stablecoin mints, 1,552 burns, 327 dormant-wallet activations. |
| First sighting in the network | **Not available.** The public source returned nothing for past transactions. The mempool clock could not be tested; the block clock could. |

### 15.3 Same-entity transfers

An alert is flagged as the exchange moving its own coins if any of these holds, using only what was knowable at the time: the same amount between the same two labels repeated within an hour; an address on the unlabelled side that earlier acted as that exchange; coins that earlier came from (or went to) that same exchange; a deposit swept from 10 or more addresses; a withdrawal paid to 10 or more addresses; the largest output returning to the sender.

| | Directional alerts with a transaction | Flagged |
|---|---|---|
| Any flag | 6,764 | 3,722 (55%), 335 of 707 billion USD |
| Strict flags only (repeated lot, address link, sweep, returns to sender) | 6,764 | 1,465 (22%) |
| Coinbase Institutional, deposits / withdrawals | 1,193 / 1,229 | 56% / 68% |
| Binance withdrawals | 411 | 89% (batches) |
| Kraken, deposits / withdrawals | 203 / 728 | 71% / 64% |
| Coinbase and Binance deposits | 943 / 440 | 25% / 25% |

The owner was right about the data: more than half of the alerts are housekeeping. The flags are heuristics. A customer who withdraws from an exchange and later deposits back is flagged like a cold wallet.

What removing them does to the copy trade (to an exchange = short, from = long), bps before costs:

| Hold | 2023-24 not flagged | 2023-24 flagged | 2025-26 not flagged | 2025-26 flagged |
|---|---|---|---|---|
| 5 min | +1.67 (t 2.7) | +0.52 (t 0.7) | +0.23 (t 0.6) | +0.03 (t 0.1) |
| 15 min | +2.49 (t 2.7) | +0.27 (t 0.2) | -0.09 (t -0.1) | -0.29 (t -0.5) |
| 60 min | +1.46 (t 0.8) | -3.58 (t -1.7) | -0.64 (t -0.5) | +0.73 (t 0.5) |

In 2023-24 the transfers that are left carried a little more information than the flagged ones. It was 2.5 bps against a cost of 14, and in 2025-26 it is zero for both. The 2025-26 columns were computed after the evaluation, as description.

### 15.4 The blockchain clock

- The block is ahead of the alert by a median 102 seconds in 2023-24 and 163 seconds in 2025-26.
- **There is nothing to be ahead of.** With 1-second prices, Bitcoin does not move in the first minute after the block. In 2023-24 it was lower five minutes after the block, by which time the alert had been posted, and by the same amount after deposits (-2.6 bps) and after withdrawals (-2.8), flagged or not. That is a small reaction to the post itself, not to what the transfer says. In 2025-26 it is gone (-0.2 and -0.6).
- Entering at the block instead of at the alert changes the copy trade by less than 1 bp at every hold in both periods.
- In the five minutes before the block of an unflagged deposit the price rose 1.6 bps (2023-24): no sign of anyone selling ahead of it.

### 15.5 What the search found on 2023-24

| Family | Combinations | Result |
|---|---|---|
| Bitcoin alerts: venue, size, counterparty, hour, bursts, quiet spells, prior move, net flow, each same-entity flag, coin age, inputs and outputs, fee; alone and on unflagged alerts; alert and block clock; 5 minutes to 24 hours | 2,314 | The best short-horizon cells beat their family placebo, so the small effect after deposits was real in those years. Six cells cleared the cost before costs were charged, by about 1 bp: 15 bps on 170 to 250 trades. |
| Stablecoin transfers to and from exchanges as a signal for Bitcoin | 465 + 57 state rules + 100 threshold and hold variants | The one lead (15.6). |
| Stablecoin mints and burns | 75 | Nothing: the best cell is matched by a third of the placebo shifts. |
| Dormant wallets waking up, short | 15 | Wrong sign (Bitcoin rose 19 bps over four hours, t -2.5), 180 alerts, almost all in one year. Not locked. |

### 15.6 The stablecoin lead, and why it had to be rebuilt before the lock

In 2023-24, being long Bitcoin for 24 hours after a USDT or USDC alert of 100M USD or more that involves an exchange: in the market 34% of the time, Sharpe 2.5 after costs against 1.8 for holding, positive in all four half-years, alpha of 11 bps a day (t 2.5), not explained by Bitcoin's own past returns (t 3.2 with them in the regression), and beaten by none of 120 day shifts. Counting all 57 state rules tried, the placebo matched the best one 1.7% of the time. Entering four hours late was as good.

Two things were wrong with it, both visible before the test:

- **The direction did not matter.** Bitcoin rose 60 bps in the day after dollars arrived at exchanges and 73 bps after dollars left. "Dollars arriving are buying power" does not predict that.
- **The threshold was not the same rule after 2024.** The tracker posted stablecoin transfers from 50M USD in 2023-24 and from 100M from 2025. "100M or more" was a quarter of the alerts in the search period and every alert afterwards: the rule would have been in the market 81% of the time. It was replaced by the alert's rank among the previous 90 days (top 10%: Sharpe 2.8, alpha 11.6 bps a day, t 3.3, in the market 21% of the time; top 25%: Sharpe 2.2).

### 15.7 The five locked rules and the test

Period: 2025-01-01 to 27 Nov 2026, 696 days. Holding Bitcoin throughout: -44.6% (log), Sharpe -0.54.

| Rule | 2023-24 (search) | 2025-26 (test) | Placebo share, test (net / alpha) | Grade |
|---|---|---|---|---|
| S1. Stablecoin alert in the top 10% by size, long 24 h | Sharpe 2.77, net +16.8 bps a day | **Sharpe -1.16**, net -6.0 bps a day (t -1.6), alpha -4.7 (t -1.4), 102 round trips | 0.46 / 0.55 | FAIL |
| S2. Same, top 25% | Sharpe 2.20, net +18.1 | **Sharpe -1.53**, net -11.9 (t -2.1) | 0.74 / 0.84 | FAIL |
| B1. Unflagged Bitcoin deposit in the top 10% by size, short 60 min | +15.0 bps a trade before costs (t 2.8), 170 trades | **+5.5** (t 0.7), 55 trades; -8.5 after costs | 0.23 | FAIL |
| B2. Unflagged deposit after Bitcoin rose 20 bps in the hour, short 60 min | +13.5 (t 2.7), 252 trades | **-0.7** (t -0.2), 314 trades; -14.7 after costs | 0.59 | FAIL |
| B3. Deposit of coins unmoved for 155 days or more, short 5 min | +16.3 (t 2.9), 85 trades | **-1.3** (t -0.6), 73 trades; -15.3 after costs | 0.83 | FAIL |

S1 ended the search period at +123% and the test period 42 points lower, while in the market 17% of the time. On random other days the same rule loses 6.8 bps a day, so its timing in the test period is indistinguishable from none.

### 15.8 What this says

- **Same-entity removal:** right about the data, no help for the trade.
- **Speed:** the chain is two to three minutes ahead of the alert and the price does not react at the block. Being faster buys nothing. Only the block clock was tested; the mempool clock could not be.
- **The stablecoin rule** is what a search produces when it is allowed to look for long enough in a rising market: Sharpe 2.8 in the search, -1.2 in the test. The in-period placebo did not catch it; the split in time did.
- **The small dip after a post** was the only thing that stood out statistically in 2023-24 (+2.2 bps for a short in five minutes after any directional alert, t 3.7). It is +0.2 in 2025-26.

Public Whale Alert messages do not give a tradeable direction for Bitcoin, on the alert clock or the block clock, with or without the exchanges' own transfers, at any hold from 5 minutes to 24 hours.

### 15.9 Checks, and corrections made along the way

- S1 and S2 recomputed from the alert file with separate pandas code, in both periods: net PnL a day, time in the market and Sharpe agree to three decimals. B1 to B3 recomputed from the feature table: trade counts and means agree. The feature table itself was not rebuilt independently.
- The evaluation code was first run on 2023-24 and reproduced the search numbers. Before the lock it refused to run on 2025-26.
- A progress note sent to the owner during the run reported the fixed 100M version (Sharpe 2.5). It was withdrawn before the lock for the reason in 15.6.
- A "surge" variant (24 hours of alert USD in the top quarter of 90 days) was dropped before the lock because it missed the placebo bar in its own search period.
- Not done: no independent reviewer; fills are 1-minute bar prices on spot, not order-book prices on the perpetual; the same-entity flags were not validated against a labelled address set.
- Known before the lock about 2025-26: the unfiltered results of section 14, that Bitcoin ended lower than it started, and how often each rule would fire. Listed in `LOCKED.md`.

### 15.10 Files

`research/whale-alerts/` on branch `claude/research-whale-alerts`: `DISCOVERY.md` (plan), `LOCKED.md` (the five rules), `d1_features.py` to `d6_stable_variants.py` and `dsearch.py` (search), `rules.py` (the rules as code), `e1_evaluate.py` and `c2_independent_rules.py` (test and check), `p3_after_evaluation.py` (description by period), outputs in `out/d` and `out/e`.

### 15.11 Where this leaves the idea

Anonymous transfers are closed: daily balances, live alerts, filtered alerts and stablecoin flows all give nothing that survives a test on unseen data. What has not been tested is a different kind of whale: accounts whose positions and past PnL are public (for example on Hyperliquid), where skill can be measured before copying. That is a new study, not a filter on this one.

## 16. The hack cases: what the average hides (29 Nov 2026)

The owner's objection to section 15: it is hard to believe there is no edge; look at how the market reacted when the Binance hackers moved the coins; and there are firms that specialise in tracking addresses, so maybe it is harder to compete now and people hide their moves.

**Answer: the objection is right about the events and it narrows the verdict.** In the two exchange hacks inside the sample, the on-chain footprint was public 30 to 60 minutes before Bitcoin fell, and the fall was 2% to 5%. What sections 14 and 15 closed is the *systematic* trade: copying the direction of every large alert. In both hacks that rule pointed the wrong way. Everything in this section is post hoc and descriptive: two events are not a test.

### 16.1 Binance, 29 Oct 2026

About 6.3 billion USD was taken from Binance on ten blockchains in about 20 minutes, attributed to the North Korean group TraderTraitor ([Wikipedia](https://en.wikipedia.org/wiki/2026_Binance_hack), [Fortune](https://fortune.com/2026/10/30/what-we-know-about-binance-hack-biggest-crypto-heist/)). Times of the theft are from the public timeline (16:05 ET = 20:05 UTC). Tracker posts and prices are from this study's data.

| UTC | Event | Bitcoin |
|---|---|---|
| 20:00 to 20:05 | Bitcoin slips 0.5% as the first theft transactions go out (cause not established) | 80,849 to 80,412 |
| 20:05 | Theft begins on the XRP Ledger | 80,412 |
| 20:06:03 | **Tracker's first post: 236M USD of XRP, Binance to an unknown new wallet** | 80,278 |
| 20:11 to 20:26 | Posts: 95M of SOL, 612M of USDT, 65M of ETH leave Binance | about 80,300 |
| 20:30 to 20:33 | Four posts: 16,687 BTC (1.34 billion USD) leave Binance for new wallets | 80,396 to 80,213 |
| 20:40 to 20:45 | **The move: -1.3% in five minutes** | 79,885 to 78,885 |
| 21:01 | Tether freezes wallets (public timeline); the tracker posts the freezes from 21:10 | 78,876 |
| 21:41 | Tracker's first post that carries the hack label | 79,487 |
| +4 hours, +24 hours from the first post | | -2.7%, -4.2% (low -5.0% after 23 hours) |

- **The footprint was public 27 to 34 minutes before the main move.** Five posts in four coins had gone out before Bitcoin had moved 0.1%.
- **The copy rule read it as bullish.** Coins leaving an exchange = long. It would have bought on each of the four Bitcoin posts, around 80,200 to 80,465. The same-entity flags of section 15 did not mark any of them.
- **The label came late.** By the time the tracker itself named the hack, 95 minutes after its first post, Bitcoin was already 1.0% lower; it lost another 1.9% by midnight.

### 16.2 Bybit, 21 Feb 2025

The cold wallet was drained at 14:13 to 14:16 UTC and the chief executive confirmed at 15:44 UTC ([Bybit's timeline](https://www.bybit.com/en/learn/this-week-in-bybit/bybit-security-incident-timeline), [SlowMist](https://slowmist.medium.com/slowmist-hacker-techniques-and-questions-behind-bybits-nearly-1-5-billion-theft-09f0b59da2e2)). The outflows were first flagged in public by the investigator ZachXBT ([Forklog](https://forklog.com/en/week-in-review-a-record-hack-altseasons-onset-and-shifts-at-the-sec/)); the sources read give no time for his post.

- 14:22:02: the tracker posts 1.13 billion USD of ETH, Bybit to an unknown wallet. Bitcoin 99,068.
- For the next 58 minutes Bitcoin does nothing (+0.1%).
- 15:21 to 15:26: -1.4% in five minutes, before the official confirmation. Kaiko reports the same for liquidity: it worsened before Bybit confirmed ([Kaiko](https://research.kaiko.com/insights/bybit-hack-by-the-numbers)).
- At the confirmation -1.9%; eight hours after the post -3.6%.
- Only Bitcoin prices were collected in this study. Ether, the coin that was stolen, fell about 3% to 4% on the day according to press reports.

### 16.3 Can the footprint be made into a rule? Not with this history

The Binance footprint as a mechanical rule: within 30 minutes, withdrawals from one exchange to non-exchange wallets in at least three coins, 500 million USD or more.

- It fires 12 times since 2023. Bitcoin was lower 24 hours later after 5 of the 12; mean -0.16%, and positive without the Binance hack itself.
- It misses Bybit, which was one coin in one transfer.
- The other eleven are routine: reserve moves at Binance, Kraken, Coinbase, OKX.

A rule fitted to two events whose outcome is known cannot be tested on those two events. What separated the hacks from the routine bursts was not in the transfer: it was someone recognising that the destination and the pattern were wrong.

### 16.4 Alerts that name a seller

| Named party | Alerts / days | Bitcoin after 15 min | 1 hour | 24 hours |
|---|---|---|---|---|
| Mt. Gox | 11 / 5 | -27 bps | -38 bps | +13 bps |
| FTX estate, Alameda | 17 / 8 | +10 | +4 | -65 |
| Genesis Trading | 16 / 9 | +8 | -18 | -83 |
| Hack and exploit wallets | 13 / 7 | -8 | +6 | +51 |
| Jump Trading | 26 / 19 | +2 | -18 | -32 |
| Wintermute | 89 / 68 | +1 | -8 | -24 |

Five to nineteen days each: too few to test, and no t-statistics were computed. Mt. Gox is the one that looks like a reaction. The German government's sales of June and July 2024 are not labelled by this tracker. Published accounts of them say Bitcoin fell about 10% over the weeks of selling, that the largest transfers came after most of the fall, and that the price rose on some days of heavy transfers ([Gemini](https://www.gemini.com/blog/crypto-for-sale-price-impacts-of-germanys-btc-liquidation-mt-gox-and-etf), [The Block](https://www.theblock.co/news/business/2024-07-10-german-government-bitcoin-transfers-july-10-304426)). The market traded the story of a known seller more than the individual transfers.

### 16.5 Is it harder to compete, and do people hide? What the sources say

Read from search summaries and one fetched page; not re-checked beyond that.

- **Specialists are faster than a public feed.** ZachXBT flagged Bybit before the exchange did, and Arkham pays bounties for such work ([Cointelegraph](https://cointelegraph.com/news/zach-xbt-identifies-lazarus-group-bybit-hack-arkham-bounty)). The Philadelphia Fed paper of section 2 finds small wallets following Whale Alert signals within minutes.
- **Copying is mostly unprofitable where it has been measured.** Bitquery: 74% of the six-figure gains on Pump.fun could not have been reproduced by a copier ([CryptoSlate](https://cryptoslate.com/pump-funs-biggest-winners-may-be-impossible-to-copy-as-752-million-study-exposes-hidden-trading-gap/)). A tracker's own simulation: most whale-copy strategies lose to buy-and-hold ([Deep Blue Alpha](https://dev.to/deepbluealpha/simulating-whale-copy-trading-the-data-says-most-strategies-fail-2fd9), a vendor blog).
- **The vendor evidence in favour is thin.** Nansen's own study (Ethereum tokens, March 2020 to March 2022) found one of six indicators built on its labels beat holding ETH, calls itself preliminary, and says the labels are mainly for discovery ([Nansen](https://www.nansen.ai/research/trading-crypto-with-nansen-smart-money)). It is a seller testing its own product in a bull market.
- **The big buyers left the chain.** Institutions buy through OTC desks and ETFs, which do not show as exchange flows ([Decrypt](https://decrypt.co/328136/chain-metrics-miss-full-picture-institutional-bitcoin-buying), [CoinDesk via KuCoin](https://www.kucoin.com/news/flash/foreign-media-etfs-are-undermining-the-relevance-of-on-chain-metrics)).
- **Those who must move on-chain split and mix.** The Bybit thieves moved the ether in 40 transfers of 10,000 ([Kaiko](https://research.kaiko.com/insights/bybit-hack-by-the-numbers)); the Binance thieves sent more than 600 million USD through THORChain and about 342 million through a coinjoin ([Crypto Briefing, citing TRM Labs](https://cryptobriefing.com/thorchain-north-korea-binance-hack-laundering)).
- **This study's own data agrees.** 55% of directional alerts are exchange housekeeping, Coinbase's custody arm is in 36% of them, and the small reaction to a post that existed in 2023-24 (2.2 bps) is gone in 2025-26.

So yes to both. A third reason sits beside them: the marginal buyer and seller of Bitcoin now trade where a block explorer cannot see.

### 16.6 What changes in the verdict

- **Stands:** copying the direction of large transfers has no edge, at any speed, with or without filters.
- **Corrected:** "anonymous transfers are closed" (15.11) was too broad. Rare, recognisable events are not closed: an exchange being drained, a known forced seller starting to move. In the two hacks here the window was 30 to 60 minutes and the move 2% to 5%.
- **What kind of edge that is:** about one event a year in this sample, a judgement about what a transfer *is* and not which way it goes, and a race against specialists who do it for a living. It cannot be given a Sharpe from two cases. It is an alarm for a person, not a strategy for the dashboard.
- **Not checked:** prices of ETH, BNB or XRP around the hacks; the time of the first public post on X in either case; whether Binance perpetuals were tradeable during the Binance hack (trading was halted at some point that evening).

### 16.7 Files

`research/whale-alerts/p4_hack_cases.py`, output `out/e/hack_cases.txt`.
