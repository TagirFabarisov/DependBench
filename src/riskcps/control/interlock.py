"""An independent methane interlock: a local protection that cuts the pump
when its own methane reading is too high, without the controller or the links.

The interlock is fed by its own sensor through a direct connection (it offers
``send``/``receive`` like a zero-latency link, so a ``Sensor`` can be wired to
it unchanged). Above ``inhibit`` it disables the pump, at or below ``release``
it enables it again. It is the smallest credible form of an independent
methane-protection path: a second sensing path and a local safety function.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core import Component, ComponentType, Message


@dataclass(frozen=True)
class MethaneInterlockType(ComponentType):
    inhibit: float = 0.8     # disable the pump at or above, %
    release: float = 0.6     # enable the pump again at or below, %


class MethaneInterlock(Component):
    domain = "control"

    def __init__(self, sim, name: str, ctype: MethaneInterlockType, pump):
        super().__init__(sim, name, ctype)
        self.pump = pump
        self.inhibiting = False

    def send(self, message: Message) -> None:     # the sensor's "link": direct, no delay
        self.receive(message)

    def receive(self, message: Message) -> None:
        m = float(message.payload)
        if not self.inhibiting and m >= self.ctype.inhibit:
            self.inhibiting = True
        elif self.inhibiting and m <= self.ctype.release:
            self.inhibiting = False
        self.pump.enabled = not self.inhibiting
        self.record("inhibit", self.inhibiting, message.tags)
