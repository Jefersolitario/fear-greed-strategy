# Filter search on Whale Alert: same-entity transfers removed, the blockchain clock, stablecoin alerts (29 Nov 2026)

**Verdict: no rule survives. About 3,000 filter combinations were searched on 2023-24, five rules were locked in writing, and all five failed the one test on 2025-26. Evidence grade: none.**

The owner asked for three things after the minute-level study (`REPORT.md`): filter the alerts to remove false positives, discard transfers between addresses of the same entity, and use the blockchain itself because it is faster. The owner also asked not to stop until alpha was found. The search stopped at the test of the locked rules. Searching further on 2025-26 would only produce a rule fitted to those two years.

## 1 How it was run

- **Split in time.** Search on alerts before 2025-01-01 only, as freely as needed. No return after that date was computed for a new filter until the rules were locked (`DISCOVERY.md`, written before the blockchain data was collected). The search scripts drop every later alert before any return is joined.
- **Lock.** Five rules with exact definitions, the grade and the expectations in `LOCKED.md`, committed (`9ee89a0`) before the evaluation (`ea086c8`). The evaluation script refuses to run unless that file is committed and the rule code is unchanged.
- **Grade.** PASS = net mean above zero after 14 bps a round trip, t of at least 2.6, and the day-shift placebo agrees (share at most 0.05). SUPPORTED = the same with t of at least 1.65.
- **Best-of-family placebo in the search.** The best filter of a family was compared with the best of the same family when all alerts are moved by whole days.

## 2 Data added

| Item | What was collected |
|---|---|
| Transactions | The real Bitcoin transaction of every Bitcoin message that carries a hash: 10,670, from two public block explorers. Inputs, outputs, addresses, fee, block time. 6,764 of the 6,814 directional alerts have one. |
| Coin age | For those 6,764: the block time of the transaction that created the largest input. |
| Prices at the block | 1-second prices from 5 minutes before to 15 minutes after each block time. |
| Other messages | 6,153 messages that are not transfers: 2,083 stablecoin mints, 1,552 burns, 327 dormant-wallet activations. |
| First sighting in the network | **Not available.** The public source returned nothing for past transactions. The mempool clock could not be tested; the block clock could. |

## 3 Same-entity transfers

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

## 4 The blockchain clock

- The block is ahead of the alert by a median 102 seconds in 2023-24 and 163 seconds in 2025-26.
- **There is nothing to be ahead of.** With 1-second prices, Bitcoin does not move in the first minute after the block. In 2023-24 it was lower five minutes after the block, by which time the alert had been posted, and by the same amount after deposits (-2.6 bps) and after withdrawals (-2.8), flagged or not. That is a small reaction to the post itself, not to what the transfer says. In 2025-26 it is gone (-0.2 and -0.6).
- Entering at the block instead of at the alert changes the copy trade by less than 1 bp at every hold in both periods.
- In the five minutes before the block of an unflagged deposit the price rose 1.6 bps (2023-24): no sign of anyone selling ahead of it.

## 5 What the search found on 2023-24

| Family | Combinations | Result |
|---|---|---|
| Bitcoin alerts: venue, size, counterparty, hour, bursts, quiet spells, prior move, net flow, each same-entity flag, coin age, inputs and outputs, fee; alone and on unflagged alerts; alert and block clock; 5 minutes to 24 hours | 2,314 | The best short-horizon cells beat their family placebo, so the small effect after deposits was real in those years. Six cells cleared the cost before costs were charged, by about 1 bp: 15 bps on 170 to 250 trades. |
| Stablecoin transfers to and from exchanges as a signal for Bitcoin | 465 + 57 state rules + 100 threshold and hold variants | The one lead (section 6 below). |
| Stablecoin mints and burns | 75 | Nothing: the best cell is matched by a third of the placebo shifts. |
| Dormant wallets waking up, short | 15 | Wrong sign (Bitcoin rose 19 bps over four hours, t -2.5), 180 alerts, almost all in one year. Not locked. |

## 6 The stablecoin lead, and why it had to be rebuilt before the lock

In 2023-24, being long Bitcoin for 24 hours after a USDT or USDC alert of 100M USD or more that involves an exchange: in the market 34% of the time, Sharpe 2.5 after costs against 1.8 for holding, positive in all four half-years, alpha of 11 bps a day (t 2.5), not explained by Bitcoin's own past returns (t 3.2 with them in the regression), and beaten by none of 120 day shifts. Counting all 57 state rules tried, the placebo matched the best one 1.7% of the time. Entering four hours late was as good.

Two things were wrong with it, both visible before the test:

