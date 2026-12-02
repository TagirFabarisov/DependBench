"""08 - Many seeds, serially and in parallel, with identical results; save a result, load it, inspect provenance.

    python examples/08_batch_and_save.py [--quick]
"""
import argparse
import tempfile
import time
from pathlib import Path

import dependbench as dbench


def main(quick: bool = False):
    architecture = dbench.Architecture(methane_interlock="local")
    conditions = dbench.Conditions(horizon_s=900.0 if quick else 7200.0)
    seeds = list(range(1, 5 if quick else 21))

    t0 = time.perf_counter()
    serial = dbench.simulate_many(architecture, seeds, conditions, workers=1)
    t1 = time.perf_counter()
    parallel = dbench.simulate_many(architecture, seeds, conditions, workers=2 if quick else 4)
    t2 = time.perf_counter()
    same = [a.digest() == b.digest() for a, b in zip(serial, parallel)]
    print(f"{len(seeds)} executions: serial {t1 - t0:.2f} s, parallel {t2 - t1:.2f} s (process start-up included)")
    print(f"order preserved: {[r.provenance['seed'] for r in parallel] == seeds}; identical results per seed: {all(same)}")
    removed = [r.metrics["water_removed_m3"] for r in serial]
    print(f"water removed over the seeds: min {min(removed):.2f}, max {max(removed):.2f} m3")

    full = dbench.simulate(architecture, conditions, seed=seeds[0], record="all")
    with tempfile.TemporaryDirectory() as tmp:
        path = full.save(Path(tmp) / "run_seed_1")
        files = sorted(p.name for p in path.iterdir())
        size = sum(p.stat().st_size for p in path.iterdir()) / 1024
        loaded = dbench.Result.load(path)
        print(f"\nsaved to a directory with {files} ({size:.0f} kB, JSON + compressed arrays, no pickle)")
        print(f"loaded result equals the original: {loaded.digest() == full.digest()} ({len(loaded.recorded())} signals, {len(loaded.events())} events)")
    p = loaded.provenance
    print("\nprovenance of the loaded result:")
    for key in ("dependbench_version", "fiblock_version", "source_sha", "dirty_state", "architecture_id", "conditions_digest",
                "exogenous_scenario_id", "source_event_digest", "seed", "rng_schema", "recording_schema_version"):
        print(f"  {key:26s} {p[key]}")
    print(f"  {'model_profile':26s} {p['model_profile']}")
    return all(same)


if __name__ == "__main__":      # needed: worker processes import this file
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="few seeds and a short horizon, for tests")
    main(p.parse_args().quick)
