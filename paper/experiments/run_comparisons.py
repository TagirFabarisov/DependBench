"""Controlled architectural comparisons and additional fault investigations (specification sections 10 and 11).

    python paper/experiments/run_comparisons.py [--workers 10] [--smoke]

Every variant of configs/campaign.json "comparisons" is evaluated on the complete panel with the re-evaluation seeds
(the same store as the re-evaluation, so the selected architectures and the base are not simulated again). The
additional fault scenarios are evaluated under high_methane for the architectures named in "additional_faults".
Running the command again continues.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation as ev  # noqa: E402


def main(cfg, workers):
    seeds = ev.seeds_of(cfg["reevaluation"]["seeds"])
    reeval = ev.data_dir(cfg, "reevaluation")
    store = reeval / "evaluations"
    store.mkdir(exist_ok=True)
    comp = cfg["comparisons"]
    variants = {}
    for label, change in comp["variants"].items():
        r = ev.evaluate({**comp["base"], **change}, cfg, seeds, store, workers, by="comparison")
        assert r["valid"], (label, r["violations"])
        variants[label] = {"architecture_id": r["architecture_id"], "decisions": r["decisions"], "changed": change, "summary": r["summary"]}
        print(f"[comparisons] {label:34s} {r['architecture_id']}  J = {r['summary']['J']:.5f}  ({r['source']}, {r['seconds']:.0f} s)", flush=True)
    (reeval / "comparisons.json").write_text(json.dumps({"base": comp["base"], "variants": variants, "groups": comp["groups"]}, indent=1))

    add = cfg["additional_faults"]
    cfg2 = copy.deepcopy(cfg)
    cfg2["conditions"] = add["conditions"] if not cfg["smoke_run"] else add["conditions"][:1]
    cfg2["fault_scenarios"] = add["fault_scenarios"]
    out_dir = ev.data_dir(cfg, "additional_faults")
    selected = json.loads((reeval / "selection.json").read_text())["selected"]
    results = {"interlock_architectures": {}, "intermittent": {}}
    for group in results:
        archs = {v: {**comp["base"], **comp["variants"][v]} for v in add[group]["variants"]}
        for e in selected:
            if group == "intermittent" or e["decisions"]["methane_interlock"] == "local":
                archs[e["label"]] = e["decisions"]
        group_store = out_dir / group
        group_store.mkdir(exist_ok=True)
        for label, decisions in archs.items():
            r = ev.evaluate(decisions, cfg2, seeds, group_store, workers, by="additional faults", scenario_labels=add[group]["scenarios"])
            results[group][label] = {"architecture_id": r["architecture_id"], "decisions": r["decisions"], "summary": r["summary"]}
            print(f"[additional faults] {group:24s} {label:30s} {r['architecture_id']}  ({r['source']}, {r['seconds']:.0f} s)", flush=True)
    (out_dir / "additional_faults.json").write_text(json.dumps({"conditions": cfg2["conditions"], "scenarios": add["fault_scenarios"], **results}, indent=1))
    print("[comparisons] finished", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    main(ev.load_config(args.smoke), args.workers)
