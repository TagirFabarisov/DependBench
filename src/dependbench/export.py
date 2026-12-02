"""Getting results out: signals on one time grid, tables across executions, CSV files, and conversion to the
structures of pandas and NetworkX.

Everything here reads :class:`dependbench.Result` objects and the structure graph; nothing is evaluated or interpreted.
NumPy is the only requirement. :func:`to_frame` needs pandas and :func:`to_networkx` needs NetworkX; both are
imported only when those functions are called.

Time alignment (:func:`aligned`)
--------------------------------
Signals are recorded in three ways (``result.registry[name].sampling``):

``step_end``       one value per physics step: the state at the end of the step, at the time ``(k + 1) * dt``.
``step_interval``  one value per physics step: the value that held *during* the step ending at ``(k + 1) * dt``.
``event``          one value at each instant at which something happened (a reading was sent, a message was
                   delivered, a decision was taken); the instants are irregular and differ between executions.

``aligned`` puts them on one grid, by default the grid of the per-step signals. For an event-sampled signal the
value on the grid is the last one recorded *at or before* the grid time: what was most recently known at that
time. That hides three distinctions which matter when executions are compared, so they are kept in companion
columns (``status=True``):

``<name>.has_value``  False until the first sample exists (nothing has been observed yet: a *missing* observation,
                      not a zero);
``<name>.new``        True when a sample was recorded within the grid interval ending at this time (*newly
                      delivered* information), False when the value is merely being held;
``<name>.age_s``      grid time minus the time of the sample being held (how *stale* the held value is).

An *unchanged* value is one that is new and equal to the previous one; it can be told from a held one by ``new``.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union

import numpy as np

from .errors import InvalidConditions, MissingOptionalDependency
from .names import node_of
from .recording import SignalInfo
from .result import Result

TEXT_STATE_ORDER = ("Stopped", "Ready", "Running", "WaterLowStopped", "MethaneHighStopped")     # default numbers 0..4
Columns = Dict[str, np.ndarray]
Rows = List[Dict[str, Any]]


# ----------------------------------------------------------------------------------------- one time grid
def step_grid(result: Result) -> np.ndarray:
    """The times of the per-step samples of an execution: ``dt, 2 dt, ..., horizon``."""
    n, dt = int(result.times["n_steps"]), float(result.times["physics_dt_s"])
    return (np.arange(n) + 1.0) * dt


def _missing(dtype: str, n: int, numeric: bool) -> np.ndarray:
    if dtype == "str" and not numeric:
        return np.full(n, "", dtype=object)
    return np.full(n, np.nan)


def align_signal(result: Result, name: str, grid: Optional[np.ndarray] = None, numeric: bool = True,
                 states: Optional[Mapping[str, float]] = None) -> Dict[str, np.ndarray]:
    """One signal on a time grid: ``{"value", "has_value", "new", "age_s"}`` (see the module description).

    ``numeric``  Booleans become 0.0 / 1.0 and missing values NaN, so that every column is a float array (what
                 tables, statistics and monitoring tools expect). With ``numeric=False`` Booleans stay Boolean
                 (False where missing) and text stays text ("" where missing).
    ``states``   for a text-valued signal with ``numeric=True``: the number to use for each text value. Default: the
                 built-in controller's states are numbered 0 to 4 in the order Stopped, Ready, Running,
                 WaterLowStopped, MethaneHighStopped, the same in every execution; other text values follow in
                 alphabetical order. The mapping used is returned as ``"codes"``. A value without a number raises.
    """
    info: SignalInfo = result.registry[name] if name in result.registry else None
    t, v = result.signal(name)                       # raises UnknownSignal / SignalNotRecorded with its own message
    own = step_grid(result)
    grid = own if grid is None else np.asarray(grid, dtype=float)
    if grid.ndim != 1 or (len(grid) > 1 and np.any(np.diff(grid) <= 0)):
        raise InvalidConditions("the time grid must be a one-dimensional, strictly increasing array of times in seconds")
    n = len(grid)
    out: Dict[str, Any] = {}
    codes: Optional[Dict[str, float]] = None
    if info.dtype == "str" and numeric:
        present = v.tolist()
        if states is not None:
            codes = {str(k): float(x) for k, x in states.items()}
            unknown = sorted(set(present) - set(codes))
            if unknown:
                raise InvalidConditions(f"states for {name!r} gives no number for the value(s) {unknown}")
        else:
            # the same numbers in every execution: the built-in controller's states in their fixed order, then any
            # other text values (for example the states of a controller of one's own) in alphabetical order
            codes = {s: float(i) for i, s in enumerate(TEXT_STATE_ORDER)} if set(present) & set(TEXT_STATE_ORDER) else {}
            for s in sorted(set(present) - set(codes)):
                codes[s] = float(len(codes))
        values = np.array([codes[s] for s in present], dtype=float)
    elif info.dtype == "bool" and numeric:
        values = v.astype(float)
    else:
        values = v
    if len(t) == 0:
        out["value"] = _missing(info.dtype, n, numeric) if not (info.dtype == "bool" and not numeric) else np.zeros(n, dtype=bool)
        out["has_value"] = np.zeros(n, dtype=bool)
        out["new"] = np.zeros(n, dtype=bool)
        out["age_s"] = np.full(n, np.nan)
    else:
        if info.sampling == "step_interval":
            # the value of the step that contains the grid time: step k covers (k dt, (k + 1) dt]
            idx = np.searchsorted(t, grid - 1e-9, side="left")
            has = idx < len(t)
            idx = np.clip(idx, 0, len(t) - 1)
            age = np.zeros(n)
        else:
            # step_end and event: the last sample at or before the grid time
            idx = np.searchsorted(t, grid + 1e-9, side="right") - 1
            has = idx >= 0
            idx = np.clip(idx, 0, len(t) - 1)
            age = np.where(has, grid - t[idx], np.nan)
        value = values[idx]
        if not np.all(has):
            if value.dtype.kind == "f":
                value = np.where(has, value, np.nan)
            elif value.dtype.kind == "b":
                value = np.where(has, value, False)
            else:
                value = np.where(has, value, "").astype(object)
        previous = np.concatenate(([-np.inf], grid[:-1]))
        if info.sampling == "event":
            # a sample recorded in (previous grid time, this grid time]
            lo = np.searchsorted(t, previous + 1e-9, side="right")
            hi = np.searchsorted(t, grid + 1e-9, side="right")
            new = hi > lo
        else:
            new = has.copy()                     # a per-step signal has a fresh value at every step
        out["value"], out["has_value"], out["new"], out["age_s"] = value, has, new, age
    if codes is not None:
        out["codes"] = codes
    return out


def aligned(result: Result, names: Optional[Iterable[str]] = None, grid: Optional[np.ndarray] = None, status: bool = False,
            numeric: bool = True, states: Optional[Mapping[str, Mapping[str, float]]] = None) -> Columns:
    """Recorded signals as columns on one time grid: ``{"time_s": ..., name: ..., ...}``.

    ``names``   the signals wanted (default: all that were recorded).
    ``grid``    the times, in seconds (default: the per-step grid ``dt, 2 dt, ..., horizon``).
    ``status``  also give ``<name>.has_value``, ``<name>.new`` and ``<name>.age_s`` for event-sampled signals.
    ``numeric``, ``states``  as in :func:`align_signal` (``states``: per signal name).

    ``pandas.DataFrame(aligned(result))`` is a table of the execution; see the module description for what a value
    on the grid means for each kind of signal."""
    names = list(result.recorded()) if names is None else list(names)
    g = step_grid(result) if grid is None else np.asarray(grid, dtype=float)
    out: Columns = {"time_s": g}
    for name in names:
        a = align_signal(result, name, g, numeric, None if states is None else states.get(name))
        out[name] = a["value"]
        if status and result.registry[name].sampling == "event":
            out[f"{name}.has_value"], out[f"{name}.new"], out[f"{name}.age_s"] = a["has_value"], a["new"], a["age_s"]
    return out


# ------------------------------------------------------------------------------ tables across executions
def _fault_label(result: Result) -> str:
    return "; ".join(f"{c['name']}@{c['point']}" for c in result.faults.configured) if len(result.faults) else ""


def run_row(result: Result, labels: Optional[Mapping[str, Any]] = None, architecture: bool = True, metrics: bool = True) -> Dict[str, Any]:
    """One execution as one flat row: identity, labels, architecture choices, conditions, fault summary, metrics."""
    prov = result.provenance
    row: Dict[str, Any] = dict(labels or {})
    row.update(run_id=result.run_id, seed=prov["seed"], architecture_id=prov["architecture_id"],
               scenario=result.conditions.get("scenario"), horizon_s=result.conditions.get("horizon_s"),
               exogenous_scenario_id=prov["exogenous_scenario_id"], controller=(prov.get("controller") or {}).get("name") or "built-in",
               role=(prov.get("pair") or {}).get("role"), faults=_fault_label(result))
    if architecture:
        for k, v in result.architecture["choices"].items():
            if not isinstance(v, (dict, list)):
                row[f"architecture.{k}"] = v
    if metrics:
        row.update(result.metrics)
    return row


def metrics_table(results: Iterable[Result], labels: Optional[Sequence[Mapping[str, Any]]] = None, architecture: bool = True) -> Rows:
    """One row per execution (see :func:`run_row`). ``labels``: optional extra columns, one mapping per result."""
    results = list(results)
    if labels is not None and len(labels) != len(results):
        raise InvalidConditions("labels must have one entry per result")
    return [run_row(r, None if labels is None else labels[i], architecture) for i, r in enumerate(results)]


def fault_table(results: Iterable[Result]) -> Rows:
    """One row per configured fault per execution: where, what, and the recorded evidence of activation and effect."""
    rows: Rows = []
    for r in results:
        for a in r.faults.activations:
            rows.append({"run_id": r.run_id, "seed": r.provenance["seed"], "fault": a.name, "point": a.point, "fault_type": a.fault_type,
                         "scheduled_s": a.scheduled_s, "activated": a.activated, "activated_s": a.activated_s,
                         "deactivated_s": a.deactivated_s, "active_at_end": a.active_at_end, "effective": a.observed_effect,
                         "first_modified_s": a.first_modified_s, "last_modified_s": a.last_modified_s,
                         "modified_count": a.modified_count, "intervals": len(a.intervals)})
    return rows


def events_table(result: Result, kind: Optional[str] = None, component: Optional[str] = None, fault: Optional[str] = None,
                 node: Optional[str] = None) -> Rows:
    """The events of an execution as rows, each with the node of the structure graph it belongs to."""
    return [{"time_s": e.time_s, "node": node_of(e.component), "component": e.component, "kind": e.kind, "before": e.before,
             "after": e.after, "caused_by": ";".join(e.caused_by), "order": e.order}
            for e in result.events(kind=kind, component=component, fault=fault, node=node)]


# ----------------------------------------------------------------------------------------------- files
def _as_rows(table: Union[Rows, Mapping[str, Any]]) -> Rows:
    if isinstance(table, Mapping):
        keys = list(table)
        n = len(table[keys[0]]) if keys else 0
        cols = {k: (v.tolist() if isinstance(v, np.ndarray) else list(v)) for k, v in table.items()}
        return [{k: cols[k][i] for k in keys} for i in range(n)]
    return list(table)


def write_csv(table: Union[Rows, Mapping[str, Any]], path) -> Path:
    """Write rows (a list of mappings) or columns (a mapping of equally long arrays) as a CSV file. Columns appear in
    order of first appearance; a value absent from a row is left empty; NaN is written as an empty field."""
    rows = _as_rows(table)
    fields: List[str] = []
    for row in rows:
        for k in row:
            if k not in fields:
                fields.append(k)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    def cell(x):
        if x is None or (isinstance(x, float) and math.isnan(x)):
            return ""
        if isinstance(x, (np.floating, np.integer, np.bool_)):
            x = x.item()
        return repr(x) if isinstance(x, float) else x

    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields)
        for row in rows:
            w.writerow([cell(row.get(k)) for k in fields])
    return path


# ---------------------------------------------------------------------------- other libraries' structures
def to_frame(table: Union[Rows, Mapping[str, Any]], index: Optional[str] = None):
    """A ``pandas.DataFrame`` from rows or columns produced by this module (``index``: a column to use as index,
    e.g. ``"time_s"``). Needs pandas."""
    try:
        import pandas as pd
    except ImportError as e:            # pragma: no cover - exercised only without the optional package
        raise MissingOptionalDependency("dependbench.export.to_frame needs the optional package pandas: pip install pandas") from e
    frame = pd.DataFrame(table if isinstance(table, Mapping) else list(table))
    return frame.set_index(index) if index is not None and index in frame.columns else frame


def to_networkx(graph: Mapping[str, Any]):
    """The structure graph (``dependbench.graph(architecture)``) as a ``networkx.MultiDiGraph``: node and edge attributes
    are those of the plain-data graph; each edge is keyed by its ``signal`` label. Needs NetworkX."""
    try:
        import networkx as nx
    except ImportError as e:            # pragma: no cover - exercised only without the optional package
        raise MissingOptionalDependency("dependbench.export.to_networkx needs the optional package NetworkX: pip install networkx") from e
    g = nx.MultiDiGraph(schema=graph.get("schema"), architecture_id=graph.get("architecture_id"), structure_id=graph.get("structure_id"))
    for n in graph["nodes"]:
        g.add_node(n["id"], **{k: v for k, v in n.items() if k != "id"})
    for e in graph["edges"]:
        g.add_edge(e["source_id"], e["target_id"], key=e["signal"], **{k: v for k, v in e.items() if k not in ("source_id", "target_id")})
    return g
