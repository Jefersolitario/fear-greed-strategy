"""Summary and grade for the altcoin extension. usage: python -I d6_summary_alts.py <results_dir>"""
import sys
from pathlib import Path
import polars as pl
pl.Config.set_tbl_rows(130); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(250); pl.Config.set_float_precision(3)
res = Path(sys.argv[1])
t = pl.read_csv(res / "alts_tests.csv", infer_schema_length=None)
p = pl.read_csv(res / "alts_pooled.csv")
r = pl.read_csv(res / "alts_rules.csv")
pr = pl.read_csv(res / "alts_portfolio_rules.csv")
print("=== 1. Per-asset tests")
for smp in ("V", "L"):
    g = t.filter(pl.col("sample") == smp)
    print(f"{smp}: tests {g.height} | placebo p<0.05: {(g['p_placebo'] < 0.05).sum()} (chance {0.05 * g.height:.0f}; placebo |t|>1.96 expected {g['placebo_share_abs_t_gt_1.96'].sum():.1f}) | in copy direction: {((g['p_placebo'] < 0.05) & (g['slope_pct_per_sd'] > 0)).sum()}"
          f" | BH survivors: {g['bh_reject'].sum()} (min q {g['q_bh'].min():.3f}) | positive slopes {(g['slope_pct_per_sd'] > 0).sum()} | median t {g['t_nw'].median():.2f}")
    print(g.group_by("asset", maintain_order=True).agg(n=pl.col("n").max(), first=pl.col("first").min(), nominal=(pl.col("p_placebo") < 0.05).sum(), nominal_copy=((pl.col("p_placebo") < 0.05) & (pl.col("slope_pct_per_sd") > 0)).sum(),
                                                       positive=(pl.col("slope_pct_per_sd") > 0).sum(), median_t=pl.col("t_nw").median(), min_t=pl.col("t_nw").min(), max_t=pl.col("t_nw").max(), min_q=pl.col("q_bh").min()))
print("--- V tests with placebo p < 0.05")
print(t.filter((pl.col("sample") == "V") & (pl.col("p_placebo") < 0.05)).select("asset", "cohort", "transform", "h", "n", "slope_pct_per_sd", "t_nw", "p_placebo", "q_bh", "t_2021-05..2023-05", "t_2023-06..2025-06", "t_own_node", "t_rel_btc").sort("p_placebo"))
print("--- L tests with BH survival")
print(t.filter((pl.col("sample") == "L") & pl.col("bh_reject")).select("asset", "cohort", "transform", "h", "n", "first", "slope_pct_per_sd", "t_nw", "p_placebo", "q_bh").sort("p_placebo"))
print("=== 2. Pooled tests, V")
for kind in ("usd", "rel_btc"):
    g = p.filter(pl.col("kind") == kind)
    print(f"{kind}: placebo p<0.05: {(g['p_placebo'] < 0.05).sum()} of {g.height} (chance 1.5) | in copy direction {((g['p_placebo'] < 0.05) & (g['mean_t'] > 0)).sum()} | BH survivors {g['bh_reject'].sum()} (min q {g['q_bh'].min():.3f}) | positive mean t {(g['mean_t'] > 0).sum()} | median mean t {g['mean_t'].median():.2f}")
    print(g.select("cohort", "transform", "h", "mean_t", "p_placebo", "q_bh", "n_assets_positive", "t_eth", "t_xrp", "t_doge", "t_ada"))
print("=== 3. Per-asset rules, long/short")
for smp in ("V", "L"):
    g = r.filter((pl.col("sample") == smp) & (pl.col("mode") == "long_short"))
    print(f"{smp}: rules {g.height} | Sharpe>0: {(g['sharpe'] > 0).sum()} | placebo p<0.05: {(g['placebo_p_sharpe'] < 0.05).sum()} (chance {0.05 * g.height:.0f}) | median Sharpe {g['sharpe'].median():.2f} | max {g['sharpe'].max():.2f} | min {g['sharpe'].min():.2f}")
    print(g.pivot(on="asset", index=["cohort", "H"], values="sharpe"))
    print(g.group_by("asset", maintain_order=True).agg(first_day=pl.col("first_day").first(), days=pl.col("days").first(), median_sharpe=pl.col("sharpe").median(), positive=(pl.col("sharpe") > 0).sum(), placebo_lt_05=(pl.col("placebo_p_sharpe") < 0.05).sum(), bh_sharpe=pl.col("bh_sharpe").first(), bh_ann=pl.col("bh_ann_return_pct").first()))
print("--- V long/short rules with placebo p < 0.05")
print(r.filter((pl.col("sample") == "V") & (pl.col("mode") == "long_short") & (pl.col("placebo_p_sharpe") < 0.05)).select("asset", "cohort", "H", "sharpe", "ann_return_pct", "max_dd_usd", "trades", "placebo_p_sharpe"))
print("=== 4. Portfolio rules, V (four assets, 1,000 USD each)")
for mode in ("long_short", "long_flat"):
    g = pr.filter(pl.col("mode") == mode)
    print(f"-- {mode}: Sharpe>0: {(g['sharpe'] > 0).sum()} of {g.height} | placebo p<0.05: {(g['placebo_p_sharpe'] < 0.05).sum()} | median Sharpe {g['sharpe'].median():.2f} (20 bps: {g['sharpe_20bps'].median():.2f}) | buy-and-hold Sharpe {g['bh_sharpe'][0]:.2f}, ann {g['bh_ann_return_pct'][0]:.1f}%, maxDD {g['bh_max_dd_usd'][0]:.0f}")
    print(g.select("cohort", "H", "ann_return_pct", "sharpe", "max_dd_usd", "sharpe_20bps", "placebo_p_sharpe", "placebo_median_sharpe", "avg_gross_exposure_pct", "avg_net_exposure_pct", "trades", "assets_with_positive_sharpe"))
# ---------- grade ----------
pu = p.filter(pl.col("kind") == "usd")
sup = pu.filter(pl.col("bh_reject") & (pl.col("mean_t") > 0))
lead_pooled = sup.height
lead_asset = t.filter((pl.col("sample") == "V") & pl.col("bh_reject") & (pl.col("slope_pct_per_sd") > 0)).height
grade = "none"
if sup.height:
    grade = "pooled survivor(s) in the copy direction: check the rule and the 3-of-4 condition by hand"
elif lead_asset:
    grade = "lead (per-asset survivor in the copy direction)"
print("=== Grade:", grade, "| pooled survivors copy direction:", lead_pooled, "| pooled survivors any sign:", pu["bh_reject"].sum(), "| per-asset V survivors copy direction:", lead_asset, "| per-asset V survivors any sign:", t.filter((pl.col("sample") == "V"))["bh_reject"].sum())
