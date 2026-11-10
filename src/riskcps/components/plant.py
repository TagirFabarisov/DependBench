"""The physical side of the mine-pump CPS: sump, methane-bearing atmosphere,
ventilation, and the pump (motor and hydraulics).

Units throughout: seconds, metres, cubic metres, cubic metres per second, kilowatts.
Methane concentration is a volume fraction inside the methane component and a
percentage by volume at every public boundary.

The equations of the default profile are those of specification 03 and 04. They are
a deliberately small model with illustrative parameters; nothing here has been
validated against measurements.
"""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

from ..core.message import NO_TAGS
from ..errors import SimulationError
from ..faults import MISSING, point
from ..recording import STEP_END, STEP_INTERVAL, SignalInfo


# ------------------------------------------------------------------------------------ pure physics
def methane_step(c: float, air_flow: float, methane_flow: float, volume: float, h: float) -> Tuple[float, float]:
    """Exact solution of ``V dc/dt = q - (Q + q) c`` over ``h`` seconds with constant ``Q`` and ``q``.

    Returns ``(c_next, exhausted_m3)`` where ``exhausted_m3`` is the methane carried out during the
    interval, ``(Q + q) * integral(c dt)``, also in closed form."""
    a = (air_flow + methane_flow) / volume
    if a <= 0.0:
        return c, 0.0
    c_inf = methane_flow / (air_flow + methane_flow)
    decay = math.exp(-a * h)
    c_next = c_inf + (c - c_inf) * decay
    integral_c = c_inf * h + (c - c_inf) * (-math.expm1(-a * h)) / a
    return c_next, (air_flow + methane_flow) * integral_c


def pump_flow(speed_fraction: float, rated_flow: float, shutoff_head: float, static_head: float) -> float:
    """Discharge at rotor speed fraction ``r``: intersection of the pump curve ``H0 r^2 - K Q^2`` with the
    static head ``Hs``, ``K = (H0 - Hs) / Q_rated^2``. Zero below the cut-off speed ``sqrt(Hs / H0)``."""
    head = shutoff_head * speed_fraction * speed_fraction - static_head
    if head <= 0.0:
        return 0.0
    return rated_flow * math.sqrt(head / (shutoff_head - static_head))


def first_order(x: float, target: float, tau: float, h: float) -> float:
    """Exact step of ``dx/dt = (target - x) / tau`` (``tau = 0``: immediate)."""
    if tau <= 0.0:
        return target
    return target + (x - target) * math.exp(-h / tau)


# ------------------------------------------------------------------------------------------ sump
class Sump:
    """Water level: ``A dh = (inflow - discharge) dt``; the pump cannot remove more water than there is."""
    node = "sump"

    def __init__(self, sys):
        self.sys = sys
        v, exo, rec = sys.env, sys.exo, sys.rec
        self.area = v["sump.area_m2"]
        self.flood = v["sump.flood_level_m"]
        self.level = exo.initial_level_m
        self.initial_level = self.level
        self.tags = NO_TAGS
        self.incoming_m3 = 0.0
        self.removed_m3 = 0.0
        self.peak = self.level
        self.time_above_flood = 0.0
        self._level = rec.grid(SignalInfo("sump.level_m", "m", "float", self.node, STEP_END, "physical", "true water level"))
        self._bg = rec.grid(SignalInfo("sump.inflow_background_m3_s", "m3/s", "float", "water_environment", STEP_INTERVAL, "external",
                                       "slowly varying water inflow, surges excluded"))
        self._total = rec.grid(SignalInfo("sump.inflow_total_m3_s", "m3/s", "float", "water_environment", STEP_INTERVAL, "external",
                                          "all water entering during the step, surges included, divided by the step"))
        self._surge = rec.sparse(SignalInfo("sump.surge_m3", "m3", "float", "water_environment", "event", "external",
                                            "volume of a surge, at the end of the step in which it entered"))
        self._tagcol = rec.tag_column("sump")
        sys.connect("water_environment", self.node, "water inflow", "m3/s", "float", "per physics step, exogenous")

    def step(self, k: int, label: float, requested_flow: float, tags) -> float:
        """Advance one step with the pump asking for ``requested_flow``; returns the discharge that actually left."""
        sys = self.sys
        dt = sys.dt
        inflow = sys.inflow[k]
        surge = sys.surge[k]
        volume_in = inflow * dt + surge
        volume_out = min(requested_flow * dt, self.level * self.area + volume_in)     # cannot pump a dry sump
        self.level = level = max(0.0, self.level + (volume_in - volume_out) / self.area)
        self.incoming_m3 += volume_in
        self.removed_m3 += volume_out
        if level > self.peak:
            self.peak = level
        if level > self.flood:
            self.time_above_flood += dt
        self.tags = tags
        if tags:
            sys.rec.reach("sump", tags, label)
        if surge:
            sys.rec.event(label, "water_environment", "surge", after=surge)
            if self._surge is not None:
                self._surge(label, surge)
        if self._level is not None:
            self._level(level)
        if self._bg is not None:
            self._bg(inflow)
        if self._total is not None:
            self._total(volume_in / dt)
        if self._tagcol is not None:
            self._tagcol(tags)
        return volume_out / dt


