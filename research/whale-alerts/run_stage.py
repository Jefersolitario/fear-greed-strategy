"""Runs the stages named in the first line of RUN, in order (probe, alerts, prices, blocks)."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STAGES = {"probe": "s0_probe.py", "alerts": "s1_alerts.py", "prices": "s2_prices.py", "blocks": "s3_blocks.py",
          "others": "s1b_other_messages.py", "allother": "s1c_all_other_messages.py", "chain": "s4_chain.py", "ages": "s4b_ages.py", "blockpx": "s5_blockpx.py"}
first = open(os.path.join(HERE, "RUN")).readline().split("#")[0].split()
names = first[0].split(",") if first else []
rc = 0
for name in names:
    if name not in STAGES:
        print("unknown stage", name)
        rc = 2
        break
    print(f"==== stage {name}", flush=True)
    r = subprocess.run([sys.executable, STAGES[name]], cwd=HERE)
    if r.returncode != 0:
        print(f"stage {name} failed with code {r.returncode}", flush=True)
        rc = r.returncode
        break
sys.exit(rc)
