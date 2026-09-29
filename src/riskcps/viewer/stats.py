"""Statistics over many seeds with one fault set."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..station import StationConfig, run_station
from .campaign_builder import FaultSpec, build_campaign, named
from .propagation import propagation_chain

COMPONENTS = ["water_sensor", "methane_sensor", "link.water_sensor->controller", "link.methane_sensor->controller",
              "controller", "link.controller->pump", "pump", "sump"]


def multi_seed(specs: List[FaultSpec], seeds: List[int], until: float, config: Optional[StationConfig] = None,
               progress=None) -> Dict[str, Any]:
    """Run the same fault set over many seeds; return reach and violation statistics.

    Each seed is an independent realisation of the environment, the initial
    conditions and the fault activation (the campaign's seed follows the run's seed).
    """
    config = config or StationConfig()
    specs = named(list(specs))
    fault_names = [sp.name for sp in specs]
    reach = {f: {c: 0 for c in COMPONENTS} for f in fault_names}
    reach_time = {f: {c: [] for c in COMPONENTS} for f in fault_names}
    activated = {f: 0 for f in fault_names}
    data_error = {f: 0 for f in fault_names}
    violations: Dict[str, int] = {}
    margins: Dict[str, List[float]] = {}
    n = 0
    for k, seed in enumerate(seeds):
        campaign = build_campaign(specs, seed=seed) if specs else None
        _, trace, verdicts = run_station(config, seed=seed, until=until, injector=campaign)
        n += 1
        for v in verdicts:
            violations[v.property] = violations.get(v.property, 0) + (0 if v.satisfied else 1)
            if v.margin is not None:
                margins.setdefault(v.property, []).append(v.margin)
        if campaign is not None:
            for f in fault_names:
                chain = propagation_chain(trace, f, campaign)
                if chain["activation_time"] is not None:
                    activated[f] += 1
                if chain["steps"]:
                    data_error[f] += 1
                for s in chain["steps"]:
                    if s["component"] in reach[f]:
                        reach[f][s["component"]] += 1
                        reach_time[f][s["component"]].append(s["t"] - (chain["activation_time"] or s["t"]))
        if progress is not None:
            progress(k + 1, len(seeds))
    return {"runs": n, "seeds": list(seeds), "faults": fault_names,
            "activated": {f: activated[f] / n for f in fault_names},
            "data_error": {f: data_error[f] / n for f in fault_names},
            "reach_probability": {f: {c: reach[f][c] / n for c in COMPONENTS} for f in fault_names},
            "time_to_reach": {f: {c: reach_time[f][c] for c in COMPONENTS} for f in fault_names},
            "violation_probability": {p: violations[p] / n for p in violations},
            "margins": margins}