# --------------------------------------------------------------------------------------- methane
class MethaneZone:
    """Methane in the ventilated volume of the station (one well-mixed volume).

    Default law: ``V dc/dt = q - (Q + q) c`` with clean incoming air, integrated exactly over every
    interval on which the air flow ``Q`` and the methane inflow ``q`` are constant; a physics step is
    split wherever a release event starts or ends. ``q`` is the background emission plus the sum of the
    rates of all release events active at that moment (overlapping events add; a later event never
    changes an earlier one).

    Legacy law (profile ``legacy_2026`` only): explicit Euler on the concentration in percent with
    concentration bursts, as in the pre-consolidation code.
    """
    node = "methane_zone"

    def __init__(self, sys):
        self.sys = sys
        v, exo, rec = sys.env, sys.exo, sys.rec
        self.volume = v["station.volume_m3"]
        self.legacy = sys.profile.methane_law == "legacy_euler"
        self.pct = exo.initial_methane_pct
        self.c = self.pct / 100.0
        self.initial_pct = self.pct
        self.tags = NO_TAGS
        self.emitted_m3 = 0.0
        self.exhausted_m3 = 0.0
        self.peak = self.pct
        self.thresholds = sys.conditions.methane_thresholds_pct
        self.time_above = [0.0] * len(self.thresholds)
        if self.legacy:
            self._base = v["methane.baseline_release_pct_per_s"]
            self._lam = v["methane.ventilation_per_s"]
            self._burst_duration = v["methane.burst_duration_s"]
            self._bursts = dict(exo.legacy_bursts)
            self._remaining = 0.0
            self._rate_now = 0.0
            self._q_nominal = sys.values["ventilation.nominal_flow_m3_s"]
        else:
            self._background = v["methane.background_m3_s"]
            changes: List[Tuple[float, int, float]] = []
            for e in exo.releases:
                changes.append((e.onset_s, +1, e.rate_m3_s))
                changes.append((e.end_s, -1, e.rate_m3_s))
            changes.sort(key=lambda x: (x[0], x[1]))
            self._changes = changes
            self._next = 0
            self._active = 0
            self._q_extra = 0.0
        self._conc = rec.grid(SignalInfo("methane.concentration_pct", "%", "float", self.node, STEP_END, "physical",
                                         "true methane concentration by volume (not a sensor reading)"))
        self._emis = rec.grid(SignalInfo("methane.emission_m3_s", "m3/s", "float", "methane_source", STEP_INTERVAL, "external",
                                         "methane entering the station during the step (background plus active releases), step mean"))
        self._tagcol = rec.tag_column("methane")
        sys.connect("methane_source", self.node, "methane emission", "m3/s", "float", "piecewise constant, exogenous")
        for e in exo.releases:
            rec.event(e.onset_s, "methane_source", "release_start", after=e.to_dict())
        for k, size in exo.legacy_bursts:
            rec.event((k + 1) * sys.dt, "methane_source", "burst", after=size)

    def step(self, k: int, label: float, air_flow: float, tags) -> None:
        sys = self.sys
        dt = sys.dt
        if self.legacy:
            m = self.pct
            lam = self._lam if air_flow == self._q_nominal else self._lam * air_flow / self._q_nominal
            removed = lam * m * dt
            m += (self._base - lam * m) * dt
            emitted = self._base * dt
            burst = self._bursts.get(k)
            if burst is not None:
                if self._burst_duration <= 0:
                    m += burst
                    emitted += burst
                else:
                    self._remaining += burst
                    self._rate_now = self._remaining / self._burst_duration
            if self._remaining > 0:
                release = min(self._remaining, self._rate_now * dt)
                m += release
                self._remaining -= release
                emitted += release
            self.pct = pct = max(0.0, m)
            self.c = pct / 100.0
            self.emitted_m3 += emitted / 100.0 * self.volume
            self.exhausted_m3 += removed / 100.0 * self.volume
            emitted_m3 = emitted / 100.0 * self.volume
        else:
            t0, t1 = k * dt, (k + 1) * dt
            c, t = self.c, t0
            changes, i = self._changes, self._next
            emitted_m3 = 0.0
            volume = self.volume
            while i < len(changes) and changes[i][0] < t1:
                tc, sign, rate = changes[i]
                if tc > t:
                    q = self._background + self._q_extra
                    c, out = methane_step(c, air_flow, q, volume, tc - t)
                    emitted_m3 += q * (tc - t)
                    self.exhausted_m3 += out
                    t = tc
                self._active += sign
                self._q_extra = self._q_extra + sign * rate if self._active > 0 else 0.0
                i += 1
            self._next = i
            if t1 > t:
                q = self._background + self._q_extra
                c, out = methane_step(c, air_flow, q, volume, t1 - t)
                emitted_m3 += q * (t1 - t)
                self.exhausted_m3 += out
            if not 0.0 <= c <= 1.0:
                raise SimulationError(f"methane fraction left [0, 1] at t = {t1:g} s (c = {c!r})")
            self.c = c
            self.pct = pct = 100.0 * c
            self.emitted_m3 += emitted_m3
        if pct > self.peak:
            self.peak = pct
        ta = self.time_above
        for j, thr in enumerate(self.thresholds):
            if pct >= thr:
                ta[j] += dt
        self.tags = tags
        if tags:
            sys.rec.reach("methane_zone", tags, label)
        if self._conc is not None:
            self._conc(pct)
        if self._emis is not None:
            self._emis(emitted_m3 / dt)
        if self._tagcol is not None:
            self._tagcol(tags)

    @property
    def content_m3(self) -> float:
        return self.volume * self.c


