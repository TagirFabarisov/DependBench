"""Performance of the evaluation procedure of the paper (specification section 13).

    python paper/experiments/run_performance.py [--smoke]

Run it while nothing else uses the processor. A fixed set of 512 executions (default architecture, 4 conditions,
fault scenarios F0 and F1, seeds 2001 to 2064, used for nothing else) is evaluated exactly as in the campaign: three
signals recorded, the four temporal properties computed in the worker processes, compact results returned.

Per number of worker processes (1, 4, 8, 10), three repetitions each of the whole set and of its first half. From the
two wall-clock times: steady-state throughput = 256 executions / (time of the whole set - time of the half), and the
start-up cost = time of the whole set - 512 / throughput (starting the processes, importing, parsing the formulas).
The cost of the temporal properties is measured by evaluating the same set three ways: scalar metrics only; with
the three signals recorded; with the signals recorded and the properties computed.
"""
import argparse
import json
import os
import resource
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation as ev  # noqa: E402
import monitors  # noqa: E402
import dependbench as dbench  # noqa: E402


def sweep(cfg, seeds, workers, mode="campaign"):
    arch = ev.architecture({}, cfg)
    conditions = {name: {"scenario": name, "horizon_s": cfg["horizon_s"]} for name in cfg["conditions"]}
    scenarios = ev.fault_scenarios(arch, cfg, ["F0", "F1"])
    started = time.perf_counter()
    table = dbench.run_sweep({"x": arch}, conditions, scenarios, seeds=seeds, workers=workers, on_error="raise",
                         record="minimal" if mode == "metrics only" else monitors.SIGNALS,
                         compute=ev.quantities if mode == "campaign" else None).table()
    return time.perf_counter() - started, table


def main(cfg, smoke):
    out = ev.data_dir(cfg, "performance")
    n_seeds = 4 if smoke else 64
    seeds = list(range(2001, 2001 + n_seeds))
    per_seed = len(cfg["conditions"]) * 2
    worker_counts = [1, 2] if smoke else [w for w in (1, 4, 8, 10) if w <= (os.cpu_count() or 1)]
    repetitions = 1 if smoke else 3
    scaling = []
    for workers in worker_counts:
        for rep in range(repetitions):
            t_half, _ = sweep(cfg, seeds[:n_seeds // 2], workers)
            t_full, table = sweep(cfg, seeds, workers)
            n_full, n_half = n_seeds * per_seed, (n_seeds // 2) * per_seed
            rate = (n_full - n_half) / (t_full - t_half)
            scaling.append({"workers": workers, "repetition": rep + 1, "executions": n_full, "seconds_whole_set": t_full, "seconds_half_set": t_half,
                            "executions_per_second_end_to_end": n_full / t_full, "executions_per_second_steady_state": rate, "start_up_seconds": t_full - n_full / rate,
                            "mean_monitor_seconds_per_execution": statistics.mean(r["monitor_s"] for r in table)})
            print(f"[performance] {workers:2d} workers, repetition {rep + 1}: {n_full} executions in {t_full:.1f} s; steady state {rate:.1f} per second; start-up {t_full - n_full / rate:.1f} s", flush=True)
    cost = []
    for workers in (worker_counts[0], worker_counts[-1]):
        for mode in ("metrics only", "signals recorded", "campaign"):
            times = [sweep(cfg, seeds, workers, mode)[0] for _ in range(repetitions)]
            cost.append({"workers": workers, "what": {"metrics only": "scalar metrics only", "signals recorded": "three signals recorded, no properties",
                                                      "campaign": "three signals recorded and four properties computed"}[mode],
                         "executions": n_seeds * per_seed, "seconds_median": statistics.median(times), "seconds_all": times})
            print(f"[performance] {workers:2d} workers, {mode}: {statistics.median(times):.1f} s", flush=True)

    def volume(path):
        return sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file()) if Path(path).exists() else 0

    def executions_in(path):
        return sum(len(ev.read_store(f)["table"]["seed"]) for f in Path(path).rglob("*.json.gz"))
    data = ev.PAPER / "data" / ("smoke" if smoke else "")
    campaign = {"stored_bytes": {d.name: volume(d) for d in sorted(data.iterdir()) if d.is_dir() and d.name != "smoke"},
                "simulation_executions": {d: executions_in(data / d) for d in ("exploration", "reevaluation", "additional_faults")},
                "samples_recorded_per_execution": 3 * int(cfg["horizon_s"]), "simulated_seconds_per_execution": cfg["horizon_s"],
                "peak_memory_main_process_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024),
                "peak_memory_largest_worker_mb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024)}
    for name in ("optuna", "ppo"):
        f = data / "exploration" / "first_run_logs" / f"{name}_summary.json"
        f = f if f.exists() else data / "exploration" / f"{name}_summary.json"
        if f.exists():
            s = json.loads(f.read_text())
            campaign[name] = {k: s[k] for k in ("proposals", "valid_proposals", "invalid_proposals", "unique_architectures", "repeated_proposals",
                                                "simulation_executions_attributed_to_this_method", "elapsed_seconds_of_this_run", "workers")}
    (out / "performance.json").write_text(json.dumps({"fixed_set": {"architecture": "default", "conditions": cfg["conditions"], "fault_scenarios": ["F0", "F1"],
                                                                     "seeds": {"first": 2001, "count": n_seeds}, "executions": n_seeds * per_seed},
                                                      "scaling": scaling, "cost_of_the_temporal_properties": cost, "campaign": campaign, "provenance": ev.provenance()}, indent=1))
    print("[performance] finished", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    main(ev.load_config(args.smoke), args.smoke)
