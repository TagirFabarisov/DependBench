"""The connection between DependBench and FIBlock-Python.

FIBlock is the only implementation of fault types, fault events and fault effects.
DependBench owns the *injection points*: named places in the wiring where a value
passes from one component to another. This module holds what lies between them:

- :class:`PointInfo` and the point catalogue of an architecture;
- the check that a fault type can act on the kind of value at a point, made before
  the execution starts (:class:`~dependbench.errors.UnsupportedFaultAtPoint`);
- a fresh, re-seeded copy of the caller's campaign for every execution, so a
  campaign object can be reused and is never modified;
- the fixed injection clock (one tick per physics step, starting at t = 0);
- the evidence afterwards: for each injector whether it was *configured*, when it
  was *activated* and deactivated, and whether it was *effective*, i.e. actually
  changed, suppressed or delayed a value (:class:`FaultResults`).

No fault type, event or effect is defined here.
"""
from __future__ import annotations

import copy
import difflib
import json
import math
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional, Tuple

import numpy as np
from fiblock import (ACTIVATION, DEACTIVATION, MISSING, Bias, BitFlip, Campaign, Delay, Drift, FaultInjector, Freeze, Gain,
                     Noise, PacketLoss, StuckAt)
from fiblock import __version__ as FIBLOCK_VERSION

from .core.message import NO_TAGS
from .names import node_of
from .errors import (CampaignReuseError, InvalidFaultConfiguration, UnavailableInjectionPoint, UnknownInjectionPoint,
                     UnsupportedFaultAtPoint)

__all__ = ["PointInfo", "FaultActivation", "FaultResults", "FaultBinding", "prepare_campaign", "FAMILIES", "MISSING",
           "FIBLOCK_VERSION"]

_FAMILY_CLASSES = (("Bias", Bias), ("Drift", Drift), ("Noise", Noise), ("Gain", Gain), ("StuckAt", StuckAt),
                   ("Freeze", Freeze), ("Delay", Delay), ("PacketLoss", PacketLoss), ("BitFlip", BitFlip))
_NUMERIC = ("Bias", "Drift", "Noise", "Gain")
# value kind -> fault families that can act on it (the point / fault-type matrix)
FAMILIES: Dict[str, Tuple[str, ...]] = {
    "float": _NUMERIC + ("StuckAt", "Freeze", "Delay", "PacketLoss"),
    "boolean": ("StuckAt", "Freeze", "Delay", "PacketLoss"),
    "message": ("PacketLoss", "Delay", "Freeze"),
}


@dataclass(frozen=True)
class PointInfo:
    """One injection point.

    ``value_kind`` is ``"float"``, ``"boolean"`` or ``"message"``. ``allows_missing`` says whether the
    value may be suppressed altogether (a reading not sent, a message lost); a physical quantity cannot
    be, so ``PacketLoss`` there needs a ``substitute`` and ``Delay`` needs ``gap="hold"``."""
    id: str
    source: str
    destination: Optional[str]
    signal: str
    value_kind: str
    unit: Optional[str]
    allowed_fault_families: Tuple[str, ...]
    writable: bool = True
    active_in_architecture: bool = True
    allows_missing: bool = False
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def point(id: str, source: str, destination: Optional[str], signal: str, value_kind: str, unit: Optional[str],
          allows_missing: bool, description: str) -> PointInfo:
    return PointInfo(id=id, source=source, destination=destination, signal=signal, value_kind=value_kind, unit=unit,
                     allowed_fault_families=FAMILIES[value_kind], allows_missing=allows_missing, description=description)


def fault_family(fault) -> Optional[str]:
    for name, cls in _FAMILY_CLASSES:
        if isinstance(fault, cls):
            return name
    return None


def _is_number(x) -> bool:
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool) and math.isfinite(float(x))


def _is_boolean(x) -> bool:
    return isinstance(x, (bool, np.bool_)) or (isinstance(x, (int, np.integer)) and int(x) in (0, 1))


