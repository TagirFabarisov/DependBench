"""How demanding are the default conditions? Observed frequencies over many seeds, with counts and 95 % intervals.

    python scripts/exposure.py [--seeds 400] [--workers 8] [--out exposure.json]

Reported, not tuned: nothing in the model is chosen to make these numbers small. They are observations on the listed
seeds with illustrative parameters; they are not guarantees and say nothing about a real mine.
"""
import argparse
import json
import math
import time
from pathlib import Path

import dependbench as dbench

ARCHITECTURES = {
    "default": dbench.Architecture(),
    "local interlock": dbench.Architecture(methane_interlock="local"),
    "precise methane sensor": dbench.Architecture(methane_sensor="precise"),
    "interlock + precise sensors": dbench.Architecture(methane_interlock="local", methane_sensor="precise", interlock_sensor="precise"),
    "hold-last on methane and command": dbench.Architecture(methane_stale_policy="hold_last", command_stale_policy="hold_last"),
}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def main(n_seeds, workers, out):
    seeds = list(range(n_seeds))
    rows = []
    for scenario in ("nominal", "high_methane"):
        cond = dbench.Conditions(scenario=scenario, horizon_s=7200.0, methane_thresholds_pct=(1.0, 1.5))
        for label, arch in ARCHITECTURES.items():
            t0 = time.perf_counter()
            results = dbench.simulate_many(arch, seeds, cond, workers=workers)
            m = [r.metrics for r in results]
            reach = sum(x["methane_time_above_1pct_s"] > 0 for x in m)
            unsafe = sum(x["motor_energized_above_1pct_s"] > 0 for x in m)
            unsafe_runs = [x["motor_energized_above_1pct_s"] for x in m if x["motor_energized_above_1pct_s"] > 0]
            row = {"scenario": scenario, "architecture": label, "architecture_id": arch.architecture_id, "executions": n_seeds,
                   "horizon_s": 7200.0, "seeds": f"0..{n_seeds - 1}",
                   "reaching_1pct": {"count": reach, "share": reach / n_seeds, "ci95": wilson(reach, n_seeds)},
                   "motor_energized_at_or_above_1pct": {"count": unsafe, "share": unsafe / n_seeds, "ci95": wilson(unsafe, n_seeds),
                                                        "mean_s_in_affected_executions": sum(unsafe_runs) / len(unsafe_runs) if unsafe_runs else 0.0},
                   "share_of_time_at_or_above_1pct": sum(x["methane_time_above_1pct_s"] for x in m) / (n_seeds * 7200.0),
                   "share_of_time_at_or_above_1p5pct": sum(x["methane_time_above_1p5pct_s"] for x in m) / (n_seeds * 7200.0),
                   "highest_peak_pct": max(x["peak_methane_pct"] for x in m),
                   "mean_water_removed_m3": sum(x["water_removed_m3"] for x in m) / n_seeds,
                   "executions_above_flood_level": sum(x["time_above_flood_level_s"] > 0 for x in m),
                   "wall_s": time.perf_counter() - t0}
            rows.append(row)
            u = row["motor_energized_at_or_above_1pct"]
            print(f"{scenario:13s} {label:42s} reach 1 %: {reach:3d}/{n_seeds}  motor energized at >= 1 %: {unsafe:3d}/{n_seeds} "
                  f"({100 * u['share']:.1f} %, 95 % interval {100 * u['ci95'][0]:.1f}-{100 * u['ci95'][1]:.1f} %)  "
                  f"time >= 1 %: {100 * row['share_of_time_at_or_above_1pct']:.2f} %  >= 1.5 %: {100 * row['share_of_time_at_or_above_1p5pct']:.3f} %  "
                  f"peak {row['highest_peak_pct']:.2f} %")
    report = {"date": time.strftime("%Y-%m-%d"), "dependbench": dbench.__version__, "model_profile": dict(results[0].provenance["model_profile"]),
              "source": results[0].provenance["source_sha"], "dirty": results[0].provenance["dirty_state"],
              "note": "observed frequencies on the listed seeds, fault-free executions, illustrative parameters; not guarantees", "rows": rows}
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(report, indent=1))
        print(f"written to {out}")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seeds", type=int, default=400)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--out", default=None)
    a = p.parse_args()
    main(a.seeds, a.workers, a.out)
