"""Check an installation of DependBench: versions, one seeded execution against its documented value, worker processes,
saving and loading, and that nothing optional was imported.

    python scripts/check_installation.py

Ends with status 0 if everything is as documented. It needs only the installed package (NumPy and FIBlock-Python).
"""
import platform
import sys
import tempfile
from pathlib import Path


def main() -> int:
    import fiblock
    import numpy
    import dependbench as dbench
    print(f"Python {platform.python_version()} on {platform.system()} {platform.machine()}; "
          f"dependbench {dbench.__version__}, fiblock {fiblock.__version__}, numpy {numpy.__version__}")
    problems = []
    optional = sorted({"gymnasium", "matplotlib", "pandas", "networkx", "ipywidgets"} & {m.split(".")[0] for m in sys.modules})
    if optional:
        problems.append(f"importing dependbench imported optional packages: {optional}")
    result = dbench.simulate(seed=1)
    value = result.metrics["water_removed_m3"]
    print(f"execution of seed 1: {value:.6f} m3 of water removed (documented: 48.574655)")
    if abs(value - 48.57465536330982) > 1e-6:
        problems.append("the execution of seed 1 differs from the documented value")
    serial = dbench.simulate_many(seeds=range(1, 5))
    parallel = dbench.simulate_many(seeds=range(1, 5), workers=2)
    same = [x.digest for x in serial] == [x.digest for x in parallel]
    print(f"four executions, in this process and in two worker processes: identical results: {same}")
    if not same:
        problems.append("results differ between this process and worker processes")
    with tempfile.TemporaryDirectory() as folder:
        full = dbench.simulate(seed=1, record="all")
        loaded = dbench.Result.load(full.save(Path(folder) / "result"))
        print(f"saved and loaded a result with all signals: equal: {loaded == full}")
        if loaded != full:
            problems.append("a saved result does not load back equal")
        sweep = dbench.run_sweep(dbench.architecture_grid(pump=["standard", "large"]), {"short": {"horizon_s": 600.0}}, seeds=[1, 2],
                             out=Path(folder) / "sweep", workers=2)
        again = dbench.run_sweep(dbench.architecture_grid(pump=["standard", "large"]), {"short": {"horizon_s": 600.0}}, seeds=[1, 2],
                             out=Path(folder) / "sweep")
        print(f"a stored sweep of {len(sweep)} executions is reused on the second call: {again.settings['reused_from_disk'] == len(sweep)}")
        if again.settings["reused_from_disk"] != len(sweep):
            problems.append("a stored sweep was not reused")
    for p in problems:
        print("PROBLEM:", p)
    print("installation check:", "passed" if not problems else "FAILED")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
