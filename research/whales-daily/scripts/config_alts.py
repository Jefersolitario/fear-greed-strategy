from datetime import date
ASSETS = ("eth", "xrp", "doge", "ada")
BASE = {"p001": "SplyAdrBal1in100K", "p01": "SplyAdrBal1in10K", "p1": "SplyAdrBal1in1K", "top100": "SplyAdrTop100"}
COHORTS_ALT = ("p001", "p01", "p1", "band", "top100")
V_FIRST = date(2021, 5, 6)
LAST = date(2025, 6, 18)
SUB_V = (("2021-05..2023-05", date(2021, 5, 1), date(2023, 5, 31)), ("2023-06..2025-06", date(2023, 6, 1), date(2025, 12, 31)))
