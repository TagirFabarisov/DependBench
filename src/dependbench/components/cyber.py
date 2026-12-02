"""Sensing, communication, supervisory control and the independent methane interlock.

The controller and the interlock never see the plant: they act on the readings
delivered to them, each with the time it was sampled, and say explicitly what they
do when a reading is old (``hold_last`` or ``fail_safe_on_timeout``).
"""
from __future__ import annotations

import math
from collections import deque
from typing import Callable, Dict, Optional, Tuple

from ..core.message import NO_TAGS, Message
from ..core.scheduler import DECISION, DELIVERY, SENSING
from ..control import ControllerContext, ControllerObservation, controller_name
from ..errors import InvalidControllerLogic
from ..faults import MISSING, point
from ..recording import EVENT, STEP_INTERVAL, SignalInfo

STOPPED, READY, RUNNING, WATER_LOW_STOPPED, METHANE_HIGH_STOPPED = (
    "Stopped", "Ready", "Running", "WaterLowStopped", "MethaneHighStopped")
CONTROLLER_STATES = (STOPPED, READY, RUNNING, WATER_LOW_STOPPED, METHANE_HIGH_STOPPED)
FAIL_SAFE = "fail_safe_on_timeout"
_TRUE_SIGNAL = {"water_level": "sump.level_m", "methane": "methane.concentration_pct"}     # the true value a sensor samples


# ---------------------------------------------------------------------------------------- sensor
class Sensor:
    """Samples a physical quantity at its own period, adds its white noise and sends the reading.

    Two injection points: ``<name>.input_<unit>`` on the true value entering the sensor (the plant-to-sensor
    boundary) and ``<name>.reading_<unit>`` on the reading leaving it. A reading made absent by a fault is not
    sent. The noise draw is made at every sample whatever the faults do, so a fault never shifts the noise of
    later samples."""

    def __init__(self, sys, name: str, node: str, quantity: str, unit: str, suffix: str, source: Callable[[], Tuple[float, frozenset]],
                 source_node: str, receiver, receiver_node: str, period: float, noise_std: float,
                 receiver_points: Tuple[str, ...] = (), receiver_signals: Tuple[str, ...] = ()):
        self.sys, self.name, self.node, self.quantity = sys, name, node, quantity
        self.source, self.receiver = source, receiver
        self.period, self.noise_std = period, noise_std
        self.rng = sys.sim.rng(f"{name}.noise")
        self.samples = 0
        self.suppressed = 0
        rec = sys.rec
        self._p_input = sys.point(point(f"{name}.input_{suffix}", source_node, node, f"true {quantity} at the sensor", "float", unit, False,
                                        f"the true value entering {name} (plant-to-sensor boundary)"))
        self._p_reading = sys.point(point(f"{name}.reading_{suffix}", node, receiver_node, f"{quantity} reading", "float", unit, True,
                                          f"the reading leaving {name}"))
        self._s_reading = rec.sparse(SignalInfo(f"{name}.reading_{suffix}", unit, "float", node, EVENT, "measured",
                                                f"reading of {name} as sent (after noise and any fault); absent readings are not listed"))
        sys.connect(source_node, node, f"true {quantity}", unit, "float", f"sampled every {period:g} s", (f"{name}.input_{suffix}",),
                    signals=(_TRUE_SIGNAL[quantity],))
        sys.connect(node, receiver_node, f"{quantity} reading", unit, "float", "sent at the sampling instant",
                    (f"{name}.reading_{suffix}",) + tuple(receiver_points),
                    signals=(f"{name}.reading_{suffix}",) + tuple(receiver_signals))
        sys.sim.scheduler.every(period, self.sample, start=period, priority=SENSING)

    def sample(self) -> None:
        sys = self.sys
        t = sys.sim.scheduler.t
        value, tags = self.source()
        self.samples += 1
        if self._p_input is not None:
            value, tg = self._p_input(value, t)
            tags = tags | tg
        if self.noise_std > 0:
            value = value + self.noise_std * self.rng.normal()
        if self._p_reading is not None:
            value, tg = self._p_reading(value, t)
            tags = tags | tg
            if value is MISSING:
                self.suppressed += 1
                sys.rec.reach(self.name, tags, t)
                sys.rec.detail_event(t, self.name, "reading_absent", tags=tags)
                return
        if tags:
            sys.rec.reach(self.name, tags, t)
        if self._s_reading is not None:
            self._s_reading(t, value)
        sys.rec.detail_event(t, self.name, "reading", after=value, tags=tags)
        self.receiver.send(Message(self.quantity, self.name, value, t, tags))


