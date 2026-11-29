"""Small, dependency-light statistics used by every test."""
import hashlib
import numpy as np


def rng_for(name: str, seed: int) -> np.random.Generator:
    h = int(hashlib.sha256(f"{seed}:{name}".encode()).hexdigest()[:16], 16)
    return np.random.default_rng(h)


def nw_slope(x: np.ndarray, y: np.ndarray, lags: int):
    """OLS slope of y on x (with intercept) and its Newey-West t-statistic (Bartlett kernel)."""
    xc = x - x.mean()
    sxx = xc @ xc
    b = (xc @ y) / sxx
    u = (y - y.mean()) - b * xc
    g = xc * u
    s = g @ g
    for j in range(1, min(lags, len(g) - 1) + 1):
        s += 2.0 * (1.0 - j / (lags + 1.0)) * (g[j:] @ g[:-j])
    se = np.sqrt(s) / sxx
    return b, b / se


def placebo_p_slope(x, y, lags, rng, n_draws, min_shift=60):
    """Two-sided p-value: share of circular shifts of x whose |t| is at least the observed |t|."""
    n = len(x)
    _, t0 = nw_slope(x, y, lags)
    ks = rng.integers(min_shift, n - min_shift, size=n_draws)
    ts = np.empty(n_draws)
    for i, k in enumerate(ks):
        _, ts[i] = nw_slope(np.roll(x, k), y, lags)
    p = (1 + np.sum(np.abs(ts) >= abs(t0))) / (n_draws + 1)
    return p, float(np.mean(np.abs(ts) > 1.96)), float(np.mean(ts))


def bh(pvals, q=0.10):
    """Benjamini-Hochberg: boolean array of rejections and the adjusted q-values."""
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order] * m / (np.arange(m) + 1)
    qv = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(qv, 1.0)
    return out <= q, out


def sharpe(pnl, days_per_year=365):
    sd = pnl.std(ddof=1)
    return float(pnl.mean() / sd * np.sqrt(days_per_year)) if sd > 0 else float("nan")


def max_drawdown(pnl):
    c = np.cumsum(pnl)
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))[1:]
    return float((c - peak).min())


def rolling_prior(a: np.ndarray, window: int, fn):
    """fn over the `window` values ending at i-1 (the value at i is excluded). NaN until a full clean window exists."""
    out = np.full(len(a), np.nan)
    if len(a) <= window:
        return out
    sw = np.lib.stride_tricks.sliding_window_view(a, window)       # sw[k] = a[k : k+window]
    vals = fn(sw)                                                  # one value per window
    ok = ~np.isnan(sw).any(axis=1)
    vals = np.where(ok, vals, np.nan)
    out[window:] = vals[: len(a) - window]                          # window ending at i-1 -> index i
    return out
