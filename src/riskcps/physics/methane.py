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
    initial: float = 0.5               # %


class MethaneZone(Component):
    """Concentration follows dm/dt = release - ventilation * m, with bursts added instantly."""
    domain = "physical"

    def __init__(self, sim, name: str, ctype: MethaneZoneType, dt: float):
        super().__init__(sim, name, ctype)
        self.dt = float(dt)
        self.concentration = ctype.initial

    def step(self) -> None:
        c = self.ctype
        rng = self.rng("release")
        m = self.concentration
        m += (c.baseline_release - c.ventilation * m) * self.dt
        if rng.random() < c.burst_rate * self.dt:
            burst = rng.exponential(c.burst_size)
            m += burst
            self.record("burst", burst)
        self.concentration = max(0.0, m)
        self.record("concentration", self.concentration)
