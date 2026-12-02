"""03 - Degrade the ventilation: a matched nominal / faulty pair that shares the methane source and differs in
air flow, hence in methane concentration.

    python examples/03_ventilation_fault.py [--quick]
"""
import argparse

import numpy as np
from fiblock import ConstantTime, Deterministic, FaultInjector, Gain

import dependbench as dbench


def main(quick: bool = False):
    horizon, onset, duration = (1800.0, 300.0, 900.0) if quick else (7200.0, 1800.0, 1800.0)
    conditions = dbench.Conditions(scenario="high_methane", horizon_s=horizon)
    faults = {"ventilation.actual_m3_s": FaultInjector(Gain(0.4), Deterministic(onset), ConstantTime(duration), name="air_flow_at_40_percent")}
    signals = ["ventilation.actual_m3_s", "methane.concentration_pct", "methane.emission_m3_s"]
    nominal, faulty = dbench.simulate_pair(dbench.Architecture(), faults, conditions, seed=4, record=signals)

    print("matching of the pair:")
    for key in ("exogenous_scenario_id", "source_event_digest"):
        print(f"  {key:22s} nominal {nominal.provenance[key]}  faulty {faulty.provenance[key]}  equal: {nominal.provenance[key] == faulty.provenance[key]}")
    print(f"  methane release events: {len(nominal.details['releases'])} in both; emission signals identical: "
          f"{np.array_equal(nominal.signal('methane.emission_m3_s')[1], faulty.signal('methane.emission_m3_s')[1])}")
    qn, qf = nominal.signal("ventilation.actual_m3_s")[1], faulty.signal("ventilation.actual_m3_s")[1]
    cn, cf = nominal.signal("methane.concentration_pct")[1], faulty.signal("methane.concentration_pct")[1]
    w = slice(int(onset), int(onset + duration))
    print(f"\nair flow during the fault : nominal {qn[w].mean():.3f} m3/s, faulty {qf[w].mean():.3f} m3/s")
    print(f"methane during the fault  : nominal mean {cn[w].mean():.3f} %, faulty mean {cf[w].mean():.3f} % (peak {cf.max():.3f} %)")
    print(f"concentration paths differ: {not np.array_equal(cn, cf)} (the faulty one is never taken from the nominal run)")
    for r, label in ((nominal, "nominal"), (faulty, "faulty")):
        m = r.metrics
        print(f"  {label:8s} emitted {m['methane_emitted_m3']:.3f} m3, exhausted {m['methane_exhausted_m3']:.3f} m3, "
              f"balance residual {m['methane_mass_balance_residual_m3']:.1e} m3, time at or above 1 %: {m['methane_time_above_1pct_s']:.0f} s")
    a = faulty.faults.activation("air_flow_at_40_percent")
    print(f"\nfault: activated {a.activated_s:g} s, deactivated {a.deactivated_s:g} s, changed the air flow in {a.modified_count} steps; "
          f"tag reached {list(faulty.faults.affected(a.name))}")
    return nominal, faulty


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="short horizon, for tests")
    main(p.parse_args().quick)