def check_fault_at_point(injector: FaultInjector, info: PointInfo, catalogue: Mapping[str, PointInfo]) -> None:
    """Raise :class:`UnsupportedFaultAtPoint` unless the injector's fault type can act on the value at ``info``."""
    fault = injector.fault
    family = fault_family(fault)
    cls = type(fault).__name__

    def fail(reason: str, hint: str = ""):
        supported = ", ".join(info.allowed_fault_families)
        raise UnsupportedFaultAtPoint(
            f"fault {cls} cannot be injected at point {info.id!r} (value kind: {info.value_kind}"
            f"{', unit ' + info.unit if info.unit else ''}): {reason}. Supported fault types at this point: {supported}."
            f"{' ' + hint if hint else ''}")

    if family is None:
        fail("it is not derived from a FIBlock fault type known to DependBench",
             "Derive a custom fault from the FIBlock type whose value kind it shares.")
    if family == "BitFlip":
        fail("no injection point carries an integer-encoded value")
    if family not in info.allowed_fault_families:
        hint = ""
        if info.value_kind == "message" and family in _NUMERIC + ("StuckAt",):
            payload = [p.id for p in catalogue.values() if p.source == info.source and p.value_kind != "message" and "payload" in p.id]
            hint = f"A message is not a number; to alter the transmitted value use the payload point(s) {payload}."
        elif info.value_kind == "boolean":
            hint = "A Boolean cannot be offset or scaled; use StuckAt(True/False), Freeze, or PacketLoss/Delay."
        fail(f"{family} does not apply to a {info.value_kind}", hint)
    if family == "PacketLoss":
        sub = fault.substitute
        if sub is MISSING:
            if not info.allows_missing:
                fail("this value cannot be absent (it is a physical quantity or a state, not a transmission)",
                     "Give PacketLoss a substitute value, or inject the loss at a reading or message point.")
        elif info.value_kind == "message":
            fail("a lost message cannot be replaced by a substitute value")
        elif info.value_kind == "float" and not _is_number(sub):
            fail(f"substitute {sub!r} is not a finite number")
        elif info.value_kind == "boolean" and not _is_boolean(sub):
            fail(f"substitute {sub!r} is not a Boolean (True/False or 1/0)")
        if not _is_number(fault.value) or not 0.0 <= float(fault.value) <= 1.0:
            fail(f"loss probability {fault.value!r} is not a number in [0, 1]")
    if family == "Delay" and fault.gap == "missing" and not info.allows_missing:
        fail('a delay with gap="missing" would leave this value absent until the first late value arrives',
             'Use Delay(..., gap="hold").')
    if family == "StuckAt":
        if info.value_kind == "float" and not _is_number(fault.value):
            fail(f"stuck-at value {fault.value!r} is not a finite number in {info.unit}")
        if info.value_kind == "boolean" and not _is_boolean(fault.value):
            fail(f"stuck-at value {fault.value!r} is not a Boolean (True/False or 1/0)")
    if family in ("Bias", "Gain") and isinstance(getattr(fault, "value", None), (int, float)) and not _is_number(fault.value):
        fail(f"fault value {fault.value!r} is not a finite number")


# ------------------------------------------------------------------------------- campaign preparation
def is_campaign_spec(faults) -> bool:
    """True for FIBlock's plain-data campaign specification (``Campaign.spec()``, also what a result stores in
    ``result.faults.campaign_spec``): a mapping with the keys ``fiblock`` and ``points``."""
    return isinstance(faults, Mapping) and "points" in faults and "fiblock" in faults and isinstance(faults["points"], Mapping)


def _as_point_map(faults) -> Tuple[Dict[str, List[FaultInjector]], Optional[str], Optional[int]]:
    if is_campaign_spec(faults):                 # FIBlock's own plain-data description of a campaign
        spec = dict(faults)
        try:
            campaign = Campaign.from_spec({k: v for k, v in spec.items() if k != "seed_supplied_by_caller"})
        except Exception as e:
            raise InvalidFaultConfiguration(f"the campaign specification could not be rebuilt by FIBlock: {e}") from e
        # a specification stored in a result says whether its seed was the caller's; keep that, so that running a
        # result's own stored description again gives the same execution with the same identifier
        supplied = spec["seed_supplied_by_caller"] if "seed_supplied_by_caller" in spec else campaign.seed
        return {p: list(campaign.at(p)) for p in campaign.points()}, campaign.name, supplied
    if isinstance(faults, Campaign):
        return {p: list(faults.at(p)) for p in faults.points()}, faults.name, faults.seed
    if isinstance(faults, Mapping):
        out: Dict[str, List[FaultInjector]] = {}
        for p, injs in faults.items():
            if not isinstance(p, str):
                raise InvalidFaultConfiguration(f"injection point names are strings, got {p!r}")
            items = list(injs) if isinstance(injs, (list, tuple)) else [injs]
            for inj in items:
                if not isinstance(inj, FaultInjector):
                    raise InvalidFaultConfiguration(f"faults[{p!r}] must be a fiblock.FaultInjector or a list of them, got {type(inj).__name__}")
            out[p] = items
        return out, None, None
    raise InvalidFaultConfiguration("faults must be None, a fiblock.Campaign, FIBlock's plain-data campaign specification, or a "
                                    f"mapping {{injection point: FaultInjector(s)}}; got {type(faults).__name__}")


