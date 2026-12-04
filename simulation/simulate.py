"""Emissions simulator: same stream of cars WITH vs WITHOUT the entry board.

CO2 comes only from the extra search time the simulation measures, never from a vacancy count.

    python -m simulation.simulate --slots data/slots.json --cars 1000 --arrivals-per-day 500
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

from detector.common import REPO_ROOT

GAL_TO_L = 3.785
CO2_PER_L_PETROL = 2.31  # kg CO2 per litre of petrol (matches the Review 1 deck)
IDLE_RATE_GAL_H = (0.2, 0.5)  # Argonne idling range already cited in the deck
SEARCH_S_PER_SLOT = (2.0, 3.0, 4.0)  # assumption, varied and shown as a range
OCCUPANCY_LEVELS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0)


def co2_kg(time_saved_s, rate_gal_h):
    """fuel (L) = t(h) * r(gal/h) * 3.785 ; CO2 (kg) = fuel(L) * 2.31"""
    fuel_l = (time_saved_s / 3600.0) * rate_gal_h * GAL_TO_L
    return fuel_l * CO2_PER_L_PETROL


def unguided_time(free_mask, t_search, p_miss, rng, max_laps=2):
    """Driver scans slots in aisle order at cruising pace. May miss a free slot with prob p_miss.
    After a full lap with no slot taken, laps again (up to max_laps) then gives up."""
    n = len(free_mask)
    t = 0.0
    for _ in range(max_laps):
        for i in range(n):
            t += t_search
            if free_mask[i] and rng.random() > p_miss:
                return t
    return t  # gave up: all time wasted


def guided_time(free_mask, t_drive):
    """Board shows the nearest free slot; car drives straight there. FULL -> car never enters."""
    idx = np.flatnonzero(free_mask)
    if idx.size == 0:
        return 0.0
    return (idx[0] + 1) * t_drive


def run(n_slots, cars=1000, t_drive=1.0, p_miss=0.2, seed=42):
    rng = np.random.default_rng(seed)
    rows = []
    for occ in OCCUPANCY_LEVELS:
        n_occ = int(round(occ * n_slots))
        for t_search in SEARCH_S_PER_SLOT:
            saved = []
            for _ in range(cars):
                mask = np.ones(n_slots, bool)  # True = free
                mask[rng.choice(n_slots, n_occ, replace=False)] = False
                saved.append(unguided_time(mask, t_search, p_miss, rng) - guided_time(mask, t_drive))
            rows.append({"occupancy": occ, "t_search_s": t_search, "mean_saved_s": float(np.mean(saved))})
    return pd.DataFrame(rows)


def summarise(df, arrivals_per_day):
    rows = []
    for occ, g in df.groupby("occupancy"):
        lo = g[g.t_search_s == min(SEARCH_S_PER_SLOT)].mean_saved_s.iloc[0]
        hi = g[g.t_search_s == max(SEARCH_S_PER_SLOT)].mean_saved_s.iloc[0]
        co2_lo_car = co2_kg(lo, IDLE_RATE_GAL_H[0])
        co2_hi_car = co2_kg(hi, IDLE_RATE_GAL_H[1])
        rows.append({
            "occupancy": occ,
            "saved_s_low": lo, "saved_s_high": hi,
            "co2_kg_per_car_low": co2_lo_car, "co2_kg_per_car_high": co2_hi_car,
            "co2_kg_per_day_low": co2_lo_car * arrivals_per_day,
            "co2_kg_per_day_high": co2_hi_car * arrivals_per_day,
        })
    return pd.DataFrame(rows)


def make_charts(summary, outdir, arrivals):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    x = summary.occupancy * 100
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.fill_between(x, summary.saved_s_low, summary.saved_s_high, alpha=0.25, color="tab:green")
    ax.plot(x, (summary.saved_s_low + summary.saved_s_high) / 2, color="tab:green", marker="o", label="mid estimate")
    ax.set(xlabel="Lot occupancy (%)", ylabel="Search time saved per car (s)",
           title="Time saved per car vs occupancy (band = 2-4 s/slot)")
    ax.grid(alpha=0.3); ax.legend(); fig.tight_layout()
    fig.savefig(os.path.join(outdir, "time_saved_vs_occupancy.png"), dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.fill_between(x, summary.co2_kg_per_day_low, summary.co2_kg_per_day_high, alpha=0.25, color="tab:blue")
    ax.plot(x, (summary.co2_kg_per_day_low + summary.co2_kg_per_day_high) / 2, color="tab:blue", marker="o",
            label="mid estimate")
    ax.set(xlabel="Lot occupancy (%)", ylabel="CO2 saved per day (kg)",
           title=f"CO2 saved per day, {arrivals} arrivals/day (idle-rate lower bound)")
    ax.grid(alpha=0.3); ax.legend(); fig.tight_layout()
    fig.savefig(os.path.join(outdir, "co2_saved_per_day.png"), dpi=160); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slots", default=os.path.join(REPO_ROOT, "data", "slots.json"))
    ap.add_argument("--n-slots", type=int, default=0, help="override slot count (default: from slots.json, else 24)")
    ap.add_argument("--cars", type=int, default=1000)
    ap.add_argument("--arrivals-per-day", type=int, default=500)
    ap.add_argument("--t-drive", type=float, default=1.0, help="s per slot when driving straight (guided)")
    ap.add_argument("--p-miss", type=float, default=0.2, help="prob. an unguided driver overlooks a free slot")
    ap.add_argument("--out", default=os.path.join(REPO_ROOT, "simulation", "results"))
    a = ap.parse_args()

    n = a.n_slots
    if not n:
        try:
            with open(a.slots, encoding="utf-8") as f:
                n = len(json.load(f)["slots"])
        except FileNotFoundError:
            n = 24
    n = max(n, 10)  # a 2-slot sample file makes a meaningless lot; use >=10
    os.makedirs(a.out, exist_ok=True)

    df = run(n, a.cars, a.t_drive, a.p_miss)
    summary = summarise(df, a.arrivals_per_day)
    df.to_csv(os.path.join(a.out, "raw_results.csv"), index=False)
    summary.to_csv(os.path.join(a.out, "summary.csv"), index=False)
    make_charts(summary, a.out, a.arrivals_per_day)

    payload = {
        "assumptions": {
            "slots": n, "cars_per_level": a.cars, "arrivals_per_day": a.arrivals_per_day,
            "search_s_per_slot_range": [min(SEARCH_S_PER_SLOT), max(SEARCH_S_PER_SLOT)],
            "guided_s_per_slot": a.t_drive, "p_miss_free_slot": a.p_miss,
            "idle_rate_gal_per_h_range": list(IDLE_RATE_GAL_H), "co2_kg_per_litre": CO2_PER_L_PETROL,
            "note": "Idle-based numbers are a conservative lower bound (slow cruising burns more than idling).",
        },
        "by_occupancy": summary.round(4).to_dict(orient="records"),
    }
    with open(os.path.join(a.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(summary.round(3).to_string(index=False))
    print(f"\nSaved CSVs, PNG charts and summary.json to {a.out}")


if __name__ == "__main__":
    main()
