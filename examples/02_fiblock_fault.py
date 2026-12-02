"""02 - Inject a FIBlock fault: list the typed injection points, bias the methane sensor, and tell apart
configured, activated and effective.

    python examples/02_fiblock_fault.py [--quick]
"""
import argparse

from fiblock import Bias, ConstantTime, Deterministic, FaultInjector

import dependbench as dbench


def main(quick: bool = False):
    architecture = dbench.Architecture()
    print("injection points of the default architecture (id, kind of value, unit, fault families);\n"
          "these are 19 of the 27 points: the others belong to variants this architecture does not have (interlock, shared link):")
    for p in dbench.injection_points(architecture):
        if p.active_in_architecture:
            print(f"  {p.id:30s} {p.value_kind:8s} {p.unit or '-':5s} {', '.join(p.allowed_fault_families)}")

    onset, duration = (300.0, 300.0) if quick else (1800.0, 600.0)
    # a genuine FIBlock injector: fault type + fault event + fault effect
    faults = {"methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(onset), ConstantTime(duration), name="methane_bias"),
              "water_sensor.reading_m": FaultInjector(Bias(0.0), Deterministic(onset + 0.3), ConstantTime(60.0), name="zero_bias")}
    conditions = dbench.Conditions(horizon_s=900.0 if quick else 3600.0)
    result = dbench.simulate(architecture, conditions, faults, seed=3, record=["methane_sensor.reading_pct", "methane.concentration_pct"])

    print("\nfault evidence:")
    for row in result.faults.summary():
        print(f"  {row['name']:13s} at {row['point']:28s} configured={row['configured']} activated={row['activated']} effective={row['effective']}"
              f" scheduled={row['scheduled_s']} activated_s={row['activated_s']} deactivated_s={row['deactivated_s']}"
              f" first_modified_s={row['first_modified_s']} modified={row['modified_count']}")
    t, active = result.faults.flag("methane_bias")
    print(f"\nfault flag 'methane_bias' on the injection clock: active on {int(active.sum())} ticks, from {t[active][0]:g} s to {t[active][-1]:g} s")
    print(f"values actually changed at: {result.faults.effect_times('methane_bias')[:5].tolist()} ... ({len(result.faults.effect_times('methane_bias'))} readings)")
    print(f"tag first seen at (observed propagation, not a causal proof): {result.faults.affected('methane_bias')}")
    ts, reading = result.signal("methane_sensor.reading_pct")
    truth = result.signal("methane.concentration_pct")[1]
    inside = (ts >= onset) & (ts < onset + duration)
    error = reading - truth[(ts - 1).astype(int)]
    print(f"\nreading minus true concentration: mean {error[inside].mean():+.3f} % while active, {error[~inside].mean():+.3f} % otherwise")

    print("\na fault that cannot act on the value at a point is refused before anything runs:")
    try:
        dbench.simulate(architecture, conditions, {"methane_link.message": FaultInjector(Bias(0.3), Deterministic(10.0), ConstantTime(10.0))}, seed=3)
    except dbench.UnsupportedFaultAtPoint as e:
        print(f"  UnsupportedFaultAtPoint: {e}")
    try:
        dbench.simulate(architecture, conditions, {"methane_sensor.readin": FaultInjector(Bias(0.3), Deterministic(10.0), ConstantTime(10.0))}, seed=3)
    except dbench.UnknownInjectionPoint as e:
        print(f"  UnknownInjectionPoint: {e.args[0]}")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="short horizon, for tests")
    main(p.parse_args().quick)
