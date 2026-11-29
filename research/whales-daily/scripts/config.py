from datetime import date
SEED = 20261129
COST = 0.001            # 10 bps per side
NOTIONAL = 1000.0       # USD per position, constant
HORIZONS = (1, 7, 30)
WINDOW = 365
CLIP = 4.0
EVENT_Q = 0.95
N_PLACEBO = 2000
COHORT_COLS = {"ge100": "SplyAdrBalNtv100", "ge1k": "SplyAdrBalNtv1K", "ge10k": "SplyAdrBalNtv10K", "top100": "SplyAdrTop100"}
COHORTS = ("ge100", "ge1k", "ge10k", "band1k_10k", "top100")
V_FIRST_SIGNAL_DAY = date(2021, 5, 6)    # first state published in real time; traded at the close of 2021-05-07
L_FIRST_SIGNAL_DAY = date(2012, 1, 1)
A_LAST_SIGNAL_DAY = date(2025, 6, 18)
SUBPERIODS_L = (("2012-2016", date(2012, 1, 1), date(2016, 12, 31)), ("2017-2020", date(2017, 1, 1), date(2020, 12, 31)), ("2021-2025", date(2021, 1, 1), date(2025, 12, 31)))
SUBPERIODS_V = (("2021-05..2023-05", date(2021, 5, 1), date(2023, 5, 31)), ("2023-06..2025-06", date(2023, 6, 1), date(2025, 12, 31)))
