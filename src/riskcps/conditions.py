"""Operating conditions (the environment of an execution) and the exogenous inputs
drawn from them.

:class:`Conditions` says which model profile is used, which operating scenario,
for how long, on which time grid, and may fix or schedule environmental inputs.
:func:`generate_exogenous` turns conditions and a seed into the *exogenous
scenario*: the initial state, the water inflow of every step, the surges and the
methane release events. It depends on nothing else: not on the architecture, not
on faults. Two executions with the same conditions and seed therefore share their
exogenous inputs exactly, whatever the design does with them; what they share is
recorded as digests so that a pair can be checked instead of assumed.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field, fields
from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np

from .core.simulation import stream
from .errors import InvalidConditions
from .profiles import (DEFAULT_PROFILE, PARAMETER_INFO, SCENARIOS, ModelProfile, check_parameter, get_profile,
                       is_environment_key)

CONDITIONS_SCHEMA = "riskcps-conditions-1"
_MAX_RESAMPLE = 1000


@dataclass(frozen=True)
class ReleaseEvent:
    """A temporary methane inflow: ``total_volume_m3`` of methane released at a constant
    rate during ``[onset_s, onset_s + duration_s)``. Overlapping events add."""
    event_id: str
    onset_s: float
    duration_s: float
    total_volume_m3: float

    @property
    def rate_m3_s(self) -> float:
        return self.total_volume_m3 / self.duration_s

    @property
    def end_s(self) -> float:
        return self.onset_s + self.duration_s

    def to_dict(self) -> Dict[str, Any]:
        return {"event_id": self.event_id, "onset_s": self.onset_s, "duration_s": self.duration_s,
                "total_volume_m3": self.total_volume_m3, "rate_m3_s": self.rate_m3_s}


def _number(name, value, low=None, strict=False, allow_none=False):
    if value is None and allow_none:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)) or not math.isfinite(float(value)):
        raise InvalidConditions(f"{name} must be a finite number, got {value!r}")
    v = float(value)
    if low is not None and (v < low or (strict and v == low)):
        raise InvalidConditions(f"{name} must be {'>' if strict else '>='} {low:g}, got {v:g}")
    return v


@dataclass(frozen=True)
class Conditions:
    """Environment of an execution. ``Conditions()`` is the nominal scenario of the default
    (illustrative) profile, 7,200 s on a 1 s physics grid.

    ``scenario`` selects the inflow statistics and the methane release rate
    (``riskcps.profiles.SCENARIOS``); the three ``*_m3_s`` / ``*_per_s`` fields override them.
    ``release_events`` adds deterministic methane releases ``(onset_s, duration_s, total_volume_m3)``;
    with ``stochastic_releases=False`` they are the only ones. ``ventilation_schedule`` is an external
    input ``(time_s, requested_flow_m3_s)``: from that time on, that air flow is requested (recorded as
    an external input; there is no automatic ventilation control). ``initial_level_m`` /
    ``initial_methane_pct`` fix the initial state instead of drawing it. ``methane_thresholds_pct`` are
    the levels for which time above is reported. ``overrides`` changes environmental parameters of the
    profile, e.g. ``{"station.volume_m3": 400.0}``.
    """
    profile: str = DEFAULT_PROFILE
    scenario: str = "nominal"
    horizon_s: float = 7200.0
    physics_dt_s: float = 1.0
    inflow_mean_m3_s: Optional[float] = None
    inflow_std_m3_s: Optional[float] = None
    methane_release_rate_per_s: Optional[float] = None
    stochastic_releases: bool = True
    release_events: Any = ()
    ventilation_schedule: Any = ()
    initial_level_m: Optional[float] = None
    initial_methane_pct: Optional[float] = None
    methane_thresholds_pct: Any = (1.0,)
    overrides: Any = field(default=())

    def __post_init__(self):
        prof = get_profile(self.profile)
        if self.scenario not in SCENARIOS:
            raise InvalidConditions(f"unknown scenario {self.scenario!r}; known scenarios: {sorted(SCENARIOS)}")
        object.__setattr__(self, "horizon_s", _number("horizon_s", self.horizon_s, 0.0, strict=True))
        object.__setattr__(self, "physics_dt_s", _number("physics_dt_s", self.physics_dt_s, 0.0, strict=True))
        n = self.horizon_s / self.physics_dt_s
        if abs(n - round(n)) > 1e-9 * max(1.0, n) or round(n) < 1:
            raise InvalidConditions(f"horizon_s ({self.horizon_s:g}) must be a whole number of physics steps of {self.physics_dt_s:g} s")
        for name in ("inflow_mean_m3_s", "inflow_std_m3_s", "methane_release_rate_per_s"):
            object.__setattr__(self, name, _number(name, getattr(self, name), 0.0, allow_none=True))
        object.__setattr__(self, "initial_level_m", _number("initial_level_m", self.initial_level_m, 0.0, allow_none=True))
        m0 = _number("initial_methane_pct", self.initial_methane_pct, 0.0, allow_none=True)
        if m0 is not None and m0 > 100.0:
            raise InvalidConditions(f"initial_methane_pct is a percentage by volume (0..100), got {m0:g}")
        object.__setattr__(self, "initial_methane_pct", m0)
        if not isinstance(self.stochastic_releases, bool):
            raise InvalidConditions("stochastic_releases must be True or False")
        events = []
        for i, ev in enumerate(self.release_events or ()):
            try:
                onset, duration, volume = ev
            except (TypeError, ValueError):
                raise InvalidConditions(f"release_events[{i}] must be (onset_s, duration_s, total_volume_m3), got {ev!r}") from None
            events.append((_number(f"release_events[{i}].onset_s", onset, 0.0),
                           _number(f"release_events[{i}].duration_s", duration, 0.0, strict=True),
                           _number(f"release_events[{i}].total_volume_m3", volume, 0.0)))
        object.__setattr__(self, "release_events", tuple(events))
        if events and prof.methane_law != "exact_mass_balance":
            raise InvalidConditions(f"release_events (methane inflow in m3) are not available in profile {prof.id!r}, "
                                    "whose bursts are concentration steps")
        schedule = []
        for i, entry in enumerate(self.ventilation_schedule or ()):
            try:
                t, q = entry
            except (TypeError, ValueError):
                raise InvalidConditions(f"ventilation_schedule[{i}] must be (time_s, requested_flow_m3_s), got {entry!r}") from None
            schedule.append((_number(f"ventilation_schedule[{i}].time_s", t, 0.0),
                             _number(f"ventilation_schedule[{i}].requested_flow_m3_s", q, 0.0)))
        object.__setattr__(self, "ventilation_schedule", tuple(sorted(schedule)))
        thresholds = tuple(sorted({_number("methane_thresholds_pct", x, 0.0) for x in self.methane_thresholds_pct}))
        if 1.0 not in thresholds:
            thresholds = tuple(sorted(thresholds + (1.0,)))        # the default metric methane_time_above_1pct_s always exists
        object.__setattr__(self, "methane_thresholds_pct", thresholds)
        items = self.overrides.items() if isinstance(self.overrides, Mapping) else (self.overrides or ())
        ov = {}
        for pair in items:
            try:
                key, value = pair
            except (TypeError, ValueError):
                raise InvalidConditions(f"overrides must map parameter names to numbers, got {pair!r}") from None
            if not isinstance(key, str) or key not in PARAMETER_INFO or not is_environment_key(key):
                settable = sorted(k for k in prof.parameters if is_environment_key(k))
                raise InvalidConditions(f"unknown environmental parameter {key!r} in overrides; settable: {settable}")
            ov[key] = check_parameter(key, value, prof, InvalidConditions)
        object.__setattr__(self, "overrides", tuple(sorted(ov.items())))
        values = self.environment_values()
        if prof.methane_law == "exact_mass_balance":
            if values["methane.release_volume_cap_m3"] > values["station.volume_m3"]:
                raise InvalidConditions("methane.release_volume_cap_m3 cannot exceed station.volume_m3")
        if prof.inflow_law == "legacy_per_step":
            if values["sump.surge_rate_per_s"] * self.physics_dt_s > 1.0 or values["methane_release_rate_per_s"] * self.physics_dt_s > 1.0:
                raise InvalidConditions("legacy profile: an event rate times the physics step exceeds 1 (per-step event probability)")
            if not 0.0 <= values["sump.inflow_correlation_per_step"] < 1.0:
                raise InvalidConditions("sump.inflow_correlation_per_step must be in [0, 1)")

    # ------------------------------------------------------------------ derived
    @property
    def n_steps(self) -> int:
        return int(round(self.horizon_s / self.physics_dt_s))

    @property
    def model_profile(self) -> ModelProfile:
        return get_profile(self.profile)

    def environment_values(self) -> Dict[str, Any]:
        """Every environmental parameter as it will be used (profile, scenario, then overrides)."""
        prof = get_profile(self.profile)
        values: Dict[str, Any] = {k: v for k, v in prof.parameters.items() if is_environment_key(k)}
        values.update(dict(self.overrides))
        sc = SCENARIOS[self.scenario]
        for name in ("inflow_mean_m3_s", "inflow_std_m3_s", "methane_release_rate_per_s"):
            values[name] = getattr(self, name) if getattr(self, name) is not None else sc[name]
        if not self.stochastic_releases:
            values["methane_release_rate_per_s"] = 0.0
        return values

    def replace(self, **changes) -> "Conditions":
        data = {f.name: getattr(self, f.name) for f in fields(self)}
        data["overrides"] = dict(self.overrides)
        data.update(changes)
        return Conditions(**data)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Conditions":
        names = {f.name for f in fields(cls)}
        data = dict(data.get("settings", data))
        unknown = sorted(set(data) - names)
        if unknown:
            raise InvalidConditions(f"unknown condition(s) {unknown}; known: {sorted(names)}")
        return cls(**data)

    def settings(self) -> Dict[str, Any]:
        out = {f.name: getattr(self, f.name) for f in fields(self)}
        out["overrides"] = dict(self.overrides)
        for k in ("release_events", "ventilation_schedule", "methane_thresholds_pct"):
            out[k] = [list(x) if isinstance(x, tuple) else x for x in out[k]]
        return out

    def canonical_json(self) -> str:
        return json.dumps({"schema": CONDITIONS_SCHEMA, "settings": self.settings()}, sort_keys=True, separators=(",", ":"))

    @property
    def conditions_digest(self) -> str:
        return "c_" + hashlib.sha256(self.canonical_json().encode()).hexdigest()[:12]

    def to_dict(self) -> Dict[str, Any]:
        prof = get_profile(self.profile)
        return {"schema": CONDITIONS_SCHEMA, "conditions_digest": self.conditions_digest, "settings": self.settings(),
                "parameters": self.environment_values(),
                "model_profile": {"id": prof.id, "version": prof.version, "provenance_status": prof.provenance_status}}


# ------------------------------------------------------------------------------ exogenous inputs
@dataclass(frozen=True)
class Exogenous:
    """The exogenous inputs of one execution, fixed before it starts."""
    seed: int
    dt: float
    n_steps: int
    initial_level_m: float
    initial_methane_pct: float
    inflow_m3_s: np.ndarray                      # background inflow during step k (k = 0 .. n-1)
    surge_m3: np.ndarray                         # surge volume entering during step k
    surges: Tuple[Tuple[float, float], ...]      # (time_s, volume_m3)
    releases: Tuple[ReleaseEvent, ...]           # methane release events (exact law)
    legacy_bursts: Tuple[Tuple[int, float], ...]  # legacy law: (step index, concentration added in %)
    ventilation_schedule: Tuple[Tuple[float, float], ...]
    source_event_digest: str                     # methane source events only
    exogenous_scenario_id: str                   # everything above


def _hex(x: float) -> str:
    return float(x).hex()


def _truncated_normal(rng, mean: float, std: float, low: float, high: float, what: str) -> float:
    """A normal draw kept only if it lies in the physical range: out-of-range draws are drawn again
    (never clipped); after a bounded number of tries the conditions are rejected."""
    if std <= 0:
        if not low <= mean <= high:
            raise InvalidConditions(f"{what}: mean {mean:g} is outside the physical range [{low:g}, {high:g}]")
        return float(mean)
    for _ in range(_MAX_RESAMPLE):
        x = mean + std * rng.normal()
        if low <= x <= high:
            return float(x)
    raise InvalidConditions(f"{what}: no value in [{low:g}, {high:g}] in {_MAX_RESAMPLE} draws from N({mean:g}, {std:g}^2)")


def _poisson_times(rng, rate: float, horizon: float) -> List[float]:
    times, t = [], 0.0
    if rate <= 0:
        return times
    while True:
        t += rng.exponential(1.0 / rate)
        if t >= horizon:
            return times
        times.append(float(t))


def generate_exogenous(conditions: Conditions, seed: int) -> Exogenous:
    """Draw the exogenous scenario of ``conditions`` for ``seed``. Deterministic; independent of
    architecture and faults; identical in every process."""
    prof = conditions.model_profile
    v = conditions.environment_values()
    seed = int(seed)
    dt, n = conditions.physics_dt_s, conditions.n_steps
    schema = prof.rng_schema
    mean, std = v["inflow_mean_m3_s"], v["inflow_std_m3_s"]
    inflow = np.empty(n)
    surge = np.zeros(n)
    surges: List[Tuple[float, float]] = []
    releases: List[ReleaseEvent] = []
    bursts: List[Tuple[int, float]] = []

    if prof.inflow_law == "legacy_per_step":
        # exactly the draws of the pre-consolidation code: per step one normal, one uniform, an exponential on a surge
        if conditions.initial_level_m is not None:
            level0 = conditions.initial_level_m
        elif v["sump.initial_level_std_m"] > 0:
            level0 = max(0.0, v["sump.initial_level_mean_m"] + v["sump.initial_level_std_m"] * stream(seed, schema, "environment", "initial_level").normal())
        else:
            level0 = v["sump.initial_level_mean_m"]
        rng = stream(seed, schema, "environment", "inflow")
        rho = v["sump.inflow_correlation_per_step"]
        scale = std * math.sqrt(1.0 - rho * rho)
        p_surge = v["sump.surge_rate_per_s"] * dt
        x = mean
        for k in range(n):
            x = max(0.0, mean + rho * (x - mean) + scale * rng.normal())
            inflow[k] = x
            if rng.random() < p_surge:
                vol = float(rng.exponential(v["sump.surge_volume_mean_m3"]))
                surge[k] = vol
                surges.append(((k + 1) * dt, vol))
    else:
        level0 = conditions.initial_level_m if conditions.initial_level_m is not None else _truncated_normal(
            stream(seed, schema, "environment", "initial_level"), v["sump.initial_level_mean_m"], v["sump.initial_level_std_m"],
            0.0, math.inf, "initial water level")
        rng = stream(seed, schema, "environment", "inflow")
        rho = math.exp(-dt / v["sump.inflow_correlation_time_s"])
        scale = std * math.sqrt(1.0 - rho * rho)
        z = rng.normal(size=n)
        x = mean
        for k in range(n):
            x = max(0.0, mean + rho * (x - mean) + scale * z[k])     # truncated at zero, as before
            inflow[k] = x
        times = _poisson_times(stream(seed, schema, "environment", "surge_times"), v["sump.surge_rate_per_s"], conditions.horizon_s)
        vols = stream(seed, schema, "environment", "surge_volumes").exponential(v["sump.surge_volume_mean_m3"], size=len(times))
        for t, vol in zip(times, vols):
            k = min(n - 1, int(math.floor(t / dt)))          # the step (k dt, (k+1) dt] that contains the event
            surge[k] += float(vol)
            surges.append((t, float(vol)))

    if prof.methane_law == "legacy_euler":
        if conditions.initial_methane_pct is not None:
            m0 = conditions.initial_methane_pct
        elif v["methane.initial_std_pct"] > 0:
            m0 = max(0.0, v["methane.initial_mean_pct"] + v["methane.initial_std_pct"] * stream(seed, schema, "environment", "initial_methane").normal())
        else:
            m0 = v["methane.initial_mean_pct"]
        rng = stream(seed, schema, "environment", "methane_release")
        p_burst = v["methane_release_rate_per_s"] * dt
        for k in range(n):
            if rng.random() < p_burst:
                bursts.append((k, float(rng.exponential(v["methane.burst_size_mean_pct"]))))
    else:
        m0 = conditions.initial_methane_pct if conditions.initial_methane_pct is not None else _truncated_normal(
            stream(seed, schema, "environment", "initial_methane"), v["methane.initial_mean_pct"], v["methane.initial_std_pct"],
            0.0, 100.0, "initial methane concentration")
        onsets = _poisson_times(stream(seed, schema, "environment", "release_onsets"), v["methane_release_rate_per_s"], conditions.horizon_s)
        vols = stream(seed, schema, "environment", "release_volumes").exponential(v["methane.release_volume_scale_m3"], size=len(onsets))
        cap = v["methane.release_volume_cap_m3"]
        for i, (t, vol) in enumerate(zip(onsets, vols)):
            releases.append(ReleaseEvent(f"stochastic-{i + 1:04d}", t, v["methane.release_duration_s"], float(min(vol, cap))))
        for i, (onset, duration, volume) in enumerate(conditions.release_events):
            releases.append(ReleaseEvent(f"scheduled-{i + 1:04d}", onset, duration, volume))
        releases.sort(key=lambda e: (e.onset_s, e.event_id))

    source = json.dumps({"law": prof.methane_law,
                         "releases": [[e.event_id, _hex(e.onset_s), _hex(e.duration_s), _hex(e.total_volume_m3)] for e in releases],
                         "bursts": [[k, _hex(s)] for k, s in bursts]}, separators=(",", ":"))
    source_digest = "s_" + hashlib.sha256(source.encode()).hexdigest()[:16]
    h = hashlib.sha256()
    h.update(json.dumps([prof.id, prof.version, _hex(dt), n, _hex(level0), _hex(m0), source_digest,
                         [[_hex(a), _hex(b)] for a, b in conditions.ventilation_schedule]]).encode())
    h.update(np.ascontiguousarray(inflow).tobytes())
    h.update(np.ascontiguousarray(surge).tobytes())
    inflow.setflags(write=False)
    surge.setflags(write=False)
    return Exogenous(seed=seed, dt=dt, n_steps=n, initial_level_m=float(level0), initial_methane_pct=float(m0),
                     inflow_m3_s=inflow, surge_m3=surge, surges=tuple(surges), releases=tuple(releases),
                     legacy_bursts=tuple(bursts), ventilation_schedule=conditions.ventilation_schedule,
                     source_event_digest=source_digest, exogenous_scenario_id="x_" + h.hexdigest()[:16])
