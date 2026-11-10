"""Deprecated entry points of the first runnable slice: ``StationConfig``, ``run_station``, ``build_station``.

They are kept for a transition period and run **only the ``legacy_2026`` physics**, through the same
core as everything else (:func:`riskcps.simulate`). New work should use ``riskcps.simulate`` with an
:class:`riskcps.Architecture` and :class:`riskcps.Conditions`.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import List, Optional

from .api import simulate
from .architecture import Architecture
from .compat import LEGACY_POINT_NAMES, legacy_trace
from .conditions import Conditions
from .core import Trace
from .profiles import LEGACY_PROFILE
from .requirements.original import (FailSafeShutdown, FloodProtection, MethaneSafety, NonStuck, Property, PumpReactivity, Verdict,
                                    evaluate)


@dataclass(frozen=True)
class SumpType:
    area: float = 10.0
    inflow_mean: float = 0.005
    inflow_std: float = 0.002
    inflow_correlation: float = 0.99
    surge_rate: float = 1.0 / 5400.0
    surge_volume: float = 3.0
    initial_level: float = 1.5
    initial_level_std: float = 0.3


@dataclass(frozen=True)
class MethaneZoneType:
    baseline_release: float = 0.0015
    ventilation: float = 0.003
    burst_rate: float = 1.0 / 2400.0
    burst_size: float = 0.5
    burst_duration: float = 120.0
    initial: float = 0.5
    initial_std: float = 0.1


@dataclass(frozen=True)
class SensorType:
    period: float = 5.0
    noise_std: float = 0.0


@dataclass(frozen=True)
class PumpControllerType:
    period: float = 5.0
    water_high: float = 2.0
    water_low: float = 1.0
    methane_inhibit: float = 0.8
    methane_release: float = 0.6
    stuck_after: float = 3600.0


@dataclass(frozen=True)
class PumpType:
    capacity: float = 0.02
    power: float = 5.0
    spin_up_time: float = 0.0
    spin_down_time: float = 0.0


@dataclass(frozen=True)
class DirectLinkType:
    latency: float = 0.5


@dataclass
class StationConfig:
    """Parameters of the first runnable slice (legacy physics). See :func:`run_station`."""
    dt: float = 1.0
    sump: SumpType = field(default_factory=SumpType)
    methane: MethaneZoneType = field(default_factory=MethaneZoneType)
    water_sensor: SensorType = field(default_factory=SensorType)
    methane_sensor: SensorType = field(default_factory=SensorType)
    controller: PumpControllerType = field(default_factory=PumpControllerType)
    pump: PumpType = field(default_factory=PumpType)
    link: DirectLinkType = field(default_factory=DirectLinkType)
    flood_level: float = 3.0
    methane_critical: float = 1.0
    reactivity_deadline: float = 60.0
    shutdown_deadline: float = 30.0

    def properties(self) -> List[Property]:
        c = self.controller
        return [MethaneSafety(self.methane_critical), FloodProtection(self.flood_level),
                PumpReactivity(c.water_high, c.methane_release, self.reactivity_deadline),
                FailSafeShutdown(c.water_low, c.methane_inhibit, self.shutdown_deadline), NonStuck()]

    def architecture(self) -> Architecture:
        c, p = self.controller, self.pump
        return Architecture.legacy(
            water_high_m=c.water_high, water_low_m=c.water_low, methane_inhibit_pct=c.methane_inhibit,
            methane_release_pct=c.methane_release,
            overrides={"water_sensor.period_s": self.water_sensor.period, "water_sensor.noise_std_m": self.water_sensor.noise_std,
                       "methane_sensor.period_s": self.methane_sensor.period, "methane_sensor.noise_std_pct": self.methane_sensor.noise_std,
                       "link.latency_s": self.link.latency, "controller.period_s": c.period, "controller.stuck_after_s": c.stuck_after,
                       "pump.rated_flow_m3_s": p.capacity, "pump.rated_power_kw": p.power, "pump.spin_up_time_s": p.spin_up_time,
                       "pump.spin_down_time_s": p.spin_down_time})

    def conditions(self, until: float) -> Conditions:
        s, m = self.sump, self.methane
        return Conditions(profile=LEGACY_PROFILE, horizon_s=until, physics_dt_s=self.dt, inflow_mean_m3_s=s.inflow_mean,
                          inflow_std_m3_s=s.inflow_std, methane_release_rate_per_s=m.burst_rate,
                          overrides={"sump.area_m2": s.area, "sump.inflow_correlation_per_step": s.inflow_correlation,
                                     "sump.surge_rate_per_s": s.surge_rate, "sump.surge_volume_mean_m3": s.surge_volume,
                                     "sump.initial_level_mean_m": s.initial_level, "sump.initial_level_std_m": s.initial_level_std,
                                     "sump.flood_level_m": self.flood_level,
                                     "methane.baseline_release_pct_per_s": m.baseline_release, "methane.ventilation_per_s": m.ventilation,
                                     "methane.burst_size_mean_pct": m.burst_size, "methane.burst_duration_s": m.burst_duration,
                                     "methane.initial_mean_pct": m.initial, "methane.initial_std_pct": m.initial_std})


class _PumpView:
    def __init__(self, result):
        self.energy = result.metrics["pump_electrical_energy_kwh"]
        self.running_time = result.metrics["motor_energized_s"]
        self.operating_time = float(result.signal("pump.hydraulic_active")[1].sum() * result.times["physics_dt_s"])


class LegacyRun:
    """What ``run_station`` returns in place of the earlier simulation object: the :class:`riskcps.Result`
    (``.result``), the pump totals the viewers read (``.components['pump']``) and the injection point names."""

    def __init__(self, result=None, points: Optional[List[str]] = None):
        self.result = result
        self.components = {"pump": _PumpView(result)} if result is not None else {}
        self._points = list(points or [])

    def injection_points(self) -> List[str]:
        return list(self._points)


def _legacy_points(architecture: Architecture) -> List[str]:
    from .api import injection_points
    active = {p.id for p in injection_points(architecture, LEGACY_PROFILE) if p.active_in_architecture}
    return [old for old, new in LEGACY_POINT_NAMES.items() if new in active]


def _warn():
    warnings.warn("riskcps.station (StationConfig, run_station, build_station) is deprecated and runs the legacy_2026 physics only; "
                  "use riskcps.simulate with riskcps.Architecture and riskcps.Conditions", DeprecationWarning, stacklevel=3)


def build_station(config: StationConfig, seed: int) -> LegacyRun:
    """Deprecated. Returns an object that lists the station's injection points under their earlier names."""
    _warn()
    return LegacyRun(None, _legacy_points(config.architecture()))


def run_station(config: StationConfig, seed: int, until: float, injector=None):
    """Deprecated. Runs the legacy physics through :func:`riskcps.simulate` and returns ``(run, trace, verdicts)``:
    a :class:`LegacyRun`, the record-list trace, and the verdicts of the original five monitors (which now judge
    the motor's electrical state, not the received command)."""
    _warn()
    arch = config.architecture()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)          # earlier point names are expected here
        result = simulate(arch, config.conditions(until), injector, seed=seed, record="all")
    trace = legacy_trace(result)
    if injector is not None and hasattr(injector, "log"):             # the caller's campaign object receives the log, as before
        try:
            injector.log.clear()
            from fiblock import InjectionRecord
            named = {inj.name: inj.point for inj in injector.injectors}       # the point names the caller used
            for r in result.faults.log:
                injector.log.record(InjectionRecord(**dict(r, point=named.get(r["injector"], r["point"]))))
        except Exception:
            pass
    return LegacyRun(result, _legacy_points(arch)), trace, evaluate(trace, config.properties())
