"""The pump: runs when commanded, moves water out of the sump, uses energy.

Its effective capacity passes an injection point, ``<name>.capacity``, every
step, so a physical fault (loss of effectiveness, seizure) is a fault on that
parameter. The pump's state carries the tags of the command that set it, and
its outflow carries those tags plus any capacity fault, into the sump.

Three states are told apart and recorded every physics step:

- ``on``: the command word last received from the controller (controller output
  as it arrived; a command lost on the link never changes it);
- ``energized``: the motor's actual electrical state: supplied with power when
  the received command is ON and no independent protection (interlock) has cut
  it. Electrical switching is immediate on receipt; the only delays before it
  are sensing, controller period and link latency.
- ``operating``: the hydraulic state, delivering flow. The mechanical response
  lags the electrical state: flow begins ``spin_up_time`` seconds after
  energization and residual rotation keeps delivering flow for
  ``spin_down_time`` seconds after de-energization. Both are ASSUMED mechanical
  parameters (no reviewed source); with both at 0 (the default) ``operating``
  equals ``energized`` and behaviour is as before.

Methane-related electrical safety is judged on ``energized`` (actual motor
power), never on the command. Residual flow after de-energization is part of
the hydraulic service model (outflow), not of the electrical safety state.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from ..core import Component, ComponentType, Message
from ..control.pump_controller import ON


@dataclass(frozen=True)
class PumpType(ComponentType):
    capacity: float = 0.02      # m^3/s when operating
    power: float = 5.0          # kW when energized
    spin_up_time: float = 0.0   # s, mechanical: from energization to delivering flow (assumed)
    spin_down_time: float = 0.0  # s, mechanical: residual flow after de-energization (assumed)


class Pump(Component):
    domain = "actuation"

    def __init__(self, sim, name: str, ctype: PumpType):
        super().__init__(sim, name, ctype)
        self.on = False                     # commanded by the controller
        self.enabled = True                 # gate of an independent protection (interlock); True = free to run
        self.operating = False              # hydraulic state: delivering flow
        self._transition_since: Optional[float] = None   # when the hydraulic state began to follow a changed electrical state
        self.tags: frozenset = frozenset()
        self.energy = 0.0           # kWh consumed
        self.running_time = 0.0     # seconds energized
        self.operating_time = 0.0   # seconds physically delivering flow
        self.point = sim.hooks.declare(f"{name}.capacity")

    def receive(self, message: Message) -> None:
        self.on = (message.payload == ON)
        self.tags = message.tags
        self.record("on", self.on, self.tags)

    def _physical_state(self, energized: bool, dt: float) -> bool:
        """The hydraulic state follows the electrical one after the mechanical delay."""
        if energized == self.operating:
            self._transition_since = None
            return self.operating
        if self._transition_since is None:
            self._transition_since = self.t               # first step at which the changed energization is seen
        delay = self.ctype.spin_up_time if energized else self.ctype.spin_down_time
        if self.t - self._transition_since >= delay:      # the hydraulic state changes ``delay`` seconds later
            self.operating = energized
            self._transition_since = None
        return self.operating

    def outflow(self, dt: float) -> Tuple[float, frozenset]:
        """Flow delivered during a step of length ``dt`` and the tags it carries."""
        injected = self.sim.hooks.apply(self.point, self.ctype.capacity)
        capacity = 0.0 if injected.missing else float(injected.value)
        energized = self.on and self.enabled      # motor electrical state: received command ON and not cut by a protection
        operating = self._physical_state(energized, dt)
        q = capacity if operating else 0.0
        tags = self.tags | injected.tags          # the command's tags travel with the pump's state, on or off
        if energized:
            self.energy += self.ctype.power * dt / 3600.0
            self.running_time += dt
        if operating:
            self.operating_time += dt
        self.record("energized", energized, tags)
        self.record("operating", operating, tags)
        self.record("outflow", q, tags)
        return q, tags
