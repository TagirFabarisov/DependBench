"""The pump: runs when commanded, moves water out of the sump, uses energy.

Its effective capacity passes an injection point, ``<name>.capacity``, every
step, so a physical fault (loss of effectiveness, seizure) is a fault on that
parameter. The pump's state carries the tags of the command that set it, and
its outflow carries those tags plus any capacity fault, into the sump.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

from ..core import Component, ComponentType, Message
from ..control.pump_controller import ON


@dataclass(frozen=True)
class PumpType(ComponentType):
    capacity: float = 0.02      # m^3/s when running
    power: float = 5.0          # kW when running


class Pump(Component):
    domain = "actuation"

    def __init__(self, sim, name: str, ctype: PumpType):
        super().__init__(sim, name, ctype)
        self.on = False                     # commanded by the controller
        self.enabled = True                 # gate of an independent protection (interlock); True = free to run
        self.tags: frozenset = frozenset()
        self.energy = 0.0           # kWh consumed
        self.running_time = 0.0     # seconds
        self.point = sim.hooks.declare(f"{name}.capacity")

    def receive(self, message: Message) -> None:
        self.on = (message.payload == ON)
        self.tags = message.tags
        self.record("on", self.on, self.tags)

    def outflow(self, dt: float) -> Tuple[float, frozenset]:
        """Flow delivered during a step of length ``dt`` and the tags it carries."""
        injected = self.sim.hooks.apply(self.point, self.ctype.capacity)
        capacity = 0.0 if injected.missing else float(injected.value)
        energized = self.on and self.enabled      # actually running: commanded on and not cut by a protection
        q = capacity if energized else 0.0
        tags = self.tags | injected.tags          # the command's tags travel with the pump's state, on or off
        if energized:
            self.energy += self.ctype.power * dt / 3600.0
            self.running_time += dt
        self.record("energized", energized, tags)
        self.record("outflow", q, tags)
        return q, tags
