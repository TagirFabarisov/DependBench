"""Sensors: sample a physical quantity at their own rate and send the reading over a link.

Each sensor offers one injection point, ``<name>.reading``, where the measured
value passes before it is sent. A fault there alters what the controller will
see; the reading record carries the fault's name and so does the message.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..core import Component, ComponentType, Message


@dataclass(frozen=True)
class SensorType(ComponentType):
    period: float = 5.0        # seconds between samples
    noise_std: float = 0.0     # intrinsic measurement noise of this sensor model (not a fault)


class Sensor(Component):
    domain = "sensing"

    def __init__(self, sim, name: str, ctype: SensorType, quantity: str, source: Callable[[], float], link):
        super().__init__(sim, name, ctype)
        self.quantity = quantity          # what the reading is: "water_level", "methane"
        self.source = source              # how to read the true value
        self.link = link
        self.point = sim.hooks.declare(f"{name}.reading")
        sim.scheduler.every(ctype.period, self.sample, start=ctype.period)

    def sample(self) -> None:
        true_value = float(self.source())
        measured = true_value
        if self.ctype.noise_std > 0:
            measured += self.ctype.noise_std * self.rng("noise").normal()
        injected = self.sim.hooks.apply(self.point, measured)
        if injected.missing:
            self.record("reading", None, injected.tags)
            return
        self.record("reading", injected.value, injected.tags)
        self.link.send(Message(self.quantity, self.name, injected.value, self.t, injected.tags))