def resolve_point(name: str, catalogue: Mapping[str, PointInfo]) -> PointInfo:
    """The catalogue entry for a point name. Raises for unknown points and for points the architecture does not have."""
    info = catalogue.get(name)
    if info is None:
        close = difflib.get_close_matches(name, list(catalogue), n=3, cutoff=0.5)
        raise UnknownInjectionPoint(f"unknown injection point {name!r}."
                                    f"{' Did you mean ' + ', '.join(repr(c) for c in close) + '?' if close else ''}"
                                    " List the points of an architecture with dependbench.injection_points(architecture).")
    if not info.active_in_architecture:
        raise UnavailableInjectionPoint(f"injection point {info.id!r} does not exist in this architecture "
                                        f"({info.description}); see dependbench.injection_points(architecture)")
    return info


def prepare_campaign(faults, catalogue: Mapping[str, PointInfo], seed: int):
    """A fresh campaign for one execution, built from the caller's fault configuration.

    The caller's objects are copied (never modified, never advanced), wired to the points, checked
    against the point/type matrix, and seeded with ``seed``. Returns
    ``(campaign, configured)`` where ``configured`` describes each injector as plain data, or
    ``(None, ())`` when ``faults`` is ``None`` or empty."""
    if faults is None:
        return None, ()
    by_point, name, supplied_seed = _as_point_map(faults)
    if not any(by_point.values()):
        return None, ()
    try:
        copied = copy.deepcopy(by_point)
    except Exception as e:      # an injector holding something that cannot be copied
        raise CampaignReuseError(f"the fault configuration could not be copied for a fresh execution: {e}") from e
    # An event, effect, fault type or trigger object keeps state of its own. If the caller gave the same object to two
    # injectors (for example through a shared ``dict(event=..., effect=...)``), a deep copy of the whole configuration
    # preserves the sharing and the second injector would never activate. Each injector gets objects of its own.
    owned = set()
    for injs in copied.values():
        for inj in injs:
            for attr in ("fault", "event", "effect", "trigger"):
                obj = getattr(inj, attr, None)
                if obj is None:
                    continue
                if id(obj) in owned:
                    setattr(inj, attr, copy.deepcopy(obj))
                else:
                    owned.add(id(obj))
    resolved: Dict[str, List[FaultInjector]] = {}
    for pname, injs in copied.items():
        info = resolve_point(pname, catalogue)
        for inj in injs:
            check_fault_at_point(inj, info, catalogue)
            inj.point = None
            inj.recorder = None
        resolved.setdefault(info.id, []).extend(injs)
    try:
        campaign = Campaign(resolved, seed=int(seed), name=name)
    except ValueError as e:
        raise InvalidFaultConfiguration(f"invalid fault configuration: {e}") from e
    names = {inj.name for inj in campaign.injectors}
    configured = []
    for inj in campaign.injectors:
        if inj.trigger is not None:
            missing = [s for s in inj.trigger.sources() if s not in names]
            if missing:
                raise InvalidFaultConfiguration(f"injector {inj.name!r} is triggered by unknown injector(s) {missing}; known: {sorted(names)}")
        configured.append({"name": inj.name, "point": inj.point, "fault_type": type(inj.fault).__name__,
                           "fault": _plain(inj.fault), "event": _plain(inj.event), "effect": _plain(inj.effect),
                           "trigger": None if inj.trigger is None else _plain(inj.trigger), "enabled": inj.enabled,
                           "scheduled_s": _scheduled(inj), "seed": dict(inj.seed_info) if inj.seed_info else None})
    spec = _plain(campaign)
    if isinstance(spec, dict):
        spec["seed_supplied_by_caller"] = supplied_seed
    return campaign, (tuple(configured), spec)


def _plain(obj) -> Any:
    """FIBlock's own plain-data description of an object, checked to be JSON-compatible."""
    try:
        spec = obj.spec()
        json.dumps(spec)
        return spec
    except Exception:
        return {"kind": type(obj).__name__, "repr": repr(obj), "serialisable": False}


def _scheduled(inj: FaultInjector) -> Optional[float]:
    t = getattr(inj.event, "time", None)
    return float(t) if type(inj.event).__name__ == "Deterministic" and _is_number(t) else None


class _Stats:
    __slots__ = ("count", "times")

    def __init__(self):
        self.count = 0
        self.times: List[float] = []


