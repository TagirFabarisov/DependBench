"""01 - One nominal execution: choose an architecture and conditions, simulate, read signals and metrics.

    python examples/01_nominal.py [--quick]
"""
import argparse

import dependbench as dbench


def main(quick: bool = False):
    architecture = dbench.Architecture(methane_interlock="local", pump="standard")
    conditions = dbench.Conditions(scenario="nominal", horizon_s=1800.0 if quick else 7200.0)
    signals = ["sump.level_m", "methane.concentration_pct", "pump.energized", "pump.discharge_m3_s"]
    result = dbench.simulate(architecture, conditions, seed=1, record=signals)

    profile = result.provenance["model_profile"]
    print(f"model profile : {profile['id']} version {profile['version']} ({profile['provenance_status']})")
    print(f"run           : {result.run_id}, seed {result.provenance['seed']}, architecture {result.architecture['architecture_id']}")
    print(f"software      : dependbench {result.provenance['dependbench_version']}, fiblock {result.provenance['fiblock_version']}")
    print()
    print("signals (first samples; a per-step sample k carries the time (k + 1) * dt):")
    for name in signals:
        t, v = result.signal(name)
        info = result.registry[name]
        print(f"  {name:28s} [{info.unit or '-':4s}] {info.sampling:13s} t={t[:4].tolist()} values={[round(float(x), 4) for x in v[:4]]}")
    t, level = result.signal("sump.level_m")
    energized = result.signal("pump.energized")[1]
    print(f"\nwater level between {level.min():.2f} and {level.max():.2f} m; motor energized {100 * energized.mean():.0f} % of the time")
    print("\nmetrics:")
    for name, value in result.metrics.items():
        print(f"  {name:38s} {value:12.4f} {result.metric_units[name]}" if isinstance(value, float) else f"  {name:38s} {value:12d} {result.metric_units[name]}")
    print("\nA result states what happened. DependBench evaluates nothing: no requirement, no objective, no verdict.")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="short horizon, for tests")
    main(p.parse_args().quick)