- **The direction did not matter.** Bitcoin rose 60 bps in the day after dollars arrived at exchanges and 73 bps after dollars left. "Dollars arriving are buying power" does not predict that.
- **The threshold was not the same rule after 2024.** The tracker posted stablecoin transfers from 50M USD in 2023-24 and from 100M from 2025. "100M or more" was a quarter of the alerts in the search period and every alert afterwards: the rule would have been in the market 81% of the time. It was replaced by the alert's rank among the previous 90 days (top 10%: Sharpe 2.8, alpha 11.6 bps a day, t 3.3, in the market 21% of the time; top 25%: Sharpe 2.2).

## 7 The five locked rules and the test

Period: 2025-01-01 to 27 Nov 2026, 696 days. Holding Bitcoin throughout: -44.6% (log), Sharpe -0.54.

| Rule | 2023-24 (search) | 2025-26 (test) | Placebo share, test (net / alpha) | Grade |
|---|---|---|---|---|
| S1. Stablecoin alert in the top 10% by size, long 24 h | Sharpe 2.77, net +16.8 bps a day | **Sharpe -1.16**, net -6.0 bps a day (t -1.6), alpha -4.7 (t -1.4), 102 round trips | 0.46 / 0.55 | FAIL |
| S2. Same, top 25% | Sharpe 2.20, net +18.1 | **Sharpe -1.53**, net -11.9 (t -2.1) | 0.74 / 0.84 | FAIL |
| B1. Unflagged Bitcoin deposit in the top 10% by size, short 60 min | +15.0 bps a trade before costs (t 2.8), 170 trades | **+5.5** (t 0.7), 55 trades; -8.5 after costs | 0.23 | FAIL |
| B2. Unflagged deposit after Bitcoin rose 20 bps in the hour, short 60 min | +13.5 (t 2.7), 252 trades | **-0.7** (t -0.2), 314 trades; -14.7 after costs | 0.59 | FAIL |
| B3. Deposit of coins unmoved for 155 days or more, short 5 min | +16.3 (t 2.9), 85 trades | **-1.3** (t -0.6), 73 trades; -15.3 after costs | 0.83 | FAIL |

S1 ended the search period at +123% and the test period 42 points lower, while in the market 17% of the time. On random other days the same rule loses 6.8 bps a day, so its timing in the test period is indistinguishable from none.

## 8 What this says

- **Same-entity removal:** right about the data, no help for the trade.
- **Speed:** the chain is two to three minutes ahead of the alert and the price does not react at the block. Being faster buys nothing. Only the block clock was tested; the mempool clock could not be.
- **The stablecoin rule** is what a search produces when it is allowed to look for long enough in a rising market: Sharpe 2.8 in the search, -1.2 in the test. The in-period placebo did not catch it; the split in time did.
- **The small dip after a post** was the only thing that stood out statistically in 2023-24 (+2.2 bps for a short in five minutes after any directional alert, t 3.7). It is +0.2 in 2025-26.

Public Whale Alert messages do not give a tradeable direction for Bitcoin, on the alert clock or the block clock, with or without the exchanges' own transfers, at any hold from 5 minutes to 24 hours.

## 9 Checks, and corrections made along the way

- S1 and S2 recomputed from the alert file with separate pandas code, in both periods: net PnL a day, time in the market and Sharpe agree to three decimals. B1 to B3 recomputed from the feature table: trade counts and means agree. The feature table itself was not rebuilt independently.
- The evaluation code was first run on 2023-24 and reproduced the search numbers. Before the lock it refused to run on 2025-26.
- A progress note sent to the owner during the run reported the fixed 100M version (Sharpe 2.5). It was withdrawn before the lock for the reason given under "The stablecoin lead" above.
- A "surge" variant (24 hours of alert USD in the top quarter of 90 days) was dropped before the lock because it missed the placebo bar in its own search period.
- Not done: no independent reviewer; fills are 1-minute bar prices on spot, not order-book prices on the perpetual; the same-entity flags were not validated against a labelled address set.
- Known before the lock about 2025-26: the unfiltered results of `REPORT.md`, that Bitcoin ended lower than it started, and how often each rule would fire. Listed in `LOCKED.md`.

## 10 Files

`research/whale-alerts/` on branch `claude/research-whale-alerts`: `DISCOVERY.md` (plan), `LOCKED.md` (the five rules), `d1_features.py` to `d6_stable_variants.py` and `dsearch.py` (search), `rules.py` (the rules as code), `e1_evaluate.py` and `c2_independent_rules.py` (test and check), `p3_after_evaluation.py` (description by period), outputs in `out/d` and `out/e`.

## 11 Where this leaves the idea

Anonymous transfers are closed: daily balances, live alerts, filtered alerts and stablecoin flows all give nothing that survives a test on unseen data. What has not been tested is a different kind of whale: accounts whose positions and past PnL are public (for example on Hyperliquid), where skill can be measured before copying. That is a new study, not a filter on this one.