class FaultBinding:
    """The run-local campaign bound to the points of one built system."""

    def __init__(self, campaign: Optional[Campaign], configured=()):
        self.campaign = campaign
        self.configured, self.spec = (configured if configured else ((), None))
        self.stats: Dict[str, _Stats] = {c["name"]: _Stats() for c in self.configured}
        self._targets = set(campaign.points()) if campaign is not None else set()
        self.ticks: List[float] = []

    def advance(self, t: float) -> None:
        self.ticks.append(t)
        if self.campaign is not None:
            self.campaign.advance(t)

    def port(self, point_id: str) -> Optional[Callable[[Any, float], Tuple[Any, FrozenSet[str]]]]:
        """The injection function of a point, or ``None`` when no injector is attached to it
        (so an execution without faults pays nothing)."""
        if point_id not in self._targets:
            return None
        inject, stats = self.campaign.inject, self.stats

        def apply(value, t):
            out = inject(point_id, value)
            caused = out.caused_by
            if not caused:
                return out.value, NO_TAGS
            for name in caused:
                s = stats[name]
                s.count += 1
                s.times.append(t)
            return out.value, frozenset(caused)
        return apply

    # ------------------------------------------------------------------ evidence
    def results(self, dt: float, n_steps: int, reach: Mapping[str, Mapping[str, float]]) -> "FaultResults":
        if self.campaign is None:
            return FaultResults((), None, (), (), dt, n_steps, {}, {})
        log = [r.to_dict() for r in self.campaign.log.faults()]
        activations = []
        for c in self.configured:
            name = c["name"]
            recs = [r for r in log if r["injector"] == name]
            intervals: List[List[Optional[float]]] = []
            for r in recs:
                if r["kind"] == ACTIVATION:
                    intervals.append([float(r["time"]), None])
                elif r["kind"] == DEACTIVATION and intervals and intervals[-1][1] is None:
                    intervals[-1][1] = float(r["time"])
            scheduled = c["scheduled_s"]
            first = next((r for r in recs if r["kind"] == ACTIVATION), None)
            if first is not None and _is_number(first["sampled"].get("scheduled_time")):
                scheduled = float(first["sampled"]["scheduled_time"])
            st = self.stats[name]
            activations.append(FaultActivation(
                name=name, point=c["point"], fault_type=c["fault_type"], configured_event=c["event"], configured_effect=c["effect"],
                scheduled_s=scheduled, activated_s=intervals[0][0] if intervals else None,
                deactivated_s=intervals[-1][1] if intervals else None,
                first_modified_s=st.times[0] if st.times else None, last_modified_s=st.times[-1] if st.times else None,
                modified_count=st.count, active_at_end=bool(intervals and intervals[-1][1] is None),
                observed_effect=st.count > 0, intervals=tuple((a, b) for a, b in intervals),
                provenance={"injector": {k: c[k] for k in ("fault", "event", "effect", "trigger", "enabled")}, "seed": c["seed"],
                            "fiblock_version": FIBLOCK_VERSION}))
        times = {c["name"]: np.asarray(self.stats[c["name"]].times, dtype=float) for c in self.configured}
        return FaultResults(tuple(self.configured), self.spec, tuple(activations), tuple(log), dt, n_steps, times,
                            {k: dict(v) for k, v in reach.items()})


@dataclass(frozen=True)
class FaultActivation:
    """What happened to one configured injector in one execution. ``activated_s`` / ``deactivated_s`` are the
    first activation and the last deactivation on the injection clock (``None`` = never / still active at the
    end); ``intervals`` lists every active interval. ``first_modified_s`` is ``None`` when the fault was active
    but changed nothing: activation is not effect."""
    name: str
    point: str
    fault_type: str
    configured_event: Any
    configured_effect: Any
    scheduled_s: Optional[float]
    activated_s: Optional[float]
    deactivated_s: Optional[float]
    first_modified_s: Optional[float]
    last_modified_s: Optional[float]
    modified_count: int
    active_at_end: bool
    observed_effect: bool
    intervals: Tuple[Tuple[float, Optional[float]], ...] = ()
    provenance: Dict[str, Any] = field(default_factory=dict)

    @property
    def activated(self) -> bool:
        return self.activated_s is not None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["intervals"] = [list(i) for i in self.intervals]
        return d