# ----------------------------------------------------------------------------------- ventilation
class Ventilation:
    """The ventilation as a component: it is asked for an air flow, it may or may not be available,
    and it delivers an actual flow, which is what the methane balance uses.

    Requested flow: the rated flow, or the latest entry of ``Conditions.ventilation_schedule`` (an external
    input). Target: ``min(request, rated flow)`` when available, the passive flow otherwise. Actual flow:
    the target immediately (response time 0) or a first-order approach to it; with a response time the
    value handed to the methane balance is the mean over the step. A fault can act on the request, on the
    availability or on the actual flow. A faulted actual flow outside ``[0, rated flow]`` is brought back
    to that range; the raw value stays recorded and an event marks the saturation. There is no automatic
    reaction to methane.
    """
    node = "ventilation"

    def __init__(self, sys):
        self.sys = sys
        v, rec = sys.values, sys.rec
        self.rated = v["ventilation.nominal_flow_m3_s"]
        self.passive = v["ventilation.passive_flow_m3_s"]
        self.tau = v["ventilation.response_time_s"]
        self.flow = self.rated
        self.air_volume_m3 = 0.0
        self.saturated_steps = 0
        self._saturated = False
        self._schedule = list(sys.exo.ventilation_schedule)
        self._next = 0
        self._request = self.rated
        self._p_request = sys.point(point("ventilation.request_m3_s", self.node, self.node, "requested air flow", "float", "m3/s",
                                          False, "air flow asked from the ventilation"))
        self._p_available = sys.point(point("ventilation.available", self.node, self.node, "availability", "boolean", None, False,
                                            "whether the ventilation can run (power, mechanical availability)"))
        self._p_actual = sys.point(point("ventilation.actual_m3_s", self.node, "methane_zone", "actual air flow", "float", "m3/s",
                                         False, "fresh-air flow delivered to the station"))
        self._s_request = rec.grid(SignalInfo("ventilation.request_m3_s", "m3/s", "float", self.node, STEP_INTERVAL, "control",
                                              "air flow requested during the step"))
        self._s_available = rec.grid(SignalInfo("ventilation.available", None, "bool", self.node, STEP_INTERVAL, "electrical",
                                                "ventilation available during the step"))
        self._s_raw = rec.grid(SignalInfo("ventilation.raw_actual_m3_s", "m3/s", "float", self.node, STEP_INTERVAL, "physical",
                                          "actual air flow before it is confined to [0, rated flow] (differs only under a fault)"))
        self._s_actual = rec.grid(SignalInfo("ventilation.actual_m3_s", "m3/s", "float", self.node, STEP_INTERVAL, "physical",
                                             "fresh-air flow used by the methane balance during the step"))
        sys.connect(self.node, "methane_zone", "fresh-air flow", "m3/s", "float", "held constant over a physics step",
                    ("ventilation.request_m3_s", "ventilation.available", "ventilation.actual_m3_s"))
        for t, q in self._schedule:
            rec.event(t, "ventilation", "scheduled_request", after=q)

    def step(self, clock: float, k: int, label: float):
        sys = self.sys
        dt = sys.dt
        t_start = k * dt
        while self._next < len(self._schedule) and self._schedule[self._next][0] <= t_start:
            self._request = self._schedule[self._next][1]
            self._next += 1
        request, available = self._request, True
        tags = NO_TAGS
        if self._p_request is not None:
            request, tg = self._p_request(request, clock)
            tags |= tg
        if self._p_available is not None:
            available, tg = self._p_available(available, clock)
            available = bool(available)
            tags |= tg
        target = min(max(request, 0.0), self.rated) if available else self.passive
        if self.tau > 0.0:
            end = first_order(self.flow, target, self.tau, dt)
            mean = target + (self.flow - target) * (-math.expm1(-dt / self.tau)) * self.tau / dt     # exact step mean
            self.flow = end
        else:
            self.flow = mean = target
        raw = mean
        if self._p_actual is not None:
            raw, tg = self._p_actual(mean, clock)
            tags |= tg
        actual = min(max(raw, 0.0), self.rated)
        if actual != raw:
            self.saturated_steps += 1
            if not self._saturated:
                sys.rec.event(label, "ventilation", "actual_flow_saturated", before=raw, after=actual, tags=tags)
        self._saturated = actual != raw
        self.air_volume_m3 += actual * dt
        if tags:
            sys.rec.reach("ventilation", tags, label)
        if self._s_request is not None:
            self._s_request(request)
        if self._s_available is not None:
            self._s_available(available)
        if self._s_raw is not None:
            self._s_raw(raw)
        if self._s_actual is not None:
            self._s_actual(actual)
        return actual, tags


