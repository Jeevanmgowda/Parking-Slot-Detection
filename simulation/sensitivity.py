"""Sensitivity of the CO2 estimate to the two least certain inputs: how often an unguided driver misses
a free slot (p_miss) and how many cars arrive per day. Reuses simulate.run/summarise unchanged.

    python -m simulation.sensitivity --slots data/slots.json --occupancy 0.8

Writes simulation/results/sensitivity.csv and sensitivity.md (paste the table into the slides).
"""
import argparse
import json
import os
import sys

import pandas as pd

from detector.common import REPO_ROOT
from simulation.simulate import OCCUPANCY_LEVELS, run, summarise

P_MISS = (0.1, 0.2, 0.3)
ARRIVALS = (250, 500, 1000)


def grid(n_slots, occupancy=0.8, cars=1000, p_miss=P_MISS, arrivals=ARRIVALS, seed=42):
    """One row per (p_miss, arrivals) at the chosen occupancy level."""
    if occupancy not in OCCUPANCY_LEVELS:
        raise ValueError(f"occupancy must be one of {OCCUPANCY_LEVELS}")
    rows = []
    for p in p_miss:
        df = run(n_slots, cars=cars, p_miss=p, seed=seed)  # arrivals only scale per-car -> per-day
        for arr in arrivals:
            s = summarise(df, arr)
            r = s[s.occupancy == occupancy].iloc[0]
            rows.append({"p_miss": p, "arrivals_per_day": arr, "occupancy": occupancy,
                         "saved_s_low": r.saved_s_low, "saved_s_high": r.saved_s_high,
                         "co2_kg_per_day_low": r.co2_kg_per_day_low, "co2_kg_per_day_high": r.co2_kg_per_day_high})
    return pd.DataFrame(rows)


def to_markdown(df, n_slots):
    occ = int(df.occupancy.iloc[0] * 100)
    lines = [f"CO₂ saved per day (kg, low–high) at {occ}% occupancy, {n_slots} slots", "",
             "| p_miss \\ arrivals/day | " + " | ".join(str(a) for a in sorted(df.arrivals_per_day.unique())) + " |",
             "|---|" + "---|" * df.arrivals_per_day.nunique()]
    for p, g in df.groupby("p_miss"):
        cells = [f"{r.co2_kg_per_day_low:.1f}–{r.co2_kg_per_day_high:.1f}" for r in g.sort_values("arrivals_per_day").itertuples()]
        lines.append(f"| {p} | " + " | ".join(cells) + " |")
    lines += ["", "Search time saved per car (s, low–high): "
              + "; ".join(f"p_miss {p}: {g.saved_s_low.iloc[0]:.0f}–{g.saved_s_high.iloc[0]:.0f}"
                          for p, g in df.groupby("p_miss")),
              "", "Model outputs under the README assumptions, not measurements."]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slots", default=os.path.join(REPO_ROOT, "data", "slots.json"))
    ap.add_argument("--n-slots", type=int, default=0)
    ap.add_argument("--occupancy", type=float, default=0.8)
    ap.add_argument("--cars", type=int, default=1000)
    ap.add_argument("--out", default=os.path.join(REPO_ROOT, "simulation", "results"))
    a = ap.parse_args()
    n = a.n_slots
    if not n:
        try:
            with open(a.slots, encoding="utf-8") as f:
                n = len(json.load(f)["slots"])
        except FileNotFoundError:
            n = 24
    n = max(n, 10)
    df = grid(n, a.occupancy, a.cars)
    os.makedirs(a.out, exist_ok=True)
    df.to_csv(os.path.join(a.out, "sensitivity.csv"), index=False)
    md = to_markdown(df, n)
    with open(os.path.join(a.out, "sensitivity.md"), "w", encoding="utf-8") as f:
        f.write(md + "\n")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows cp1252 console vs CO₂
    print(md)


if __name__ == "__main__":
    main()
