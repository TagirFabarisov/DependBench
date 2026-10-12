"""SEAMS milestone demonstration: two structurally different designs, their graphs,
a qualification pass on one seed, a workload pair and a stability pair, with every
record written to test_runs/seams_milestone_<UTC>/.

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

out = Path("test_runs") / f"seams_milestone_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
(out / "machine").mkdir(parents=True)
designs = {"baseline": default_design(),
           "shared_link_with_interlock": default_design(comm_topology="shared", methane_interlock="local")}
lines = ["# SEAMS milestone run", ""]
for label, d in designs.items():
    t0 = time.time()
    g = build_graph(d)
    nx.write_graphml(g, out / "machine" / f"{label}_graph.graphml")
    q = qualify(d, seeds=[1])
    for i, r in enumerate(q.pop("records")):
        r.save(out / "machine" / f"{label}_record_{i:02d}.json")
    lo, hi, p3 = workload_pair(d, OPERATING_SCENARIOS["low_demand"], OPERATING_SCENARIOS["high_demand"], 1)
    a, b, p5 = stability_pair(d, OPERATING_SCENARIOS["nominal"], 1, 2)
    for name, rec in (("low", lo), ("high", hi), ("seed1", a), ("seed2", b)):
        rec.save(out / "machine" / f"{label}_{name}.json")
    plan = [f.fault_id for f in exploration_fault_plan(d, budget=4)]
    (out / "machine" / f"{label}_qualification.json").write_text(json.dumps(q, indent=1, default=str))
    lines += [f"## {label} ({d.subspace_id})", "",
              f"- design_id {d.design_id}; graph: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges",
              f"- qualification on seed 1: q1 = {q['q1']:+.3f}, q2 = {q['q2']:+.3f} -> {'qualified' if q['qualified'] else 'not qualified'}",
              f"- P4 per fault (min margin): " + ", ".join(f"{k.split('@')[0]}@{k.split('@')[1]} {v:+.2f}" for k, v in q["p4_per_fault"].items()),
              f"- P3 low vs high demand: {p3.margin:+.3f} (backlog {p3.detail['backlog_low']:.3f} -> {p3.detail['backlog_high']:.3f})",
              f"- P5 seeds 1 vs 2: {p5.margin:+.3f}",
              f"- ranked fault locations: " + ", ".join(f"{r['point']} ({r['score']})" for r in rank_fault_locations(g)[:4]),
              f"- exploration plan (budget 4): " + ", ".join(plan),
              f"- {time.time() - t0:.1f} s", ""]
(out / "REPORT.md").write_text("\n".join(lines))
print("\n".join(lines))
print("written to", out)
