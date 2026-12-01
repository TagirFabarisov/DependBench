"""Export the environment of one execution from the Python reference implementation,
so that the Simulink implementation can run exactly the same environment.

    python export_exogenous.py --out environment.json --seed 1 --conditions '{"scenario": "nominal", "horizon_s": 7200}'

The file holds what riskcps.generate_exogenous(conditions, seed) returns: the initial state, the
background inflow and the surge volume of every step, the surge and methane release events and the
ventilation schedule. In MATLAB:  exo = riskcps_load_exogenous('environment.json');
run_riskcps(arch, cond, faults, seed, 'exogenous', exo)  with the same conditions.

The sensors' noise is not part of the environment (each implementation draws its own).
This script only reads the riskcps package; it writes nothing but the file named by --out.
"""
import argparse
import json

import riskcps as rc


def export(conditions: dict, seed: int) -> dict:
    from riskcps.adapters.simulink import environment_for_simulink
    return environment_for_simulink(conditions, seed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--conditions", default="{}", help="JSON object with fields of riskcps.Conditions")
    args = parser.parse_args()
    with open(args.out, "w") as f:
        json.dump(export(json.loads(args.conditions), args.seed), f)
    print(f"environment written to {args.out}")