# ------------------------------------------------------------------------------------------ link
class Link:
    """A communication link with a fixed latency.

    For each kind of content it carries there is a *payload* point (the number or Boolean inside the
    message: value faults) and there is one *message* point for the link (the delivery itself: loss, delay,
    repetition). A numerical fault on the payload keeps the message's creation time and tags; a fault on the
    message point never does arithmetic on the message."""

    def __init__(self, sys, name: str, receiver, receiver_node: str, latency: float,
                 payloads: Dict[str, Tuple[str, str, Optional[str]]], receiver_points: Tuple[str, ...] = (),
                 signals: Tuple[str, ...] = ()):
        self.sys, self.name, self.receiver, self.latency = sys, name, receiver, latency
        self.sent = self.delivered = self.dropped = 0
        self._p_payload = {}
        ids = []
        for kind, (pid, value_kind, unit) in payloads.items():
            self._p_payload[kind] = sys.point(point(pid, name, receiver_node, f"{kind} carried by {name}", value_kind, unit, False,
                                                    f"the {kind} value inside messages on {name}"))
            ids.append(pid)
        self._p_message = sys.point(point(f"{name}.message", name, receiver_node, "message delivery", "message", None, True,
                                          f"delivery of messages on {name} (loss, delay, repetition)"))
        ids.append(f"{name}.message")
        sys.connect(name, receiver_node, "delivered messages", None, "message", f"delivered {latency:g} s after sending",
                    tuple(ids) + tuple(receiver_points), signals=tuple(signals))

    def send(self, message: Message) -> None:
        sys = self.sys
        t = sys.sim.scheduler.t
        port = self._p_payload.get(message.kind)
        if port is not None:
            payload, tg = port(message.payload, t)
            if tg:
                message = message.with_payload(payload, tg)
        if self._p_message is not None:
            out, tg = self._p_message(message, t)
            if out is MISSING:
                self.dropped += 1
                sys.rec.reach(self.name, message.tags | tg, t)
                sys.rec.detail_event(t, self.name, "dropped", before=message.kind, tags=message.tags | tg)
                return
            message = out.with_tags(tg)             # may be an older message under a delay or a repetition
        self.sent += 1
        if message.tags:
            sys.rec.reach(self.name, message.tags, t)
        sys.rec.detail_event(t, self.name, "sent", after=message.kind, tags=message.tags)
        sys.sim.scheduler.after(self.latency, lambda m=message: self._deliver(m), DELIVERY)

    def _deliver(self, message: Message) -> None:
        self.delivered += 1
        self.sys.rec.detail_event(self.sys.sim.scheduler.t, self.name, "delivered", after=message.kind, tags=message.tags)
        self.receiver.receive(message)


