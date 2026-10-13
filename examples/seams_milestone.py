"""SEAMS demonstration: structurally different designs, their graphs, a
qualification pass on two environmental realisations, a matched inflow pair and a
pair of repeated executions, with every record written to
test_runs/seams_requirements_<UTC>/.

    PYTHONPATH=src:../FIBlock-Py/src python3 examples/seams_milestone.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "FIBlock-Py" / "src"))

import networkx as nx  # noqa: E402

from riskcps.seams import (OPERATING_SCENARIOS, build_graph, default_design, exploration_fault_plan, qualify,  # noqa: E402
                           rank_fault_locations, stability_pair, workload_pair)

out = Path("test_runs") / f"seams_requirements_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
(out / "machine").mkdir(parents=True)
designs = {"baseline": default_design(),
           "shared_link_with_interlock": default_design(comm_topology="shared", methane_interlock="local"),
           "precise_sensing_early_inhibit": default_design(water_sensor_model="precise", methane_sensor_model="precise",
                                                           methane_inhibit=0.7, methane_release=0.6),
           "interlock_precise_early_inhibit": default_design(methane_interlock="local", methane_sensor_model="precise",
                                                             methane_inhibit=0.7, methane_release=0.6, interlock_inhibit=0.8)}
SEEDS = [1, 2]


def fmt(v, spec="+.3f"):
    return "undefined" if v is None else format(v, spec)


lines = ["# SEAMS requirements run", "", f"Repeated executions: {len(SEEDS)} realisations; fault campaign: every injection point × representative fault types.", ""]
for label, d in designs.items():
    t0 = time.time()
    g = build_graph(d)
    nx.write_graphml(g, out / "machine" / f"{label}_graph.graphml")
    q = qualify(d, seeds=SEEDS)
    records = q.pop("records")
    for i, r in enumerate(records):
        r.save(out / "machine" / f"{label}_record_{i:02d}.json")
    lo, hi, p3 = workload_pair(d, OPERATING_SCENARIOS["low_demand"], OPERATING_SCENARIOS["high_demand"], SEEDS[0])
    a, b, p5 = stability_pair(d, OPERATING_SCENARIOS["nominal"], SEEDS[0], SEEDS[1])
    for name, rec in (("low", lo), ("high", hi), ("rep1", a), ("rep2", b)):
        rec.save(out / "machine" / f"{label}_{name}.json")
    plan = [f.fault_id for f in exploration_fault_plan(d, budget=4)]
    (out / "machine" / f"{label}_qualification.json").write_text(json.dumps(q, indent=1, default=str))
    p4f = {k.split("@")[0] + "@" + k.split("@")[1]: v["value"] for k, v in q["p4_per_fault"].items()}
    lines += [f"## {label} ({d.subspace_id})", "",
              f"- design_id {d.design_id}; graph: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges",
              f"- qualification: q1 = {fmt(q['q1'])} (P1a {fmt(q['p1_components']['P1a'])} %, P1b {fmt(q['p1_components']['P1b'], '+.4f')} m³/s), "
              f"q2 = {fmt(q['q2'])} (P2a {fmt(q['p2_components']['P2a'])} %, P2b {fmt(q['p2_components']['P2b'], '+.4f')} m³/s), "
              f"hard safety violation: {q['hard_safety_violation']} -> {'qualified' if q['qualified'] else 'not qualified'}",
              f"- P4 design level (min over the campaign): {fmt(q['p4_design']['value'], '+.0f')} s; per fault: "
              + ", ".join(f"{k} {fmt(v, '+.0f')}" for k, v in p4f.items()),
              f"- P3 low vs high inflow: {fmt(p3.margin)} m (max deficit {p3.detail.get('max_deficit_low', float('nan')):.2f} -> {p3.detail.get('max_deficit_high', float('nan')):.2f} m)",
              f"- P5 two repeated executions: {fmt(p5.margin)} (inputs close: {p5.detail.get('inputs_close')}, max level difference {p5.detail.get('max_level_difference', float('nan')):.2f} m)",
              f"- reward (mean over nominal executions): {q['reward']['total']:.2f} = service {q['reward']['service_value']:.2f} − operation {q['reward']['operation_cost']:.2f} − architecture {q['reward']['architecture_cost']:.2f}",
              f"- ranked fault locations: " + ", ".join(f"{r['point']} ({r['score']})" for r in rank_fault_locations(g)[:4]),
              f"- exploration plan (budget 4): " + ", ".join(plan),
              f"- {time.time() - t0:.1f} s", ""]
lines += ["Requirement parameters: " + json.dumps(q["requirements"]), "", "Reward parameters: " + json.dumps(q["reward_parameters"]), ""]
(out / "REPORT.md").write_text("\n".join(lines))
print("\n".join(lines))
print("written to", out)
