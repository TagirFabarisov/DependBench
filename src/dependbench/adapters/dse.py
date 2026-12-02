"""Plain-data interface for an external design-space exploration method.

    from dependbench.adapters import dse
    space = dse.design_space()
    obs = dse.evaluate({"methane_interlock": "local"}, conditions={"scenario": "nominal"}, seeds=[1, 2])
    obs.to_dict()

``evaluate`` validates the decisions, runs the executions through :func:`dependbench.simulate_many` and returns
what was observed: run identities, descriptive metrics with units, the dependency graph of the architecture
that was actually built, the fault evidence, versions, and the cost in executions. It evaluates nothing:
objectives, constraints, requirements and rankings are defined by the method that calls it.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from .. import api
from ..architecture import Architecture
from ..architecture import design_space as _design_space
from ..conditions import Conditions
from ..faults import FIBLOCK_VERSION
from ..errors import InvalidArchitecture
from ..profiles import DEFAULT_PROFILE, get_profile
from ..result import RESULT_SCHEMA
from ..version import __version__

OBSERVATION_SCHEMA = "dependbench-dse-observation-2"


def design_space(profile: str = DEFAULT_PROFILE, ranges: Optional[Mapping[str, Sequence[float]]] = None) -> Dict[str, Any]:
    """The decisions that can be varied, as JSON-compatible data (see :func:`dependbench.design_space`)."""
    return _design_space(profile, ranges)


class DesignEncoding:
    """The free decisions of the design space as a list a search library can be told about, and as a vector.

    Most optimisation and search libraries want one of two things: a declaration of each variable (its name, and
    either its options or its range), or a point in a box. This class gives both for the decisions that are free
    (categorical decisions with more than one option, numerical decisions that have a range; decisions in ``fixed``
    are pinned), and checks a candidate against the constraints of the design space *before* anything is executed.

        enc = DesignEncoding(fixed={"methane_interlock": "local"})
        enc.variables            # [{"name": "comm_topology", "kind": "categorical", "options": [...]}, {"name": "water_high_m", "kind": "numerical", "low": 1.5, "high": 2.6, "unit": "m"}, ...]
        decisions = enc.decode(x)             # x in the unit cube [0, 1]^n  ->  {"comm_topology": "shared", ...}
        problems = enc.violations(decisions)  # [] or the reasons the combination is not a valid architecture
        x = enc.encode(decisions)

    A categorical decision with ``m`` options occupies one coordinate, cut into ``m`` equal intervals; a numerical one
    is scaled linearly over its range. It defines no objective and no search method."""

    def __init__(self, fixed: Optional[Mapping[str, Any]] = None, ranges: Optional[Mapping[str, Sequence[float]]] = None,
                 profile: str = DEFAULT_PROFILE):
        self.profile, self.fixed = profile, dict(fixed or {})
        self.space = _design_space(profile, ranges)
        Architecture.from_dict(self.fixed)                         # the pinned decisions must be valid on their own
        self.variables: List[Dict[str, Any]] = []
        for d in self.space["decisions"]:
            if d["name"] in self.fixed:
                continue
            if d["kind"] == "categorical" and len(d["options"]) > 1:
                self.variables.append({"name": d["name"], "kind": "categorical", "options": list(d["options"]), "default": d["default"],
                                       "applicable_when": d["applicable_when"]})
            elif d["kind"] == "numerical" and d["range"] is not None:
                self.variables.append({"name": d["name"], "kind": "numerical", "low": float(d["range"][0]), "high": float(d["range"][1]),
                                       "unit": d["unit"], "default": d["default"], "applicable_when": d["applicable_when"]})
        self.names = [v["name"] for v in self.variables]
        self.constraints = list(self.space["constraints"])

    def __len__(self) -> int:
        return len(self.variables)

    def decode(self, x: Sequence[float]) -> Dict[str, Any]:
        """Decisions for a point of the unit cube (coordinates are confined to [0, 1]); includes the pinned decisions."""
        if len(x) != len(self.variables):
            raise InvalidArchitecture(f"expected {len(self.variables)} coordinates ({self.names}), got {len(x)}")
        out = dict(self.fixed)
        for v, xi in zip(self.variables, x):
            u = min(1.0, max(0.0, float(xi)))
            if v["kind"] == "categorical":
                out[v["name"]] = v["options"][min(len(v["options"]) - 1, int(u * len(v["options"])))]
            else:
                out[v["name"]] = v["low"] + u * (v["high"] - v["low"])
        return out

    def encode(self, decisions: Union[Mapping[str, Any], Architecture]) -> List[float]:
        """The point of the unit cube that stands for these decisions (the centre of a categorical option's interval)."""
        choices = decisions.choices() if isinstance(decisions, Architecture) else dict(decisions)
        x: List[float] = []
        for v in self.variables:
            value = choices.get(v["name"], v["default"])
            if v["kind"] == "categorical":
                if value not in v["options"]:
                    raise InvalidArchitecture(f"{v['name']}={value!r} is not one of {v['options']}")
                x.append((v["options"].index(value) + 0.5) / len(v["options"]))
            else:
                if not v["low"] <= float(value) <= v["high"]:
                    raise InvalidArchitecture(f"{v['name']}={value!r} is outside its range [{v['low']:g}, {v['high']:g}]")
                x.append((float(value) - v["low"]) / (v["high"] - v["low"]))
        return x

    def applicable(self, name: str, decisions: Mapping[str, Any]) -> bool:
        """Whether the decision ``name`` has any effect given the other ``decisions`` (e.g. the interlock's settings
        matter only with ``methane_interlock="local"``). A search method may leave inapplicable decisions out."""
        by_name = {v["name"]: v for v in self.variables}
        when = by_name[name]["applicable_when"] if name in by_name else None
        merged = dict(self.fixed, **dict(decisions))
        return when is None or all(merged.get(k, Architecture().choices().get(k)) == v for k, v in when.items())

    def violations(self, decisions: Mapping[str, Any]) -> List[str]:
        """Why these decisions are not a valid architecture (an empty list if they are). Nothing is executed."""
        try:
            Architecture.from_dict(dict(self.fixed, **dict(decisions))).component_values(get_profile(self.profile))
        except InvalidArchitecture as e:
            return [str(e)]
        return []

    def is_valid(self, decisions: Mapping[str, Any]) -> bool:
        return not self.violations(decisions)

    def sample(self, rng) -> Dict[str, Any]:
        """Valid decisions drawn uniformly from the free variables with ``rng`` (a ``numpy.random.Generator``);
        combinations that violate a constraint are drawn again."""
        for _ in range(10000):
            d = self.decode(rng.random(len(self.variables)))
            if self.is_valid(d):
                return d
        raise InvalidArchitecture("no valid combination found in 10,000 draws; check the pinned decisions and ranges")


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
    schema: str = OBSERVATION_SCHEMA
    results: List[Any] = field(default_factory=list, repr=False)       # the Result objects, not serialised

    def to_dict(self) -> Dict[str, Any]:
        return {"schema": self.schema, "design": self.design, "conditions": self.conditions, "seeds": list(self.seeds),
                "runs": self.runs, "metric_units": self.metric_units, "graph": self.graph,
                "fault_provenance": self.fault_provenance, "versions": self.versions, "cost": self.cost}


def evaluate(decisions: Optional[Mapping[str, Any]] = None, conditions=None, seeds: Sequence[int] = (0,), faults=None,
             record="minimal", workers: int = 1) -> Observation:
    """Evaluate one architecture on the given seeds.

    ``decisions``     mapping of architecture choices (anything left out keeps its default); validated.
    ``conditions``    mapping of condition settings or a :class:`dependbench.Conditions`.
    ``faults``        ``None``, FIBlock objects (a ``Campaign`` or ``{point: FaultInjector}``), or the plain-data
                      specification produced by ``Campaign.spec()``.
    ``record``        ``"minimal"``, ``"all"`` or a list of signal names; the :class:`dependbench.Result` objects, with
                      their signals, are in ``Observation.results`` for the caller's own evaluation.
    ``workers``       processes used; the observation is the same for any value.
    """
    arch = Architecture.from_dict(dict(decisions or {}))
    cond = conditions if isinstance(conditions, Conditions) else Conditions.from_dict(dict(conditions or {}))
    t0 = time.perf_counter()
    results = api.simulate_many(arch, seeds, cond, faults, workers, record)
    elapsed = time.perf_counter() - t0
    runs = []
    for r in results:
        run = {"seed": r.provenance["seed"], "run_id": r.run_id, "result_digest": r.digest(), "metrics": dict(r.metrics),
               "exogenous_scenario_id": r.provenance["exogenous_scenario_id"],
               "source_event_digest": r.provenance["source_event_digest"], "faults": r.faults.summary(),
               "fault_seed": r.provenance["fault_seed"]}
        runs.append(run)
    first = results[0] if results else None
    prof = cond.model_profile
    return Observation(
        design={"architecture_id": arch.architecture_id, "structure_id": arch.structure_id, "choices": arch.choices()},
        conditions=cond.to_dict(), seeds=[int(s) for s in seeds], runs=runs,
        metric_units=dict(first.metric_units) if first is not None else {}, graph=api.graph(arch, cond.profile),
        fault_provenance=None if first is None or first.faults.campaign_spec is None else
        {"campaign_spec": first.faults.campaign_spec, "configured": list(first.faults.configured), "fiblock_version": FIBLOCK_VERSION},
        versions={"dependbench": __version__, "fiblock": FIBLOCK_VERSION, "result_schema": RESULT_SCHEMA,
                  "model_profile": {"id": prof.id, "version": prof.version, "provenance_status": prof.provenance_status}},
        cost={"executions": len(results), "wall_time_s": elapsed}, results=list(results))
