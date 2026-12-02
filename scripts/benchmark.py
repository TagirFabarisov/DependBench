"""Performance measurements of DependBench.

    python scripts/benchmark.py [--quick] [--out benchmark.json]

Every figure is a median over repeated serial executions after warm-up, with the interquartile range.
Measured, not promised: the numbers describe this machine, this Python and these package versions.
"""
import argparse
import gc
import json
import os
import platform
import resource
import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from fiblock import Bias, ConstantTime, Deterministic, FaultInjector, Gain, PacketLoss, StuckAt
from fiblock import __version__ as fiblock_version

import dependbench as dbench


def timed(fn, repeats, warmup=3):
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(repeats):
        gc.collect()
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    q = statistics.quantiles(samples, n=4)
    return {"median_s": statistics.median(samples), "iqr_s": q[2] - q[0], "min_s": min(samples), "repeats": repeats}


def faults_one():
    return {"methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(1800.0), ConstantTime(1800.0), name="bias")}


def faults_dormant():
    late = lambda fault, name: FaultInjector(fault, Deterministic(1e9), ConstantTime(10.0), name=name)
    return {"methane_sensor.reading_pct": late(Bias(-0.3), "d1"), "water_link.message": late(PacketLoss(1.0), "d2"),
            "pump.capacity_m3_s": late(Gain(0.5), "d3"), "controller.command": late(StuckAt(True), "d4")}


def job(seed):
    return dbench.simulate(seed=seed).metrics["water_removed_m3"]


def main(quick, out):
    repeats = 5 if quick else 15
    horizon = 7200.0
    cond = dbench.Conditions(horizon_s=horizon)
    arch = dbench.Architecture()
    seeds = iter(range(10_000))
    rows = {}
    rows["record='minimal'"] = timed(lambda: dbench.simulate(arch, cond, seed=next(seeds)), repeats)
    rows["record='all'"] = timed(lambda: dbench.simulate(arch, cond, seed=next(seeds), record="all"), repeats)
    rows["4 selected signals"] = timed(lambda: dbench.simulate(arch, cond, seed=next(seeds), record=[
        "sump.level_m", "methane.concentration_pct", "pump.energized", "pump.discharge_m3_s"]), repeats)
    rows["one active fault (sensor bias 1800 s), minimal"] = timed(lambda: dbench.simulate(arch, cond, faults_one(), seed=next(seeds)), repeats)
    rows["four dormant faults, minimal"] = timed(lambda: dbench.simulate(arch, cond, faults_dormant(), seed=next(seeds)), repeats)
    rows["with the local interlock, minimal"] = timed(lambda: dbench.simulate(dbench.Architecture(methane_interlock="local"), cond, seed=next(seeds)), repeats)
    full = dbench.simulate(arch, cond, seed=1, record="all")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "r"
        rows["save a full result (record='all')"] = timed(lambda: full.save(path), repeats)
        rows["load a full result"] = timed(lambda: dbench.Result.load(path), repeats)
        size_kb = sum(p.stat().st_size for p in path.iterdir()) / 1024
    throughput = {}
    n = 20 if quick else 80
    for workers in (1, 4, 10):
        if workers > (os.cpu_count() or 1):
            continue
        dbench.simulate_many(arch, list(range(workers)), cond, workers=workers)          # start-up, not timed for workers=1 only
        t0 = time.perf_counter()
        dbench.simulate_many(arch, list(range(100, 100 + n)), cond, workers=workers)
        throughput[str(workers)] = {"executions": n, "wall_s": time.perf_counter() - t0, "per_s": n / (time.perf_counter() - t0),
                                    "note": "includes starting the worker processes" if workers > 1 else "in-process"}

    gc.collect()
    rss = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024)
    for s in range(20):
        dbench.simulate(arch, cond, seed=s, record="all")
    before = rss()
    runs = 100 if quick else 300
    for s in range(runs):
        dbench.simulate(arch, cond, seed=s, record="all")
    after = rss()
    memory = {"sequential_runs": runs, "record": "all", "peak_rss_mb_after_20_runs": before, "peak_rss_mb_after_all": after,
              "growth_mb": after - before}

    report = {"date": time.strftime("%Y-%m-%d"), "machine": platform.machine(), "processor": platform.processor(), "cpu_count": os.cpu_count(),
              "platform": platform.platform(), "python": platform.python_version(), "numpy": np.__version__, "dependbench": dbench.__version__,
              "fiblock": fiblock_version, "source": full.provenance["source_sha"], "dirty": full.provenance["dirty_state"],
              "conditions": "nominal scenario, 7200 s, physics step 1 s, default architecture unless stated", "repeats": repeats,
              "single_execution": rows, "throughput": throughput, "memory": memory,
              "sizes": {"signals_recorded_all": len(full.recorded()), "events_all": len(full.events()), "saved_result_kb": size_kb},
              "reference_v0_2_0_same_machine": {"minimal_s": 0.048, "all_s": 0.098, "executions_per_s_10_workers": 78,
                                                "source": "measured on 2026-11-10 with package 0.2.0 on the development machine"}}
    print(f"{report['platform']}, {report['machine']}, {report['cpu_count']} cores, Python {report['python']}, numpy {report['numpy']}, "
          f"dependbench {report['dependbench']}, fiblock {report['fiblock']}")
    print(f"{'single execution (7200 s)':95s} {'median':>9s} {'IQR':>8s}")
    for name, r in rows.items():
        if "median_s" in r:
            print(f"  {name:93s} {1000 * r['median_s']:7.1f} ms {1000 * r['iqr_s']:6.1f} ms")
    for w, t in throughput.items():
        print(f"  simulate_many, {w:>2s} worker(s): {t['per_s']:7.1f} executions/s ({t['note']})")
    print(f"  memory over {runs} sequential full-trace runs: peak resident size {before:.0f} -> {after:.0f} MB (growth {after - before:.1f} MB)")
    print(f"  full result: {report['sizes']['signals_recorded_all']} signals, {report['sizes']['events_all']} events, {size_kb:.0f} kB saved")
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(report, indent=1))
        print(f"written to {out}")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="fewer repetitions")
    p.add_argument("--out", default=None, help="write the measurements as JSON to this file")
    a = p.parse_args()
    main(a.quick, a.out)
