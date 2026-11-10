"""The architecture of one mine-pump CPS: which components and connections exist,
which component variants are used, how the controller and the pump treat old
information, and the thresholds.

An :class:`Architecture` is immutable, validated when it is created, independent of
the random seed and of the operating conditions, and serialises to plain data with a
stable identity. Environmental quantities (inflow, methane release, station volume)
are *not* architectural choices; they belong to :class:`riskcps.Conditions`.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field, fields
from typing import Any, Dict, List, Mapping, Optional, Tuple

import numpy as np

from .errors import InvalidArchitecture
from .profiles import DEFAULT_PROFILE, PARAMETER_INFO, ModelProfile, check_parameter, get_profile, is_environment_key

ARCHITECTURE_SCHEMA = "riskcps-architecture-1"
HOLD_LAST, FAIL_SAFE = "hold_last", "fail_safe_on_timeout"

CATEGORICAL: Dict[str, Dict[str, Any]] = {
    "comm_topology": {"options": ("independent", "shared"), "default": "independent", "structural": True,
                      "description": "one link per sensor, or both sensors on one shared link (a common dependency)"},
    "methane_interlock": {"options": ("none", "local"), "default": "none", "structural": True,
                          "description": "optional independent protection: own methane sensor and a gate on the motor supply"},
    "water_sensor": {"options": ("basic", "precise"), "default": "basic", "structural": False,
                     "description": "water-level sensor variant (sampling period, noise)"},
    "methane_sensor": {"options": ("basic", "precise"), "default": "basic", "structural": False,
                       "description": "the controller's methane sensor variant"},
    "interlock_sensor": {"options": ("basic", "precise"), "default": "basic", "structural": False,
                         "description": "the interlock's own methane sensor variant, chosen independently (S07)",
                         "applicable_when": {"methane_interlock": "local"}},
    "link": {"options": ("fast", "slow"), "default": "fast", "structural": False,
             "description": "latency of every communication link"},
    "pump": {"options": ("standard", "large"), "default": "standard", "structural": False,
             "description": "pump variant (rated flow, rated power, rotor time constants)"},
    "ventilation": {"options": ("baseline",), "default": "baseline", "structural": False,
                    "description": "ventilation variant (rated fresh-air flow); other flows through overrides"},
    "methane_stale_policy": {"options": (FAIL_SAFE, HOLD_LAST), "default": FAIL_SAFE, "structural": False,
                             "description": "what the controller does when its methane reading is older than the timeout (S06)"},
    "water_stale_policy": {"options": (HOLD_LAST, FAIL_SAFE), "default": HOLD_LAST, "structural": False,
                           "description": "what the controller does when its water reading is older than the timeout (S06)"},
    "command_stale_policy": {"options": (FAIL_SAFE, HOLD_LAST), "default": FAIL_SAFE, "structural": False,
                             "description": "what the pump does when its last command is older than the timeout (S06)"},
    "interlock_stale_policy": {"options": (FAIL_SAFE, HOLD_LAST), "default": FAIL_SAFE, "structural": False,
                               "description": "what the interlock does when its own reading is older than the timeout (S07)",
                               "applicable_when": {"methane_interlock": "local"}},
}

# name -> (default, unit, search range or None, description, status)
NUMERICAL: Dict[str, Dict[str, Any]] = {
    "water_high_m": {"default": 2.0, "unit": "m", "range": (1.5, 2.6), "description": "controller starts pumping at or above"},
    "water_low_m": {"default": 1.0, "unit": "m", "range": (0.5, 1.4), "description": "controller stops pumping at or below"},
    "methane_inhibit_pct": {"default": 0.8, "unit": "%", "range": (0.6, 0.95), "description": "controller inhibits the pump at or above"},
    "methane_release_pct": {"default": 0.6, "unit": "%", "range": (0.3, 0.75), "description": "controller allows the pump again at or below"},
    "interlock_inhibit_pct": {"default": 0.9, "unit": "%", "range": (0.7, 0.95), "description": "interlock cuts the motor supply at or above (S07)",
                              "applicable_when": {"methane_interlock": "local"}},
    "interlock_hysteresis_pct": {"default": 0.2, "unit": "% points", "range": None,
                                 "description": "interlock releases at or below inhibit minus this (S07)",
                                 "applicable_when": {"methane_interlock": "local"}},
    "methane_timeout_s": {"default": 25.0, "unit": "s", "range": None, "description": "age at or beyond which the controller's methane reading is expired (S06, illustrative)"},
    "water_timeout_s": {"default": 30.0, "unit": "s", "range": None, "description": "age at or beyond which the controller's water reading is expired (S06, illustrative)"},
    "command_timeout_s": {"default": 25.0, "unit": "s", "range": None, "description": "age at or beyond which the pump's last command is expired (S06, illustrative)"},
    "interlock_timeout_s": {"default": 25.0, "unit": "s", "range": None,
                            "description": "age at or beyond which the interlock's own reading is expired (the methane-input timeout of S06 applied to the interlock)",
                            "applicable_when": {"methane_interlock": "local"}},
}
CONSTRAINTS = ("water_low_m < water_high_m", "methane_release_pct < methane_inhibit_pct",
               "0 <= interlock_hysteresis_pct <= interlock_inhibit_pct")


def _freeze_overrides(overrides) -> Tuple[Tuple[str, float], ...]:
    if overrides is None:
        return ()
    items = overrides.items() if isinstance(overrides, Mapping) else overrides
    out = {}
    for pair in items:
        try:
            key, value = pair
        except (TypeError, ValueError):
            raise InvalidArchitecture(f"overrides must map parameter names to numbers, got {pair!r}") from None
        if not isinstance(key, str) or key not in PARAMETER_INFO or is_environment_key(key):
            settable = sorted(k for k in PARAMETER_INFO if not is_environment_key(k))
            raise InvalidArchitecture(f"unknown component parameter {key!r} in overrides; settable: {settable}")
        if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)) or not math.isfinite(float(value)):
            raise InvalidArchitecture(f"override {key!r} must be a finite number, got {value!r}")
        out[key] = float(value)
    return tuple(sorted(out.items()))


@dataclass(frozen=True)
class Architecture:
    """All architectural choices of one candidate. ``Architecture()`` is the documented default:
    independent links, no interlock, basic sensors, fast links, standard pump, baseline ventilation,
    fail-safe on expired methane readings and commands, last water reading held."""
    comm_topology: str = "independent"
    methane_interlock: str = "none"
    water_sensor: str = "basic"
    methane_sensor: str = "basic"
    interlock_sensor: str = "basic"
    link: str = "fast"
    pump: str = "standard"
    ventilation: str = "baseline"
    methane_stale_policy: str = FAIL_SAFE
    water_stale_policy: str = HOLD_LAST
    command_stale_policy: str = FAIL_SAFE
    interlock_stale_policy: str = FAIL_SAFE
    water_high_m: float = 2.0
    water_low_m: float = 1.0
    methane_inhibit_pct: float = 0.8
    methane_release_pct: float = 0.6
    interlock_inhibit_pct: float = 0.9
    interlock_hysteresis_pct: float = 0.2
    methane_timeout_s: float = 25.0
    water_timeout_s: float = 30.0
    command_timeout_s: float = 25.0
    interlock_timeout_s: float = 25.0
    overrides: Any = field(default=())       # {"pump.rated_flow_m3_s": 0.025, ...}: component parameters, see riskcps.profiles

    def __post_init__(self):
        for name, spec in CATEGORICAL.items():
            value = getattr(self, name)
            if value not in spec["options"]:
                raise InvalidArchitecture(f"{name}={value!r} is not one of {list(spec['options'])}")
        for name, spec in NUMERICAL.items():
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float, np.integer, np.floating)) or not math.isfinite(float(value)):
                raise InvalidArchitecture(f"{name} must be a finite number in {spec['unit']}, got {value!r}")
            object.__setattr__(self, name, float(value))
            if float(value) < 0 or (float(value) == 0 and name != "interlock_hysteresis_pct"):
                raise InvalidArchitecture(f"{name} must be positive, got {value!r}")
        for name in ("methane_inhibit_pct", "methane_release_pct", "interlock_inhibit_pct"):
            if getattr(self, name) > 100.0:
                raise InvalidArchitecture(f"{name} is a percentage by volume (0..100), got {getattr(self, name)!r}")
        if self.water_low_m >= self.water_high_m:
            raise InvalidArchitecture(f"water_low_m ({self.water_low_m:g}) must be below water_high_m ({self.water_high_m:g})")
        if self.methane_release_pct >= self.methane_inhibit_pct:
            raise InvalidArchitecture(f"methane_release_pct ({self.methane_release_pct:g}) must be below methane_inhibit_pct ({self.methane_inhibit_pct:g})")
        if self.interlock_hysteresis_pct > self.interlock_inhibit_pct:
            raise InvalidArchitecture("interlock_hysteresis_pct must not exceed interlock_inhibit_pct (the release level would be negative)")
        object.__setattr__(self, "overrides", _freeze_overrides(self.overrides))

    # ------------------------------------------------------------- construction helpers
    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Architecture":
        """From plain data (as produced by :meth:`to_dict`, or any mapping of choices). Unknown keys are rejected."""
        names = {f.name for f in fields(cls)}
        data = dict(data.get("choices", data)) if isinstance(data, Mapping) else data
        unknown = sorted(set(data) - names)
        if unknown:
            raise InvalidArchitecture(f"unknown architecture choice(s) {unknown}; known: {sorted(names)}")
        return cls(**data)

    @classmethod
    def legacy(cls, **choices) -> "Architecture":
        """The default with every expiry policy at ``hold_last``: the only behaviour the ``legacy_2026`` profile has."""
        base = {"methane_stale_policy": HOLD_LAST, "water_stale_policy": HOLD_LAST, "command_stale_policy": HOLD_LAST,
                "interlock_stale_policy": HOLD_LAST}
        base.update(choices)
        return cls(**base)

    def replace(self, **changes) -> "Architecture":
        data = self.choices()
        data.update(changes)
        return Architecture.from_dict(data)

    # ---------------------------------------------------------------------- identity
    def choices(self) -> Dict[str, Any]:
        out = {f.name: getattr(self, f.name) for f in fields(self)}
        out["overrides"] = dict(self.overrides)
        return out

    @property
    def interlock_release_pct(self) -> float:
        return self.interlock_inhibit_pct - self.interlock_hysteresis_pct

    def canonical_json(self) -> str:
        return json.dumps({"schema": ARCHITECTURE_SCHEMA, "choices": self.choices()}, sort_keys=True, separators=(",", ":"))

    @property
    def architecture_id(self) -> str:
        return "a_" + hashlib.sha256(self.canonical_json().encode()).hexdigest()[:12]

    @property
    def structure_id(self) -> str:
        """The structural choices only (which components and connections exist)."""
        return "|".join(f"{k}={getattr(self, k)}" for k, s in CATEGORICAL.items() if s["structural"])

    def to_dict(self) -> Dict[str, Any]:
        return {"schema": ARCHITECTURE_SCHEMA, "architecture_id": self.architecture_id, "structure_id": self.structure_id,
                "choices": self.choices()}

    # ------------------------------------------------------------- resolved component values
    def component_values(self, profile: ModelProfile) -> Dict[str, Any]:
        """Every component parameter as it will be used: the profile's values, the selected
        variants, then the overrides. Raises :class:`InvalidArchitecture` for anything the
        profile cannot represent."""
        values: Dict[str, Any] = {k: v for k, v in profile.parameters.items() if not is_environment_key(k)}
        for decision, options in profile.variants.items():
            values.update(options[getattr(self, decision)])
        for key, value in self.overrides:
            values[key] = check_parameter(key, value, profile, InvalidArchitecture)
        for name in ("methane_stale_policy", "water_stale_policy", "command_stale_policy", "interlock_stale_policy"):
            if getattr(self, name) not in profile.stale_policies:
                raise InvalidArchitecture(
                    f"{name}={getattr(self, name)!r} is not available in profile {profile.id!r} "
                    f"(available: {list(profile.stale_policies)}); use Architecture.legacy(...) for the legacy profile")
        if profile.pump_law == "speed_and_head_curve" and values["pump.shutoff_head_m"] <= values["pump.static_head_m"]:
            raise InvalidArchitecture("pump.shutoff_head_m must exceed pump.static_head_m (otherwise the pump can never deliver)")
        if values["ventilation.passive_flow_m3_s"] > values["ventilation.nominal_flow_m3_s"]:
            raise InvalidArchitecture("ventilation.passive_flow_m3_s must not exceed ventilation.nominal_flow_m3_s")
        for name in NUMERICAL:
            values[f"architecture.{name}"] = getattr(self, name)
        values["architecture.interlock_release_pct"] = self.interlock_release_pct
        for name in CATEGORICAL:
            values[f"architecture.{name}"] = getattr(self, name)
        return values


# ------------------------------------------------------------------------------- design space
def design_space(profile: str = DEFAULT_PROFILE, ranges: Optional[Mapping[str, Tuple[float, float]]] = None) -> Dict[str, Any]:
    """The decisions an external method may vary, as plain JSON-compatible data.

    Each decision has a kind, its options or its numerical range, default, unit, when it is
    applicable, and whether it changes the structure. ``range`` is ``None`` for a numerical
    setting that can be set but for which no search range has been agreed; ``ranges`` lets the
    caller supply ranges of their own. No search policy is implied."""
    prof = get_profile(profile)
    ranges = dict(ranges or {})
    unknown = sorted(set(ranges) - set(NUMERICAL))
    if unknown:
        raise InvalidArchitecture(f"ranges given for unknown numerical decision(s) {unknown}; known: {sorted(NUMERICAL)}")
    decisions: List[Dict[str, Any]] = []
    for name, spec in CATEGORICAL.items():
        options = list(spec["options"])
        if name.endswith("_stale_policy"):
            options = [o for o in options if o in prof.stale_policies]
        decisions.append({"name": name, "kind": "categorical", "options": options,
                          "default": spec["default"] if spec["default"] in options else options[0],
                          "structural": spec["structural"], "unit": None, "applicable_when": spec.get("applicable_when"),
                          "description": spec["description"]})
    for name, spec in NUMERICAL.items():
        rng = ranges.get(name, spec["range"])
        decisions.append({"name": name, "kind": "numerical", "range": list(rng) if rng is not None else None,
                          "default": spec["default"], "structural": False, "unit": spec["unit"],
                          "applicable_when": spec.get("applicable_when"), "description": spec["description"]})
    overrides = sorted(k for k in set(prof.parameters) | {k for o in prof.variants.values() for v in o.values() for k in v}
                       if not is_environment_key(k))
    return {"schema": "riskcps-design-space-1", "model_profile": {"id": prof.id, "version": prof.version},
            "decisions": decisions, "constraints": list(CONSTRAINTS),
            "overrides": [{"name": k, "unit": PARAMETER_INFO[k][0], "status": PARAMETER_INFO[k][3],
                           "description": PARAMETER_INFO[k][4]} for k in overrides],
            "note": "values and ranges are illustrative benchmark settings, not validated mine data"}


def random_architecture(seed: int, fixed: Optional[Mapping[str, Any]] = None, profile: str = DEFAULT_PROFILE,
                        ranges: Optional[Mapping[str, Tuple[float, float]]] = None, max_tries: int = 200) -> Architecture:
    """One valid architecture drawn uniformly from :func:`design_space` (categorical options uniform,
    numerical decisions uniform over their range, decisions without a range at their default;
    rejection for the ordering constraints). ``fixed`` pins decisions. Deterministic in ``seed``."""
    space = design_space(profile, ranges)
    fixed = dict(fixed or {})
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 0x5EED_A2C4]))
    last_error: Optional[Exception] = None
    for _ in range(max_tries):
        choices: Dict[str, Any] = {}
        for d in space["decisions"]:
            if d["name"] in fixed:
                continue
            if d["kind"] == "categorical":
                choices[d["name"]] = d["options"][int(rng.integers(len(d["options"])))]
            elif d["range"] is not None:
                choices[d["name"]] = round(float(rng.uniform(*d["range"])), 4)
        choices.update(fixed)
        try:
            arch = Architecture.from_dict(choices)
            arch.component_values(get_profile(profile))
            return arch
        except InvalidArchitecture as e:
            last_error = e
            if any(k in str(e) for k in fixed):
                raise
    raise InvalidArchitecture(f"no valid architecture found in {max_tries} draws: {last_error}")
