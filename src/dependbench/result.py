"""The result of one execution: signals, events, fault evidence, descriptive metrics and provenance.

A result states what happened: it contains no evaluation of any kind. What the signals,
events and metrics mean for a requirement, an objective or a verdict is defined by whoever
reads the result.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .errors import IncompatibleResultSchema, SignalNotRecorded, UnknownSignal
from .faults import FaultResults
from .names import node_of
from .recording import SignalInfo
from .version import same_format

RESULT_SCHEMA = "dependbench-result-1"
_DTYPES = {"float": np.float64, "bool": np.bool_, "str": np.str_}


class _Digest(str):
    """A digest that can be read as an attribute (``a.digest == b.digest``) or called (``a.digest()``), both giving
    the same text. Earlier versions offered only the call; comparing the uncalled method was silently always False."""
    __slots__ = ()

    def __call__(self) -> str:
        return str(self)


@dataclass(frozen=True)
class Event:
    """Something that happened at one instant. ``order`` makes events at the same time totally ordered."""
    time_s: float
    component: str
    kind: str
    before: Any = None
    after: Any = None
    caused_by: Tuple[str, ...] = ()
    order: int = 0

    @property
    def node(self) -> str:
        """The node of the structure graph this event belongs to (see :mod:`dependbench.names`)."""
        return node_of(self.component)

    def to_dict(self) -> Dict[str, Any]:
        return {"time_s": self.time_s, "component": self.component, "kind": self.kind, "before": self.before,
                "after": self.after, "caused_by": list(self.caused_by), "order": self.order}


def _readonly(a: np.ndarray) -> np.ndarray:
    a = np.asarray(a)
    a.setflags(write=False)
    return a


def _jsonable(x):
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (frozenset, set, tuple)):
        return sorted(x) if isinstance(x, (frozenset, set)) else list(x)
    raise TypeError(f"not serialisable: {type(x).__name__}")


def _dumps(obj) -> str:
    return json.dumps(obj, default=_jsonable, sort_keys=True, separators=(",", ":"))


class Result:
    """Outcome of :func:`dependbench.simulate`.

    ``signal(name)`` returns ``(times, values)`` as read-only arrays. For a per-step signal the times are
    ``dt, 2·dt, ..., horizon``; whether a value is the state at that instant or the value that held during
    the step ending there is given by ``registry[name].sampling``. Signals not recorded in this execution
    raise :class:`~dependbench.errors.SignalNotRecorded`; nothing is ever filled in.
    """

    def __init__(self, run_id: str, architecture: Mapping, conditions: Mapping, times: Mapping, registry: Mapping[str, SignalInfo],
                 signals: Mapping[str, Tuple[Optional[np.ndarray], np.ndarray]], events: Sequence[Event], faults: FaultResults,
                 metrics: Mapping[str, Any], metric_units: Mapping[str, str], details: Mapping, provenance: Mapping,
                 schema_version: str = RESULT_SCHEMA):
        self.run_id = run_id
        self.schema_version = schema_version
        self.architecture = MappingProxyType(dict(architecture))
        self.conditions = MappingProxyType(dict(conditions))
        self.times = MappingProxyType(dict(times))
        self.registry: Mapping[str, SignalInfo] = MappingProxyType(dict(registry))
        self.metrics = MappingProxyType(dict(metrics))
        self.metric_units = MappingProxyType(dict(metric_units))
        self.details = MappingProxyType(dict(details))
        self.provenance = MappingProxyType(dict(provenance))
        self.faults = faults
        self._digest: Optional[_Digest] = None
        self._events: Tuple[Event, ...] = tuple(events)
        n, dt = int(times["n_steps"]), float(times["physics_dt_s"])
        self._grid = _readonly((np.arange(n, dtype=float) + 1.0) * dt)
        self._signals: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        for name, (t, v) in signals.items():
            self._signals[name] = (self._grid if t is None else _readonly(t), _readonly(v))

    _MAPPINGS = ("architecture", "conditions", "times", "registry", "metrics", "metric_units", "details", "provenance")

    def __getstate__(self):           # read-only mapping views cannot be pickled: send plain dictionaries between processes
        state = dict(self.__dict__)
        for key in self._MAPPINGS:
            state[key] = dict(state[key])
        return state

    def __setstate__(self, state):
        for key in self._MAPPINGS:
            state[key] = MappingProxyType(state[key])
        self.__dict__.update(state)
        for t, v in self._signals.values():
            t.setflags(write=False)
            v.setflags(write=False)
        self._grid.setflags(write=False)

    # ------------------------------------------------------------------ signals
    def signal(self, name: str) -> Tuple[np.ndarray, np.ndarray]:
        if name in self._signals:
            return self._signals[name]
        if name in self.registry:
            raise SignalNotRecorded(f"signal {name!r} was not recorded in this execution (record={self.provenance.get('record')!r}); "
                                    f"run with record='all' or record=[{name!r}, ...]")
        raise UnknownSignal(f"unknown signal {name!r}; signals of this architecture: {sorted(self.registry)}")

    def signals(self, names: Optional[Iterable[str]] = None) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
        """The recorded signals (all of them, or the named ones) as ``{name: (times, values)}``."""
        if names is None:
            return dict(self._signals)
        return {n: self.signal(n) for n in names}

    def recorded(self) -> List[str]:
        return sorted(self._signals)

    def unit(self, name: str) -> Optional[str]:
        if name in self.registry:
            return self.registry[name].unit
        if name in self.metric_units:
            return self.metric_units[name]
        raise UnknownSignal(f"unknown signal or metric {name!r}")

    # ------------------------------------------------------------------- events
    def events(self, kind: Optional[str] = None, component: Optional[str] = None, fault: Optional[str] = None,
               node: Optional[str] = None) -> Tuple[Event, ...]:
        """Events in time order, optionally filtered by kind, by component (the short name, e.g. ``"controller"``), by
        ``node`` (the identifier of the structure graph, e.g. ``"supervisory_controller"``), or by the name of a fault
        they carry."""
        out = self._events
        if kind is not None:
            out = tuple(e for e in out if e.kind == kind)
        if component is not None:
            out = tuple(e for e in out if e.component == component)
        if node is not None:
            out = tuple(e for e in out if e.node == node)
        if fault is not None:
            out = tuple(e for e in out if fault in e.caused_by)
        return out

    # ------------------------------------------------------------------ identity
    @property
    def digest(self) -> _Digest:
        """Digest of everything the execution produced (signals, events, metrics, fault evidence), without host- or
        time-dependent metadata. Equal digests mean the same execution outcome. Usable as ``result.digest`` or
        ``result.digest()``."""
        if self._digest is None:
            self._digest = _Digest(self._compute_digest())
        return self._digest

    def _compute_digest(self) -> str:
        h = hashlib.sha256()
        h.update(self.run_id.encode())
        h.update(_dumps({k: (float(v).hex() if isinstance(v, float) else v) for k, v in self.metrics.items()}).encode())
        for name in sorted(self._signals):
            t, v = self._signals[name]
            h.update(name.encode())
            h.update(np.ascontiguousarray(t).tobytes())
            h.update(np.ascontiguousarray(v).tobytes() if v.dtype.kind != "U" else "|".join(v.tolist()).encode())
        h.update(_dumps([e.to_dict() for e in self._events]).encode())
        h.update(_dumps(self.faults.digest_data()).encode())
        return "r_" + h.hexdigest()[:20]

    def __eq__(self, other):
        return isinstance(other, Result) and self.digest() == other.digest()

    def __hash__(self):
        return hash(self.run_id)

    def summary(self) -> Dict[str, Any]:
        """Plain data: identity, metrics with units, fault summary, provenance (no signals)."""
        return {"run_id": self.run_id, "schema_version": self.schema_version, "architecture_id": self.architecture["architecture_id"],
                "model_profile": self.provenance["model_profile"], "seed": self.provenance["seed"],
                "metrics": dict(self.metrics), "metric_units": dict(self.metric_units), "faults": self.faults.summary(),
                "exogenous_scenario_id": self.provenance["exogenous_scenario_id"],
                "source_event_digest": self.provenance["source_event_digest"]}

    def __repr__(self):
        return (f"Result({self.run_id}, {self.provenance['model_profile']['id']}, seed={self.provenance['seed']}, "
                f"{len(self._signals)} signals, {len(self._events)} events, {len(self.faults)} faults)")

    # --------------------------------------------------------------- persistence
    def save(self, path) -> Path:
        """Write the result to the directory ``path``: ``manifest.json`` (everything but arrays, human-readable)
        and ``arrays.npz`` (compressed arrays). No pickle. Returns the directory."""
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        arrays: Dict[str, np.ndarray] = {}
        table = {}
        for i, name in enumerate(sorted(self._signals)):
            t, v = self._signals[name]
            on_grid = t is self._grid
            arrays[f"s{i}_v"] = v
            if not on_grid:
                arrays[f"s{i}_t"] = t
            table[name] = {"values": f"s{i}_v", "times": None if on_grid else f"s{i}_t"}
        fault_table = {}
        for i, name in enumerate(self.faults.names()):
            arrays[f"f{i}"] = self.faults.effect_times(name)
            fault_table[name] = f"f{i}"
        npz = path / "arrays.npz"
        np.savez_compressed(npz, **arrays)
        manifest = {"schema_version": self.schema_version, "run_id": self.run_id, "architecture": dict(self.architecture),
                    "conditions": dict(self.conditions), "times": dict(self.times), "metrics": dict(self.metrics),
                    "metric_units": dict(self.metric_units), "details": dict(self.details), "provenance": dict(self.provenance),
                    "signal_registry": {k: v.to_dict() for k, v in self.registry.items()}, "signals": table,
                    "events": [e.to_dict() for e in self._events], "faults": self.faults.to_dict(), "fault_effect_times": fault_table,
                    "result_digest": self.digest(),
                    "integrity": {"arrays_sha256": hashlib.sha256(npz.read_bytes()).hexdigest()}}
        body = json.dumps(manifest, default=_jsonable, indent=1, sort_keys=True)
        manifest["integrity"]["manifest_sha256"] = hashlib.sha256(body.encode()).hexdigest()
        (path / "manifest.json").write_text(json.dumps(manifest, default=_jsonable, indent=1, sort_keys=True))
        return path

    @classmethod
    def load(cls, path) -> "Result":
        """Read a result written by :meth:`save`. The schema version and the integrity digests are checked."""
        path = Path(path)
        try:
            manifest = json.loads((path / "manifest.json").read_text())
        except (OSError, json.JSONDecodeError) as e:
            raise IncompatibleResultSchema(f"{path}: no readable manifest.json ({e})") from e
        schema = manifest.get("schema_version")
        if not same_format(schema, RESULT_SCHEMA):                 # also results saved under the former name of the package
            raise IncompatibleResultSchema(f"{path}: result schema {schema!r} cannot be read by this version (reads {RESULT_SCHEMA!r})")
        integrity = dict(manifest["integrity"])
        claimed = integrity.pop("manifest_sha256", None)
        manifest["integrity"] = integrity
        body = json.dumps(manifest, default=_jsonable, indent=1, sort_keys=True)
        if hashlib.sha256(body.encode()).hexdigest() != claimed:
            raise IncompatibleResultSchema(f"{path}: manifest.json does not match its recorded digest (changed after saving)")
        npz = path / "arrays.npz"
        if not npz.exists() or hashlib.sha256(npz.read_bytes()).hexdigest() != integrity["arrays_sha256"]:
            raise IncompatibleResultSchema(f"{path}: arrays.npz is missing or does not match its recorded digest")
        with np.load(npz, allow_pickle=False) as data:
            arrays = {k: data[k] for k in data.files}
        signals = {name: (None if ref["times"] is None else arrays[ref["times"]], arrays[ref["values"]])
                   for name, ref in manifest["signals"].items()}
        registry = {k: SignalInfo(**v) for k, v in manifest["signal_registry"].items()}
        events = [Event(e["time_s"], e["component"], e["kind"], e["before"], e["after"], tuple(e["caused_by"]), e["order"])
                  for e in manifest["events"]]
        faults = FaultResults.from_dict(manifest["faults"], {n: arrays[k] for n, k in manifest["fault_effect_times"].items()})
        result = cls(manifest["run_id"], manifest["architecture"], manifest["conditions"], manifest["times"], registry, signals,
                     events, faults, manifest["metrics"], manifest["metric_units"], manifest["details"], manifest["provenance"],
                     schema)
        if result.digest() != manifest["result_digest"]:
            raise IncompatibleResultSchema(f"{path}: the loaded content does not reproduce the saved result digest")
        return result


def make_signals(recorder, n_steps: int) -> Dict[str, Tuple[Optional[np.ndarray], np.ndarray]]:
    """Turn the recorder's columns into typed arrays."""
    out: Dict[str, Tuple[Optional[np.ndarray], np.ndarray]] = {}
    for name, column in recorder._grid.items():
        if len(column) != n_steps:
            raise RuntimeError(f"signal {name!r} has {len(column)} samples for {n_steps} steps")
        out[name] = (None, np.asarray(column, dtype=_DTYPES[recorder.registry[name].dtype]))
    for name, (times, values) in recorder._sparse.items():
        dtype = _DTYPES[recorder.registry[name].dtype]
        out[name] = (np.asarray(times, dtype=float), np.asarray(values, dtype=dtype) if values else np.empty(0, dtype=dtype))
    return out


def make_events(recorder) -> List[Event]:
    raw = sorted(recorder._events, key=lambda e: (e[0], e[1]))
    return [Event(float(t), component, kind, before, after, tuple(sorted(tags)), i)
            for i, (t, _, component, kind, before, after, tags) in enumerate(raw)]
