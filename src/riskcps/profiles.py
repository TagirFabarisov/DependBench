"""Model profiles: named, versioned sets of equations, stochastic laws and physical parameters.

Two profiles exist.

``minepump_v2_illustrative`` (the default) is the model of specification version 1.0
(decisions S02–S08, approved 10 November 2026). Every number in it is an
**illustrative benchmark parameter**: none is measured mine data and none has been
validated against an experiment.

``legacy_2026`` reproduces the physics of the code before the consolidation (branch
``SEAMS2027``, commit ``3089a32``): explicit-Euler methane with concentration bursts,
a pump that delivers full flow for a fixed time after losing power, readings and
commands held for ever, per-step inflow persistence and physical state committed one
step late. It exists only so that earlier results can be reproduced and compared. It
is marked ``legacy_unvalidated`` and is never the default.

Every quantity that influences dynamics has a name, a unit, a status and a validity
rule in :data:`PARAMETER_INFO`; a profile's values are in ``ModelProfile.parameters``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Tuple

from .errors import InvalidArchitecture, InvalidConditions

DEFAULT_PROFILE = "minepump_v2_illustrative"
LEGACY_PROFILE = "legacy_2026"

ILLUSTRATIVE = "illustrative"          # approved as a benchmark value; not measured, not validated
LEGACY = "legacy_unvalidated"          # value of the pre-consolidation code, kept for reproduction
ENGINEERING = "engineering"            # numerical / organisational setting without physical meaning

# key -> (unit, lower bound, bound is inclusive, status, description)
PARAMETER_INFO: Dict[str, Tuple[str, float, bool, str, str]] = {
    # ---- environment (changed through Conditions.overrides)
    "station.volume_m3": ("m3", 0.0, False, ILLUSTRATIVE, "ventilated volume of the pump station (S02)"),
    "methane.background_m3_s": ("m3/s", 0.0, True, ILLUSTRATIVE, "steady methane emission into the station (S02)"),
    "methane.initial_mean_pct": ("%", 0.0, True, ILLUSTRATIVE, "mean of the initial methane concentration (S02)"),
    "methane.initial_std_pct": ("%", 0.0, True, ILLUSTRATIVE, "spread of the initial methane concentration (S02)"),
    "methane.release_duration_s": ("s", 0.0, False, ILLUSTRATIVE, "duration of a stochastic release episode, rectangular (S03)"),
    "methane.release_volume_scale_m3": ("m3", 0.0, False, ILLUSTRATIVE, "scale of the exponential law of a release's methane volume (S03)"),
    "methane.release_volume_cap_m3": ("m3", 0.0, False, ILLUSTRATIVE, "cap of a release's methane volume: min(Exp(scale), cap); a design proposal, not a geological maximum (S03)"),
    "sump.area_m2": ("m2", 0.0, False, ILLUSTRATIVE, "cross-section of the sump"),
    "sump.initial_level_mean_m": ("m", 0.0, True, ILLUSTRATIVE, "mean of the initial water level"),
    "sump.initial_level_std_m": ("m", 0.0, True, ILLUSTRATIVE, "spread of the initial water level"),
    "sump.inflow_correlation_time_s": ("s", 0.0, False, ILLUSTRATIVE, "correlation time of the slow inflow variation; -1/ln(0.99) s keeps the earlier behaviour at a 1 s step (S08)"),
    "sump.surge_rate_per_s": ("1/s", 0.0, True, ILLUSTRATIVE, "rate of sudden water influx events (Poisson in physical time)"),
    "sump.surge_volume_mean_m3": ("m3", 0.0, False, ILLUSTRATIVE, "mean volume of a surge (exponential)"),
    "sump.flood_level_m": ("m", 0.0, False, ILLUSTRATIVE, "level above which time is reported as overflow (an observation, no physical diversion)"),
    # ---- components (changed through Architecture.overrides)
    "ventilation.nominal_flow_m3_s": ("m3/s", 0.0, False, ILLUSTRATIVE, "fresh-air flow requested from and rated for the ventilation (S02, S04)"),
    "ventilation.passive_flow_m3_s": ("m3/s", 0.0, True, ILLUSTRATIVE, "air flow that remains when the ventilation is not available (S04)"),
    "ventilation.response_time_s": ("s", 0.0, True, ILLUSTRATIVE, "first-order response time of the air flow; 0 = immediate (S04)"),
    "pump.rated_flow_m3_s": ("m3/s", 0.0, False, ILLUSTRATIVE, "discharge at full speed against the static head"),
    "pump.rated_power_kw": ("kW", 0.0, True, ILLUSTRATIVE, "electrical input while the motor is energized (S05)"),
    "pump.tau_up_s": ("s", 0.0, True, ILLUSTRATIVE, "time constant of the rotor speed while energized (S05)"),
    "pump.tau_down_s": ("s", 0.0, True, ILLUSTRATIVE, "time constant of the rotor speed while not energized (S05)"),
    "pump.shutoff_head_m": ("m", 0.0, False, ILLUSTRATIVE, "head at full speed and zero flow, H0 (S05)"),
    "pump.static_head_m": ("m", 0.0, True, ILLUSTRATIVE, "static head the pump works against, Hs (S05)"),
    "water_sensor.period_s": ("s", 0.0, False, ILLUSTRATIVE, "sampling period of the water-level sensor"),
    "water_sensor.noise_std_m": ("m", 0.0, True, ILLUSTRATIVE, "standard deviation of the water-level sensor's white noise"),
    "methane_sensor.period_s": ("s", 0.0, False, ILLUSTRATIVE, "sampling period of the controller's methane sensor"),
    "methane_sensor.noise_std_pct": ("%", 0.0, True, ILLUSTRATIVE, "standard deviation of the methane sensor's white noise"),
    "interlock_sensor.period_s": ("s", 0.0, False, ILLUSTRATIVE, "sampling period of the interlock's own methane sensor (S07)"),
    "interlock_sensor.noise_std_pct": ("%", 0.0, True, ILLUSTRATIVE, "standard deviation of the interlock sensor's white noise (S07)"),
    "link.latency_s": ("s", 0.0, True, ILLUSTRATIVE, "delay of every communication link"),
    "controller.period_s": ("s", 0.0, False, ILLUSTRATIVE, "period of the supervisory controller's decisions"),
    "controller.stuck_after_s": ("s", 0.0, False, ILLUSTRATIVE, "time in one state after which the controller's `stuck` status flag is raised (a status only)"),
    "interlock.response_delay_s": ("s", 0.0, True, ILLUSTRATIVE, "delay between the interlock's decision and its gate (S07)"),
    # ---- legacy_2026 only
    "methane.baseline_release_pct_per_s": ("%/s", 0.0, True, LEGACY, "legacy: rise of concentration per second"),
    "methane.ventilation_per_s": ("1/s", 0.0, True, LEGACY, "legacy: fraction of methane removed per second at nominal air flow"),
    "methane.burst_size_mean_pct": ("%", 0.0, False, LEGACY, "legacy: mean concentration added by a burst (unbounded exponential)"),
    "methane.burst_duration_s": ("s", 0.0, True, LEGACY, "legacy: time over which a burst is added"),
    "sump.inflow_correlation_per_step": ("1", 0.0, True, LEGACY, "legacy: persistence of the inflow per physics step (step-dependent)"),
    "pump.spin_up_time_s": ("s", 0.0, True, LEGACY, "legacy: delay from energization to full flow"),
    "pump.spin_down_time_s": ("s", 0.0, True, LEGACY, "legacy: time of full flow after de-energization"),
}

SCENARIOS: Dict[str, Dict[str, Any]] = {
    # the four operating scenarios of the earlier study, unchanged: inflow mean / spread (m3/s), release rate (1/s)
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

_LEGACY_PARAMETERS: Dict[str, Any] = {
    "station.volume_m3": 300.0,              # used only to express legacy amounts in m3; the legacy law itself has no volume
    "methane.baseline_release_pct_per_s": 0.0015,
    "methane.ventilation_per_s": 0.003,
    "methane.burst_size_mean_pct": 0.5,
    "methane.burst_duration_s": 120.0,
    "methane.initial_mean_pct": 0.5,
    "methane.initial_std_pct": 0.1,
    "sump.area_m2": 10.0,
    "sump.initial_level_mean_m": 1.5,
    "sump.initial_level_std_m": 0.3,
    "sump.inflow_correlation_per_step": 0.99,
    "sump.surge_rate_per_s": 1.0 / 5400.0,
    "sump.surge_volume_mean_m3": 3.0,
    "sump.flood_level_m": 3.0,
    "ventilation.passive_flow_m3_s": 0.0,
    "ventilation.response_time_s": 0.0,
    "controller.period_s": 5.0,
    "controller.stuck_after_s": 3600.0,
    "interlock.response_delay_s": 0.0,
}
_LEGACY_VARIANTS = dict(_V2_VARIANTS)
_LEGACY_VARIANTS["pump"] = {
    "standard": {"pump.rated_flow_m3_s": 0.02, "pump.rated_power_kw": 5.0, "pump.spin_up_time_s": 5.0, "pump.spin_down_time_s": 15.0},
    "large": {"pump.rated_flow_m3_s": 0.03, "pump.rated_power_kw": 8.0, "pump.spin_up_time_s": 8.0, "pump.spin_down_time_s": 25.0}}


@dataclass(frozen=True)
class ModelProfile:
    id: str
    version: str                    # physical-model version: changes whenever an equation, a law or a value changes
    equations_version: str
    provenance_status: str
    rng_schema: str                 # how random streams are named ("riskcps-v2" | "legacy-2026")
    timing: str                     # "commit_then_sense" | "legacy_one_step_lag"
    methane_law: str                # "exact_mass_balance" | "legacy_euler"
    pump_law: str                   # "speed_and_head_curve" | "legacy_full_flow_delay"
    inflow_law: str                 # "physical_time" | "legacy_per_step"
    stale_policies: Tuple[str, ...]
    parameters: Mapping[str, Any]
    variants: Mapping[str, Mapping[str, Mapping[str, float]]]
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "version": self.version, "equations_version": self.equations_version,
                "provenance_status": self.provenance_status, "rng_schema": self.rng_schema, "timing": self.timing,
                "methane_law": self.methane_law, "pump_law": self.pump_law, "inflow_law": self.inflow_law,
                "parameter_values": dict(self.parameters),
                "variants": {k: {o: dict(v) for o, v in opts.items()} for k, opts in self.variants.items()}}

    @property
    def is_legacy(self) -> bool:
        return self.id == LEGACY_PROFILE


PROFILES: Dict[str, ModelProfile] = {
    DEFAULT_PROFILE: ModelProfile(
        id=DEFAULT_PROFILE, version="2.0", equations_version="2026-11-10", provenance_status="illustrative_not_validated",
        rng_schema="riskcps-v2", timing="commit_then_sense", methane_law="exact_mass_balance",
        pump_law="speed_and_head_curve", inflow_law="physical_time",
        stale_policies=("hold_last", "fail_safe_on_timeout"), parameters=_V2_PARAMETERS, variants=_V2_VARIANTS,
        description="specification v1.0: gas balance of one well-mixed volume, ventilation component, release episodes as "
                    "methane inflow, rotor-speed pump with a head curve, message ages and timeouts"),
    LEGACY_PROFILE: ModelProfile(
        id=LEGACY_PROFILE, version="1.0", equations_version="2026-10-16", provenance_status=LEGACY,
        rng_schema="legacy-2026", timing="legacy_one_step_lag", methane_law="legacy_euler",
        pump_law="legacy_full_flow_delay", inflow_law="legacy_per_step",
        stale_policies=("hold_last",), parameters=_LEGACY_PARAMETERS, variants=_LEGACY_VARIANTS,
        description="physics of the code before the consolidation (commit 3089a32); for reproduction only"),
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
