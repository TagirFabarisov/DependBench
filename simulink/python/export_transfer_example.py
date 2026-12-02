"""Write an example transfer file: a few architectures chosen in Python, the conditions, the environments of two
seeds, one common fault scenario and what the Python implementation obtained.

    python export_transfer_example.py --out transfer_example.json

In MATLAB, from the folder simulink/:  results = run_dependbench_transfer('transfer_example.json')

Three of the four architectures have noise-free sensors (an override), so that the two implementations can be
compared execution by execution; the fourth keeps its sensor noise, which each implementation draws for itself.
This script only reads the dependbench package; it writes nothing but the file named by --out.
"""
import argparse

import dependbench as dbench
from dependbench.adapters.simulink import export_transfer

QUIET = {"water_sensor.noise_std_m": 0.0, "methane_sensor.noise_std_pct": 0.0, "interlock_sensor.noise_std_pct": 0.0}
FAULTS = {"schema": "dependbench-common-faults-1",
          "faults": [{"name": "readings lost", "point": "controller.methane_input_pct", "kind": "absent", "start_s": 600, "duration_s": 300}]}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    architectures = {"default, noise-free": dbench.Architecture(overrides=QUIET),
                     "interlock, precise sensors, noise-free": dbench.random_architecture(8).replace(overrides=QUIET),
                     "shared link, large pump, noise-free": dbench.random_architecture(11).replace(overrides=QUIET),
                     "shared link, large pump, with sensor noise": dbench.random_architecture(20)}
    path = export_transfer(args.out, architectures, {"scenario": "high_methane", "horizon_s": 1800.0}, seeds=[5, 6], faults=FAULTS,
                           reference=True)
    print(f"transfer file written to {path}")
