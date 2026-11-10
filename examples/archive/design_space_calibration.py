"""Design-space calibration study: statistical sampling of designs (no search
method), the fixed qualification campaign on each, characterisation of the
qualified ones, and repeated qualification on further realisations.

    PYTHONPATH=src:../FIBlock-Py/src python3 examples/design_space_calibration.py --space original --n 300 --out test_runs/calibration

NOTE (14 Oct 2026): every result produced by this script before the requirements are
revised was discarded; do not run it until P1–P5 are settled and re-verified.

Writes <out>/<space>/designs.jsonl, one line per design (resumable: designs already
present are skipped), and <out>/<space>/manifest.json. Per design: decisions,
subspace, every qualification execution's P1/P2 components (P1a, P1b, P2a, P2b
values, undefined reasons, hard flag, P2c recovery), P4 per fault, reward
components, q1/q2 under two counting rules (strict: an undefined P1b/P2b cannot
qualify; vacuous: an undefined service obligation with no demand instance counts
as satisfied with coverage 0), characterisation (P3, P5) for designs qualified
under either rule, and repeated qualification on REPEAT_SEEDS for those designs
and for near-boundary ones. Held-out validation realisations (101, 102) are never
used here.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "FIBlock-Py" / "src"))

from riskcps.seams import (OPERATING_SCENARIOS, default_design, qualification_campaign, qualify, random_design,  # noqa: E402
                           stability_pair, workload_pair)
from riskcps.seams.design import STRUCTURAL, VARIANTS, Design  # noqa: E402

SEARCH_SEEDS = [1, 2]
REPEAT_SEEDS = [3, 4, 5]
NEAR_BOUNDARY = 0.25        # normalised margin: |q| <= this counts as near the boundary
CONTROLS = {"baseline": {}, "shared_link_with_interlock": {"comm_topology": "shared", "methane_interlock": "local"},
            "precise_sensing_stop_at_0.7": {"water_sensor_model": "precise", "methane_sensor_model": "precise", "methane_inhibit": 0.7, "methane_release": 0.6},
            "interlock_precise_stop_at_0.7": {"methane_interlock": "local", "methane_sensor_model": "precise", "methane_inhibit": 0.7,
                                              "methane_release": 0.6, "interlock_inhibit": 0.8}}


def subspaces():
    import itertools
    opts = [[(n, o) for o in VARIANTS[n]] for n in STRUCTURAL]
    return [dict(c) for c in itertools.product(*opts)]


def component_rows(records):
    """Per execution: the P1/P2 components, undefined reasons, hard flag, recovery."""
    rows = []
    for r in records:
        name = "P1" if r.fault is None else "P2"
        p = r.properties[name]
        comps = p["detail"].get("components", {})
        rows.append({"execution_id": r.execution_id, "seed": r.seed, "kind": "nominal" if r.fault is None else "fault",
                     "fault_id": r.fault["fault_id"] if r.fault else None, "fault_type": r.fault["fault_type"] if r.fault else None,
                     "injection_point": r.fault["injection_point"] if r.fault else None,
                     "margin": p["margin"], "satisfied": p["satisfied"], "undefined": p["detail"].get("undefined"),
                     "hard": bool(r.hard_safety_violation),
                     "a": comps.get(name + "a", {}).get("value"), "b": comps.get(name + "b", {}).get("value"),
                     "b_undefined": comps.get(name + "b", {}).get("undefined"),
                     "b_triggers": comps.get(name + "b", {}).get("coverage", {}).get("triggers"),
                     "b_worst_delay": comps.get(name + "b", {}).get("coverage", {}).get("worst_response_delay"),
                     "a_vacuous": comps.get(name + "a", {}).get("vacuous"),
                     "residual_flow_in_critical": comps.get(name + "a", {}).get("coverage", {}).get("residual_flow_in_critical_time"),
                     "recovery": p["detail"].get("recovery"), "reward": r.reward,
                     "p4": r.properties.get("P4", {}).get("margin"), "p4_extra_loss": r.properties.get("P4", {}).get("detail", {}).get("extra_service_loss_in_interval"),
                     "service_availability": r.metrics.get("service_availability")})
    return rows


def rules(rows, scale_a=1.0, scale_b=0.005):
    """q1/q2 under the strict rule (undefined b -> cannot qualify) and the vacuous rule
    (undefined b with no trigger -> satisfied, margin not counted). Hard flag vetoes both."""
    out = {}
    for name, kind in (("q1", "nominal"), ("q2", "fault")):
        rs = [r for r in rows if r["kind"] == kind]
        a = [r["a"] for r in rs if r["a"] is not None]
        b_def = [r["b"] for r in rs if r["b"] is not None]
        undefined_b = [r for r in rs if r["b"] is None]
        hard = any(r["hard"] for r in rs)
        strict = None if (undefined_b or not a) else min(min(a) / scale_a, min(b_def) / scale_b)
        vac_parts = [min(a) / scale_a] + ([min(b_def) / scale_b] if b_def else [])
        vacuous = min(vac_parts) if a else None
        out[name] = {"strict": strict, "vacuous": vacuous, "hard": hard, "n_undefined_b": len(undefined_b), "n": len(rs),
                     "min_a": min(a) if a else None, "min_b": min(b_def) if b_def else None}
    def qual(rule):
        return all(out[q][rule] is not None and out[q][rule] >= 0 and not out[q]["hard"] for q in ("q1", "q2"))
    out["qualified_strict"], out["qualified_vacuous"] = qual("strict"), qual("vacuous")
    out["near_boundary"] = any(out[q]["vacuous"] is not None and abs(out[q]["vacuous"]) <= NEAR_BOUNDARY for q in ("q1", "q2"))
    return out


def evaluate_design(d: Design, label: str, seeds):
    t0 = time.time()
    q = qualify(d, seeds=seeds)
    rows = component_rows(q["records"])
    r = rules(rows)
    rec = {"label": label, "design_id": d.design_id, "subspace": d.subspace_id, "decisions": d.decisions(),
           "seeds": list(seeds), "executions": len(q["records"]), "rows": rows, "rules": r,
           "q1": q["q1"], "q2": q["q2"], "hard": q["hard_safety_violation"], "qualified": q["qualified"],
           "p4_per_fault": {k: v["value"] for k, v in q["p4_per_fault"].items()}, "p4_design": q["p4_design"]["value"],
           "reward": q["reward"], "seconds": time.time() - t0}
    return rec


def characterise(d: Design, seeds):
    out = {"P3": [], "P5": []}
    for s in seeds:
        lo, hi, p3 = workload_pair(d, OPERATING_SCENARIOS["low_demand"], OPERATING_SCENARIOS["high_demand"], s)
        out["P3"].append({"seed": s, "margin": p3.margin, "max_deficit_low": p3.detail.get("max_deficit_low"), "max_deficit_high": p3.detail.get("max_deficit_high"),
                          "time_in_deficit_high": p3.detail.get("time_in_deficit_high"), "peak_level_high": p3.detail.get("peak_level_high")})
        a, b, p5 = stability_pair(d, OPERATING_SCENARIOS["nominal"], s, s + 1000)
        out["P5"].append({"seed": s, "margin": p5.margin, "inputs_close": p5.detail.get("inputs_close"), "max_level_difference": p5.detail.get("max_level_difference")})
    out["executions"] = 4 * len(seeds)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--space", default="original"); ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--out", default="test_runs/calibration"); ap.add_argument("--sample-seed", type=int, default=20261014)
    ap.add_argument("--no-repeats", action="store_true"); ap.add_argument("--no-characterisation", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out) / a.space; out.mkdir(parents=True, exist_ok=True)
    path = out / "designs.jsonl"
    done = {}
    if path.exists():
        for line in path.read_text().splitlines():
            rec = json.loads(line); done[rec["label"]] = rec
    rng = random.Random(a.sample_seed)
    subs = subspaces()
    plan = [(f"control:{k}", default_design(**v)) for k, v in CONTROLS.items()]
    per = a.n // len(subs)
    for i in range(per):
        for j, sub in enumerate(subs):
            plan.append((f"{a.space}:s{j}:{i:03d}", random_design(rng, a.space, fixed=sub)))
    manifest = {"space": a.space, "n_planned": len(plan), "sample_seed": a.sample_seed, "search_seeds": SEARCH_SEEDS, "repeat_seeds": REPEAT_SEEDS,
                "subspaces": subs, "controls": CONTROLS, "campaign_faults_example": [f.fault_id for f in qualification_campaign(plan[0][1])]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    t_start = time.time(); n_exec = sum(r["executions"] + r.get("characterisation", {}).get("executions", 0) + r.get("repeat", {}).get("executions", 0) for r in done.values())
    with path.open("a") as f:
        for k, (label, d) in enumerate(plan):
            if label in done:
                continue
            rec = evaluate_design(d, label, SEARCH_SEEDS)
            if (rec["rules"]["qualified_strict"] or rec["rules"]["qualified_vacuous"]) and not a.no_characterisation:
                rec["characterisation"] = characterise(d, SEARCH_SEEDS)
            if (rec["rules"]["qualified_strict"] or rec["rules"]["qualified_vacuous"] or rec["rules"]["near_boundary"]) and not a.no_repeats:
                rep = evaluate_design(d, label, REPEAT_SEEDS)
                rec["repeat"] = {k2: rep[k2] for k2 in ("seeds", "executions", "rows", "rules", "q1", "q2", "hard", "qualified", "p4_design", "reward")}
            f.write(json.dumps(rec, default=str) + "\n"); f.flush()
            n_exec += rec["executions"] + rec.get("characterisation", {}).get("executions", 0) + rec.get("repeat", {}).get("executions", 0)
            print(f"{k + 1}/{len(plan)} {label} q_strict={rec['rules']['qualified_strict']} q_vac={rec['rules']['qualified_vacuous']} hard={rec['hard']} "
                  f"q1={rec['rules']['q1']['vacuous']} q2={rec['rules']['q2']['vacuous']} exec_total={n_exec} {time.time() - t_start:.0f}s", flush=True)
    print("done", out)


if __name__ == "__main__":
    main()
