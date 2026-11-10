"""Reference executions of the OLD physics (branch SEAMS2027, code of commit 3089a32).

Run once on 10 November 2026 before the consolidation started, with the old
interface (riskcps.seams). It is kept as a record of how the stored numbers in
``tests/fixtures/legacy_2026_baseline_3089a32.json`` were produced; it is not
expected to run against later versions of the code.

3 realisations x 4 architectures x (fault-free + 4 fault scenarios), nominal
operating conditions, 7,200 s.
"""
import hashlib, json, os, platform, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, os.path.abspath(os.path.join(ROOT, "..", "FIBlock-Py", "src")))
from riskcps.seams import OPERATING_SCENARIOS, default_design, fault_scenario   # noqa: E402
from riskcps.seams.build import build_system                                    # noqa: E402
from riskcps.seams.properties import signals_of                                # noqa: E402

ARCHITECTURES = {
    "default": {},
    "interlock": {"methane_interlock": "local"},
    "shared_slow": {"comm_topology": "shared", "link_model": "slow"},
    "interlock_precise_large": {"methane_interlock": "local", "methane_sensor_model": "precise",
                                "water_sensor_model": "precise", "pump_model": "large"},
}
ONSET, DURATION = 1800.0, 1800.0


def faults_for(design):
    link = "link.sensors->controller" if design.variants["comm_topology"] == "shared" else "link.methane_sensor->controller"
    return {"methane_sensor_bias": fault_scenario("methane_sensor.reading", "sensor_bias", ONSET, DURATION),
            "methane_link_loss": fault_scenario(link, "link_loss", ONSET, DURATION),
            "pump_capacity_loss": fault_scenario("pump.capacity", "pump_capacity_loss", ONSET, DURATION),
            "command_stuck_on": fault_scenario("controller.command", "command_stuck_on", ONSET, DURATION)}


def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()[:16]


def one(design, fault, seed):
    sim = build_system(design, OPERATING_SCENARIOS["nominal"], seed)
    campaign = None
    if fault is not None:
        campaign = fault.campaign(seed)
        sim.attach_injector(campaign)
    trace = sim.run(7200.0)
    s = signals_of(trace)
    pump = sim.components["pump"]
    acts = [(r.kind, r.time, r.injector) for r in campaign.log.faults()] if campaign else []
    states = [v for _, v in trace.series("controller", "state")]
    return {"final_level_m": float(s.level[-1]), "peak_level_m": float(s.level.max()), "peak_methane_pct": float(s.methane.max()),
            "energized_s": float(s.energized.sum() * s.dt), "operating_s": float(s.operating.sum() * s.dt),
            "removed_m3": float(s.outflow.sum() * s.dt), "energy_kwh": float(pump.energy),
            "unsafe_energized_s": float(np.sum(s.energized & (s.methane >= 1.0)) * s.dt),
            "state_changes": int(sum(1 for a, b in zip(states, states[1:]) if a != b)),
            "initial_level_m": s.initial_level, "initial_methane_pct": s.initial_methane,
            "activations": acts, "activation_digest": hashlib.sha256(json.dumps(acts).encode()).hexdigest()[:16],
            "digest": {"level": digest(s.level), "methane": digest(s.methane), "outflow": digest(s.outflow), "inflow": digest(s.inflow),
                       "energized": digest(s.energized), "operating": digest(s.operating), "commanded": digest(s.commanded)},
            "trace_records": len(trace)}


if __name__ == "__main__":
    sha = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    fib = subprocess.run(["git", "-C", os.path.join(ROOT, "..", "FIBlock-Py"), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    out = {"fixture": "legacy_2026_baseline_3089a32", "physics": "old physics (legacy_2026)", "code_of_commit": "3089a32 (run at " + sha[:7] + ", which adds only the audit report)",
           "fiblock_commit": fib[:7], "python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine(),
           "conditions": "nominal, 7200 s, step 1 s", "fault_onset_s": ONSET, "fault_duration_s": DURATION, "runs": {}}
    for aname, overrides in ARCHITECTURES.items():
        d = default_design(**overrides)
        for seed in (1, 2, 3):
            out["runs"][f"{aname}|nominal|{seed}"] = one(d, None, seed)
            for fname, f in faults_for(d).items():
                out["runs"][f"{aname}|{fname}|{seed}"] = one(d, f, seed)
    path = os.path.join(ROOT, "tests", "fixtures", "legacy_2026_baseline_3089a32.json")
    json.dump(out, open(path, "w"), indent=1)
    print(len(out["runs"]), "executions written to", path)
