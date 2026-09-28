"""Supervisory pump control with methane safety inhibition.

The classic mine-pump logic: pump when the water is high, stop when it is
low, and never run the pump while methane is above the inhibition level.
Both rules use hysteresis so the pump does not chatter. The controller acts on
the latest readings it received, whatever their age or truth; it does not see
the physical state. Its command word passes an injection point,
``<name>.command``, before it is sent.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from ..core import Component, ComponentType, Message

ON = 1
OFF = 0


@dataclass(frozen=True)
class PumpControllerType(ComponentType):
    period: float = 5.0            # seconds between decisions
    water_high: float = 2.0        # start pumping at or above, m
    water_low: float = 1.0         # stop pumping at or below, m
    methane_inhibit: float = 0.8   # inhibit the pump at or above, %
    methane_release: float = 0.6   # allow the pump again at or below, %


class PumpController(Component):
    domain = "control"

    def __init__(self, sim, name: str, ctype: PumpControllerType, link=None):
        super().__init__(sim, name, ctype)
        self.link = link                              # to the pump; set after construction if needed
        self.latest: Dict[str, Tuple[float, frozenset, float]] = {}   # quantity -> (value, tags, t)
        self.demand = False
        self.inhibited = False
        self.point = sim.hooks.declare(f"{name}.command")
        sim.scheduler.every(ctype.period, self.decide, start=ctype.period)

    def receive(self, message: Message) -> None:
        self.latest[message.kind] = (float(message.payload), message.tags, self.t)
        self.record(f"received_{message.kind}", message.payload, message.tags)

    def decide(self) -> None:
        c = self.ctype
        water = self.latest.get("water_level")
        methane = self.latest.get("methane")
        if water is None or methane is None:
            return                                    # nothing received yet
        h, water_tags, _ = water
        m, methane_tags, _ = methane
        if m >= c.methane_inhibit:
            self.inhibited = True
        elif m <= c.methane_release:
            self.inhibited = False
        if h >= c.water_high:
            self.demand = True
        elif h <= c.water_low:
            self.demand = False
        word = ON if (self.demand and not self.inhibited) else OFF
        tags = water_tags | methane_tags
        injected = self.sim.hooks.apply(self.point, word)
        if not injected.missing:
            word = injected.value
            tags = tags | injected.tags
        self.record("demand", self.demand, water_tags)
        self.record("inhibited", self.inhibited, methane_tags)
        self.record("command", word, tags)
        if self.link is not None and not injected.missing:
            self.link.send(Message("command", self.name, word, self.t, tags))
