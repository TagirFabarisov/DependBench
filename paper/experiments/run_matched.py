"""Representative matched executions with complete signals (specification section 12).

    python paper/experiments/run_matched.py [--smoke]

For every case of configs/campaign.json "matched_executions": the seed is chosen by the documented rule from the
stored re-evaluation results; then, for each of the two architectures, the fault-free and the faulty execution are
run again with every signal recorded (same environment, only the fault differs), and stored with the comparison of
the two (which components' recorded behaviour differs, and from when), the fault evidence and the structure graph.
A stored execution is reproduced from the decisions, condition, fault scenario and seed written beside it; its
identifier (digest) is stored so that a repetition can be checked.

Observed differences and structural connections are what is stored. Neither is a causal attribution.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation as ev  # noqa: E402
import dependbench as dbench  # noqa: E402


def named_architectures(cfg):
    reeval = ev.data_dir(cfg, "reevaluation")
    names = {e["label"]: e for e in json.loads((reeval / "selection.json").read_text())["selected"]}
    for label, v in json.loads((reeval / "comparisons.json").read_text())["variants"].items():
        names[label] = v
    return names, reeval / "evaluations"


def choose_seed(table_a, table_b, condition, fault, quantities):
    def column(t, q):
        return {s: v for c, f, s, v in zip(t["conditions_label"], t["faults_label"], t["seed"], t[q]) if c == condition and f == fault}
    for q in quantities:
        a, b = column(table_a, q), column(table_b, q)
        diff = {s: abs(a[s] - b[s]) for s in a if a[s] != b[s]}
        if diff:
            median = float(np.median(list(diff.values())))
            seed = min(diff, key=lambda s: (abs(diff[s] - median), s))
            return seed, {"quantity": q, "seeds_that_differ": len(diff), "seeds": len(a), "median_absolute_difference": median,
                          "chosen_absolute_difference": diff[seed], "largest_absolute_difference": max(diff.values())}
    return min(column(table_a, quantities[0])), {"quantity": None, "seeds_that_differ": 0, "note": "the two architectures do not differ in any of the quantities on any seed"}


def main(cfg):
    spec = cfg["matched_executions"]
    out = ev.data_dir(cfg, "matched_executions")
    names, store = named_architectures(cfg)
    condition = spec["condition"] if spec["condition"] in cfg["conditions"] else cfg["conditions"][-1]
    manifest = {"seed_rule": spec["seed_rule"], "condition": condition, "cases": {}}
    for case, c in spec["cases"].items():
        entries = [names[a] for a in c["architectures"]]
        tables = [ev.read_store(store / f"{e['architecture_id']}.json.gz")["table"] for e in entries]
        seed, why = choose_seed(tables[0], tables[1], condition, c["fault_scenario"], c["quantities"])
        record = {"architectures": c["architectures"], "fault_scenario": c["fault_scenario"], "seed": seed, "seed_choice": why, "executions": {}}
        for label, entry in zip(c["architectures"], entries):
            arch = ev.architecture(entry["decisions"], cfg)
            faults = ev.fault_scenarios(arch, cfg, [c["fault_scenario"]])[c["fault_scenario"]]
            nominal, faulty = dbench.simulate_pair(arch, faults, {"scenario": condition, "horizon_s": cfg["horizon_s"]}, seed=seed, record="all")
            comparison = dbench.compare(nominal, faulty)
            stem = f"{case}__{label.replace('+', '_and_')}"
            for role, result in (("fault_free", nominal), ("faulty", faulty)):
                columns = dbench.aligned(result)
                np.savez_compressed(out / f"{stem}__{role}.npz", **{k.replace(".", "__"): np.asarray(v) for k, v in columns.items()})
            (out / f"{stem}__graph.json").write_text(json.dumps(dbench.graph(arch), indent=1, default=str))
            record["executions"][label] = {
                "architecture_id": arch.architecture_id, "decisions": entry["decisions"], "files": [f"{stem}__fault_free.npz", f"{stem}__faulty.npz", f"{stem}__graph.json"],
                "digest_fault_free": str(nominal.digest), "digest_faulty": str(faulty.digest), "environment_id": faulty.provenance["exogenous_scenario_id"],
                "metrics_fault_free": {k: nominal.metrics[k] for k in ev.METRICS if k in nominal.metrics}, "metrics_faulty": {k: faulty.metrics[k] for k in ev.METRICS if k in faulty.metrics},
                "fault_evidence": faulty.faults.summary(),
                "tag_first_seen_at_s": {f["name"]: faulty.faults.affected(f["name"]) for f in faulty.faults.summary()},
                "components_whose_recorded_behaviour_differs": {node: {"first_time_s": d["first_time_s"], "signals": d["signals"]} for node, d in comparison.by_node().items()},
                "same_environment": bool(comparison.matched) if not callable(comparison.matched) else None}
            print(f"[matched] {case:20s} {label:32s} seed {seed}  hazardous {faulty.metrics['motor_energized_above_1pct_s']:.0f} s (fault-free {nominal.metrics['motor_energized_above_1pct_s']:.0f})  "
                  f"flooding {faulty.metrics['time_above_flood_level_s']:.0f} s (fault-free {nominal.metrics['time_above_flood_level_s']:.0f})", flush=True)
        manifest["cases"][case] = record
    manifest["provenance"] = ev.provenance()
    (out / "matched_executions.json").write_text(json.dumps(manifest, indent=1, default=str))
    print("[matched] finished", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    main(ev.load_config(parser.parse_args().smoke))
