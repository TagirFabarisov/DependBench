"""The sump: a water reservoir fed by a stochastic inflow and drained by pumps."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List

from ..core import Component, ComponentType


@dataclass(frozen=True)
class SumpType(ComponentType):
    """Parameters of a sump. Units: metres, square metres, cubic metres per second."""
    area: float = 10.0                 # cross-section, m^2 (level rises by volume/area)
    inflow_mean: float = 0.005         # long-run mean inflow, m^3/s
    inflow_std: float = 0.002          # spread of the slow inflow variation, m^3/s
    inflow_correlation: float = 0.99   # persistence of the variation from one step to the next
    surge_rate: float = 1.0 / 5400.0   # sudden influx events per second (about 0.7 per hour)
    surge_volume: float = 3.0          # mean volume of a surge, m^3 (exponential)
    initial_level: float = 1.5         # m, mean of the initial level
    initial_level_std: float = 0.3     # m, spread of the initial level drawn per run (0 = fixed)


class Sump(Component):
    """Water level driven by inflow minus the outflow of the pumps attached to it.

    Inflow is a slowly varying random process (first-order autoregressive around
    the mean) plus occasional surges (Poisson arrivals, exponential volume).
    Outflow is asked from each attached pump every step, together with the fault
    tags the pump's behaviour carries, so the level record inherits them.
    """
    domain = "physical"

    def __init__(self, sim, name: str, ctype: SumpType, dt: float):
        super().__init__(sim, name, ctype)
        self.dt = float(dt)
        self.level = max(0.0, ctype.initial_level + ctype.initial_level_std * self.rng("initial").normal()) if ctype.initial_level_std > 0 else ctype.initial_level
        self.record("initial_level", self.level)
        self.inflow = ctype.inflow_mean
        self._pumps: List[object] = []

    def add_pump(self, pump) -> None:
        self._pumps.append(pump)

    def step(self) -> None:
        c = self.ctype
        rng = self.rng("inflow")
        rho = c.inflow_correlation
        self.inflow = max(0.0, c.inflow_mean + rho * (self.inflow - c.inflow_mean)
                          + c.inflow_std * math.sqrt(1.0 - rho * rho) * rng.normal())
        volume_in = self.inflow * self.dt
        if rng.random() < c.surge_rate * self.dt:
            surge = rng.exponential(c.surge_volume)
            volume_in += surge
            self.record("surge", surge)
        q_out, tags = 0.0, frozenset()
        for pump in self._pumps:
            q, ptags = pump.outflow(self.dt)
            q_out += q
            tags = tags | ptags
        volume_out = min(q_out * self.dt, self.level * c.area + volume_in)   # cannot pump a dry sump
        self.level = max(0.0, self.level + (volume_in - volume_out) / c.area)
        self.record("inflow", self.inflow)
        self.record("outflow", volume_out / self.dt, tags)
        self.record("level", self.level, tags)