# ------------------------------------------------------------------------------------ controller
class Controller:
    """Supervisory pump control: pump when the water is high, stop when it is low, never while methane is
    at or above the inhibition level. Five states:

        Stopped -> Ready -(water high and methane below inhibit)-> Running
        Running -(water low)-> WaterLowStopped -(water high)-> Running
        Running / WaterLowStopped -(methane at or above inhibit)-> MethaneHighStopped -(methane at or below release)-> Ready

    The controller decides every ``period`` seconds on the readings last delivered to it. Each reading has an
    age (now minus its sampling time); a reading whose age has reached the timeout is *expired*.
    ``hold_last`` keeps using it and reports it as stale. ``fail_safe_on_timeout`` stops trusting it: an
    expired methane reading is treated like methane at the inhibition level (no energization, command OFF);
    an expired water reading is treated like low water (no demand). Until both readings have arrived once,
    the controller waits in Ready and sends nothing. ``stuck`` is a status flag (too long in one state); it
    changes nothing.

    The decision can be taken by logic supplied by the user instead (``simulate(controller=...)``, see
    :mod:`dependbench.control`): everything around the decision (schedule, inputs with their injection points,
    recording of ages and expiry, the command's injection point, the command link) stays the same.
    """
    node = "supervisory_controller"

    def __init__(self, sys):
        self.sys = sys
        v, rec, arch = sys.values, sys.rec, sys.architecture
        self.period = v["controller.period_s"]
        self.stuck_after = v["controller.stuck_after_s"]
        self.water_high, self.water_low = arch.water_high_m, arch.water_low_m
        self.inhibit, self.release = arch.methane_inhibit_pct, arch.methane_release_pct
        self.methane_fail_safe = arch.methane_stale_policy == FAIL_SAFE
        self.water_fail_safe = arch.water_stale_policy == FAIL_SAFE
        self.methane_timeout, self.water_timeout = arch.methane_timeout_s, arch.water_timeout_s
        self.link = None
        self.latest: Dict[str, Tuple[float, frozenset, float, float]] = {}     # kind -> (value, tags, sampled, received)
        self.logic = getattr(sys, "controller_logic", None)        # None: the built-in five-state logic
        self.last_command: Optional[bool] = None
        if self.logic is not None:
            reset = getattr(self.logic, "reset", None)
            if callable(reset):
                reset(ControllerContext(
                    parameters={"period_s": self.period, "stuck_after_s": self.stuck_after, "water_high_m": self.water_high,
                                "water_low_m": self.water_low, "methane_inhibit_pct": self.inhibit, "methane_release_pct": self.release,
                                "methane_timeout_s": self.methane_timeout, "water_timeout_s": self.water_timeout,
                                "methane_stale_policy": arch.methane_stale_policy, "water_stale_policy": arch.water_stale_policy},
                    architecture=arch.choices(), horizon_s=sys.conditions.horizon_s, physics_dt_s=sys.dt,
                    rng=sys.sim.rng("controller.external")))
        self.state = STOPPED
        self.t_state_entered = 0.0
        self.stuck = False
        self.transitions = 0
        self.decisions = 0
        self._stale = {"water_level": False, "methane": False}
        self._p_in = {
            "water_level": sys.point(point("controller.water_input_m", "water_link" if not sys.shared else "sensor_link", self.node,
                                           "water reading as delivered", "float", "m", True, "the water reading as it reaches the controller")),
            "methane": sys.point(point("controller.methane_input_pct", "methane_link" if not sys.shared else "sensor_link", self.node,
                                       "methane reading as delivered", "float", "%", True, "the methane reading as it reaches the controller")),
        }
        self._p_command = sys.point(point("controller.command", self.node, "command_link", "pump command", "boolean", None, True,
                                          "the command word as the controller issues it (True = ON)"))
        self._s_in = {
            "water_level": rec.sparse(SignalInfo("controller.water_input_m", "m", "float", self.node, EVENT, "measured",
                                                 "water reading as delivered to the controller")),
            "methane": rec.sparse(SignalInfo("controller.methane_input_pct", "%", "float", self.node, EVENT, "measured",
                                             "methane reading as delivered to the controller")),
        }
        self._s_state = rec.sparse(SignalInfo("controller.state", None, "str", self.node, EVENT, "control", "controller state at each decision"))
        self._s_command = rec.sparse(SignalInfo("controller.command", None, "bool", self.node, EVENT, "control",
                                                "command issued at each decision (True = ON), after any fault on it"))
        self._s_mstale = rec.sparse(SignalInfo("controller.methane_stale", None, "bool", self.node, EVENT, "control",
                                               "methane reading expired at the decision"))
        self._s_wstale = rec.sparse(SignalInfo("controller.water_stale", None, "bool", self.node, EVENT, "control",
                                               "water reading expired at the decision"))
        self._s_mage = rec.sparse(SignalInfo("controller.methane_age_s", "s", "float", self.node, EVENT, "control",
                                             "age of the methane reading at the decision (NaN before the first)"))
        self._s_wage = rec.sparse(SignalInfo("controller.water_age_s", "s", "float", self.node, EVENT, "control",
                                             "age of the water reading at the decision (NaN before the first)"))
        self._s_stuck = rec.sparse(SignalInfo("controller.stuck", None, "bool", self.node, EVENT, "control",
                                              "status flag: longer than stuck_after in one state"))
        sys.connect(self.node, "command_link", "pump command", None, "boolean", f"issued every {self.period:g} s", ("controller.command",),
                    signals=("controller.command",))
        sys.sim.scheduler.every(self.period, self.decide, start=self.period, priority=DECISION)

    def receive(self, message: Message) -> None:
        sys = self.sys
        t = sys.sim.scheduler.t
        value, tags = message.payload, message.tags
        port = self._p_in[message.kind]
        if port is not None:
            value, tg = port(value, t)
            tags = tags | tg
            if value is MISSING:
                sys.rec.reach("controller", tags, t)
                sys.rec.detail_event(t, "controller", f"{message.kind}_not_received", tags=tags)
                return
        self.latest[message.kind] = (float(value), tags, message.t_sent, t)
        if self.logic is not None:
            on_reading = getattr(self.logic, "on_reading", None)
            if callable(on_reading):
                on_reading(message.kind, float(value), message.t_sent, t)
        if tags:
            sys.rec.reach("controller", tags, t)
        sink = self._s_in[message.kind]
        if sink is not None:
            sink(t, float(value))
        sys.rec.detail_event(t, "controller", f"received_{message.kind}", after=float(value), tags=tags)

    def _next_state(self, h: float, m: float) -> str:
        s = self.state
        if s == STOPPED:
            return READY
        if s == READY:
            return RUNNING if (h >= self.water_high and m < self.inhibit) else READY
        if s == RUNNING:
            if m >= self.inhibit:
                return METHANE_HIGH_STOPPED
            if h <= self.water_low:
                return WATER_LOW_STOPPED
            return RUNNING
        if s == WATER_LOW_STOPPED:
            if m >= self.inhibit:
                return METHANE_HIGH_STOPPED
            return RUNNING if h >= self.water_high else WATER_LOW_STOPPED
        if s == METHANE_HIGH_STOPPED:
            return READY if m <= self.release else METHANE_HIGH_STOPPED
        return s

    def _enter(self, state: str, t: float, tags) -> None:
        if state != self.state:
            self.sys.rec.event(t, "controller", "state", before=self.state, after=state, tags=tags)
            self.state = state
            self.t_state_entered = t
            self.transitions += 1
        if self._s_state is not None:
            self._s_state(t, state)

    def decide(self) -> None:
        sys = self.sys
        rec = sys.rec
        t = sys.sim.scheduler.t
        self.decisions += 1
        water = self.latest.get("water_level")
        methane = self.latest.get("methane")
        w_age = math.nan if water is None else t - water[2]
        m_age = math.nan if methane is None else t - methane[2]
        w_stale = water is not None and w_age >= self.water_timeout
        m_stale = methane is not None and m_age >= self.methane_timeout
        for kind, stale, age in (("water_level", w_stale, w_age), ("methane", m_stale, m_age)):
            if stale != self._stale[kind]:
                self._stale[kind] = stale
                rec.event(t, "controller", f"{kind}_reading_expired" if stale else f"{kind}_reading_fresh", after=age)
        if self._s_mstale is not None:
            self._s_mstale(t, m_stale)
        if self._s_wstale is not None:
            self._s_wstale(t, w_stale)
        if self._s_mage is not None:
            self._s_mage(t, m_age)
        if self._s_wage is not None:
            self._s_wage(t, w_age)
        if self.logic is not None:
            # a controller supplied by the user: it receives what this controller has received and returns the command
            tags = (water[1] if water is not None else NO_TAGS) | (methane[1] if methane is not None else NO_TAGS)
            out = self.logic.decide(ControllerObservation(
                time_s=t,
                water_level_m=None if water is None else water[0], water_sampled_s=None if water is None else water[2],
                water_received_s=None if water is None else water[3], water_age_s=w_age, water_expired=w_stale,
                methane_pct=None if methane is None else methane[0], methane_sampled_s=None if methane is None else methane[2],
                methane_received_s=None if methane is None else methane[3], methane_age_s=m_age, methane_expired=m_stale,
                last_command=self.last_command, decision=self.decisions))
            if out is not None and not isinstance(out, (bool, int)) and type(out).__name__ not in ("bool_", "bool"):
                raise InvalidControllerLogic(f"{controller_name(self.logic)}.decide must return True (ON), False (OFF) or None "
                                             f"(no command); got {out!r} at t = {t:g} s")
            self._enter(str(getattr(self.logic, "state", "External")), t, tags)
            self.stuck = (t - self.t_state_entered) > self.stuck_after
            if self._s_stuck is not None:
                self._s_stuck(t, self.stuck)
            rec.detail_event(t, "controller", "decision", after=self.state, tags=tags)
            rec.detail_event(t, "controller", "stuck", after=self.stuck, tags=tags)
            if out is None:
                rec.detail_event(t, "controller", "no_command", tags=tags)
                return
            word = bool(out)
        else:
            if water is None or methane is None:
                self._enter(READY, t, NO_TAGS)
                rec.detail_event(t, "controller", "decision", after=self.state)
                return
            h, m = water[0], methane[0]
            tags = water[1] | methane[1]
            if m_stale and self.methane_fail_safe:
                m = math.inf                     # not trusted: behave as at the inhibition level
            if w_stale and self.water_fail_safe:
                h = -math.inf                    # not trusted: no demand
            self._enter(self._next_state(h, m), t, tags)
            self.stuck = (t - self.t_state_entered) > self.stuck_after
            if self._s_stuck is not None:
                self._s_stuck(t, self.stuck)
            rec.detail_event(t, "controller", "decision", after=self.state, tags=tags)
            rec.detail_event(t, "controller", "stuck", after=self.stuck, tags=tags)
            word = self.state == RUNNING
        sent = True
        if self._p_command is not None:
            out, tg = self._p_command(word, t)
            if out is MISSING:
                sent = False
                rec.reach("controller", tags | tg, t)
            else:
                word = bool(out)
                tags = tags | tg
        if tags:
            rec.reach("controller", tags, t)
        if self._s_command is not None:
            self._s_command(t, word)
        self.last_command = word
        rec.detail_event(t, "controller", "command" if sent else "command_not_sent", after=word, tags=tags)
        if sent and self.link is not None:
            self.link.send(Message("command", "controller", word, t, tags))


