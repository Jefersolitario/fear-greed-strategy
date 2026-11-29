# Pre-specification: does copying Whale Alert pay within minutes?

Written on 29 Nov 2026, before any alert history was collected and before any price was put next to any
alert. The git history of this branch shows the order: this file is committed before the first data run.
Anything changed after results were seen is listed in `REPORT.md` under "Deviations".

Research only. Public pages and public market data, no API key, no account, no orders.

## Why this study

The daily study (project document `claude/whale-copy-study.md`) found no edge in copying daily whale balance
changes over 1 to 30 days. The owner's objection: the market reacts within minutes, so a rule that trades 24
to 48 hours later tests the wrong thing. This study tests the fast version.

Choices made by the owner on 29 Nov 2026, before the data:
- **Tracker:** Whale Alert (`@whale_alert` on X).
- **Direction:** both sides. Coins sent to an exchange = short. Coins taken off an exchange = long.
  Wallet-to-wallet transfers carry no direction.
- **Venue:** Binance perpetuals, taker orders.
- **Coin:** Bitcoin only.

Known from the owner's earlier notes: a bot that can act within seconds on a normal internet connection, no
co-location.

## Data

- **Alerts.** Whale Alert's public Telegram channel `whale_alert_io`, read through Telegram's public web
  preview (`https://t.me/s/whale_alert_io`), from 2023-01-01 00:00 UTC to the newest message. X itself cannot
  be read by a program. The channel carries the same automatic alerts; whether a post appears on Telegram and
  on X in the same second is **not verified**, and the channel has had no new message since 27 Oct 2026.
  Each message gives the post time to the second (the page's `datetime` attribute), the text, and a link
  that holds the transaction hash.
- **An alert** is a message whose text matches
  `<amount> $BTC (<usd> USD) transferred from <source> to <destination>` (`#BTC` in older messages).
  Mints, burns, news posts and other coins are not Bitcoin alerts.
- **Counterparty kinds.** A name that starts with "unknown" is *unknown*. A name on the exchange list in
  `wa_common.py` (fixed in this commit) is an *exchange*. Any other name is *other* and counts as
  non-exchange. The full table of names and counts is published; an exchange found missing from the list is
  reported and tested as a sensitivity, never added to the primary sample.
- **Alert kinds.** `to_exchange`: destination is an exchange, source is not; copy direction = short (-1).
  `from_exchange`: source is an exchange, destination is not; copy direction = long (+1).
  `inter_exchange` and `unlabelled` (neither side an exchange): no direction.
  **Directional alerts** = `to_exchange` and `from_exchange`.
- **Prices.** Binance spot BTCUSDT from `https://data-api.binance.vision/api/v3/klines`: every 1-minute bar
  over the whole period, and 1-second bars from 10 minutes before to 10 minutes after each alert. Spot stands
  in for the perpetual.
- **Block times** (best effort): for a random sample of alerts, the confirmation time of the transaction from
  a public block explorer, to measure how late the alert is.

## Clocks and outcomes

- `t` = the post time of the alert. `m0` = the minute that contains `t`.
- **Minute clock (primary).** Entry = the open of minute `m0 + 1`: the first minute boundary after the post,
  0 to 60 seconds later. Exit = the open of the minute `H` minutes after entry.
  `H` in {1, 5, 15, 60, 240, 1440}.
- **Second clock.** Entry = the close of the 1-second bar that opens at `t + 5 s`. Exits at
  `t + {10, 15, 30, 60, 120, 300, 600} s`. Also reported: the move from `t` to `t + 5 s` (what a follower who is
  5 seconds late gives up) and the path from `t - 600 s` to `t`.
- **Outcome.** Copy-signed return in basis points: direction x 10,000 x ln(exit / entry).
- **Before the alert.** Copy-signed return over the 10 and the 60 minutes that end at the open of `m0`. A
  positive value means the market had already moved the copy way before the post.

## Tests

**Family P (primary, 6 tests):** the mean copy-signed return of all directional alerts, one test for each `H`
on the minute clock.

- **Placebo (the p-value that counts).** Every alert is moved by the same whole number of days, drawn from
  -60..-1 and +1..+60, keeping its time of day, its direction and the clustering of alerts. 2,000 draws.
  Two-sided p = share of draws whose absolute mean is at least the observed one. Alerts whose shifted time
  falls outside the price data are dropped from that draw.
- Also reported: a t-statistic clustered by UTC day (mean of the daily sums over its standard error).
- Benjamini-Hochberg at q = 0.10 across the 6 tests, on the placebo p.

**Family S (secondary, reported, not graded on its own):** the same by direction; without Coinbase
Institutional; alerts at or above the median USD size; `unlabelled` and `inter_exchange` alerts as
no-direction controls (raw and absolute return).

**Tradeable cells (15):** {all directional, without Coinbase Institutional, size at or above the median,
to_exchange only, from_exchange only} x hold `H` in {5, 15, 60} minutes on the minute clock. Every alert is
one trade of 1,000 USD. Cost: 5 bps taker fee and 2 bps half-spread per side, **14 bps a round trip**, no
market impact, no funding.

- **Split in time.** Selection: alerts before 2025-01-01. Evaluation: from 2025-01-01. The cell with the
  highest mean net return in selection is evaluated once on evaluation. All 15 cells are shown for both
  periods.
- Inference for a cell: the day-clustered t on net returns, and the placebo on gross returns.

**Fast moves.** The share of directional alerts followed within 5, 15 and 60 minutes by a second in which
Bitcoin had moved 0.4% or more within 60 seconds (the trigger file of the Bitcoin-shocks study, 2023-01-02
to 2026-11-21), against the same day-shift placebo; and the sign of those moves against the copy direction.

## Grade, fixed now

- **Supported:** a family-P test at 5, 15 or 60 minutes survives Benjamini-Hochberg with a positive mean, the
  mean is positive in both periods, and the selected tradeable cell has a positive mean net return in the
  evaluation period with a day-clustered t of 2 or more.
- **Lead:** a family-P survivor in the copy direction that fails the cost or the period condition; or a
  tradeable cell with a positive mean net return in both periods.
- **None:** anything else.

A significant mean in the opposite direction (fading the alert) is a different idea. It is reported as a
lead at most, never as support.

## What this cannot show

- Fills. Entry and exit are bar prices, not order-book prices.
- X's own timing, the perpetual's price, anything after 27 Oct 2026, any coin other than Bitcoin.
- Whether a faster reader of the chain (who sees the transaction before the alert) has an edge. The path
  before the alert and the block-time sample show only how much had happened before a follower could act.

Seeds: `numpy.random.default_rng(20261129 + k)`, k fixed in the code.
