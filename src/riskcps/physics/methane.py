"""Methane in the pump station's atmosphere: a baseline release, ventilation
removal and episodic bursts."""
from __future__ import annotations

from dataclasses import dataclass

from ..core import Component, ComponentType


@dataclass(frozen=True)
class MethaneZoneType(ComponentType):
    """Parameters of the methane process. Concentration in percent by volume."""
    baseline_release: float = 0.0015   # % per second entering the zone (steady state = release / ventilation)
    ventilation: float = 0.003         # fraction removed per second (time constant about 5.5 min)
    burst_rate: float = 1.0 / 2400.0   # bursts per second (about 1.5 per hour)
    burst_size: float = 0.5            # mean concentration added by a burst, % (exponential)
    burst_duration: float = 120.0      # seconds over which a burst is released (0 = instantaneous)
    initial: float = 0.5               # %, mean of the initial concentration
    initial_std: float = 0.1           # %, spread of the initial concentration drawn per run (0 = fixed)


class MethaneZone(Component):
    """Concentration follows dm/dt = release - ventilation * m; a burst adds its
    size over ``burst_duration`` seconds (a release episode), instantly if 0."""
    domain = "physical"

    def __init__(self, sim, name: str, ctype: MethaneZoneType, dt: float):
        super().__init__(sim, name, ctype)
        self.dt = float(dt)
        self._burst_remaining = 0.0      # concentration still to be released by ongoing bursts, %
        self._burst_rate_now = 0.0       # % per second
        self.concentration = max(0.0, ctype.initial + ctype.initial_std * self.rng("initial").normal()) if ctype.initial_std > 0 else ctype.initial
        self.record("initial_concentration", self.concentration)

    def step(self) -> None:
        c = self.ctype
        rng = self.rng("release")
        m = self.concentration
        m += (c.baseline_release - c.ventilation * m) * self.dt
        if rng.random() < c.burst_rate * self.dt:
            burst = rng.exponential(c.burst_size)
            self.record("burst", burst)
            if c.burst_duration <= 0:
                m += burst
            else:
                self._burst_remaining += burst
                self._burst_rate_now = self._burst_remaining / c.burst_duration
        if self._burst_remaining > 0:
            release = min(self._burst_remaining, self._burst_rate_now * self.dt)
            m += release
            self._burst_remaining -= release
        self.concentration = max(0.0, m)
        self.record("concentration", self.concentration)
