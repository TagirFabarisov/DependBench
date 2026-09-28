"""Supervisory pump control with methane safety inhibition, as an explicit state machine.

The classic mine-pump logic: pump when the water is high, stop when it is low,
and never run the pump while methane is above the inhibition level. The
controller has five operating states:

    Stopped ──online──► Ready ──water high & methane safe──► Running
    Running ──water low──► WaterLowStopped ──water high──► Running
    Running ──methane high──► MethaneHighStopped ──methane released──► Ready
    any ──offline──► Stopped

Both thresholds have hysteresis (high/low for water, inhibit/release for
methane). The controller acts on the latest readings it received, whatever
their age or truth; it does not see the physical state. A watchdog raises the
``stuck`` flag when the controller stays in one state longer than
``stuck_after``. The command word passes an injection point,
``<name>.command``, before it is sent.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from ..core import Component, ComponentType, Message

ON = 1
OFF = 0

STOPPED, READY, RUNNING, WATER_LOW_STOPPED, METHANE_HIGH_STOPPED = (
    "Stopped", "Ready", "Running", "WaterLowStopped", "MethaneHighStopped")


@dataclass(frozen=True)
class PumpControllerType(ComponentType):
    period: float = 5.0            # seconds between decisions
    water_high: float = 2.0        # start pumping at or above, m
    water_low: float = 1.0         # stop pumping at or below, m
    methane_inhibit: float = 0.8   # inhibit the pump at or above, %
    methane_release: float = 0.6   # allow the pump again at or below, %
    stuck_after: float = 3600.0    # seconds in one state after which the controller is considered stuck


class PumpController(Component):
    domain = "control"

    def __init__(self, sim, name: str, ctype: PumpControllerType, link=None, online: bool = True):
        super().__init__(sim, name, ctype)
        self.link = link                              # to the pump; set after construction if needed
        self.online = online                          # the system-online input of the original controller
        self.latest: Dict[str, Tuple[float, frozenset, float]] = {}   # quantity -> (value, tags, t)
        self.state = STOPPED
        self.state_tags: frozenset = frozenset()
        self.t_state_entered = self.t
        self.stuck = False
        self.point = sim.hooks.declare(f"{name}.command")
        sim.scheduler.every(ctype.period, self.decide, start=ctype.period)

    # ---------------------------------------------------------------- inputs
    def receive(self, message: Message) -> None:
        self.latest[message.kind] = (float(message.payload), message.tags, self.t)
        self.record(f"received_{message.kind}", message.payload, message.tags)

    # ------------------------------------------------------------ transitions
    def _enter(self, state: str, tags: frozenset) -> None:
        if state != self.state:
            self.state = state
            self.t_state_entered = self.t
        self.state_tags = tags
        self.record("state", self.state, tags)

    def _next_state(self, h, m) -> str:
        c = self.ctype
        s = self.state
        if not self.online:
            return STOPPED
        if s == STOPPED:
            return READY
        if s == READY:
            return RUNNING if (h >= c.water_high and m < c.methane_inhibit) else READY
        if s == RUNNING:
            if m >= c.methane_inhibit:
                return METHANE_HIGH_STOPPED
            if h <= c.water_low:
                return WATER_LOW_STOPPED
            return RUNNING
        if s == WATER_LOW_STOPPED:
            if m >= c.methane_inhibit:
                return METHANE_HIGH_STOPPED
            return RUNNING if h >= c.water_high else WATER_LOW_STOPPED
        if s == METHANE_HIGH_STOPPED:
            return READY if m <= c.methane_release else METHANE_HIGH_STOPPED
        return s

    def decide(self) -> None:
        water = self.latest.get("water_level")
        methane = self.latest.get("methane")
        if water is None or methane is None:
            self._enter(READY if self.online else STOPPED, frozenset())
            return
        h, water_tags, _ = water
        m, methane_tags, _ = methane
        tags = water_tags | methane_tags
        self._enter(self._next_state(h, m), tags)
        self.stuck = (self.t - self.t_state_entered) > self.ctype.stuck_after
        self.record("stuck", self.stuck, self.state_tags)
        word = ON if self.state == RUNNING else OFF
        injected = self.sim.hooks.apply(self.point, word)
        if not injected.missing:
            word = injected.value
            tags = tags | injected.tags
        self.record("command", word, tags)
        if self.link is not None and not injected.missing:
            self.link.send(Message("command", self.name, word, self.t, tags))
