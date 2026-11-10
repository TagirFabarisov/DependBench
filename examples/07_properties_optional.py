"""07 - Requirements are optional and evaluated after the simulation: P1 on a nominal execution, P2 and P4 on
a matched nominal / faulty pair, and two cases where the outcome is neither "satisfied" nor "violated".

    python examples/07_properties_optional.py [--quick]
"""
import argparse

from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import riskcps as rc
from riskcps import requirements          # optional: never imported by riskcps.simulate


def show(record):
    margin = record["robustness_or_measure"]
    print(f"  {record['property_id']} [{record['role']}] status={record['status']:13s} margin={'-' if margin is None else format(margin, '+.3f'):>8s}"
          f" runs={record['input_run_ids']} matched={record['matched_pair_verified']}"
          + (f"\n      reason: {record['reason']}" if record["reason"] else ""))


def main(quick: bool = False):
    horizon = 1800.0 if quick else 7200.0
    conditions = rc.Conditions(horizon_s=horizon)
    record = requirements.REQUIRED_SIGNALS        # the signals these monitors read

    print("1. simulate first; the result contains no requirement outcome:")
    nominal = rc.simulate(rc.Architecture(), conditions, seed=1, record=record)
    print(f"   provenance['requirements'] = {nominal.provenance['requirements']}")

    print(f"\n2. then, if wanted, evaluate an example requirement set (version {requirements.REQUIREMENTS.version}):")
    show(requirements.evaluate(nominal)[0])

    print("\n3. a matched pair: P1 on the nominal execution, P2 on the faulty one, P4 on the pair:")
    faults = {"command_link.message": FaultInjector(PacketLoss(1.0), Deterministic(horizon / 3), ConstantTime(600.0), name="command_lost")}
    pair = rc.simulate_pair(rc.Architecture(), faults, conditions, seed=1, record=record)
    for r in requirements.evaluate(pair, relation="nominal_faulty"):
        show(r)

    print("\n4. absence of a violation is not a pass. A fault scheduled after the end never activates, so P2 was not exercised:")
    never = {"command_link.message": FaultInjector(PacketLoss(1.0), Deterministic(horizon + 1000.0), ConstantTime(600.0), name="after_the_end")}
    show(requirements.evaluate(rc.simulate(rc.Architecture(), conditions, never, seed=1, record=record))[0])

    print("\n5. and P4 on two executions that are not a matched pair (different architectures) is undefined:")
    other = rc.simulate(rc.Architecture(pump="large"), conditions, faults, seed=1, record=record)
    show(requirements.evaluate((pair[0], other), relation="nominal_faulty")[2])
    print("\nStatuses:", ", ".join(requirements.STATUSES))
    print("An outcome concerns the listed executions only; no verdict about a design is formed here.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="short horizon, for tests")
    main(p.parse_args().quick)
