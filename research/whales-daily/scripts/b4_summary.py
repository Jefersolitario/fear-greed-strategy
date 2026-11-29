"""Summary and grade. usage: python -I b4_summary.py <results_dir>"""
import sys
from pathlib import Path
import polars as pl
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(250); pl.Config.set_float_precision(3)
res = Path(sys.argv[1])
t = pl.read_csv(res / "tests.csv", infer_schema_length=None)
r = pl.read_csv(res / "rules.csv")
pc = pl.read_csv(res / "tests_price_controls.csv")
prim = t.filter(pl.col("variant") == "primary")
print("=== 1. Family counts (primary variant)")
for (fam, smp), g in prim.group_by(["family", "sample"], maintain_order=True):
    print(f"{fam}:{smp}: tests {g.height} | placebo p<0.05: {(g['p_placebo'] < 0.05).sum()} (chance {0.05 * g.height:.1f}) | of those with positive slope: {((g['p_placebo'] < 0.05) & (g['slope_pct_per_sd'] > 0)).sum()}"
          f" | |t|>1.96: {(g['t_nw'].abs() > 1.96).sum()} | BH survivors q=0.10: {g['bh_reject'].sum()} | min p {g['p_placebo'].min():.4f} | positive slopes {(g['slope_pct_per_sd'] > 0).sum()} of {g.height} | median t {g['t_nw'].median():.2f}")
print("=== 2. Family A, sample V (headline)")
print(prim.filter((pl.col("family") == "A") & (pl.col("sample") == "V")).select("cohort", "transform", "h", "n", "slope_pct_per_sd", "t_nw", "p_placebo", "q_bh", "t_2021-05..2023-05", "t_2023-06..2025-06", "t_nonoverlap_median"))
print("=== 3. Family A, sample L")
print(prim.filter((pl.col("family") == "A") & (pl.col("sample") == "L")).select("cohort", "transform", "h", "n", "slope_pct_per_sd", "t_nw", "p_placebo", "q_bh", "t_2012-2016", "t_2017-2020", "t_2021-2025", "t_nonoverlap_median"))
print("=== 4. Family B")
print(t.filter(pl.col("family") == "B").select("variant", "h", "n", "slope_pct_per_sd", "t_nw", "p_placebo", "q_bh", "t_2012-2016", "t_2017-2020", "t_2021-2025", "t_2026"))
print("=== 5. Supplementary: own-node timing and same-day relation (t, family A)")
sup = t.filter((pl.col("family") == "A") & (pl.col("variant") != "primary")).pivot(on=["variant", "h"], index=["sample", "cohort", "transform"], values="t_nw")
print(sup)
print("=== 6. Rules, family A")
for smp in ("V", "L"):
    for mode in ("long_short", "long_flat"):
        g = r.filter((pl.col("family") == "A") & (pl.col("sample") == smp) & (pl.col("mode") == mode))
        print(f"-- {smp} {mode}: Sharpe>0: {(g['sharpe'] > 0).sum()} of {g.height}; above buy-and-hold Sharpe: {(g['sharpe'] > g['bh_sharpe']).sum()}; placebo p<0.05: {(g['placebo_p_sharpe'] < 0.05).sum()}; median Sharpe {g['sharpe'].median():.2f}; buy-and-hold Sharpe {g['bh_sharpe'][0]:.2f}, ann {g['bh_ann_return_pct'][0]:.1f}%, maxDD {g['bh_max_dd_usd'][0]:.0f}")
        print(g.select("cohort", "H", "days", "ann_return_pct", "sharpe", "max_dd_usd", "days_long_pct", "days_short_pct", "trades", "gross_pnl_usd", "pnl_usd", "placebo_p_sharpe", "placebo_median_sharpe"))
print("=== 7. Rules, family B")
print(r.filter(pl.col("family") == "B").select("mode", "H", "first_day", "last_day", "days", "ann_return_pct", "sharpe", "max_dd_usd", "days_long_pct", "days_short_pct", "trades", "placebo_p_sharpe", "placebo_median_sharpe", "bh_ann_return_pct", "bh_sharpe", "bh_max_dd_usd"))
print("=== 8. Price controls (family A)")
for smp in ("V", "L"):
    g = pc.filter(pl.col("sample") == smp)
    print(f"{smp}: |t|>1.96 with controls: {(g['t_with_controls'].abs() > 1.96).sum()} of {g.height}; median R2 of the signal on past returns {g['signal_r2_on_price'].median():.3f}; max {g['signal_r2_on_price'].max():.3f}")
# ---------- grade ----------
aV = prim.filter((pl.col("family") == "A") & (pl.col("sample") == "V"))
aL = prim.filter((pl.col("family") == "A") & (pl.col("sample") == "L"))
bL = prim.filter(pl.col("family") == "B")
surv_V = aV.filter(pl.col("bh_reject") & (pl.col("slope_pct_per_sd") > 0))
surv_L = aL.filter(pl.col("bh_reject"))
surv_B = bL.filter(pl.col("bh_reject"))
grade = "none"
if surv_V.height:
    grade = "check rule condition by hand"
elif surv_L.height or surv_B.height:
    grade = "possible lead: check signs in V and sub-periods by hand"
print("=== Grade:", grade, "| V survivors with positive slope:", surv_V.height, "| V survivors any sign:", aV['bh_reject'].sum(), "| L survivors:", surv_L.height, "| B survivors:", surv_B.height)
