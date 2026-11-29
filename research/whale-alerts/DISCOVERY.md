# Filter search: can any subset of the alerts be traded?

Written on 29 Nov 2026, after the pre-specified study (`REPORT.md`) found nothing, and before any blockchain
data was collected. The owner asked for three things: dig for filters that remove the false positives, discard
transfers between addresses of the same entity, and use the blockchain itself because it is faster than the
alert.

## The danger, and the rule that answers it

Searching filters until one looks good always ends with one that looks good. With a few hundred subsets of a
few hundred alerts each, the best one shows 12 to 17 bps by luck alone. So the search is split in time:

1. **Discovery: alerts before 2025-01-01 only.** Anything may be tried there, as often as needed.
2. **No return after 2025-01-01 is computed for a new filter until the rules are locked.** The scripts of this
   search drop every alert from 2025 onward before any return is joined.
3. **Lock:** at most five rules, each with an exact definition, a clock and a hold, written in `LOCKED.md` and
   committed before the evaluation is run.
4. **Evaluation, once:** each locked rule on alerts from 2025-01-01. A rule passes if its mean return net of
   14 bps a round trip is positive with a day-clustered t of at least 2.6 (one-sided 5% after dividing by five
   rules), and the day-shift placebo agrees.
5. **In discovery, the best filter is compared with what the best of the same family reaches under the
   day-shift placebo.** A best-of-family that chance matches often is not locked.
6. A rule that passes is still only a candidate for forward paper trading on alerts after the lock date.

**What is already known about 2025-26** from `REPORT.md`, and so is not a clean test any more: all directional
alerts, by side, without Coinbase Institutional, by size, by venue and by year, on the alert clock. Those cuts
showed nothing there. The filters below have not been looked at in 2025-26.

## What will be searched

**A. Same-entity transfers (discard).** A directional alert is flagged internal if any of these holds, using
only what was knowable at the time of the alert:
- *address link:* an address on its unlabelled side appeared, in an earlier alert, on the side labelled with
  the same exchange;
- *sweep:* a deposit whose transaction has many inputs from many addresses (the exchange collecting its own
  deposit addresses);
- *round trip of the address:* the largest output returns to an address that is among the inputs;
- *repeated lots:* the same amount between the same two labels repeated within a short time;
- *batch:* a withdrawal with many outputs (the exchange paying many customers is not one whale).

**B. Chain features of what remains.** Age of the coins spent (time since the largest input was created),
number of inputs and outputs, share of the transaction that the alerted amount represents, whether the
destination is new, fee paid.

**C. Alert features.** Venue; size; named non-exchange counterparties (funds, miners, governments, market
makers); hour and weekday; whether the alert is the first after a quiet spell or part of a burst; the move of
the market before it.

**D. Clocks.** The alert time, the block time, and the first time the transaction was seen by the network if a
public source has it.

**E. Flow instead of single alerts.** Net USD to exchanges minus from exchanges over a rolling window, with
internal transfers removed.

**F. Other alert types.** Dormant-address activations.

**Holds:** 5, 15, 60 and 240 minutes. **Cost:** 14 bps a round trip, as before. **Direction:** as before (to an
exchange = short, from an exchange = long), unless a filter is found that reverses it in discovery, which is
then locked as its own rule.
