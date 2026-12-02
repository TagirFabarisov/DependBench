"""Comparing two executions, typically the nominal and the faulty execution of a matched pair.

Four different kinds of information are reported, and kept apart, because they answer different questions:

1. **Fault activation** — when FIBlock reported an injector active (``Comparison.faults[...]["intervals"]``).
2. **Direct modification** — when an active injector actually changed, suppressed or delayed a value at its
   injection point (``first_modified_s``, ``modified_count``, ``modification_times``). A fault can be active
   without modifying anything.
3. **Observed behavioural divergence** — where and when the recorded behaviour of the two executions differs
   (``Comparison.signals``, ``Comparison.by_node()``). This is an observation about two traces. In a matched pair
   the environment and all noise are identical, so the fault is the only thing that was changed; even so, a
   divergence at a component says that its behaviour differs, not by which path the difference arrived.
4. **Structural connectivity** — which components can be reached from the injection point along the directed
   connections of the architecture (``Comparison.structure()``). This is what is *possible* by structure; it says
   nothing about what happened.

Nothing here is a causal attribution, a dependability measure or a verdict. Combining the four into an error-propagation
analysis, by whatever method, is left to the user.

Time alignment and tolerances
-----------------------------
Per-step signals of two executions with the same conditions share their time grid and are compared sample by
sample. A numerical sample differs when ``|a - b| > abs_tol + rel_tol * max(|a|, |b|)``; Boolean and text samples
differ when they are not equal; two NaN are equal. The default tolerances are zero (exact comparison), which is
meaningful for matched pairs because they are reproducible to the last bit.

Event-sampled signals (readings, delivered messages, decisions) have irregular instants that differ between
executions, so they are compared in two separate ways:

``samples``  by their own instants: instants present in only one execution (an observation that is *missing* or
             *additional* in the second execution) and instants present in both whose values differ;
``held``     on the per-step grid, as the value last recorded at or before each grid time: what the component was
             holding. Together with it the comparison reports where the *age* of the held value differs although
             the value does not (the same value, but *staler* in one execution) and where one execution holds a
             value and the other none.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .api import graph as _graph
from .api import injection_points as _points
from .architecture import Architecture
from .errors import InvalidConditions
from .export import align_signal, step_grid
from .result import Result

Interval = Tuple[float, float]


def _intervals(times: np.ndarray, mask: np.ndarray) -> List[Interval]:
    """Maximal runs of consecutive True samples as (first time, last time)."""
    if not mask.any():
        return []
    idx = np.flatnonzero(mask)
    breaks = np.flatnonzero(np.diff(idx) > 1)
    starts = np.concatenate(([idx[0]], idx[breaks + 1]))
    ends = np.concatenate((idx[breaks], [idx[-1]]))
    return [(float(times[a]), float(times[b])) for a, b in zip(starts, ends)]


def _differs(a: np.ndarray, b: np.ndarray, abs_tol: float, rel_tol: float) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    if a.dtype.kind in "fiu" and b.dtype.kind in "fiu":
        a = a.astype(float)
        b = b.astype(float)
        both_nan = np.isnan(a) & np.isnan(b)
        with np.errstate(invalid="ignore"):
            d = np.abs(a - b)
            mask = d > (abs_tol + rel_tol * np.maximum(np.abs(a), np.abs(b)))
        mask = np.where(np.isnan(d), ~both_nan, mask)
        return mask, np.where(np.isnan(d), 0.0, d)
    return np.asarray(a != b), None


@dataclass(frozen=True)
class SignalDifference:
    """How one signal differs between execution ``a`` (reference) and execution ``b``.

    ``differs``            any difference of the kinds below.
    ``first_time_s``       the earliest time at which any of them is observed (``None`` if none).
    ``intervals``          per-step signals: runs of consecutive differing samples as (first, last) times;
                           event-sampled signals: the same for the *held* values on the per-step grid.
    ``n_different``        number of differing samples (per-step grid).
    ``max_abs_difference`` largest absolute difference of a numerical signal (``None`` for Boolean and text).
    Event-sampled signals only:
    ``missing_in_b``       instants at which ``a`` has a sample and ``b`` has none (within ``time_tol_s``);
    ``additional_in_b``    instants at which ``b`` has a sample and ``a`` has none;
    ``changed_samples``    instants present in both whose values differ;
    ``staler_intervals``   runs where the held values agree but their ages differ (same value, older in one);
    ``presence_intervals`` runs where one execution holds a value and the other holds none.
    """
    name: str
    node: str
    unit: Optional[str]
    sampling: str
    nature: str
    differs: bool
    first_time_s: Optional[float]
    last_time_s: Optional[float]
    intervals: Tuple[Interval, ...]
    n_different: int
    max_abs_difference: Optional[float]
    missing_in_b: Tuple[float, ...] = ()
    additional_in_b: Tuple[float, ...] = ()
    changed_samples: Tuple[float, ...] = ()
    staler_intervals: Tuple[Interval, ...] = ()
    presence_intervals: Tuple[Interval, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        d = dict(self.__dict__)
        for k in ("intervals", "staler_intervals", "presence_intervals"):
            d[k] = [list(i) for i in d[k]]
        for k in ("missing_in_b", "additional_in_b", "changed_samples"):
            d[k] = list(d[k])
        return d


@dataclass
class Comparison:
    """The outcome of :func:`compare`. See the module description for what each part does and does not mean."""
    a_run_id: str
    b_run_id: str
    matched: Dict[str, bool]
    settings: Dict[str, Any]
    signals: Dict[str, SignalDifference]
    not_compared: Dict[str, str]
    metrics: Dict[str, Dict[str, Any]]
    faults: Dict[str, Dict[str, Any]]
    graph: Dict[str, Any] = field(repr=False, default_factory=dict)

    # ------------------------------------------------------------ observed divergence
    def diverging(self) -> List[SignalDifference]:
        """The signals that differ, ordered by the time at which the difference is first observed."""
        return sorted((s for s in self.signals.values() if s.differs), key=lambda s: (s.first_time_s, s.name))

    def identical(self) -> List[str]:
        return sorted(s.name for s in self.signals.values() if not s.differs)

    def by_node(self) -> Dict[str, Dict[str, Any]]:
        """Observed divergence grouped by node of the structure graph: for each node with at least one differing
        signal, the earliest time and the differing signals. Nodes are ordered by that time. A node missing here
        showed no difference *in the signals that were recorded and compared*."""
        out: Dict[str, Dict[str, Any]] = {}
        for s in self.diverging():
            entry = out.setdefault(s.node, {"first_time_s": s.first_time_s, "signals": []})
            entry["first_time_s"] = min(entry["first_time_s"], s.first_time_s)
            entry["signals"].append(s.name)
        return dict(sorted(out.items(), key=lambda kv: (kv[1]["first_time_s"], kv[0])))

    # --------------------------------------------------------- structural connectivity
    def structure(self, fault: Optional[str] = None) -> Dict[str, Any]:
        """Structural connectivity from a fault's injection point, next to what was observed.

        For the injector ``fault`` (default: the only one, or the first): the point, the nodes it lies between,
        and for every node of the architecture the number of connections on the shortest directed path from the
        point's source node (0 = that node itself; ``None`` = not reachable), whether it was reached by the fault's tag
        (``tag_first_time_s``), and the time of its first observed divergence (``divergence_first_time_s``).
        Reachability is a property of the wiring: a reachable node need not have been affected, and an observed
        divergence at a reachable node is not proof that the difference travelled along that path."""
        if not self.faults:
            raise InvalidConditions("execution b has no configured fault; structural connectivity is reported from an injection point")
        name = fault if fault is not None else next(iter(self.faults))
        if name not in self.faults:
            raise InvalidConditions(f"no injector named {name!r} in execution b; known: {sorted(self.faults)}")
        f = self.faults[name]
        nodes = [n["id"] for n in self.graph["nodes"]]
        succ: Dict[str, List[str]] = {n: [] for n in nodes}
        for e in self.graph["edges"]:
            succ[e["source_id"]].append(e["target_id"])
        start = f["source_node"] if f["source_node"] in succ else f["destination_node"]
        dist: Dict[str, int] = {start: 0} if start in succ else {}
        queue = deque(dist)
        while queue:
            u = queue.popleft()
            for w in succ[u]:
                if w not in dist:
                    dist[w] = dist[u] + 1
                    queue.append(w)
        observed = self.by_node()
        rows = [{"node": n, "connections_from_point": dist.get(n), "reachable": n in dist,
                 "tag_first_time_s": f["tag_reached_nodes"].get(n),
                 "divergence_first_time_s": observed.get(n, {}).get("first_time_s"),
                 "diverging_signals": observed.get(n, {}).get("signals", [])} for n in nodes]
        rows.sort(key=lambda r: (r["connections_from_point"] is None, r["connections_from_point"] or 0, r["node"]))
        return {"fault": name, "point": f["point"], "source_node": f["source_node"], "destination_node": f["destination_node"],
                "start_node": start, "nodes": rows,
                "note": "reachability is structural possibility; divergence is an observation; neither is a proof of cause"}

    # ------------------------------------------------------------------------ timeline
    def timeline(self) -> List[Dict[str, Any]]:
        """Fault activations, first direct modifications and first observed divergences in order of time, each
        labelled with its kind (``"activation"``, ``"deactivation"``, ``"modification"``, ``"divergence"``)."""
        items: List[Dict[str, Any]] = []
        for name, f in self.faults.items():
            for a, b in f["intervals"]:
                items.append({"time_s": a, "kind": "activation", "fault": name, "node": f["destination_node"], "point": f["point"]})
                if b is not None:
                    items.append({"time_s": b, "kind": "deactivation", "fault": name, "node": f["destination_node"], "point": f["point"]})
            if f["first_modified_s"] is not None:
                items.append({"time_s": f["first_modified_s"], "kind": "modification", "fault": name, "node": f["destination_node"],
                              "point": f["point"]})
        for s in self.diverging():
            items.append({"time_s": s.first_time_s, "kind": "divergence", "signal": s.name, "node": s.node})
        order = {"activation": 0, "modification": 1, "divergence": 2, "deactivation": 3}
        return sorted(items, key=lambda i: (i["time_s"], order[i["kind"]], i.get("signal") or i.get("fault") or ""))

    def to_dict(self) -> Dict[str, Any]:
        return {"a_run_id": self.a_run_id, "b_run_id": self.b_run_id, "matched": dict(self.matched), "settings": dict(self.settings),
                "signals": {k: v.to_dict() for k, v in self.signals.items()}, "not_compared": dict(self.not_compared),
                "metrics": self.metrics, "faults": self.faults, "by_node": self.by_node(), "timeline": self.timeline()}

    def __repr__(self):
        n = sum(s.differs for s in self.signals.values())
        return (f"Comparison({self.a_run_id} vs {self.b_run_id}: {n} of {len(self.signals)} compared signals differ; "
                f"matched environment: {self.matched['environment']})")


def _event_times(ta: np.ndarray, tb: np.ndarray, tol: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Match the sample instants of two event-sampled signals: (only in a, only in b, index in a, index in b of common)."""
    if len(ta) == 0 or len(tb) == 0:
        return ta, tb, np.zeros(0, dtype=int), np.zeros(0, dtype=int)
    j = np.clip(np.searchsorted(tb, ta), 0, len(tb) - 1)
    j0 = np.clip(j - 1, 0, len(tb) - 1)
    best = np.where(np.abs(tb[j0] - ta) <= np.abs(tb[j] - ta), j0, j)
    hit = np.abs(tb[best] - ta) <= tol
    used = np.zeros(len(tb), dtype=bool)
    used[best[hit]] = True
    return ta[~hit], tb[~used], np.flatnonzero(hit), best[hit]


