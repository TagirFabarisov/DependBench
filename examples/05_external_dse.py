"""05 - An external design-space exploration method, here a plain random search, connected through the
plain-data interface. The objective is defined in this file, by the user of the benchmark; DependBench has none.

    python examples/05_external_dse.py [--quick]
"""
import argparse
import random

from dependbench.adapters import dse


def my_objective(run_metrics) -> float:
    """ILLUSTRATIVE objective of this example only: water removed, minus a price for energy, minus a price for
    every second the motor was energized at or above 1 % methane. Any other method would bring its own."""
    return run_metrics["water_removed_m3"] - 2.0 * run_metrics["pump_electrical_energy_kwh"] - 1.0 * run_metrics["motor_energized_above_1pct_s"]


def propose(space, rng):
    """Draw one candidate from the design-space manifest (categorical: uniform; numerical with a range: uniform)."""
    decisions = {}
    for d in space["decisions"]:
        if d["kind"] == "categorical":
            decisions[d["name"]] = rng.choice(d["options"])
        elif d["range"] is not None:
            decisions[d["name"]] = round(rng.uniform(*d["range"]), 3)
    return decisions


def main(quick: bool = False):
    rng = random.Random(0)
    space = dse.design_space()
    print(f"design space: {len(space['decisions'])} decisions ({sum(d['kind'] == 'categorical' for d in space['decisions'])} categorical), "
          f"constraints {space['constraints']}, model {space['model_profile']}")
    conditions = {"scenario": "high_methane", "horizon_s": 900.0 if quick else 7200.0}
    seeds = [1, 2]
    best, executions, tried = None, 0, 0
    while tried < (4 if quick else 12):
        decisions = propose(space, rng)
        try:
            observation = dse.evaluate(decisions, conditions, seeds)
        except ValueError as e:             # dependbench.InvalidArchitecture is a ValueError: the candidate violates a constraint
            print(f"  rejected before simulation: {e}")
            continue
        tried += 1
        data = observation.to_dict()        # plain JSON-compatible data: this is all a method needs
        executions += data["cost"]["executions"]
        score = sum(my_objective(run["metrics"]) for run in data["runs"]) / len(data["runs"])
        nodes = len(data["graph"]["nodes"])
        print(f"  candidate {data['design']['architecture_id']} interlock={decisions['methane_interlock']:5s} pump={decisions['pump']:8s} "
              f"graph nodes={nodes:2d} objective={score:8.2f}")
        if best is None or score > best[0]:
            best = (score, data)
    score, data = best
    print(f"\nbest of {tried} candidates after {executions} executions: objective {score:.2f}")
    print(f"  choices : { {k: v for k, v in data['design']['choices'].items() if k != 'overrides'} }")
    print(f"  run ids : {[run['run_id'] for run in data['runs']]}")
    print(f"  versions: {data['versions']}")
    return best


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="few candidates and a short horizon, for tests")
    main(p.parse_args().quick)
