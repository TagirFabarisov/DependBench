"""Digests of the simulator's behaviour over a fixed matrix of executions, to show that a reorganisation of the code
left the model's behaviour exactly as it was.

    python scripts/behaviour_digests.py --out before.json        # before the change
    python scripts/behaviour_digests.py --compare before.json    # after: exits 1 on any difference

A digest covers everything an execution produces with record="all": every signal (times and values, bit for bit),
every event, every metric, and the fault evidence (intervals, modification instants, reached components). It does not
cover identifiers such as run_id, which contain the package version.
"""
import argparse
import hashlib
import json
import sys

import numpy as np
from fiblock import Bias, ConstantTime, Deterministic, FailureRate, FaultInjector, Gain, MeanTimeToRepair, PacketLoss, StuckAt

import dependbench as dbench

ARCHITECTURES = {
    "default": {},
    "interlock": {"methane_interlock": "local"},
    "shared_slow": {"comm_topology": "shared", "link": "slow"},
    "interlock_precise_large": {"methane_interlock": "local", "methane_sensor": "precise", "water_sensor": "precise",
                                "interlock_sensor": "precise", "pump": "large"},
    "hold_last_everywhere": {"methane_stale_policy": "hold_last", "command_stale_policy": "hold_last", "methane_interlock": "local",
                             "interlock_stale_policy": "hold_last"},
    "overrides": {"overrides": {"ventilation.response_time_s": 30.0, "pump.tau_down_s": 3.0, "interlock.response_delay_s": 2.0},
                  "methane_interlock": "local", "water_stale_policy": "fail_safe_on_timeout"},
}


def faults(architecture, name):
    w = lambda fault, n: FaultInjector(fault, Deterministic(900.0), ConstantTime(900.0), name=n)
    link = "sensor_link.message" if architecture.comm_topology == "shared" else "methane_link.message"
    table = {
        "nominal": None,
        "sensor_bias": {"methane_sensor.reading_pct": w(Bias(-0.3), "bias")},
        "link_loss": {link: w(PacketLoss(1.0), "loss")},
        "ventilation": {"ventilation.actual_m3_s": w(Gain(0.4), "air"), "ventilation.available": FaultInjector(StuckAt(False), Deterministic(2400.0), ConstantTime(300.0), name="off")},
        "stochastic_wear": {"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1 / 600.0), MeanTimeToRepair(120.0), name="wear"),
                            "command_link.message": FaultInjector(PacketLoss(0.3), Deterministic(1200.0), ConstantTime(600.0), name="lossy")},
    }
    if architecture.methane_interlock == "local":
        table["interlock_gate"] = {"interlock.gate": w(StuckAt(True), "gate"), "interlock_sensor.reading_pct": w(Bias(0.2), "il_bias")}
    return table[name] if name in table else None


CONDITIONS = {
    "nominal_1s": dict(scenario="nominal", horizon_s=3600.0),
    "high_methane_1s": dict(scenario="high_methane", horizon_s=3600.0),
    "high_demand_half_s": dict(scenario="high_demand", horizon_s=1800.0, physics_dt_s=0.5),
    "scheduled": dict(scenario="low_demand", horizon_s=1800.0, physics_dt_s=2.0, release_events=[(100.3, 120.0, 1.0), (150.7, 45.5, 0.4)],
                      ventilation_schedule=[(600.0, 0.3), (1200.0, 0.9)], methane_thresholds_pct=(1.0, 1.5),
                      overrides={"station.volume_m3": 250.0, "sump.surge_rate_per_s": 1 / 600.0}),
}
FAULTS = ("nominal", "sensor_bias", "link_loss", "ventilation", "stochastic_wear", "interlock_gate")
SEEDS = (1, 2)


def digest(result) -> str:
    h = hashlib.sha256()
    h.update(json.dumps({k: (float(v).hex() if isinstance(v, float) else v) for k, v in sorted(result.metrics.items())}).encode())
    for name in sorted(result.recorded()):
        t, v = result.signal(name)
        h.update(name.encode())
        h.update(np.ascontiguousarray(t).tobytes())
        h.update(np.ascontiguousarray(v).tobytes() if v.dtype.kind != "U" else "|".join(v.tolist()).encode())
    h.update(json.dumps([[e.time_s, e.component, e.kind, e.before, e.after, list(e.caused_by)] for e in result.events()], default=str).encode())
    for name in result.faults.names():
        a = result.faults.activation(name)
        h.update(json.dumps([name, a.point, [list(i) for i in a.intervals], a.modified_count, result.faults.affected(name)]).encode())
        h.update(result.faults.effect_times(name).tobytes())
    return h.hexdigest()[:24]


def compute():
    out = {}
    for aname, choices in ARCHITECTURES.items():
        arch = dbench.Architecture(**choices)
        for cname, settings in CONDITIONS.items():
            cond = dbench.Conditions(**settings)
            for fname in FAULTS:
                f = faults(arch, fname)
                if f is None and fname != "nominal":
                    continue
                for seed in SEEDS:
                    r = dbench.simulate(arch, cond, faults(arch, fname), seed=seed, record="all")
                    out[f"{aname}|{cname}|{fname}|{seed}"] = {"digest": digest(r), "signals": len(r.recorded()), "events": len(r.events())}
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out")
    p.add_argument("--compare")
    a = p.parse_args()
    now = compute()
    profile = dbench.get_profile(dbench.DEFAULT_PROFILE)
    meta = {"dependbench": dbench.__version__, "model_profile": {"id": profile.id, "version": profile.version}, "executions": len(now)}
    if a.out:
        json.dump({"meta": meta, "runs": now}, open(a.out, "w"), indent=1)
        print(f"{len(now)} behaviour digests written to {a.out} ({meta})")
    if a.compare:
        before = json.load(open(a.compare))
        diff = [k for k in sorted(set(before["runs"]) | set(now)) if before["runs"].get(k) != now.get(k)]
        print(f"compared {len(now)} executions with {a.compare} (made with dependbench {before['meta']['dependbench']}; now {meta['dependbench']}): "
              f"{len(diff)} differ")
        for k in diff[:20]:
            print("  DIFFERENT:", k, before["runs"].get(k), now.get(k))
        sys.exit(1 if diff else 0)
