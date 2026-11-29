"""Size and power of the placebo test on simulated data, plus unit checks. usage: python -I tests/test_stats.py <scripts_dir>"""
import sys
import numpy as np
sys.path.insert(0, sys.argv[1])
from stats import nw_slope, placebo_p_slope, bh, rolling_prior, sharpe, max_drawdown

rng = np.random.default_rng(7)

# unit checks
a = np.arange(10, dtype=float)
r = rolling_prior(a, 3, lambda sw: sw.mean(axis=1))
assert np.isnan(r[:3]).all() and r[3] == 1.0 and r[9] == 7.0, r           # mean of the 3 values BEFORE i
rej, q = bh([0.001, 0.04, 0.5, 0.9], 0.10)
assert rej.tolist() == [True, True, False, False] and abs(q[1] - 0.08) < 1e-12
assert abs(max_drawdown(np.array([1.0, -2.0, -1.0, 5.0])) + 3.0) < 1e-12
x = rng.normal(size=500); y = 2 * x + rng.normal(size=500)
b, t = nw_slope(x, y, 0)
assert abs(b - 2) < 0.2 and t > 20
print("unit checks ok")


def simulate(n, h, effect):
    e = rng.normal(size=n + 7)
    x = np.convolve(e, np.ones(7) / np.sqrt(7), mode="valid")[:n]                 # persistent signal, like a 7-day change
    vol = np.exp(0.5 * np.convolve(rng.normal(size=n + 60), np.ones(60) / np.sqrt(60), mode="valid")[:n + 1][:n])  # slow volatility
    r = 0.03 * vol * rng.standard_t(4, size=n) / np.sqrt(2)
    r[1:] += effect * x[:-1]                                                       # x(t) moves r(t+1)
    c = np.concatenate([[0.0], np.cumsum(r)])
    y = c[1 + h: n + 1] - c[1: n + 1 - h]                                         # sum of r(t+1..t+h)
    return np.clip(x[: n - h], -4, 4), y


for n in (1480, 4900):
    for h in (1, 7, 30):
        for effect, label in ((0.0, "null"), (0.0025, "planted 0.25% a day per sd")):
            sims = 200
            rej_p = rej_t = 0
            for s in range(sims):
                x, y = simulate(n, h, effect)
                p, _, _ = placebo_p_slope(x, y, h + 5, rng, 300)
                _, t = nw_slope(x, y, h + 5)
                rej_p += p < 0.05; rej_t += abs(t) > 1.96
            print("n=%d h=%2d %-27s rejects at 5%%: placebo %5.1f%%   Newey-West %5.1f%%" % (n, h, label, 100 * rej_p / sims, 100 * rej_t / sims))
