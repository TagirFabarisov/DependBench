"""Sweeps: many executions over architectures, operating conditions, fault scenarios and seeds, in one call.

    sweep = dbench.run_sweep(architectures=dbench.architecture_grid(pump=["standard", "large"], methane_interlock=["none", "local"]),
                         conditions={"nominal": {}, "gassy": {"scenario": "high_methane"}},
                         faults={"none": None, "readings lost": {...}},
                         seeds=range(1, 9), pairs=True, workers=8)
    rows = sweep.table()                 # one row per execution: labels, identity, architecture, metrics
    nominal, faulty = sweep.pairs()[0]   # matched executions on the same environment

Every execution goes through the ordinary :func:`dependbench.simulate` path; a sweep adds only the enumeration of the
cases, the worker processes, optional storage on disk and the bookkeeping that lets an interrupted sweep continue.
Nothing is evaluated: a sweep returns what happened in each execution.
"""
from __future__ import annotations

import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from . import api
from .architecture import Architecture
from .conditions import Conditions
from .core import fault_seed as _derive_fault_seed
from .errors import InvalidArchitecture, InvalidConditions, DependBenchError, SimulationError
from .export import run_row
from .faults import prepare_campaign
from .result import Result

Labelled = Union[None, Sequence[Any], Mapping[str, Any]]


# -------------------------------------------------------------------------------------------- helpers
def architecture_grid(base: Union[None, Architecture, Mapping[str, Any]] = None, skip_invalid: bool = True,
                      **options: Sequence[Any]) -> Dict[str, Architecture]:
    """Every combination of the given values of architecture decisions, on top of ``base``.

        dbench.architecture_grid(pump=["standard", "large"], methane_stale_policy=["hold_last", "fail_safe_on_timeout"])

    Returns ``{label: Architecture}`` with labels such as ``"pump=large, methane_stale_policy=hold_last"``. A
    combination that violates a constraint of the design space is left out (``skip_invalid=True``) or raises."""
    base = api._architecture(base)
    names = list(options)
    out: Dict[str, Architecture] = {}
    for values in itertools.product(*(list(options[n]) for n in names)):
        try:
            arch = base.replace(**dict(zip(names, values)))
        except InvalidArchitecture:
            if skip_invalid:
                continue
            raise
        out[", ".join(f"{n}={v}" for n, v in zip(names, values)) or "default"] = arch
    return out


def _labelled(items: Labelled, prefix: str, convert: Callable[[Any], Any], default) -> List[Tuple[str, Any]]:
    if items is None:
        return [(prefix + "0" if prefix != "f" else "none", default)]
    if isinstance(items, Mapping) and not (prefix == "c" and _looks_like_conditions(items)) and not (prefix == "a" and _looks_like_architecture(items)):
        return [(str(k), convert(v)) for k, v in items.items()]
    if isinstance(items, (Architecture, Conditions)) or isinstance(items, Mapping):
        return [(prefix + "0", convert(items))]
    return [(f"{prefix}{i}", convert(v)) for i, v in enumerate(items)]


def _looks_like_conditions(m: Mapping) -> bool:
    return bool(m) and all(k in Conditions.__dataclass_fields__ for k in m)


def _looks_like_architecture(m: Mapping) -> bool:
    return bool(m) and all(k in Architecture.__dataclass_fields__ for k in m)


def _fault_scenarios(faults) -> List[Tuple[str, Any]]:
    """Fault scenarios with labels. A mapping whose values are scenarios (``None``, campaigns, point mappings,
    plain-data specifications) is ``{label: scenario}``; a list is numbered ``f0, f1, ...``; a single scenario is
    labelled ``f0``; ``None`` means one scenario without faults, labelled ``none``."""
    from fiblock import Campaign, FaultInjector
    from .faults import is_campaign_spec
    if faults is None:
        return [("none", None)]
    if isinstance(faults, Campaign) or is_campaign_spec(faults):
        return [("f0", faults)]
    if isinstance(faults, Mapping):
        values = list(faults.values())
        single = bool(values) and all(isinstance(v, FaultInjector) or (isinstance(v, (list, tuple)) and v and all(isinstance(x, FaultInjector) for x in v))
                                      for v in values)
        return [("f0", faults)] if single else [(str(k), v) for k, v in faults.items()]
    return [(f"f{i}", v) for i, v in enumerate(faults)]


