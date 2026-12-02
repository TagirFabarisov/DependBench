"""07 - Signal extraction and an evaluation defined by the user. DependBench returns signals; every quantity, threshold
and requirement below is defined in this file. Replace them with your own (STL, statistics, an objective, nothing).

    python examples/07_user_defined_evaluation.py [--quick]
"""
import argparse

import numpy as np
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench

SIGNALS = ["sump.level_m", "methane.concentration_pct", "pump.energized", "pump.discharge_m3_s"]


# ------------------------------------------------------------ the user's own definitions (not part of DependBench)
def longest_run(condition, dt):
    """Longest uninterrupted time for which a per-step Boolean condition holds, in seconds."""
    best = current = 0
    for x in condition:
        current = current + 1 if x else 0
        best = max(best, current)
    return best * dt


def response_delays(level, discharge, t, start_level=2.0):
    """For every upward crossing of ``start_level``: seconds until water is actually being discharged."""
    delays = []
    crossings = np.flatnonzero((level[1:] >= start_level) & (level[:-1] < start_level)) + 1
    for k in crossings:
        later = np.flatnonzero(discharge[k:] > 0)
        delays.append(float(t[k + later[0]] - t[k]) if len(later) else float("inf"))
    return delays


def my_requirement_a(methane, energized, limit_pct=1.0):
    """'The motor is never energized during a step that ends at or above ``limit_pct`` methane.'
    Returns (holds, margin): margin = smallest distance to the limit while energized (negative = violated)."""
    if not energized.any():
        return True, float("inf")
    margin = float((limit_pct - methane[energized]).min())
    return margin > 0, margin


def my_requirement_b(level, dt, bound_m=2.8, tolerated_s=60.0):
    """'The water level is never above ``bound_m`` for longer than ``tolerated_s``.'"""
    worst = longest_run(level > bound_m, dt)
    return worst <= tolerated_s, tolerated_s - worst


def evaluate(result):
    t, level = result.signal("sump.level_m")
    methane = result.signal("methane.concentration_pct")[1]
    energized = result.signal("pump.energized")[1]
    discharge = result.signal("pump.discharge_m3_s")[1]
    dt = result.times["physics_dt_s"]
    a_ok, a_margin = my_requirement_a(methane, energized)
    b_ok, b_margin = my_requirement_b(level, dt)
    delays = response_delays(level, discharge, t)
    return {"longest_above_2p5_s": longest_run(level > 2.5, dt), "delays_s": delays, "A": (a_ok, a_margin), "B": (b_ok, b_margin)}


# ---------------------------------------------------------------------------------------------- the experiment
def main(quick: bool = False):
    horizon = 1800.0 if quick else 7200.0
    conditions = dbench.Conditions(scenario="high_methane", horizon_s=horizon)
    faults = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(horizon / 3), ConstantTime(horizon / 3), name="methane_link_lost")}
    architecture = dbench.Architecture(methane_stale_policy="hold_last")
    seeds = [1, 2] if quick else [1, 2, 3, 4, 5]
    print("Everything evaluated here is defined in this file: the quantities, the thresholds and the two requirements.\n")
    print("per seed, nominal execution / execution with the methane link lost for a third of the time")
    print("(response delay: time from the level crossing 2.5 m to the pump discharging; inf: it did not discharge before the end):")
    print(f"{'seed':>4s}  {'longest time above 2.5 m [s]':>30s}  {'response delays [s]':>34s}  {'my requirement A (margin %)':>30s}  {'my requirement B (margin s)':>30s}")
    for seed in seeds:
        nominal, faulty = dbench.simulate_pair(architecture, faults, conditions, seed=seed, record=SIGNALS)
        n, f = evaluate(nominal), evaluate(faulty)
        fmt_delays = lambda d: "none" if not d else f"{len(d)} crossings, worst {max(d):.0f}"   # inf: no discharge followed before the end
        fmt = lambda r: f"{'holds' if r[0] else 'VIOLATED':8s} ({r[1]:+.2f})" if np.isfinite(r[1]) else "holds (motor never on)"
        print(f"{seed:4d}  {n['longest_above_2p5_s']:13.0f} / {f['longest_above_2p5_s']:<14.0f}  {fmt_delays(n['delays_s']):>16s} / {fmt_delays(f['delays_s']):<16s}"
              f"  {fmt(n['A']):>14s} / {fmt(f['A']):<14s}  {fmt(n['B']):>14s} / {fmt(f['B']):<14s}")
    print("\nDependBench evaluated none of this. It returned the signals", SIGNALS)
    print("with units", {s: nominal.registry[s].unit for s in SIGNALS}, "and the fault evidence:")
    print(" ", faulty.faults.summary()[0])
    print("What counts as a requirement, a margin, an objective or a verdict is the user's choice; these outcomes describe the listed executions only.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="short horizon, for tests")
    main(p.parse_args().quick)
