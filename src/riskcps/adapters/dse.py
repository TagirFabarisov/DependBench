"""Plain-data interface for an external design-space exploration method.

    from riskcps.adapters import dse
    space = dse.design_space()
    obs = dse.evaluate({"methane_interlock": "local"}, conditions={"scenario": "nominal"}, seeds=[1, 2])
    obs.to_dict()

``evaluate`` validates the decisions, runs the executions through :func:`riskcps.simulate_many` and returns
what was observed: run identities, descriptive metrics with units, the dependency graph of the architecture
that was actually built, the fault evidence, versions, and the cost in executions. It computes no reward,
no ranking and no qualification. Requirement outcomes are included only when asked for by name.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

from fiblock import Campaign

from .. import api
from ..architecture import Architecture
from ..architecture import design_space as _design_space
from ..conditions import Conditions
from ..errors import InvalidFaultConfiguration
from ..faults import FIBLOCK_VERSION
from ..profiles import DEFAULT_PROFILE
from ..result import RESULT_SCHEMA
from ..version import __version__

OBSERVATION_SCHEMA = "riskcps-dse-observation-1"


def design_space(profile: str = DEFAULT_PROFILE, ranges: Optional[Mapping[str, Sequence[float]]] = None) -> Dict[str, Any]:
    """The decisions that can be varied, as JSON-compatible data (see :func:`riskcps.design_space`)."""
    return _design_space(profile, ranges)


@dataclass
class Observation:
    """What one call of :func:`evaluate` observed. ``runs`` is in the order of the seeds given.
    ``cost`` is the cost of observing (number of executions, wall time), not a design objective."""
    design: Dict[str, Any]
    conditions: Dict[str, Any]
    seeds: List[int]
    runs: List[Dict[str, Any]]
    metric_units: Dict[str, str]
    graph: Dict[str, Any]
    fault_provenance: Optional[Dict[str, Any]]
    versions: Dict[str, Any]
    cost: Dict[str, Any]
    requirements: Optional[str] = None
    schema: str = OBSERVATION_SCHEMA
    results: List[Any] = field(default_factory=list, repr=False)       # the Result objects, not serialised

    def to_dict(self) -> Dict[str, Any]:
        return {"schema": self.schema, "design": self.design, "conditions": self.conditions, "seeds": list(self.seeds),
                "runs": self.runs, "metric_units": self.metric_units, "graph": self.graph,
                "fault_provenance": self.fault_provenance, "versions": self.versions, "cost": self.cost,
                "requirements": self.requirements}


def _faults(faults):
    if isinstance(faults, Mapping) and "points" in faults and "fiblock" in faults:     # FIBlock's own plain-data campaign specification
        try:
            return Campaign.from_spec(dict(faults))
        except Exception as e:
            raise InvalidFaultConfiguration(f"the campaign specification could not be rebuilt by FIBlock: {e}") from e
    return faults


def evaluate(decisions: Optional[Mapping[str, Any]] = None, conditions=None, seeds: Sequence[int] = (0,), faults=None,
             record="minimal", requirements: Optional[str] = None, workers: int = 1) -> Observation:
    """Evaluate one architecture on the given seeds.

    ``decisions``     mapping of architecture choices (anything left out keeps its default); validated.
    ``conditions``    mapping of condition settings or a :class:`riskcps.Conditions`.
    ``faults``        ``None``, FIBlock objects (a ``Campaign`` or ``{point: FaultInjector}``), or the plain-data
                      specification produced by ``Campaign.spec()``.
    ``requirements``  ``None`` (default: nothing is evaluated) or the name of an example requirement set
                      (``"seams_p1_p5"``): each run then also carries the outcomes of the single-execution
                      requirements that apply to it (P1 without faults, P2 with a fault).
    ``workers``       processes used; the observation is the same for any value.
    """
    arch = Architecture.from_dict(dict(decisions or {}))
    cond = conditions if isinstance(conditions, Conditions) else Conditions.from_dict(dict(conditions or {}))
    faults = _faults(faults)
    if requirements is not None:
        from .. import requirements as req
        if requirements not in req.REQUIREMENT_SETS:
            raise ValueError(f"unknown requirement set {requirements!r}; available: {list(req.REQUIREMENT_SETS)}")
        if record != "all":
            record = sorted(set(req.REQUIRED_SIGNALS) | (set() if isinstance(record, str) else set(record)))
    t0 = time.perf_counter()
    results = api.simulate_many(arch, seeds, cond, faults, workers, record)
    elapsed = time.perf_counter() - t0
    runs = []
    for r in results:
        run = {"seed": r.provenance["seed"], "run_id": r.run_id, "result_digest": r.digest(), "metrics": dict(r.metrics),
               "exogenous_scenario_id": r.provenance["exogenous_scenario_id"],
               "source_event_digest": r.provenance["source_event_digest"], "faults": r.faults.summary(),
               "fault_seed": r.provenance["fault_seed"], "properties": None}
        if requirements is not None:
            run["properties"] = req.evaluate(r, requirements)
        runs.append(run)
    first = results[0] if results else None
    prof = cond.model_profile
    return Observation(
        design={"architecture_id": arch.architecture_id, "structure_id": arch.structure_id, "choices": arch.choices()},
        conditions=cond.to_dict(), seeds=[int(s) for s in seeds], runs=runs,
        metric_units=dict(first.metric_units) if first is not None else {}, graph=api.graph(arch, cond.profile),
        fault_provenance=None if first is None or first.faults.campaign_spec is None else
        {"campaign_spec": first.faults.campaign_spec, "configured": list(first.faults.configured), "fiblock_version": FIBLOCK_VERSION},
        versions={"riskcps": __version__, "fiblock": FIBLOCK_VERSION, "result_schema": RESULT_SCHEMA,
                  "model_profile": {"id": prof.id, "version": prof.version, "provenance_status": prof.provenance_status}},
        cost={"executions": len(results), "wall_time_s": elapsed}, requirements=requirements, results=list(results))
