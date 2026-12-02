"""10 - A sweep over architectures, operating conditions, fault scenarios and seeds in one call, as matched
pairs, in parallel; then tables and files.

    python examples/10_sweep_and_export.py [--quick] [--workers 4] [--out DIR]
"""
import argparse
import tempfile
from pathlib import Path

from fiblock import ConstantTime, Deterministic, FaultInjector, Gain, PacketLoss

import dependbench as dbench


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="fewer seeds and a shorter horizon")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--out", default=None, help="folder for the stored results (default: a temporary folder)")
    a = p.parse_args()
    horizon = 1800.0 if a.quick else 7200.0
    seeds = range(1, 3) if a.quick else range(1, 9)

    architectures = dbench.architecture_grid(pump=["standard", "large"], methane_stale_policy=["fail_safe_on_timeout", "hold_last"])
    conditions = {"nominal": {"horizon_s": horizon}, "gassy": {"scenario": "high_methane", "horizon_s": horizon}}
    window = dict(event=Deterministic(600.0), effect=ConstantTime(600.0))
    faults = {
        "no fault": None,
        "methane readings lost": {"methane_link.message": FaultInjector(PacketLoss(1.0), name="readings lost", **window)},
        "ventilation at 40 %": {"ventilation.actual_m3_s": FaultInjector(Gain(0.4), name="ventilation degraded", **window)},
    }
    print("architectures:", list(architectures))
    print("conditions   :", list(conditions), "| fault scenarios:", list(faults), "| seeds:", list(seeds))

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(a.out) if a.out else Path(tmp) / "sweep"
        sweep = dbench.run_sweep(architectures, conditions, faults, seeds=seeds, pairs=True, workers=a.workers, out=out)
        print(f"\n{sweep}")
        print("executed now:", sweep.settings["executed_now"], "| reused from disk:", sweep.settings["reused_from_disk"])
        again = dbench.run_sweep(architectures, conditions, faults, seeds=seeds, pairs=True, workers=a.workers, out=out)
        print("the same call again runs", again.settings["executed_now"], "executions and reuses", again.settings["reused_from_disk"])

        rows = sweep.table()                               # one row per execution
        print("\ncolumns of the table:", len(rows[0]), "e.g.", [k for k in rows[0]][:6], "...")
        nominal, faulty = sweep.pairs()[0]                 # matched: same environment, only the fault differs
        print("a matched pair shares its environment:",
              nominal.provenance["exogenous_scenario_id"] == faulty.provenance["exogenous_scenario_id"])

        # a summary computed here, by the user: mean of two quantities per fault scenario and expiry policy (faulty executions)
        print("\nmean over seeds and pump variants, faulty executions (a description, not a verdict):")
        print(f"  {'fault scenario':24s} {'policy':22s} {'time above flood level [s]':>28s} {'motor energized at >= 1 % [s]':>32s}")
        groups = {}
        for r in rows:
            if r["pair_role"] == "faulty" and r["conditions_label"] == "gassy":
                key = (r["faults_label"], r["architecture.methane_stale_policy"])
                groups.setdefault(key, []).append((r["time_above_flood_level_s"], r["motor_energized_above_1pct_s"]))
        for (fault, policy), values in sorted(groups.items()):
            n = len(values)
            print(f"  {fault:24s} {policy:22s} {sum(v[0] for v in values) / n:28.1f} {sum(v[1] for v in values) / n:32.1f}")

        files = [dbench.write_csv(rows, out / "executions.csv"), dbench.write_csv(dbench.fault_table(sweep.results), out / "faults.csv")]
        one = dbench.simulate(next(iter(architectures.values())), conditions["gassy"], faults["methane readings lost"], seed=1,
                          record=["sump.level_m", "methane.concentration_pct", "pump.energized", "controller.methane_input_pct"])
        files.append(dbench.write_csv(dbench.aligned(one, status=True), out / "one_execution_signals.csv"))
        print("\nfiles written:", [f.name for f in files], "and one folder per execution with", sorted(x.name for x in Path(again.cases[0].path).iterdir()))
        print("first line of executions.csv:", (out / "executions.csv").read_text().splitlines()[0][:110], "...")
    print("\nA sweep runs the ordinary executions and returns what happened in each. Any summary or judgement is the user's.")


if __name__ == "__main__":
    main()