@dataclass(frozen=True)
class Case:
    """One execution of a sweep: its labels, what was run, and where its result is."""
    index: int
    architecture: str
    conditions: str
    faults: str
    seed: int
    role: Optional[str]                  # None, or "nominal" / "faulty" in a sweep of matched pairs
    case_id: str
    status: str = "done"                 # "done" or "failed"
    error: Optional[str] = None
    path: Optional[str] = None
    row: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)

    def labels(self) -> Dict[str, Any]:
        return {"case": self.index, "architecture_label": self.architecture, "conditions_label": self.conditions,
                "faults_label": self.faults, "seed": self.seed, "pair_role": self.role}


class Sweep:
    """The outcome of :func:`run_sweep`: the cases, their results (in memory, or on disk when ``out`` was given) and
    tables over them."""

    def __init__(self, cases: List[Case], results: Optional[List[Optional[Result]]], out: Optional[Path], settings: Dict[str, Any]):
        self.cases, self._results, self.out, self.settings = cases, results, out, settings

    def __len__(self) -> int:
        return len(self.cases)

    def result(self, i: int) -> Result:
        """The result of case ``i`` (loaded from disk if the sweep was stored there)."""
        case = self.cases[i]
        if case.status != "done":
            raise SimulationError(f"case {i} failed: {case.error}", seed=case.seed)
        if self._results is not None and self._results[i] is not None:
            return self._results[i]
        if case.path is None:
            raise DependBenchError("this sweep kept only summaries (keep='summaries' without out=...); the full results were not stored")
        return Result.load(case.path)

    @property
    def results(self) -> List[Result]:
        """All results of the cases that completed, in case order."""
        return [self.result(c.index) for c in self.cases if c.status == "done"]

    def table(self) -> List[Dict[str, Any]]:
        """One row per case: the sweep's labels, the identity of the execution, its architecture and its metrics.
        Failed cases have a row with ``status`` and ``error`` only."""
        return [dict(c.labels(), status=c.status, error=c.error, **dict(c.row)) for c in self.cases]

    def select(self, **labels) -> List[int]:
        """Indices of the cases whose labels equal the given ones, e.g. ``select(faults="readings lost", role="faulty")``."""
        return [c.index for c in self.cases if all(getattr(c, k) == v for k, v in labels.items())]

    def pairs(self) -> List[Tuple[Result, Result]]:
        """``(nominal, faulty)`` results of a sweep run with ``pairs=True``, in case order."""
        nominal = {(c.architecture, c.conditions, c.faults, c.seed): c.index for c in self.cases if c.role == "nominal"}
        out = []
        for c in self.cases:
            if c.role == "faulty" and c.status == "done":
                j = nominal.get((c.architecture, c.conditions, c.faults, c.seed))
                if j is not None and self.cases[j].status == "done":
                    out.append((self.result(j), self.result(c.index)))
        return out

    def failed(self) -> List[Case]:
        return [c for c in self.cases if c.status != "done"]

    def __repr__(self):
        return f"Sweep({len(self.cases)} executions, {len(self.failed())} failed{', stored in ' + str(self.out) if self.out else ''})"


# ------------------------------------------------------------------------------------------ execution
def _run_case(job):
    """One case, or one matched pair, in the calling or a worker process. Returns a list of (role, payload) where the
    payload is a Result, or a summary (row, path) when results are stored or not kept."""
    arch, cond, faults, seed, record, controller, pair, out_dirs, keep, compute, compute_pair = job
    try:
        if pair:
            results = dict(zip(("nominal", "faulty"), api.simulate_pair(arch, faults, cond, seed, record, controller=controller)))
        else:
            results = {None: api.simulate(arch, cond, faults, seed, record, controller=controller)}
    except DependBenchError as e:
        return [(role, ("failed", f"{type(e).__name__}: {e}")) for role in (("nominal", "faulty") if pair else (None,))]
    done = []
    extra_pair = {}
    try:
        computed = {role: _checked(compute(r), "compute") for role, r in results.items()} if compute is not None else {}
        if pair and compute_pair is not None:
            extra_pair = _checked(compute_pair(results["nominal"], results["faulty"]), "compute_pair")
    except DependBenchError as e:
        return [(role, ("failed", f"{type(e).__name__}: {e}")) for role in results]
    except Exception as e:                  # an error inside the user's function: report it with its origin
        return [(role, ("failed", f"the function given as compute / compute_pair failed: {type(e).__name__}: {e}")) for role in results]
    for role, r in results.items():
        path = None
        if out_dirs is not None:
            path = str(r.save(out_dirs[role]))
        row = run_row(r)
        row.update(computed.get(role, {}))
        if role == "faulty":
            row.update(extra_pair)
        done.append((role, ("done", r if (keep == "results" and out_dirs is None) else None, row, path)))
    return done


