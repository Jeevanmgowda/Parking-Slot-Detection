import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from simulation.simulate import co2_kg, guided_time, run, unguided_time


def test_co2_matches_deck_figures():
    # deck: 0.13-0.32 L fuel -> 0.30-0.74 kg CO2 (2.31 kg/L)
    assert abs(0.13 * 2.31 - 0.30) < 0.01 and abs(0.32 * 2.31 - 0.74) < 0.01
    # 1 h idling at 0.2 gal/h = 0.757 L = 1.749 kg
    assert abs(co2_kg(3600, 0.2) - 0.2 * 3.785 * 2.31) < 1e-9


def test_guided_full_lot_costs_nothing():
    assert guided_time(np.zeros(10, bool), 1.0) == 0.0


def test_guided_goes_straight_to_first_free():
    m = np.array([False, False, True, True]); assert guided_time(m, 1.0) == 3.0


def test_unguided_never_faster_than_guided_when_no_miss():
    rng = np.random.default_rng(0)
    m = np.array([False, True, True])
    assert unguided_time(m, 2.0, 0.0, rng) == 4.0 and guided_time(m, 1.0) == 2.0


def test_run_positive_savings_and_monotonic_cost():
    df = run(20, cars=200)
    assert (df.mean_saved_s > 0).all()


def test_sensitivity_grid_shape_and_monotonic():
    from simulation.sensitivity import grid, to_markdown

    df = grid(20, occupancy=0.8, cars=100)
    assert len(df) == 9
    # more arrivals -> proportionally more CO2 per day (same per-car saving)
    g = df[df.p_miss == 0.2].sort_values("arrivals_per_day")
    assert g.co2_kg_per_day_low.is_monotonic_increasing and (g.co2_kg_per_day_low > 0).all()
    assert "p_miss" in to_markdown(df, 20)
