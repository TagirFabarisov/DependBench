"""Sample statistics of the environment generator of the Python reference implementation,
for comparison with the MATLAB generator (verification/v09_environment_statistics.m).

    python environment_statistics.py --out statistics.json --seeds 400

For each scenario and the seeds 1..N (7200 s each): mean of the background inflow, its spread about the
scenario mean, its correlation at a lag of 60 s (both pooled over all seeds), numbers of surges and of
methane release events per execution, mean volumes. This script only reads the dependbench package.
"""
import argparse
import json

import numpy as np

import dependbench as dbench

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seeds", type=int, default=400)
    args = parser.parse_args()
    out = {}
    for scenario in dbench.SCENARIOS:
        cond = dbench.Conditions(scenario=scenario)
        mu = cond.environment_values()["inflow_mean_m3_s"]
        sxx = s60 = s00 = 0.0
        count = 0
        means, surges, releases, surge_vol, release_vol, level0, methane0 = [], [], [], [], [], [], []
        for seed in range(1, args.seeds + 1):
            x = dbench.generate_exogenous(cond, seed)
            dev = x.inflow_m3_s - mu
            sxx += float(np.sum(dev ** 2)); count += dev.size
            s60 += float(np.sum(dev[:-60] * dev[60:])); s00 += float(np.sum(dev[:-60] ** 2))
            means.append(float(np.mean(x.inflow_m3_s)))
            surges.append(len(x.surges)); releases.append(len(x.releases))
            surge_vol += [v for _, v in x.surges]; release_vol += [e.total_volume_m3 for e in x.releases]
            level0.append(x.initial_level_m); methane0.append(x.initial_methane_pct)
        out[scenario] = {"seeds": args.seeds, "inflow_mean": float(np.mean(means)), "inflow_spread": float(np.sqrt(sxx / count)),
                         "inflow_correlation_60s": s60 / s00, "surges_per_execution": float(np.mean(surges)),
                         "releases_per_execution": float(np.mean(releases)), "surge_volume_mean": float(np.mean(surge_vol)),
                         "release_volume_mean": float(np.mean(release_vol)), "initial_level_mean": float(np.mean(level0)),
                         "initial_level_spread": float(np.std(level0, ddof=1)), "initial_methane_mean": float(np.mean(methane0)),
                         "initial_methane_spread": float(np.std(methane0, ddof=1))}
    with open(args.out, "w") as f:
        json.dump(out, f)
    print(f"statistics written to {args.out}")
