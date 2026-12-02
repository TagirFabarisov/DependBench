"""04 - Nominal against faulty over several seeds: each pair shares its environment exactly; outcomes are
reported per seed with their record versions. Nothing here says that any execution is "safe".

    python examples/04_matched_pair.py [--quick]
"""
import argparse

from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench


def main(quick: bool = False):
    seeds = [1, 2] if quick else [1, 2, 3, 4, 5]
    horizon = 1800.0 if quick else 7200.0
    conditions = dbench.Conditions(scenario="high_methane", horizon_s=horizon)
    # the controller loses its methane readings for the middle third of the run
    faults = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(horizon / 3), ConstantTime(horizon / 3), name="methane_link_lost")}
    print(f"Fault: every message of the methane link is lost from {horizon / 3:.0f} s for {horizon / 3:.0f} s (scenario high_methane).\n"
          "Columns: the controller's policy for readings that are too old; whether the pair shares its environment;\n"
          "time with the motor energized while methane >= 1 %, without and with the fault; water removed, without and with it.\n")
    print(f"{'policy':22s} {'seed':>4s} {'matched':>8s} {'energized>=1% nom [s]':>22s} {'faulty [s]':>11s} {'removed nom [m3]':>17s} {'faulty [m3]':>12s}")
    rows = []
    for policy in ("fail_safe_on_timeout", "hold_last"):
        architecture = dbench.Architecture(methane_stale_policy=policy)
        for seed in seeds:
            nominal, faulty = dbench.simulate_pair(architecture, faults, conditions, seed=seed)
            matched = (nominal.provenance["exogenous_scenario_id"] == faulty.provenance["exogenous_scenario_id"]
                       and nominal.provenance["source_event_digest"] == faulty.provenance["source_event_digest"])
            row = (policy, seed, matched, nominal.metrics["motor_energized_above_1pct_s"], faulty.metrics["motor_energized_above_1pct_s"],
                   nominal.metrics["water_removed_m3"], faulty.metrics["water_removed_m3"])
            rows.append(row)
            print(f"{policy:22s} {seed:4d} {str(matched):>8s} {row[3]:22.0f} {row[4]:11.0f} {row[5]:17.2f} {row[6]:12.2f}")
    last = faulty
    print(f"\nwhat was matched: {last.provenance['pair']['matched_on']}")
    print(f"what was varied : {last.provenance['pair']['varied']}")
    print(f"versions        : model {last.provenance['model_profile']['id']} v{last.provenance['model_profile']['version']}, "
          f"result schema {last.schema_version}, dependbench {last.provenance['dependbench_version']}, fiblock {last.provenance['fiblock_version']}")
    print("\nThese are observations on the listed seeds only (illustrative parameters); they are not a statement about other executions.")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="fewer seeds and a short horizon, for tests")
    main(p.parse_args().quick)
