"""Select representative architectures from the exploration and re-evaluate them on seeds not used before.

    python paper/experiments/run_reevaluation.py [--workers 10] [--smoke]

The selection rules are those of the experiment specification (section 9); every reason for which an architecture
was selected is kept. Running the command again continues: architectures already re-evaluated are read from the store.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation as ev  # noqa: E402


def select(cfg, workers):
    explo = ev.data_dir(cfg, "exploration")
    store = explo / "evaluations"
    store.mkdir(exist_ok=True)
    seeds = ev.seeds_of(cfg["exploration"]["seeds"])
    default = ev.evaluate({}, cfg, seeds, store, workers, by="reference")       # the default architecture on the exploration panel
    found = {}                                                                   # architecture_id -> line of the proposals files
    by_method = {}
    for method in ("optuna", "ppo"):
        lines = [json.loads(x) for x in (explo / f"{method}_proposals.jsonl").read_text().splitlines()]
        by_method[method] = [x for x in lines if x["valid"]]
        for x in by_method[method]:
            found.setdefault(x["architecture_id"], x)
    everything = list(found.values())
    haz, flood, energy = "mean_hazardous_energization_s", "mean_flooding_s", "mean_energy_kwh"
    rules = [
        ("default architecture of DependBench", {"architecture_id": default["architecture_id"], "decisions": default["decisions"], **default["summary"]}),
        ("lowest objective found by Optuna", min(by_method["optuna"], key=lambda x: x["J"])),
        ("lowest objective found by PPO", min(by_method["ppo"], key=lambda x: x["J"])),
        ("lowest mean hazardous energization (ties: flooding, energy)", min(everything, key=lambda x: (x[haz], x[flood], x[energy]))),
        ("lowest mean flooding (ties: hazardous energization, energy)", min(everything, key=lambda x: (x[flood], x[haz], x[energy]))),
        ("lowest mean energy (ties: hazardous energization, flooding)", min(everything, key=lambda x: (x[energy], x[haz], x[flood]))),
    ]
    for label, value in (("without a local methane interlock", "none"), ("with a local methane interlock", "local")):
        group = [x for x in everything if x["decisions"]["methane_interlock"] == value]
        if group:
            rules.append((f"lowest objective among architectures {label}", min(group, key=lambda x: x["J"])))
    selected = {}
    for reason, x in rules:
        entry = selected.setdefault(x["architecture_id"], {"architecture_id": x["architecture_id"], "decisions": x["decisions"], "reasons": [],
                                                           "exploration": {k: x[k] for k in ("J", "z_m", "z_f", "z_e", haz, flood, energy)}})
        entry["reasons"].append(reason)
    out = list(selected.values())[:cfg["reevaluation"]["max_architectures"]]
    for i, entry in enumerate(out, 1):
        entry["label"] = f"A{i}"
    return out, len(everything)


def main(cfg, workers):
    out_dir = ev.data_dir(cfg, "reevaluation")
    store = out_dir / "evaluations"
    store.mkdir(exist_ok=True)
    selected, explored = select(cfg, workers)
    (out_dir / "selection.json").write_text(json.dumps({"explored_architectures": explored, "selected": selected}, indent=1))
    seeds = ev.seeds_of(cfg["reevaluation"]["seeds"])
    results = []
    for entry in selected:
        r = ev.evaluate(entry["decisions"], cfg, seeds, store, workers, by="reevaluation")
        assert r["architecture_id"] == entry["architecture_id"]
        results.append({**entry, "reevaluation": r["summary"], "source": r["source"], "seconds": r["seconds"]})
        print(f"[reevaluation] {entry['label']} {entry['architecture_id']}  J = {r['summary']['J']:.5f} (exploration {entry['exploration']['J']:.5f})  "
              f"{r['summary']['executions']} executions ({r['source']}, {r['seconds']:.0f} s)  {'; '.join(entry['reasons'])}", flush=True)
    (out_dir / "reevaluation_summary.json").write_text(json.dumps({"seeds": cfg["reevaluation"]["seeds"], "architectures": results,
                                                                   "provenance": ev.provenance()}, indent=1))
    print("[reevaluation] finished", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    main(ev.load_config(args.smoke), args.workers)
