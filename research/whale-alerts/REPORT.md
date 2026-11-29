# Does copying Whale Alert pay within minutes? Bitcoin, 2023 to 2026

**Status (29 Nov 2026):** finished. Verdict: **no. Evidence grade: none.** Nothing was built for trading. No
independent reviewer has run; the session that ran the study recomputed the key numbers with separate code.

Research only. Public pages and public market data, no API key, no account, no orders.

## 1. Verdict

**The market does not respond to a Whale Alert Bitcoin alert in a way a follower can trade.**

- **The primary test.** Copying all 6,812 directional alerts (short when coins go to an exchange, long when they
  leave one) earned +0.07 bps over 1 minute, +0.46 over 5, +0.35 over 15, -0.25 over 60, -0.88 over 4 hours and
  -0.81 over 24 hours, before costs. No horizon survives false-discovery control (smallest q 0.25). The cost
  to beat is 14 bps a round trip.
- **The first seconds.** Entering 5 seconds after the post: +0.04 bps after 10 seconds, +0.08 after one
  minute, +0.58 after five. In the first 5 seconds the price moved -0.01 bps.
- **Nothing changes at the alert.** The mean absolute move in the 60 seconds before the post is 5.02 bps and in
  the 60 seconds after it 5.02 bps; over five minutes 11.6 before and 11.5 after.
- **Every tradeable cell loses.** All 15 pre-specified cells (five filters, three holding periods) lose 9 to 20
  bps a trade after costs in 2023-24 and 13 to 15 in 2025-26. The cell chosen on 2023-24 loses 14.7 bps a
  trade in 2025-26.
- **One real but tiny effect.** After coins are sent to an exchange the price falls 1.45 bps over the next five
  minutes (placebo p 0.008). It was 5.4 bps in 2024, 1.3 in 2025 and -0.4 in 2026. It never came near 14.
- **The alert is late.** It is posted a median 142 seconds after its block (80% between 75 and 250 seconds), and
  in the ten minutes before the post the price moved 1.0 bp *against* the copy direction (t -3.0).

The test was strong enough to see far less than the cost: on simulated data a planted drift of 2 bps over five
minutes was found every time.

## 2. What was tested

Fixed in `PRESPEC.md`, committed before any alert or price was collected. The owner's choices:
Whale Alert; both sides (to an exchange = short, from an exchange = long, wallet-to-wallet ignored); Binance
perpetuals at taker cost, 14 bps a round trip; Bitcoin only.

- **Alerts:** Whale Alert's public Telegram channel, read through Telegram's public web preview. Post times
  are to the second. X cannot be read by a program; whether a post appears on both in the same second is not
  verified.
- **Prices:** Binance spot BTCUSDT, every 1-minute bar and 1-second bars from 10 minutes before to 10 minutes
  after each alert. Spot stands in for the perpetual.
- **Minute clock (primary):** entry at the first minute boundary after the post, 0 to 60 seconds later.
- **Second clock:** entry 5 seconds after the post.
- **Placebo:** every alert moved by the same whole number of days (all 120 shifts from -60 to +60), keeping its
  time of day, direction and clustering.
- **Split:** selection before 2025-01-01, evaluation after.

## 3. Data

| | |
|---|---|
| Messages read | 37,303 since 2023-01-01, in 1,866 page requests, all answered |
| Bitcoin transfer alerts | 10,536, from 3 Jan 2023 to 29 Nov 2026 |
| Directional | 6,814 on 1,102 days: 3,178 to an exchange, 3,636 from an exchange; 713 billion USD |
| No direction | 3,167 unknown to unknown or other names, 555 between exchanges |
| Coinbase Institutional | a party to 2,423 of the directional alerts (36%) |
| Size | median 66 million USD, 90th percentile 179 million, largest 3.2 billion |
| Clustering | median 4 directional alerts on an active day; 22% come within 10 minutes of the previous one |
| Minute bars | 2,145,600, of which 80 missing and filled with the previous close |
| 1-second windows | all 10,536 alerts, 14,720 requests, none refused |
| Block times | 2,500 randomly sampled alerts, all answered |