# ------------------------------------------------------------------------------------------ pump
class Pump:
    """The pump: four quantities that must not be confused.

    ``command``      the command last delivered to the pump (may be old);
    ``energized``    the motor's actual electrical state: command ON, not expired (under the fail-safe
                     policy), supply available, and the interlock gate (if installed) letting power through;
    ``speed_fraction``  rotor speed as a fraction of full speed, a first-order response to ``energized``;
    ``discharge``    water actually leaving the sump.

    Default law: the speed follows ``dr/dt = (target - r) / tau`` exactly; the discharge is the pump curve
    against a static head (:func:`pump_flow`), averaged over the step's two ends, limited by the water
    present. Electrical input is the rated power while energized and zero otherwise; flow during coast-down
    is fed by the rotor's stored energy and draws nothing.

    Legacy law (profile ``legacy_2026`` only): full flow from ``spin_up`` seconds after energization until
    ``spin_down`` seconds after de-energization.
    """
    motor, hydraulics = "pump_motor", "pump_hydraulics"

    def __init__(self, sys):
        self.sys = sys
        v, rec, arch = sys.values, sys.rec, sys.architecture
        self.legacy = sys.profile.pump_law == "legacy_full_flow_delay"
        self.rated_flow = v["pump.rated_flow_m3_s"]
        self.rated_power = v["pump.rated_power_kw"]
        if self.legacy:
            self.spin_up, self.spin_down = v["pump.spin_up_time_s"], v["pump.spin_down_time_s"]
            self._transition_since: Optional[float] = None
            self.operating = False
        else:
            self.tau_up, self.tau_down = v["pump.tau_up_s"], v["pump.tau_down_s"]
            self.h0, self.hs = v["pump.shutoff_head_m"], v["pump.static_head_m"]
        self.fail_safe = arch.command_stale_policy == "fail_safe_on_timeout"
        self.timeout = arch.command_timeout_s
        self.interlock = None
        self.on = False
        self.command_tags = NO_TAGS
        self.t_created: Optional[float] = None       # creation time of the command last delivered
        self.t_received: Optional[float] = None
        self.speed = 0.0
        self.energized = False
        self.energy_kwh = 0.0
        self.energized_s = 0.0
        self.discharging_s = 0.0
        self.energization_changes = 0
        self._expired = False
        self._cap_saturated = False
        self._p_received = sys.point(point("pump.command_received", "command_link", self.motor, "command as received", "boolean",
                                           None, True, "the command word as it arrives at the pump"))
        self._p_power = sys.point(point("pump.power_available", self.motor, self.motor, "electrical supply", "boolean", None, False,
                                        "whether electrical supply is available to the motor"))
        self._p_capacity = sys.point(point("pump.capacity_m3_s", self.hydraulics, "sump", "rated discharge", "float", "m3/s", False,
                                           "the pump's rated discharge (loss of effectiveness, seizure)", aliases=("pump.capacity",)))
        self._s_command = rec.grid(SignalInfo("pump.command", None, "bool", self.motor, STEP_INTERVAL, "control",
                                              "command last delivered to the pump, ON = True (may be old)"))
        self._s_age = rec.grid(SignalInfo("pump.command_age_s", "s", "float", self.motor, STEP_INTERVAL, "control",
                                          "age of the command last delivered, from its creation; NaN before the first command"))
        self._s_energized = rec.grid(SignalInfo("pump.energized", None, "bool", self.motor, STEP_INTERVAL, "electrical",
                                                "motor actually supplied with power during the step"))
        self._s_power = rec.grid(SignalInfo("pump.power_kw", "kW", "float", self.motor, STEP_INTERVAL, "electrical",
                                            "electrical input during the step"))
        self._s_speed = rec.grid(SignalInfo("pump.speed_fraction", "1", "float", self.motor, STEP_END, "physical",
                                            "rotor speed as a fraction of full speed (legacy profile: 1 while delivering, else 0)"))
        self._s_active = rec.grid(SignalInfo("pump.hydraulic_active", None, "bool", self.hydraulics, STEP_INTERVAL, "physical",
                                             "pump able to deliver flow during the step (speed above cut-off; legacy: operating)"))
        self._s_discharge = rec.grid(SignalInfo("pump.discharge_m3_s", "m3/s", "float", self.hydraulics, STEP_INTERVAL, "physical",
                                                "water actually removed from the sump during the step, divided by the step"))
        self._tagcol = rec.tag_column("pump")
        sys.connect(self.motor, self.hydraulics, "rotor speed", "1", "float", "first-order response", ("pump.power_available",))
        sys.connect(self.hydraulics, "sump", "discharge", "m3/s", "float", "per physics step", ("pump.capacity_m3_s",))

    # ------------------------------------------------------------------ command input
    def receive(self, message) -> None:
        sys = self.sys
        t = sys.sim.scheduler.t
        value, tags = message.payload, message.tags
        if self._p_received is not None:
            value, tg = self._p_received(value, t)
            if value is MISSING:
                sys.rec.detail_event(t, "pump", "command_not_received", before=message.payload, tags=tags | tg)
                return
            tags = tags | tg
        before = self.on
        self.on = bool(value)
        self.command_tags = tags
        self.t_created = message.t_sent
        self.t_received = t
        if tags:
            sys.rec.reach("pump", tags, t)
        sys.rec.detail_event(t, "pump", "command_received", before=before, after=self.on, tags=tags)

    # ---------------------------------------------------------------------- one step
    def step(self, clock: float, k: int, label: float) -> Tuple[float, frozenset]:
        """Electrical state and rotor speed for the step; returns the discharge the pump would deliver and its tags."""
        sys = self.sys
        dt = sys.dt
        tags = self.command_tags
        age = math.nan if self.t_created is None else clock - self.t_created
        expired = self.t_created is None or age >= self.timeout
        if self.fail_safe and self.on and expired != self._expired:
            sys.rec.event(clock, "pump", "command_expired" if expired else "command_fresh", after=age)
        self._expired = expired and self.t_created is not None      # "never commanded" is not an expiry
        commanded = self.on and not (self.fail_safe and expired)
        power = True
        if self._p_power is not None:
            power, tg = self._p_power(True, clock)
            power = bool(power)
            tags = tags | tg
        gate = True
        if self.interlock is not None:
            gate, tg = self.interlock.permit(clock, label)
            tags = tags | tg
        energized = commanded and power and gate
        capacity = self.rated_flow
        if self._p_capacity is not None:
            raw, tg = self._p_capacity(capacity, clock)
            tags = tags | tg
            capacity = max(0.0, raw)
            if raw < 0.0 and not self._cap_saturated:
                sys.rec.event(label, "pump", "capacity_saturated", before=raw, after=0.0, tags=tags)
            self._cap_saturated = raw < 0.0
        if energized != self.energized:
            self.energization_changes += 1
            sys.rec.event(label, "pump", "energized" if energized else "de_energized", before=self.energized, after=energized, tags=tags)
        self.energized = energized
        if self.legacy:
            operating = self._legacy_state(energized, clock)
            flow = capacity if operating else 0.0
            self.speed = 1.0 if operating else 0.0
            active = operating
        else:
            r0 = self.speed
            r1 = first_order(r0, 1.0 if energized else 0.0, self.tau_up if energized else self.tau_down, dt)
            self.speed = r1
            q0, q1 = pump_flow(r0, capacity, self.h0, self.hs), pump_flow(r1, capacity, self.h0, self.hs)
            flow = 0.5 * (q0 + q1)
            active = flow > 0.0
        power_kw = self.rated_power if energized else 0.0
        if energized:
            self.energy_kwh += self.rated_power * dt / 3600.0
            self.energized_s += dt
        if tags:
            sys.rec.reach("pump", tags, label)
        if self._s_command is not None:
            self._s_command(self.on)
        if self._s_age is not None:
            self._s_age(age)
        if self._s_energized is not None:
            self._s_energized(energized)
        if self._s_power is not None:
            self._s_power(power_kw)
        if self._s_speed is not None:
            self._s_speed(self.speed)
        if self._s_active is not None:
            self._s_active(active)
        if self._tagcol is not None:
            self._tagcol(tags)
        return flow, tags

    def delivered(self, discharge: float) -> None:
        """Told by the sump what actually left during the step."""
        if discharge > 0.0:
            self.discharging_s += self.sys.dt
        if self._s_discharge is not None:
            self._s_discharge(discharge)

    def _legacy_state(self, energized: bool, clock: float) -> bool:
        if energized == self.operating:
            self._transition_since = None
            return self.operating
        if self._transition_since is None:
            self._transition_since = clock
        delay = self.spin_up if energized else self.spin_down
        if clock - self._transition_since >= delay:
            self.operating = energized
            self._transition_since = None
        return self.operating