def compare(a: Result, b: Result, signals: Optional[Sequence[str]] = None, abs_tol: float = 0.0, rel_tol: float = 0.0,
            tolerances: Optional[Mapping[str, Tuple[float, float]]] = None, time_tol_s: float = 1e-9) -> Comparison:
    """Compare execution ``b`` with the reference execution ``a``.

    ``a``, ``b``     two results, normally ``dbench.simulate_pair(...)`` run with ``record="all"`` (or with the signals
                     of interest); only signals recorded in both are compared, the others are listed in
                     ``not_compared`` with the reason.
    ``signals``      restrict the comparison to these signals.
    ``abs_tol``, ``rel_tol``  tolerances for numerical samples (default 0: exact); ``tolerances`` gives
                     ``(abs_tol, rel_tol)`` for individual signals.
    ``time_tol_s``   two samples of an event-sampled signal are the same instant when their times differ by no
                     more than this.

    Both executions must have the same horizon and physics step. Whether they also share architecture,
    conditions, seed and environment is reported in ``Comparison.matched`` and is not required: two different
    architectures in the same environment can be compared as well, and then every difference between them, not a
    fault, is what the divergence reflects."""
    if not isinstance(a, Result) or not isinstance(b, Result):
        raise InvalidConditions("compare needs two dependbench.Result objects")
    if a.times["n_steps"] != b.times["n_steps"] or a.times["physics_dt_s"] != b.times["physics_dt_s"]:
        raise InvalidConditions("the two executions have different horizons or physics steps and cannot be compared sample by sample")
    grid = step_grid(a)
    pa, pb = a.provenance, b.provenance
    matched = {"architecture": pa["architecture_id"] == pb["architecture_id"],
               "conditions": pa["conditions_digest"] == pb["conditions_digest"], "seed": pa["seed"] == pb["seed"],
               "environment": pa["exogenous_scenario_id"] == pb["exogenous_scenario_id"] and pa["source_event_digest"] == pb["source_event_digest"],
               "controller": (pa.get("controller") or {}) == (pb.get("controller") or {})}
    tolerances = dict(tolerances or {})
    wanted = list(signals) if signals is not None else sorted(set(a.registry) | set(b.registry))
    rec_a, rec_b = set(a.recorded()), set(b.recorded())
    out: Dict[str, SignalDifference] = {}
    skipped: Dict[str, str] = {}
    for name in wanted:
        if name not in a.registry or name not in b.registry:
            skipped[name] = "exists in only one of the two architectures"
            continue
        if name not in rec_a or name not in rec_b:
            skipped[name] = "not recorded in " + ("either execution" if name not in rec_a and name not in rec_b else
                                                  "execution a" if name not in rec_a else "execution b")
            continue
        info = a.registry[name]
        at, rt = tolerances.get(name, (abs_tol, rel_tol))
        ta, va = a.signal(name)
        tb, vb = b.signal(name)
        missing = additional = changed = np.zeros(0)
        staler: List[Interval] = []
        presence: List[Interval] = []
        if info.sampling == "event":
            only_a, only_b, ia, ib = _event_times(ta, tb, time_tol_s)
            mask_c, _ = _differs(va[ia], vb[ib], at, rt) if len(ia) else (np.zeros(0, dtype=bool), None)
            missing, additional, changed = only_a, only_b, ta[ia][mask_c] if len(ia) else np.zeros(0)
            ha = align_signal(a, name, grid, numeric=info.dtype != "str")
            hb = align_signal(b, name, grid, numeric=info.dtype != "str")
            both = ha["has_value"] & hb["has_value"]
            mask, diff = _differs(ha["value"], hb["value"], at, rt)
            mask = mask & both
            presence_mask = ha["has_value"] != hb["has_value"]
            with np.errstate(invalid="ignore"):
                staler_mask = both & ~mask & (np.abs(ha["age_s"] - hb["age_s"]) > time_tol_s)
            staler, presence = _intervals(grid, staler_mask), _intervals(grid, presence_mask)
            first_candidates = [x[0] for x in (missing, additional, changed) if len(x)]
            if mask.any():
                first_candidates.append(grid[np.flatnonzero(mask)[0]])
            if presence:
                first_candidates.append(presence[0][0])
            if staler:
                first_candidates.append(staler[0][0])
            last_candidates = [x[-1] for x in (missing, additional, changed) if len(x)]
            if mask.any():
                last_candidates.append(grid[np.flatnonzero(mask)[-1]])
        else:
            mask, diff = _differs(va, vb, at, rt)
            first_candidates = [grid[np.flatnonzero(mask)[0]]] if mask.any() else []
            last_candidates = [grid[np.flatnonzero(mask)[-1]]] if mask.any() else []
        differs = bool(first_candidates)
        out[name] = SignalDifference(
            name=name, node=info.source, unit=info.unit, sampling=info.sampling, nature=info.nature, differs=differs,
            first_time_s=float(min(first_candidates)) if differs else None,
            last_time_s=float(max(last_candidates)) if last_candidates else None,
            intervals=tuple(_intervals(grid, mask)), n_different=int(mask.sum()),
            max_abs_difference=None if diff is None or info.dtype != "float" or not mask.any() else float(diff[mask].max()),
            missing_in_b=tuple(float(x) for x in missing), additional_in_b=tuple(float(x) for x in additional),
            changed_samples=tuple(float(x) for x in changed), staler_intervals=tuple(staler), presence_intervals=tuple(presence))
    metrics = {}
    for k in sorted(set(a.metrics) | set(b.metrics)):
        x, y = a.metrics.get(k), b.metrics.get(k)
        numeric = isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool)
        metrics[k] = {"a": x, "b": y, "difference": (y - x) if numeric else None, "unit": a.metric_units.get(k, b.metric_units.get(k))}
    arch_b = Architecture.from_dict(dict(b.architecture["choices"]))
    g = _graph(arch_b, b.provenance["model_profile"]["id"])
    catalogue = {p.id: p for p in _points(arch_b, b.provenance["model_profile"]["id"])}
    faults: Dict[str, Dict[str, Any]] = {}
    for act in b.faults.activations:
        info = catalogue.get(act.point)
        faults[act.name] = {"point": act.point, "fault_type": act.fault_type,
                            "source_node": info.source if info else None, "destination_node": info.destination if info else None,
                            "scheduled_s": act.scheduled_s, "activated": act.activated, "intervals": [list(i) for i in act.intervals],
                            "first_modified_s": act.first_modified_s, "last_modified_s": act.last_modified_s,
                            "modified_count": act.modified_count, "modification_times": b.faults.effect_times(act.name).tolist(),
                            "tag_reached_nodes": b.faults.affected_nodes(act.name)}
    return Comparison(a.run_id, b.run_id, matched, {"abs_tol": abs_tol, "rel_tol": rel_tol, "tolerances": tolerances, "time_tol_s": time_tol_s},
                      out, skipped, metrics, faults, g)
