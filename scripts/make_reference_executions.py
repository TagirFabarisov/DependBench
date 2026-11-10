"""Store a small set of reference executions of a model profile: 3 seeds x 4 architectures x (fault-free + 4 faults).

    python scripts/make_reference_executions.py [--profile minepump_v2_illustrative]

The file is named after the profile and its version (tests/fixtures/reference_<profile>_v<version>.json) and is never
overwritten under the same version by accident: when an equation, a law or a parameter is changed on purpose, the
profile's version changes and a new file is written beside the old one. It is a working aid for noticing unintended
changes while the code is reorganised, compared with a small numerical tolerance; it is not a statement that the
model is final or validated.
"""
import argparse
import json
import platform
import sys
from pathlib import Path

import numpy as np
from fiblock import Bias, ConstantTime, Deterministic, FaultInjector, Gain, PacketLoss, StuckAt

import riskcps as rc

ROOT = Path(__file__).resolve().parents[1]
SEEDS = (1, 2, 3)
ONSET, DURATION = 1800.0, 1800.0
KEYS = ("final_water_level_m", "peak_water_level_m", "peak_methane_pct", "motor_energized_s", "water_removed_m3",
        "pump_electrical_energy_kwh", "methane_emitted_m3", "methane_exhausted_m3", "ventilation_air_volume_m3",
        "motor_energized_above_1pct_s", "controller_transitions", "messages_dropped")


def architectures(profile):
    make = rc.Architecture.legacy if rc.get_profile(profile).is_legacy else rc.Architecture
    return {"default": make(), "interlock": make(methane_interlock="local"), "shared_slow": make(comm_topology="shared", link="slow"),
            "interlock_precise_large": make(methane_interlock="local", methane_sensor="precise", water_sensor="precise",
                                            interlock_sensor="precise", pump="large")}


def faults(architecture_name):
    link = "sensor_link.message" if architecture_name == "shared_slow" else "methane_link.message"
    spec = {"methane_sensor_bias": ("methane_sensor.reading_pct", Bias(-0.3)), "methane_link_loss": (link, PacketLoss(1.0)),
            "pump_capacity_loss": ("pump.capacity_m3_s", Gain(0.5)), "ventilation_at_40_percent": ("ventilation.actual_m3_s", Gain(0.4))}
    out = {"nominal": None}
    for name, (point, fault) in spec.items():
        out[name] = {point: FaultInjector(fault, Deterministic(ONSET), ConstantTime(DURATION), name=name)}
    return out


def execute(profile):
    cond = rc.Conditions(profile=profile)
    runs = {}
    for aname, arch in architectures(profile).items():
        for fname, f in faults(aname).items():
            for seed in SEEDS:
                r = rc.simulate(arch, cond, f, seed=seed)
                runs[f"{aname}|{fname}|{seed}"] = {
                    "metrics": {k: r.metrics[k] for k in KEYS}, "initial": dict(r.details["initial"]),
                    "activations": [[a.name, a.activated_s, a.deactivated_s, a.modified_count] for a in r.faults.activations],
                    "exogenous_scenario_id": r.provenance["exogenous_scenario_id"], "source_event_digest": r.provenance["source_event_digest"]}
    return runs


def path_for(profile):
    p = rc.get_profile(profile)
    return ROOT / "tests" / "fixtures" / f"reference_{p.id}_v{p.version}.json"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--profile", default=rc.DEFAULT_PROFILE)
    ap.add_argument("--force", action="store_true", help="rewrite an existing file of the same profile version")
    a = ap.parse_args()
    out = path_for(a.profile)
    if out.exists() and not a.force:
        sys.exit(f"{out.name} exists. A changed model needs a new profile version (and so a new file); "
                 "use --force only to regenerate after a change that is not supposed to alter the physics.")
    p = rc.get_profile(a.profile)
    sample = rc.simulate(conditions=rc.Conditions(profile=a.profile, horizon_s=60.0), architecture=architectures(a.profile)["default"], seed=1)
    data = {"fixture": out.stem, "model_profile": {"id": p.id, "version": p.version, "equations_version": p.equations_version,
                                                   "provenance_status": p.provenance_status},
            "conditions": "nominal scenario, 7200 s, physics step 1 s", "fault_onset_s": ONSET, "fault_duration_s": DURATION,
            "riskcps": rc.__version__, "fiblock": sample.provenance["fiblock_version"], "source": sample.provenance["source_sha"],
            "dirty": sample.provenance["dirty_state"], "python": platform.python_version(), "numpy": np.__version__,
            "machine": platform.machine(), "runs": execute(a.profile)}
    out.write_text(json.dumps(data, indent=1))
    print(f"{len(data['runs'])} executions written to {out}")
