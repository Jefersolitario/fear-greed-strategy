# Locked rules of the filter search

Written and committed on 29 Nov 2026, before any return from 2025-01-01 onwards was computed for any of these
rules. The commit that adds this file is the evidence of the order. `e1_evaluate.py` refuses to run on 2025-26
unless this file is committed and the rule code is unchanged since.

The rules are code in `rules.py` (`locked_rules`). The words below describe that code. If the two disagree, the
code as committed with this file is the rule.

## What the search on 2023-24 found (details in `out/d/*.txt`)

- **Bitcoin whale alerts.** 2,314 filter x clock x hold combinations. Using each alert's real transaction, 55% of
  the directional alerts are flagged as the exchange moving its own coins (22% by the strict flags alone). The
  transfers that are left carry a little more information than the flagged ones (+2.5 bps against +0.3 bps at 15
  minutes), but no filter lifts the copy trade clearly above the 14 bps cost. The best cells reach 15 bps before
  costs on 170 to 250 trades.
- **The blockchain clock.** The block is a median 102 seconds ahead of the alert. With 1-second prices nothing
  happens between the block and the alert. About 3 bps of fall arrive 2 to 5 minutes after the block, which is after
  the alert is posted, and it is the same after deposits and after withdrawals, flagged or not. The time a
  transaction was first seen by the network could not be recovered from a public source.
- **Stablecoin mints and burns, dormant wallets.** Nothing that beats the placebo for its family and holds in both
  years.
- **Stablecoin whale alerts.** Being long Bitcoin for a day after a large USDT or USDC transfer that involves an
  exchange beat the day-shift placebo, in both years and all four half-years, was not explained by Bitcoin's own
  past returns, and did not need speed (entering four hours late was as good). The direction of the transfer did not
  matter, which the "dollars arriving are buying power" story does not predict. The first version used a fixed
  100M USD threshold. That cannot be carried forward: the tracker posted stablecoin transfers from 50M in 2023-24
  and from 100M from 2025, so every later alert passes it. The locked versions use the alert's rank among the
  previous 90 days instead.

## The five rules

Common to all: the signal is the Whale Alert Telegram message as posted. Entry at the open of the first whole
minute after the post, on Binance BTCUSDT (spot price as the mark, as in the earlier study). Cost 7 bps each time a
position is opened or closed (14 bps a round trip). An "exchange" is a name on the list fixed in `wa_common.py`
before any data was collected.

**S1. Stablecoin alert in the top 10% by size -> long 24 hours.**
Universe: transfers of USDT or USDC where exactly one side is an exchange (either direction). For each alert,
rank = share of the universe alerts posted in the 90 days before it (at least 20 of them) whose USD amount is not
larger. Signal when rank >= 0.90. Position: long from the entry until 1,440 minutes after the most recent signal
(a new signal extends the hold, it does not add to it).

**S2. Stablecoin alert in the top 25% by size -> long 24 hours.**
As S1 with rank >= 0.75. It is the weaker sibling of S1 and is here to show whether the effect has a dose.

**B1. Real Bitcoin deposit in the top 10% by size -> short 60 minutes.**
A Bitcoin transfer from a non-exchange to an exchange, whose transaction is known and carries none of the
same-entity flags of `d1_features.py` (repeated lot, address linked to the same exchange, coins that came from this
exchange before, sweep of 10 or more input addresses, largest output returning to the sender), and whose USD amount
is in the top 10% of the directional Bitcoin alerts of the previous 90 days (at least 30 of them). One trade per
alert, closed after 60 minutes. Trades may overlap.

**B2. Real Bitcoin deposit after Bitcoin rose 20 bps or more in the previous hour -> short 60 minutes.**
Same "real deposit" as B1, without the size condition, when Bitcoin's 1-minute open at the alert's minute is at
least 20 bps above the open 60 minutes earlier.

**B3. Deposit of coins unmoved for 155 days or more -> short 5 minutes.**
A Bitcoin transfer from a non-exchange to an exchange whose largest input was created at least 155 days before the
transaction's block. No same-entity filter (that is the cell that was found). One trade per alert, closed after 5
minutes.

## The evaluation, run once

Period: 2025-01-01 00:00 UTC to the end of the price data (696 whole days, to 27 Nov 2026).

For S1 and S2 (one position that is on or off): daily net PnL in bps of notional; its mean and t; Sharpe; alpha
after removing the market's own daily return; the circular day-shift placebo (every signal moved by k whole days,
k = -60..60 without 0, wrapping round the period, so the number of signals and the time in the market stay the
same): the share of shifts whose net PnL, and whose alpha, is at least the observed one.

For B1 to B3 (one trade per alert): mean return per trade before and after the 14 bps, t with trades grouped by day,
and the day-shift placebo on the mean.

**Grade, fixed now:**
- **PASS:** net mean above zero, t of the net mean at least 2.6 (one-sided 5% divided by five rules), and placebo
  share at most 0.05 (for S1 and S2: both the net and the alpha share).
- **SUPPORTED, not proven:** net mean above zero, placebo share at most 0.05, t at least 1.65.
- **FAIL:** anything else.

A PASS makes a rule a candidate for forward paper trading on alerts after today. It is not a licence to trade
money. A SUPPORTED rule may be paper traded as a watch item. Nothing else will be changed after seeing the result:
no new threshold, no new hold, no rescue of a failed rule.

## Expectations written down before the run

- B1 and B2 earned about the cost and no more in 2023-24 (+1.0 and -0.5 bps net). They are locked to answer the
  question that was asked, and I expect them to fail on the net.
- B3 rests on 85 trades on 40 days, most of them in mid-2024. I expect it to fail.
- S1 is the only rule with a real chance. Being long only, in a period in which Bitcoin fell overall, it has to
  have real timing to show a positive net mean.

## What was already known about 2025-26 when this was written

- From `REPORT.md`: the copy trade on all directional Bitcoin alerts, by side, by size, by venue and by year, on the
  alert clock, loses 13 to 15 bps a trade net in 2025-26.
- From other documents of the project: Bitcoin was lower at the end of November 2026 than at the start of 2025.
- Counts that need no return: how many stablecoin alerts were posted each quarter and their sizes; how often each
  locked rule fires in 2025-26 (S1: 282 signals on 119 days, in the market 17% of the time; S2: 656 on 264 days,
  39%; B1: 56 trades; B2: 314; B3: 73); how many Bitcoin alerts carry each same-entity flag.
- Not known: any return after a stablecoin alert in 2025-26, and any return of a Bitcoin alert filtered by the
  transaction-based flags, by coin age or on the block clock in 2025-26.
