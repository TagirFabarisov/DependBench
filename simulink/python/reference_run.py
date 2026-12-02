"""Run one execution of the Python reference implementation and write what the comparison
with the Simulink implementation needs (signals, metrics, versions) to a JSON file.

    python reference_run.py --out reference.json --seed 1 \
        --architecture '{"overrides": {"water_sensor.noise_std_m": 0.0}}' \
        --conditions '{"horizon_s": 3600, "stochastic_releases": false}' \
        --faults '[{"point": "methane_link.message", "fault": "PacketLoss", "value": 1.0, "onset_s": 1800, "duration_s": 600}]'

Faults (optional) are deterministic windows of one of the fault types PacketLoss, Bias, StuckAt.
This script only reads the dependbench and fiblock packages; it writes nothing but the file named by --out.
"""
import argparse
import json
import math
import time

import numpy as np

import fiblock
import dependbench as dbench

SIGNALS = ["sump.level_m", "sump.inflow_total_m3_s", "methane.concentration_pct", "methane.emission_m3_s",
           "pump.command", "pump.energized", "pump.speed_fraction", "pump.discharge_m3_s",
           "ventilation.actual_m3_s", "controller.state", "controller.command", "controller.methane_stale",
           "controller.water_stale", "controller.methane_age_s", "controller.water_age_s",
           "controller.water_input_m", "controller.methane_input_pct", "water_sensor.reading_m",
           "methane_sensor.reading_pct", "interlock.gate_open", "interlock.inhibit"]


def plain(values):
    out = []
    for v in np.asarray(values).tolist():
        if isinstance(v, float) and math.isnan(v):
            out.append(None)
        elif isinstance(v, bool):
            out.append(1.0 if v else 0.0)
        else:
            out.append(v)
    return out


def build_faults(specs):
    kinds = {"PacketLoss": fiblock.PacketLoss, "Bias": fiblock.Bias, "StuckAt": fiblock.StuckAt}
    faults = {}
    for i, s in enumerate(specs):
        faults[s["point"]] = fiblock.FaultInjector(kinds[s["fault"]](s["value"]), fiblock.Deterministic(float(s["onset_s"])),
                                                   fiblock.ConstantTime(float(s["duration_s"])), name=f"fault_{i + 1}")
    return faults


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--architecture", default="{}")
    parser.add_argument("--conditions", default="{}")
    parser.add_argument("--faults", default="[]")
    args = parser.parse_args()
    arch = dbench.Architecture(**json.loads(args.architecture))
    cond = dbench.Conditions(**json.loads(args.conditions))
    faults = build_faults(json.loads(args.faults))
    started = time.perf_counter()
    result = dbench.simulate(arch, cond, faults or None, seed=args.seed, record="all")
    wall_time_s = time.perf_counter() - started
    signals = {}
    for name in SIGNALS:
        try:
            t, v = result.signal(name)
        except Exception:
            continue
        signals[name] = {"time": plain(t), "values": plain(v)}
    exo = dbench.generate_exogenous(cond, args.seed)
    data = {"versions": {"dependbench": dbench.version.__version__ if hasattr(dbench.version, "__version__") else None,
                         "fiblock": getattr(fiblock, "__version__", None), "numpy": np.__version__,
                         "model_profile": cond.model_profile.id, "model_profile_version": cond.model_profile.version},
            "seed": args.seed, "architecture": arch.choices(), "conditions": cond.settings(),
            "exogenous_scenario_id": exo.exogenous_scenario_id, "wall_time_s": wall_time_s,
            "initial": {"water_level_m": exo.initial_level_m, "methane_pct": exo.initial_methane_pct},
            "metrics": {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in result.metrics.items()},
            "signals": signals}
    with open(args.out, "w") as f:
        json.dump(data, f)
    print(f"reference execution written to {args.out}")