def _checked(values, name: str) -> Dict[str, Any]:
    if not isinstance(values, Mapping) or not all(isinstance(k, str) for k in values):
        raise InvalidConditions(f"{name} must return a mapping from column names to values, got {type(values).__name__}")
    return dict(values)


def run_sweep(architectures: Labelled = None, conditions: Labelled = None, faults=None, seeds: Iterable[int] = (0,),
              record="minimal", workers: int = 1, pairs: bool = False, out=None, keep: str = "results", controller=None,
              on_error: str = "raise", progress: Optional[Callable[[int, int], None]] = None,
              compute: Optional[Callable[[Result], Mapping[str, Any]]] = None,
              compute_pair: Optional[Callable[[Result, Result], Mapping[str, Any]]] = None) -> Sweep:
    """Run every combination of the given architectures, conditions, fault scenarios and seeds.

    ``architectures``  a list of :class:`Architecture` (or mappings of choices), or ``{label: architecture}``, e.g.
                       from :func:`architecture_grid`; default: the default architecture.
    ``conditions``     a list of :class:`Conditions` (or mappings of settings), or ``{label: conditions}``; default:
                       the nominal conditions.
    ``faults``         fault scenarios: ``{label: scenario}`` or a list, where a scenario is anything
                       :func:`dependbench.simulate` accepts as ``faults`` (``None`` for no fault); default: no fault.
    ``seeds``          the seeds; each seed fixes the environment, so the same seed gives the same environment to
                       every architecture and fault scenario under the same conditions.
    ``pairs``          for every case with a fault scenario, also run the fault-free execution on the *same*
                       environment (:func:`dependbench.simulate_pair`); cases are then labelled ``nominal`` / ``faulty``.
    ``record``         as in :func:`dependbench.simulate`.
    ``workers``        number of processes; the results do not depend on it. With more than one, call from under
                       ``if __name__ == "__main__":`` in a script.
    ``out``            a folder: each result is saved in its own sub-folder and an index is written
                       (``index.jsonl``); running the same sweep again with the same folder runs only the cases that
                       are not yet there. Results are then read from disk on demand, not kept in memory.
    ``keep``           ``"results"`` (default) keeps the results in memory when ``out`` is not given; ``"summaries"``
                       keeps only the table row of each execution (for sweeps too large for memory).
    ``controller``     as in :func:`dependbench.simulate`.
    ``on_error``       ``"raise"`` (default) stops at the first execution that fails; ``"record"`` marks the case as
                       failed and continues.
    ``progress``       an optional function called as ``progress(done, total)`` after each finished job.
    ``compute``        a function of your own, ``compute(result) -> {column: value}``, applied to every execution *where
                       it runs* (in the worker process when ``workers > 1``); what it returns becomes columns of the
                       table. This is how quantities you define on the signals (for example the robustness of a
                       temporal-logic requirement) are evaluated in parallel and without sending the signals back.
                       Record the signals it needs (``record=[...]``). For worker processes define it at the top level
                       of a module.
    ``compute_pair``   the same for matched pairs: ``compute_pair(nominal, faulty) -> {column: value}``, stored in the
                       row of the faulty execution (for example quantities taken from ``dependbench.compare``).

    With ``out``, the values computed are stored with each row; a case that is reused from disk keeps the values it was
    stored with, so use a new folder if you change what ``compute`` returns.
    """
    if keep not in ("results", "summaries"):
        raise InvalidConditions("keep must be 'results' or 'summaries'")
    if on_error not in ("raise", "record"):
        raise InvalidConditions("on_error must be 'raise' or 'record'")
    archs = _labelled(architectures, "a", api._architecture, Architecture())
    conds = _labelled(conditions, "c", api._conditions, Conditions())
    scenarios = _fault_scenarios(faults)
    seeds = [api._seed(s) for s in seeds]
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise InvalidConditions(f"workers must be a positive integer, got {workers!r}")
    out = None if out is None else Path(out)
    index_path = None if out is None else out / "index.jsonl"
    known: Dict[str, Dict[str, Any]] = {}
    if index_path is not None and index_path.exists():
        for line in index_path.read_text().splitlines():
            if line.strip():
                entry = json.loads(line)
                if entry.get("status") == "done" and Path(entry["path"]).exists():
                    known[entry["case_id"]] = entry
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)

    # enumerate: (architecture, conditions, fault scenario, seed), each case a single execution or a matched pair
    slots: List[Tuple[str, str, str, int, Optional[str], str]] = []          # labels, seed, role, case id
    jobs = []
    job_slots: List[List[int]] = []
    for (al, arch), (cl, cond), (fl, scenario), seed in itertools.product(archs, conds, scenarios, seeds):
        arch.component_values(cond.model_profile)                            # refuse an invalid combination before running anything
        pair = pairs and scenario is not None
        fseed = _derive_fault_seed(seed)
        _, configured = prepare_campaign(scenario, api.point_catalogue(arch, cond.model_profile.id), fseed)
        spec = configured[1] if configured else None
        logic = api._controller(controller) if (controller is not None and not callable(getattr(controller, "decide", None))) else controller
        roles = ("nominal", "faulty") if pair else (None,)
        ids = {}
        for role in roles:
            run_id, _ = api._run_id(arch, cond, seed, fseed, None if role == "nominal" else spec, logic)
            ids[role] = run_id if role is None else f"{run_id}_{role}"
        mine = []
        for role in roles:
            slots.append((al, cl, fl, seed, role, ids[role]))
            mine.append(len(slots) - 1)
        if all(ids[r] in known for r in roles):
            continue                                                         # already on disk from an earlier run of this sweep
        dirs = None if out is None else {role: str(out / ids[role]) for role in roles}
        jobs.append((arch, cond, scenario, seed, record, controller, pair, dirs, keep, compute, compute_pair))
        job_slots.append(mine)

    cases: List[Optional[Case]] = [None] * len(slots)
    results: Optional[List[Optional[Result]]] = [None] * len(slots) if (out is None and keep == "results") else None
    for i, (al, cl, fl, seed, role, cid) in enumerate(slots):
        if cid in known:
            e = known[cid]
            cases[i] = Case(i, al, cl, fl, seed, role, cid, "done", None, e["path"], e["row"])

    def store(slot_ids: List[int], outcome) -> None:
        for i, (role, payload) in zip(slot_ids, outcome):
            al, cl, fl, seed, _, cid = slots[i]
            if payload[0] == "failed":
                if on_error == "raise":
                    raise SimulationError(f"sweep case {i} ({al}; {cl}; {fl}; seed {seed}) failed: {payload[1]}", seed=seed)
                cases[i] = Case(i, al, cl, fl, seed, role, cid, "failed", payload[1])
                continue
            _, result, row, path = payload
            cases[i] = Case(i, al, cl, fl, seed, role, cid, "done", None, path, row)
            if results is not None:
                results[i] = result
            if index_path is not None:
                with index_path.open("a") as f:
                    f.write(json.dumps({"case_id": cid, "status": "done", "path": path, "row": row, "labels": cases[i].labels()},
                                       default=str) + "\n")

    total = len(jobs)
    if workers == 1 or total <= 1:
        for k, (job, mine) in enumerate(zip(jobs, job_slots), 1):
            store(mine, _run_case(job))
            if progress is not None:
                progress(k, total)
    else:
        for job in jobs[:1]:
            api.check_picklable(job[2], job[5])
        import pickle
        for fn, label in ((compute, "compute"), (compute_pair, "compute_pair")):
            try:
                pickle.dumps(fn)
            except Exception as e:
                raise InvalidConditions(f"the function given as {label} cannot be sent to worker processes ({e}); define it at the "
                                        "top level of a module, or use workers=1") from e
        with ProcessPoolExecutor(max_workers=workers) as pool:
            chunk = max(1, total // (8 * workers))
            for k, (mine, outcome) in enumerate(zip(job_slots, pool.map(_run_case, jobs, chunksize=chunk)), 1):
                store(mine, outcome)
                if progress is not None:
                    progress(k, total)
    settings = {"architectures": [l for l, _ in archs], "conditions": [l for l, _ in conds], "faults": [l for l, _ in scenarios],
                "seeds": seeds, "pairs": pairs, "record": record if isinstance(record, str) else list(record),
                "executions": len(slots), "executed_now": sum(len(m) for m in job_slots), "reused_from_disk": len(slots) - sum(len(m) for m in job_slots),
                "compute": getattr(compute, "__name__", None) if compute is not None else None,
                "compute_pair": getattr(compute_pair, "__name__", None) if compute_pair is not None else None}
    if out is not None:
        (out / "sweep.json").write_text(json.dumps(settings, indent=1, default=str))
    return Sweep([c for c in cases if c is not None], results, out, settings)