Names that are exchanges but were not on the fixed list, so count as non-exchange: Coinbene (21 mentions),
HashKey (4), FixedFloat (4), Paxful (1). Ceffu (153, Binance's custody partner), Cumberland (184), Galaxy
Digital (80) and other trading firms are also non-exchange by the rule. 30 of 10,536 alerts are too few to move
any number here, so no sensitivity run was made.

## 4. Results

Full tables: `out/p1/tables.md`. Per-alert returns: `out/p1/event_level.csv.gz`.

### 4.1 Family P: all directional alerts, copy-signed return in bps

| Hold | n | Mean | t by day | Placebo p | q | 2023-24 | 2025-26 |
|---|---|---|---|---|---|---|---|
| 1 min | 6,812 | +0.07 | 0.78 | 0.438 | 0.818 | +0.32 | -0.06 |
| 5 min | 6,812 | +0.46 | 1.78 | 0.041 | 0.248 | +1.14 | +0.08 |
| 15 min | 6,811 | +0.35 | 0.85 | 0.347 | 0.818 | +1.48 | -0.27 |
| 60 min | 6,810 | -0.25 | -0.31 | 0.711 | 0.818 | -0.89 | +0.11 |
| 4 hours | 6,810 | -0.88 | -0.52 | 0.579 | 0.818 | -1.98 | -0.27 |
| 24 hours | 6,810 | -0.81 | -0.23 | 0.818 | 0.818 | -2.88 | +0.33 |

### 4.2 By side

| | 5 min | 15 min | 60 min | 4 hours |
|---|---|---|---|---|
| To an exchange (short), 3,176 alerts | +1.45 (p 0.008) | +1.13 (p 0.074) | +1.31 | +4.15 |
| From an exchange (long), 3,636 alerts | -0.41 | -0.33 | -1.61 | -5.27 (p 0.066) |
| Without Coinbase Institutional, 4,389 | +0.57 (p 0.025) | +0.41 | -0.53 | +0.55 |
| At or above the median size, 3,914 | +0.28 | +0.17 | -0.64 | -0.70 |

- The "sell" reading of a deposit has the right sign and is statistically visible at five minutes. The "buy"
  reading of a withdrawal has the wrong sign at every horizon.
- Deposits by year, 5 minutes: +1.05 (2023), +5.36 (2024), +1.26 (2025), -0.40 (2026). Post hoc.
- By size (post hoc): top 10% -0.15 bps at 5 minutes; top 1% (69 alerts) +1.43, t 1.0. Bigger is not better.
- By venue (post hoc): deposits to Binance +0.28 at 5 minutes; to Coinbase +2.21; to Kraken +12.4 at 60 minutes
  (204 alerts, t 2.75, the largest number in the table and still under the cost).

### 4.3 Tradeable cells, net of 14 bps a round trip

| | 2023-24 | 2025-26 |
|---|---|---|
| Gross mean per trade, range over the 15 cells | -6.3 to +4.7 bps | -0.8 to +0.8 bps |
| Net mean per trade | -20.3 to -9.3 bps | -14.8 to -13.2 bps |
| Cells with a positive net mean | 0 of 15 | 0 of 15 |
| Share of trades that beat the cost, 2025-26 | | 12% to 35% |

Selected on 2023-24: deposits only, 60-minute hold: -9.3 bps net, then -14.7 in 2025-26 (t by day -8.5).

A single trade is noise around zero: at 15 minutes 24.2% of copy trades gain more than 14 bps and 23.5% lose
more than 14.

### 4.4 Second clock (1-second prices, 6,814 directional alerts)

| From | To | Copy-signed mean (bps) | t by day |
|---|---|---|---|
| 10 min before | the post | -1.00 | -2.99 |
| 5 min before | the post | -0.72 | -3.02 |
| 1 min before | the post | -0.22 | -2.28 |
| the post | +5 s | -0.01 | -0.52 |
| +5 s | +10 s | +0.04 | 1.46 |
| +5 s | +60 s | +0.08 | 0.79 |
| +5 s | +2 min | +0.28 | 1.97 |
| +5 s | +5 min | +0.58 | 2.21 |
| +5 s | +10 min | +0.62 | 1.84 |

Before a deposit alert the price had risen about 1 bp; before a withdrawal alert it had fallen about 1 bp. Coins
are sent to exchanges into small strength and taken off into small weakness. Someone who traded the copy
direction ten minutes before the post would have been 1 bp down when it appeared.

### 4.5 Is the market more active around alerts?

- Against the same clock time on other days, yes: the mean absolute 5-minute move after an alert is 11.4 bps
  against 9.8 (p 0.025); a move of 0.4% or more within a minute follows 3.7% of alerts within five minutes
  against 2.5% (p 0.008).
- Against the minutes just before the alert, no: such a fast move precedes 4.0% of alerts within five minutes
  and follows 3.7%; within an hour 17.5% before and 17.3% after. The absolute move is the same before and after.
- When a fast move does follow, it is in the copy direction 54% of the time within 5 minutes and 50% within 60.

So alerts arrive when the market is already busy. They do not make it busier, and they do not say which way.

### 4.6 How late the alert is

Post time minus the block's own timestamp, 2,500 alerts: median 142 seconds, 10th percentile 75, 90th percentile
250; 93% within five minutes. 1.7% are stamped before their block, which is a quirk of miner-set block times.
The transaction was public before its block, so a reader of the chain is further ahead than these numbers.

## 5. Deviations and choices made after the pre-specification

See `DEVIATIONS.md`. All three were made before any price was read: exchange names compared on letters and
digits only; the placebo enumerates its 120 shifts instead of sampling them; the median size is taken from the
selection period.

Post hoc, not tests: everything marked so in 4.2, section 4.5's before-and-after comparison, and
`out/p1/diagnostics.txt`.

## 6. Checks

- `calibrate_placebo.py` (synthetic data, before any price was read): the placebo rejects 4% to 9% of true nulls
  at a nominal 5%, and finds a planted 2 bps drift over five minutes in 100% of simulations.
- `c1_independent_check.py`: the six family-P rows (n, mean, t by day, both periods), one tradeable cell, the
  pre-alert mean and two second-clock windows recomputed with pandas from the raw outputs. All match to four
  decimals.
- A second run of `p1_event_study.py` gives identical tables.
- The 44 alerts read by hand earlier on 29 Nov, whose dates had been reconstructed, match the collected history
  on all 44: same date, minute, amount and USD value.
- `selfcheck.py` runs in the workflow before every data stage.

## 7. What this does not show

- Fills. Entry and exit are bar prices on Binance spot, not order-book prices on the perpetual.
- X's own timing. If X posts earlier than Telegram, a follower there starts earlier; the path before the post
  (4.4) shows nothing to gain in those minutes.
- Other coins, other trackers, alerts that name a known trader.
- A drift under about 0.5 bps, which could not pay for anything.

## 8. How to reproduce

`RUN` names the stages the workflow `research-whale-alerts` runs on a push: `probe`, `alerts`, `prices`,
`blocks`. The analysis runs offline on the committed outputs:

```
cd research/whale-alerts
python p1_event_study.py <btc_triggers.csv.gz>     # the file is on branch claude/research-btc-alts, out/s1
python p2_diagnostics.py <btc_triggers.csv.gz>
python c1_independent_check.py
```

Order of work in the git history: pre-specification and collectors (`be1e8cd`), probe output, name-matching
fix and first deviation (`c29253e`), analysis script and calibration (`f6b3603`), then the data
(`fd6dd67`), then the results.
