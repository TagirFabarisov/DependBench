"""The model profile: the named, versioned set of equations, stochastic laws and physical parameters.

There is one maintained profile, ``minepump_v2_illustrative``. Every number in it is an **illustrative
benchmark parameter**: none is measured mine data and none has been validated against an experiment.

Every quantity that influences dynamics has a name, a unit, a status and a validity rule in
:data:`PARAMETER_INFO`; the profile's values are in ``ModelProfile.parameters`` and ``.variants``.
A change of an equation, a stochastic law or a value is a new ``version`` of the profile.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Tuple

from .errors import InvalidArchitecture, InvalidConditions

DEFAULT_PROFILE = "minepump_v2_illustrative"

ILLUSTRATIVE = "illustrative"          # a benchmark value; not measured, not validated

# key -> (unit, lower bound, bound is inclusive, status, description)
PARAMETER_INFO: Dict[str, Tuple[str, float, bool, str, str]] = {
    # ---- environment (changed through Conditions.overrides)
    "station.volume_m3": ("m3", 0.0, False, ILLUSTRATIVE, "ventilated volume of the pump station"),
    "methane.background_m3_s": ("m3/s", 0.0, True, ILLUSTRATIVE, "steady methane emission into the station"),
    "methane.initial_mean_pct": ("%", 0.0, True, ILLUSTRATIVE, "mean of the initial methane concentration"),
    "methane.initial_std_pct": ("%", 0.0, True, ILLUSTRATIVE, "spread of the initial methane concentration"),
    "methane.release_duration_s": ("s", 0.0, False, ILLUSTRATIVE, "duration of a stochastic release episode, rectangular"),
    "methane.release_volume_scale_m3": ("m3", 0.0, False, ILLUSTRATIVE, "scale of the exponential law of a release's methane volume"),
    "methane.release_volume_cap_m3": ("m3", 0.0, False, ILLUSTRATIVE, "cap of a release's methane volume: min(Exp(scale), cap); a design proposal, not a geological maximum"),
    "sump.area_m2": ("m2", 0.0, False, ILLUSTRATIVE, "cross-section of the sump"),
    "sump.initial_level_mean_m": ("m", 0.0, True, ILLUSTRATIVE, "mean of the initial water level"),
    "sump.initial_level_std_m": ("m", 0.0, True, ILLUSTRATIVE, "spread of the initial water level"),
    "sump.inflow_correlation_time_s": ("s", 0.0, False, ILLUSTRATIVE, "correlation time of the slow inflow variation, -1/ln(0.99) s"),
    "sump.surge_rate_per_s": ("1/s", 0.0, True, ILLUSTRATIVE, "rate of sudden water influx events (Poisson in physical time)"),
    "sump.surge_volume_mean_m3": ("m3", 0.0, False, ILLUSTRATIVE, "mean volume of a surge (exponential)"),
    "sump.flood_level_m": ("m", 0.0, False, ILLUSTRATIVE, "level above which time is reported as overflow (an observation, no physical diversion)"),
    # ---- components (changed through Architecture.overrides)
    "ventilation.nominal_flow_m3_s": ("m3/s", 0.0, False, ILLUSTRATIVE, "fresh-air flow requested from and rated for the ventilation"),
    "ventilation.passive_flow_m3_s": ("m3/s", 0.0, True, ILLUSTRATIVE, "air flow that remains when the ventilation is not available"),
    "ventilation.response_time_s": ("s", 0.0, True, ILLUSTRATIVE, "first-order response time of the air flow; 0 = immediate"),
    "pump.rated_flow_m3_s": ("m3/s", 0.0, False, ILLUSTRATIVE, "discharge at full speed against the static head"),
    "pump.rated_power_kw": ("kW", 0.0, True, ILLUSTRATIVE, "electrical input while the motor is energized"),
    "pump.tau_up_s": ("s", 0.0, True, ILLUSTRATIVE, "time constant of the rotor speed while energized"),
    "pump.tau_down_s": ("s", 0.0, True, ILLUSTRATIVE, "time constant of the rotor speed while not energized"),
    "pump.shutoff_head_m": ("m", 0.0, False, ILLUSTRATIVE, "head at full speed and zero flow, H0"),
    "pump.static_head_m": ("m", 0.0, True, ILLUSTRATIVE, "static head the pump works against, Hs"),
    "water_sensor.period_s": ("s", 0.0, False, ILLUSTRATIVE, "sampling period of the water-level sensor"),
    "water_sensor.noise_std_m": ("m", 0.0, True, ILLUSTRATIVE, "standard deviation of the water-level sensor's white noise"),
    "methane_sensor.period_s": ("s", 0.0, False, ILLUSTRATIVE, "sampling period of the controller's methane sensor"),
    "methane_sensor.noise_std_pct": ("%", 0.0, True, ILLUSTRATIVE, "standard deviation of the methane sensor's white noise"),
    "interlock_sensor.period_s": ("s", 0.0, False, ILLUSTRATIVE, "sampling period of the interlock's own methane sensor"),
    "interlock_sensor.noise_std_pct": ("%", 0.0, True, ILLUSTRATIVE, "standard deviation of the interlock sensor's white noise"),
    "link.latency_s": ("s", 0.0, True, ILLUSTRATIVE, "delay of every communication link"),
    "controller.period_s": ("s", 0.0, False, ILLUSTRATIVE, "period of the supervisory controller's decisions"),
    "controller.stuck_after_s": ("s", 0.0, False, ILLUSTRATIVE, "time in one state after which the controller's `stuck` status flag is raised (a status only)"),
    "interlock.response_delay_s": ("s", 0.0, True, ILLUSTRATIVE, "delay between the interlock's decision and its gate"),
}

SCENARIOS: Dict[str, Dict[str, Any]] = {
    # inflow mean / spread (m3/s), methane release rate (1/s)
    "nominal": {"inflow_mean_m3_s": 0.005, "inflow_std_m3_s": 0.002, "methane_release_rate_per_s": 1.0 / 2400.0,
                "description": "reference water inflow and methane release rate"},
    "low_demand": {"inflow_mean_m3_s": 0.003, "inflow_std_m3_s": 0.0015, "methane_release_rate_per_s": 1.0 / 2400.0,
                   "description": "lower water inflow"},
    "high_demand": {"inflow_mean_m3_s": 0.010, "inflow_std_m3_s": 0.003, "methane_release_rate_per_s": 1.0 / 2400.0,
                    "description": "double water inflow"},
    "high_methane": {"inflow_mean_m3_s": 0.005, "inflow_std_m3_s": 0.002, "methane_release_rate_per_s": 1.0 / 900.0,
                     "description": "frequent methane releases"},
}

_SENSORS = {"basic": {"period_s": 10.0, "noise_std": 0.05}, "precise": {"period_s": 5.0, "noise_std": 0.01}}
_LINKS = {"slow": {"latency_s": 2.0}, "fast": {"latency_s": 0.5}}

_V2_PARAMETERS: Dict[str, Any] = {
    "station.volume_m3": 300.0,
    "methane.background_m3_s": 0.0045,
    "methane.initial_mean_pct": 0.5,
    "methane.initial_std_pct": 0.1,
    "methane.release_duration_s": 120.0,
    "methane.release_volume_scale_m3": 1.5,
    "methane.release_volume_cap_m3": 4.5,
    "sump.area_m2": 10.0,
    "sump.initial_level_mean_m": 1.5,
    "sump.initial_level_std_m": 0.3,
    "sump.inflow_correlation_time_s": -1.0 / math.log(0.99),
    "sump.surge_rate_per_s": 1.0 / 5400.0,
    "sump.surge_volume_mean_m3": 3.0,
    "sump.flood_level_m": 3.0,
    "ventilation.passive_flow_m3_s": 0.0,
    "ventilation.response_time_s": 0.0,
    "pump.shutoff_head_m": 12.0,
    "pump.static_head_m": 4.0,
    "controller.period_s": 5.0,
    "controller.stuck_after_s": 3600.0,
    "interlock.response_delay_s": 0.0,
}
_V2_VARIANTS: Dict[str, Dict[str, Dict[str, float]]] = {
    "water_sensor": {k: {"water_sensor.period_s": v["period_s"], "water_sensor.noise_std_m": v["noise_std"]} for k, v in _SENSORS.items()},
    "methane_sensor": {k: {"methane_sensor.period_s": v["period_s"], "methane_sensor.noise_std_pct": v["noise_std"]} for k, v in _SENSORS.items()},
    "interlock_sensor": {k: {"interlock_sensor.period_s": v["period_s"], "interlock_sensor.noise_std_pct": v["noise_std"]} for k, v in _SENSORS.items()},
    "link": {k: {"link.latency_s": v["latency_s"]} for k, v in _LINKS.items()},
    "pump": {"standard": {"pump.rated_flow_m3_s": 0.02, "pump.rated_power_kw": 5.0, "pump.tau_up_s": 5.0, "pump.tau_down_s": 5.0},
             "large": {"pump.rated_flow_m3_s": 0.03, "pump.rated_power_kw": 8.0, "pump.tau_up_s": 8.0, "pump.tau_down_s": 8.0}},
    "ventilation": {"baseline": {"ventilation.nominal_flow_m3_s": 0.9}},
}

@dataclass(frozen=True)
class ModelProfile:
    id: str
    version: str                    # physical-model version: changes whenever an equation, a law or a value changes
    equations_version: str
    provenance_status: str
    parameters: Mapping[str, Any]
    variants: Mapping[str, Mapping[str, Mapping[str, float]]]
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "version": self.version, "equations_version": self.equations_version,
                "provenance_status": self.provenance_status, "parameter_values": dict(self.parameters),
                "variants": {k: {o: dict(v) for o, v in opts.items()} for k, opts in self.variants.items()}}


PROFILES: Dict[str, ModelProfile] = {
    DEFAULT_PROFILE: ModelProfile(
        id=DEFAULT_PROFILE, version="2.0", equations_version="2026-11-10", provenance_status="illustrative_not_validated",
        parameters=_V2_PARAMETERS, variants=_V2_VARIANTS,
        description="gas balance of one well-mixed volume integrated exactly, ventilation component, release episodes as methane "
                    "inflow, rotor-speed pump with a head curve, message ages and timeouts, physical state committed at the end "
                    "of the step that starts when it is computed"),
}


def get_profile(name: str) -> ModelProfile:
    if name not in PROFILES:
        raise InvalidConditions(f"unknown model profile {name!r}; known profiles: {sorted(PROFILES)}")
    return PROFILES[name]


ENVIRONMENT_PREFIXES = ("station.", "methane.", "sump.")


def is_environment_key(key: str) -> bool:
    return key.startswith(ENVIRONMENT_PREFIXES)


def check_parameter(key: str, value: Any, profile: ModelProfile, error=InvalidArchitecture) -> float:
    """Validate one numerical parameter against its rule; returns it as a float."""
    known = set(profile.parameters) | {k for opts in profile.variants.values() for vals in opts.values() for k in vals}
    if key not in PARAMETER_INFO or key not in known:
        raise error(f"unknown parameter {key!r} for profile {profile.id!r}; settable parameters: {sorted(known)}")
    unit, low, inclusive, _, _ = PARAMETER_INFO[key]
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise error(f"parameter {key!r} must be a number in {unit}, got {value!r}") from None
    if isinstance(value, bool) or not math.isfinite(v):
        raise error(f"parameter {key!r} must be a finite number in {unit}, got {value!r}")
    if v < low or (v == low and not inclusive):
        raise error(f"parameter {key!r} = {v:g} {unit} is outside its valid range ({'>=' if inclusive else '>'} {low:g})")
    return v


def parameter_table(profile_name: str = DEFAULT_PROFILE):
    """Rows (key, value, unit, status, description) of every parameter of a profile, variants included."""
    profile = get_profile(profile_name)
    rows = []
    for key, value in profile.parameters.items():
        unit, _, _, status, text = PARAMETER_INFO[key]
        rows.append({"parameter": key, "value": value, "unit": unit, "status": status, "description": text, "variant": None})
    for decision, options in profile.variants.items():
        for option, values in options.items():
            for key, value in values.items():
                unit, _, _, status, text = PARAMETER_INFO[key]
                rows.append({"parameter": key, "value": value, "unit": unit, "status": status, "description": text,
                             "variant": f"{decision}={option}"})
    return rows
