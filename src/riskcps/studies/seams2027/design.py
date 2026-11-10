"""A candidate design x = (G_x, v_x, p_x) of the SEAMS 2027 study.

This is the study's own design vector. It is translated into a :class:`riskcps.Architecture` by
:meth:`Design.to_architecture`; the physical values of the component variants are those of the model
profile in use (the numbers listed in ``VARIANTS`` describe the legacy profile).

``v_x`` are categorical architecture and component choices, ``p_x`` numerical
parameters, ``G_x`` the typed dependency graph derived from them
(:mod:`.architecture`). Every choice below changes executable behaviour:
structural choices change which components and connections exist, component
variants change component parameters, numerical parameters change controller
and protection thresholds.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List

from ...architecture import Architecture
from ...profiles import LEGACY_PROFILE

# ----------------------------------------------------------------- categorical choices (v_x)
# Structural choices (define the architectural subspace) come first. Costs of
# components and links are not here: they belong to the client-side reward
# (:mod:`.reward`, architecture cost over the dependency graph).
VARIANTS: Dict[str, Dict[str, Dict[str, Any]]] = {
    # how the two sensor readings reach the controller
    "comm_topology": {
        "independent": {"structural": True, "description": "one link per sensor"},
        "shared":      {"structural": True, "description": "both sensors share one link (common dependency)"},
    },
    # an independent methane-protection path (own sensor + local interlock on the pump)
    "methane_interlock": {
        "none":  {"structural": True, "description": "protection only through the controller"},
        "local": {"structural": True, "description": "own methane sensor and local interlock cut the pump"},
    },
    # component variants (parameters of existing component types)
    "water_sensor_model": {
        "basic":   {"structural": False, "period": 10.0, "noise_std": 0.05},
        "precise": {"structural": False, "period": 5.0, "noise_std": 0.01},
    },
    "methane_sensor_model": {
        "basic":   {"structural": False, "period": 10.0, "noise_std": 0.05},
        "precise": {"structural": False, "period": 5.0, "noise_std": 0.01},
    },
    "link_model": {
        "slow": {"structural": False, "latency": 2.0},
        "fast": {"structural": False, "latency": 0.5},
    },
    # spin-up / spin-down are the pump's MECHANICAL response after electrical switching
    # (ASSUMED values, no reviewed source; a larger pump has more inertia). They affect
    # the hydraulic service (outflow), not the electrical safety state.
    "pump_model": {
        "standard": {"structural": False, "capacity": 0.02, "power": 5.0, "spin_up_time": 5.0, "spin_down_time": 15.0},
        "large":    {"structural": False, "capacity": 0.03, "power": 8.0, "spin_up_time": 8.0, "spin_down_time": 25.0},
    },
}
STRUCTURAL = [k for k, opts in VARIANTS.items() if next(iter(opts.values()))["structural"]]

# ----------------------------------------------------------------- numerical parameters (p_x)
# Defaults are the existing RiskCPS values. Ranges are versioned so that a revised
# design space can be added beside the original once the requirements are settled
# (14 Oct 2026: a provisional "calibrated" version was discarded together with all
# evidence produced under the defective requirements; see
# docs/SEAMS_REQUIREMENTS_ADVERSARIAL_VERIFICATION.md).
PARAMETER_RANGES: Dict[str, Dict[str, tuple]] = {
    "original": {"water_high": (1.5, 2.6), "water_low": (0.5, 1.4), "methane_inhibit": (0.6, 0.95),
                 "methane_release": (0.3, 0.75), "interlock_inhibit": (0.7, 0.95)},
}
DEFAULT_SPACE = "original"
PARAMETERS: Dict[str, Dict[str, Any]] = {
    "water_high":        {"default": 2.0, "range": PARAMETER_RANGES[DEFAULT_SPACE]["water_high"], "unit": "m",  "description": "start pumping at or above"},
    "water_low":         {"default": 1.0, "range": PARAMETER_RANGES[DEFAULT_SPACE]["water_low"], "unit": "m",  "description": "stop pumping at or below"},
    "methane_inhibit":   {"default": 0.8, "range": PARAMETER_RANGES[DEFAULT_SPACE]["methane_inhibit"], "unit": "%", "description": "controller inhibits the pump at or above"},
    "methane_release":   {"default": 0.6, "range": PARAMETER_RANGES[DEFAULT_SPACE]["methane_release"], "unit": "%", "description": "controller allows the pump again at or below"},
    "interlock_inhibit": {"default": 0.9, "range": PARAMETER_RANGES[DEFAULT_SPACE]["interlock_inhibit"], "unit": "%", "description": "local interlock cuts the pump at or above (active only with methane_interlock=local)"},
}


def parameter_ranges(space: str = DEFAULT_SPACE) -> Dict[str, tuple]:
    if space not in PARAMETER_RANGES:
        raise ValueError(f"unknown design-space version {space!r}; known: {sorted(PARAMETER_RANGES)}")
    return dict(PARAMETER_RANGES[space])


def random_design(rng, space: str = DEFAULT_SPACE, fixed: Dict[str, Any] = None, max_tries: int = 100) -> "Design":
    """One feasible design drawn uniformly (categorical options uniform, numerical
    uniform over the version's ranges; rejection for the ordering constraints).
    ``fixed`` pins decisions, e.g. the structural choices of a subspace."""
    ranges = parameter_ranges(space)
    fixed = fixed or {}
    for _ in range(max_tries):
        v = {k: fixed.get(k, rng.choice(list(opts))) for k, opts in VARIANTS.items()}
        p = {k: float(fixed.get(k, round(rng.uniform(*ranges[k]), 4))) for k in PARAMETERS}
        try:
            return Design(v, p)
        except ValueError:
            continue
    raise RuntimeError("no feasible design found")


@dataclass(frozen=True)
class Design:
    variants: Dict[str, str]
    parameters: Dict[str, float]

    def __post_init__(self):
        for k, v in self.variants.items():
            if k not in VARIANTS or v not in VARIANTS[k]:
                raise ValueError(f"unknown variant {k}={v!r}")
        for k in VARIANTS:
            if k not in self.variants:
                raise ValueError(f"missing variant {k}")
        for k in PARAMETERS:
            if k not in self.parameters:
                raise ValueError(f"missing parameter {k}")
        if self.parameters["water_low"] >= self.parameters["water_high"]:
            raise ValueError("water_low must be below water_high")
        if self.parameters["methane_release"] >= self.parameters["methane_inhibit"]:
            raise ValueError("methane_release must be below methane_inhibit")

    # ---- identities
    def to_dict(self) -> Dict[str, Any]:
        return {"variants": dict(self.variants), "parameters": dict(self.parameters)}

    @property
    def design_id(self) -> str:
        return "d_" + hashlib.sha256(json.dumps(self.to_dict(), sort_keys=True).encode()).hexdigest()[:12]

    @property
    def subspace_id(self) -> str:
        """Architectural subspace: the structural choices. The partitioning rule is a
        placeholder for an established method to be adopted later."""
        return "|".join(f"{k}={self.variants[k]}" for k in STRUCTURAL)

    @property
    def active_parameters(self) -> List[str]:
        """Parameters that influence behaviour under the current structural choices."""
        active = [k for k in PARAMETERS if k != "interlock_inhibit"]
        if self.variants["methane_interlock"] == "local":
            active.append("interlock_inhibit")
        return active

    def to_architecture(self, profile: str = LEGACY_PROFILE) -> Architecture:
        """The :class:`riskcps.Architecture` this design stands for. The study's design vector has no decision for
        the interlock's sensor (it follows the methane sensor, as in the study), the ventilation or the expiry
        policies; those take the profile's defaults (``hold_last`` everywhere under the legacy profile)."""
        v, p = self.variants, self.parameters
        make = Architecture.legacy if profile == LEGACY_PROFILE else Architecture
        return make(comm_topology=v["comm_topology"], methane_interlock=v["methane_interlock"],
                    water_sensor=v["water_sensor_model"], methane_sensor=v["methane_sensor_model"],
                    interlock_sensor=v["methane_sensor_model"], link=v["link_model"], pump=v["pump_model"],
                    water_high_m=p["water_high"], water_low_m=p["water_low"], methane_inhibit_pct=p["methane_inhibit"],
                    methane_release_pct=p["methane_release"], interlock_inhibit_pct=p["interlock_inhibit"],
                    interlock_hysteresis_pct=min(0.2, p["interlock_inhibit"]))

    def with_variant(self, name: str, value: str) -> "Design":
        return Design({**self.variants, name: value}, dict(self.parameters))

    def with_parameter(self, name: str, value: float) -> "Design":
        return Design(dict(self.variants), {**self.parameters, name: float(value)})

    def decisions(self) -> Dict[str, Any]:
        """All design decisions as one flat mapping (the items a model sees)."""
        return {**self.variants, **self.parameters}


def default_design(**overrides) -> Design:
    """The existing RiskCPS station: independent links, no interlock, basic components."""
    variants = {"comm_topology": "independent", "methane_interlock": "none", "water_sensor_model": "basic",
                "methane_sensor_model": "basic", "link_model": "fast", "pump_model": "standard"}
    parameters = {k: spec["default"] for k, spec in PARAMETERS.items()}
    for k, v in overrides.items():
        if k in VARIANTS:
            variants[k] = v
        elif k in PARAMETERS:
            parameters[k] = float(v)
        else:
            raise ValueError(f"unknown design decision {k}")
    return Design(variants, parameters)

