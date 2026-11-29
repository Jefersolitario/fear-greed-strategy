# Deviations from the pre-specification

1. **Exchange names are matched on letters and digits only** (29 Nov 2026, after the endpoint probe, before the
   alert history was collected and before any price was read). The probe showed that Whale Alert writes some
   exchanges as one hashtag word (`#CryptoCom`), which the list spells with punctuation (`crypto.com`). The
   list itself is unchanged; only the comparison ignores spaces and punctuation. No exchange was added.
2. **The placebo enumerates the 120 possible day shifts once each** instead of drawing 2,000 times from them
   (29 Nov 2026, written with the analysis script, before any price was read). It is the same null, computed
   exactly. The smallest attainable p-value is 1/121 = 0.008, which still allows a test to pass
   Benjamini-Hochberg across six.
3. **Median size is taken from the selection period** (directional alerts before 2025-01-01), so that the
   size filter could have been applied in real time. The pre-specification did not say which period.

## Calibration of the placebo (synthetic data, before any price was read)

`calibrate_placebo.py`, 100 simulated markets with slow volatility, 6,000 alerts in clusters of eight:
- No effect: the placebo rejects at a nominal 5% in 4% to 9% of simulations, depending on the hold (about 7%
  on average, so slightly liberal).
- A planted drift of 2 bps in the copy direction over the first five minutes is found in 100% of simulations
  at 5 minutes, 97% at 15 and 54% at 60.
- The fast-move test rejects 5% to 8% of true nulls.