# ------------------------------------------------------------------------------------- interlock
class Interlock:
    """Optional independent methane protection: its own sensor, wired directly, and a gate in the motor's supply.

    It inhibits when its reading is at or above ``inhibit`` and releases at or below ``release`` (hysteresis).
    Under ``fail_safe_on_timeout`` it also inhibits while it has no reading or its reading is expired.
    The decision ("enable", True = power permitted) passes the point ``interlock.enable``; after the response
    delay it sets the gate, whose state passes the point ``interlock.gate``. ``gate_open`` = True means the
    gate lets power through to the motor. The gate acts on the motor's supply only: not on the methane, not
    on the water, not on the controller. A fault on the gate or on the enable signal can therefore defeat the
    protection; nothing forces a safe state behind it.
    """
    node = "methane_interlock_gate"

    def __init__(self, sys):
        self.sys = sys
        v, rec, arch = sys.values, sys.rec, sys.architecture
        self.inhibit_level, self.release_level = arch.interlock_inhibit_pct, arch.interlock_release_pct
        self.fail_safe = arch.interlock_stale_policy == FAIL_SAFE
        self.timeout = arch.interlock_timeout_s
        self.delay = v["interlock.response_delay_s"]
        self.inhibiting = False
        self.reading: Optional[float] = None
        self.t_sampled: Optional[float] = None
        self.tags = NO_TAGS
        self.inhibit_steps = 0
        self._pending = deque()
        self._gate = not self.fail_safe        # before the first delayed decision arrives: the safe state under fail-safe
        self._last_inhibit = False
        self._p_input = sys.point(point("interlock.sensor_input_pct", "methane_interlock_sensor", self.node, "reading at the interlock",
                                        "float", "%", True, "the interlock sensor's reading as it reaches the interlock"))
        self._p_enable = sys.point(point("interlock.enable", self.node, self.node, "enable decision", "boolean", None, False,
                                         "the interlock's decision before the gate (True = power permitted)"))
        self._p_gate = sys.point(point("interlock.gate", self.node, "pump_motor", "gate state", "boolean", None, False,
                                       "the state of the gate in the motor's supply (True = lets power through)"))
        self._s_reading = rec.sparse(SignalInfo("interlock.sensor_reading_pct", "%", "float", self.node, EVENT, "measured",
                                                "methane reading as received by the interlock"))
        self._s_inhibit = rec.grid(SignalInfo("interlock.inhibit", None, "bool", self.node, STEP_INTERVAL, "control",
                                              "interlock demands that the motor be without power (reading high, or expired under fail-safe)"))
        self._s_gate = rec.grid(SignalInfo("interlock.gate_open", None, "bool", self.node, STEP_INTERVAL, "electrical",
                                           "gate lets power through to the motor (True) during the step"))
        self._s_age = rec.grid(SignalInfo("interlock.input_age_s", "s", "float", self.node, STEP_INTERVAL, "control",
                                          "age of the interlock's reading (NaN before the first)"))
        sys.connect(self.node, "pump_motor", "supply gate", None, "boolean",
                    f"evaluated every physics step, {self.delay:g} s response delay", ("interlock.enable", "interlock.gate"),
                    signals=("interlock.gate_open", "interlock.inhibit"))

    # the sensor's "link": a direct wire, no latency
    def send(self, message: Message) -> None:
        sys = self.sys
        t = sys.sim.scheduler.t
        value, tags = message.payload, message.tags
        if self._p_input is not None:
            value, tg = self._p_input(value, t)
            tags = tags | tg
            if value is MISSING:
                sys.rec.reach("interlock", tags, t)
                sys.rec.detail_event(t, "interlock", "reading_not_received", tags=tags)
                return
        value = float(value)
        self.reading, self.t_sampled, self.tags = value, message.t_sent, tags
        before = self.inhibiting
        if not self.inhibiting and value >= self.inhibit_level:
            self.inhibiting = True
        elif self.inhibiting and value <= self.release_level:
            self.inhibiting = False
        if tags:
            sys.rec.reach("interlock", tags, t)
        if self._s_reading is not None:
            self._s_reading(t, value)
        sys.rec.detail_event(t, "interlock", "reading_evaluated", before=before, after=self.inhibiting, tags=tags)

    def permit(self, clock: float, label: float) -> Tuple[bool, frozenset]:
        """Gate state for the physics step starting at ``clock``: True = power may reach the motor."""
        sys = self.sys
        age = math.nan if self.t_sampled is None else clock - self.t_sampled
        expired = self.fail_safe and (self.t_sampled is None or age >= self.timeout)
        inhibit = self.inhibiting or expired
        if inhibit != self._last_inhibit:
            sys.rec.event(clock, "interlock", "inhibit" if inhibit else "release",
                          after={"reading_pct": self.reading, "age_s": None if math.isnan(age) else age, "expired": expired}, tags=self.tags)
            self._last_inhibit = inhibit
        tags = self.tags
        enable = not inhibit
        if self._p_enable is not None:
            enable, tg = self._p_enable(enable, clock)
            enable = bool(enable)
            tags = tags | tg
        if self.delay > 0.0:
            self._pending.append((clock + self.delay, enable))
            while self._pending and self._pending[0][0] <= clock:
                self._gate = self._pending.popleft()[1]
            gate = self._gate
        else:
            gate = enable
        if self._p_gate is not None:
            gate, tg = self._p_gate(gate, clock)
            gate = bool(gate)
            tags = tags | tg
        if inhibit:
            self.inhibit_steps += 1
        if tags:
            sys.rec.reach("interlock", tags, label)
        if self._s_inhibit is not None:
            self._s_inhibit(inhibit)
        if self._s_gate is not None:
            self._s_gate(gate)
        if self._s_age is not None:
            self._s_age(age)
        return gate, tags