class FaultResults:
    """Fault evidence of one execution: what was configured, what was activated, what was effective."""

    def __init__(self, configured, campaign_spec, activations, log, dt: float, n_steps: int,
                 modification_times: Mapping[str, np.ndarray], reach: Mapping[str, Mapping[str, float]]):
        self.configured: Tuple[Dict[str, Any], ...] = tuple(configured)
        self.campaign_spec: Optional[Dict[str, Any]] = campaign_spec
        self.activations: Tuple[FaultActivation, ...] = tuple(activations)
        self.log: Tuple[Dict[str, Any], ...] = tuple(log)
        self._dt, self._n = float(dt), int(n_steps)
        self._times = {k: np.asarray(v, dtype=float) for k, v in modification_times.items()}
        self._reach = {k: dict(v) for k, v in reach.items()}

    # ---------------------------------------------------------------- queries
    def names(self) -> List[str]:
        return [a.name for a in self.activations]

    def __len__(self) -> int:
        return len(self.activations)

    def activation(self, name: str) -> FaultActivation:
        for a in self.activations:
            if a.name == name:
                return a
        raise KeyError(f"no injector named {name!r} in this execution; configured: {self.names()}")

    def clock(self) -> np.ndarray:
        """The injection clock: the instants at which the fault injector was advanced (0, dt, ..., horizon)."""
        t = np.arange(self._n + 1, dtype=float) * self._dt
        t.setflags(write=False)
        return t

    def flag(self, name: str) -> Tuple[np.ndarray, np.ndarray]:
        """``(times, active)``: whether the injector was **active** at each tick of the injection clock.
        Active is not effective: see :meth:`effect_flag`."""
        a = self.activation(name)
        t = self.clock()
        active = np.zeros(len(t), dtype=bool)
        for start, end in a.intervals:
            active |= (t >= start) & (t < (math.inf if end is None else end))
        active.setflags(write=False)
        return t, active

    def effect_times(self, name: str) -> np.ndarray:
        """The instants at which the injector actually changed, suppressed or delayed a value (sparse)."""
        self.activation(name)
        out = self._times.get(name, np.empty(0)).copy()
        out.setflags(write=False)
        return out

    def effect_flag(self, name: str) -> Tuple[np.ndarray, np.ndarray]:
        """``(times, effective)`` on the injection clock: true at tick ``t`` when the injector changed at least one
        value during ``[t, t + dt)``."""
        t = self.clock()
        eff = np.zeros(len(t), dtype=bool)
        times = self.effect_times(name)
        if len(times):
            idx = np.clip(np.floor(times / self._dt + 1e-9).astype(int), 0, len(t) - 1)
            eff[idx] = True
        eff.setflags(write=False)
        return t, eff

    def affected(self, name: str) -> Dict[str, float]:
        """Components whose recorded values carried this injector's tag, with the first time each was reached.
        This is observed propagation of the tag, which is passed on conservatively through decisions and
        physics; it is evidence of a possible causal path, not a proof of cause."""
        self.activation(name)
        return dict(sorted(self._reach.get(name, {}).items(), key=lambda kv: (kv[1], kv[0])))

    def affected_nodes(self, name: str) -> Dict[str, float]:
        """The same as :meth:`affected`, keyed by the identifiers of the structure graph (``dependbench.graph``)."""
        out: Dict[str, float] = {}
        for component, t in self.affected(name).items():
            node = node_of(component)
            out[node] = min(t, out.get(node, t))
        return dict(sorted(out.items(), key=lambda kv: (kv[1], kv[0])))

    def summary(self) -> List[Dict[str, Any]]:
        return [{"name": a.name, "point": a.point, "fault_type": a.fault_type, "configured": True, "activated": a.activated,
                 "effective": a.observed_effect, "scheduled_s": a.scheduled_s, "activated_s": a.activated_s,
                 "deactivated_s": a.deactivated_s, "first_modified_s": a.first_modified_s, "modified_count": a.modified_count}
                for a in self.activations]

    def digest_data(self) -> List[Any]:
        return [[a.name, a.point, [list(i) for i in a.intervals], a.modified_count, a.first_modified_s, a.last_modified_s]
                for a in self.activations]

    # ------------------------------------------------------------ persistence
    def to_dict(self) -> Dict[str, Any]:
        return {"configured": list(self.configured), "campaign_spec": self.campaign_spec,
                "activations": [a.to_dict() for a in self.activations], "log": list(self.log),
                "injection_clock": {"period_s": self._dt, "ticks": self._n + 1, "first_tick_s": 0.0},
                "affected": self._reach, "fiblock_version": FIBLOCK_VERSION}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], modification_times: Mapping[str, np.ndarray]) -> "FaultResults":
        acts = []
        for a in data["activations"]:
            a = dict(a)
            a["intervals"] = tuple((i[0], i[1]) for i in a["intervals"])
            acts.append(FaultActivation(**a))
        clock = data["injection_clock"]
        return cls(data["configured"], data["campaign_spec"], acts, data["log"], clock["period_s"], clock["ticks"] - 1,
                   modification_times, data["affected"])
