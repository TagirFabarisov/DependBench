"""Exploration behind the trade-off figure of the paper: every combination of the categorical architecture decisions,
each executed without faults and under three faults, on the same environments.

    python paper/explore.py [--workers 10] [--seeds 4] [--out paper/data/exploration.json]

This is a *demonstration of use*, written against the public interface only. The faults, the fault window, the seeds and
the two quantities read from each execution are choices of this demonstration, not part of RiskCPS.
"""
import argparse
import itertools
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fiblock import ConstantTime, Deterministic, FaultInjector, Gain, PacketLoss

import riskcps as rc

CONDITIONS = dict(scenario="high_methane", horizon_s=7200.0)
ONSET, DURATION = 2400.0, 1800.0
FAULTS = ("none", "methane_readings_lost", "command_lost", "ventilation_degraded")
KEEP = ("water_removed_m3", "peak_water_level_m", "time_above_flood_level_s", "motor_energized_above_1pct_s", "motor_energized_s",
        "pump_electrical_energy_kwh", "peak_methane_pct", "methane_time_above_1pct_s")


def candidates():
    """Every combination of the categorical decisions; decisions that concern the interlock only when it exists."""
    space = {d["name"]: d for d in rc.design_space()["decisions"] if d["kind"] == "categorical" and len(d["options"]) > 1}
    always = [n for n, d in space.items() if d["applicable_when"] is None and n != "methane_interlock"]
    with_interlock = [n for n, d in space.items() if d["applicable_when"] == {"methane_interlock": "local"}]
    for values in itertools.product(*(space[n]["options"] for n in always)):
        base = dict(zip(always, values), methane_interlock="none")
        yield base
        for extra in itertools.product(*(space[n]["options"] for n in with_interlock)):
            yield dict(base, methane_interlock="local", **dict(zip(with_interlock, extra)))


def fault(choices, name):
    window = lambda f: FaultInjector(f, Deterministic(ONSET), ConstantTime(DURATION), name=name)
    if name == "none":
        return None
    if name == "methane_readings_lost":       # the link that carries the controller's methane readings
        return {("sensor_link.message" if choices["comm_topology"] == "shared" else "methane_link.message"): window(PacketLoss(1.0))}
    if name == "command_lost":
        return {"command_link.message": window(PacketLoss(1.0))}
    if name == "ventilation_degraded":
        return {"ventilation.actual_m3_s": window(Gain(0.4))}
    raise ValueError(name)


def job(args):
    choices, seeds = args
    arch = rc.Architecture.from_dict(choices)
    cond = rc.Conditions(**CONDITIONS)
    out = {"architecture_id": arch.architecture_id, "choices": choices, "stats": {}}
    for name in FAULTS:
        rows, effective = [], 0
        for seed in seeds:
            r = rc.simulate(arch, cond, fault(choices, name), seed=seed)
            rows.append([r.metrics[k] for k in KEEP])
            if name != "none":
                effective += int(r.faults.activations[0].observed_effect)
        n = len(rows)
        mean = [sum(col) / n for col in zip(*rows)]
        sd = [(sum((x - m) ** 2 for x in col) / max(1, n - 1)) ** 0.5 for col, m in zip(zip(*rows), mean)]
        out["stats"][name] = {"mean": dict(zip(KEEP, mean)), "sd": dict(zip(KEEP, sd)),
                              "seeds_with_motor_energized_above_1pct": sum(1 for row in rows if row[KEEP.index("motor_energized_above_1pct_s")] > 0),
                              "seeds_above_flood_level": sum(1 for row in rows if row[KEEP.index("time_above_flood_level_s")] > 0),
                              "seeds_fault_effective": effective if name != "none" else None}
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--seeds", type=int, default=16)
    p.add_argument("--out", default="paper/data/exploration.json")
    a = p.parse_args()
    seeds = list(range(1, a.seeds + 1))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Progress is kept in a side file, one finished architecture per line, so the run can be stopped at any moment and
    # continued later by running the same command again. The side file belongs to one setting of the seeds.
    progress = out.with_suffix(f".progress_{a.seeds}seeds.jsonl")
    rows = [json.loads(line) for line in progress.read_text().splitlines() if line.strip()] if progress.exists() else []
    done = {r["architecture_id"] for r in rows}
    todo = [(c, seeds) for c in candidates() if rc.Architecture.from_dict(c).architecture_id not in done]
    total = len(done) + len(todo)
    print(f"{len(done)} of {total} architectures already done, {len(todo)} to go", flush=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(a.workers) as pool, progress.open("a") as f:
        for i, row in enumerate(pool.map(job, todo, chunksize=2), 1):
            rows.append(row)
            f.write(json.dumps(row) + "\n")
            f.flush()
            if i % 64 == 0:
                print(f"{len(rows)} of {total} architectures after {time.perf_counter() - t0:.0f} s of this session", flush=True)
    elapsed = time.perf_counter() - t0
    sample = rc.simulate(seed=1)
    meta = {"riskcps": rc.__version__, "model_profile": dict(sample.provenance["model_profile"]), "source": sample.provenance["source_sha"],
            "conditions": CONDITIONS, "fault_onset_s": ONSET, "fault_duration_s": DURATION, "faults": list(FAULTS), "seeds": seeds,
            "architectures": len(rows), "executions": len(rows) * len(FAULTS) * len(seeds), "workers": a.workers,
            "wall_s": elapsed if not done else None,     # only meaningful when the whole exploration ran in one session
            "statistics": "per architecture and fault: mean and sample standard deviation over the seeds of each quantity",
            "note": "demonstration of use; the faults, seeds and quantities are choices of the demonstration, not of RiskCPS"}
    out.write_text(json.dumps({"meta": meta, "architectures": rows}))
    print(f"{meta['architectures']} architectures, {meta['executions']} executions; this session {elapsed:.0f} s -> {a.out}")
