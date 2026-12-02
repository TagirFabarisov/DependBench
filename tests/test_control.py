"""Supervisory control, communication loss, and the independent interlock (PHY-10, PHY-11)."""
import numpy as np
import pytest
from fiblock import ConstantTime, Delay, Deterministic, FaultInjector, Freeze, PacketLoss, StuckAt

import dependbench as dbench
from dependbench.build import build_system
from dependbench.components import METHANE_HIGH_STOPPED, READY, RUNNING, STOPPED, WATER_LOW_STOPPED
from dependbench.core import Message

CALM = dict(initial_level_m=2.5, initial_methane_pct=0.3, stochastic_releases=False, inflow_std_m3_s=0.0, overrides={"sump.surge_rate_per_s": 0.0})


def inj(fault, onset, duration, name):
    return FaultInjector(fault, Deterministic(float(onset)), ConstantTime(float(duration)), name=name)


def at(result, name, t):
    """Value of a per-step signal for the step labelled ``t`` (or of an event signal at ``t``)."""
    times, values = result.signal(name)
    i = np.flatnonzero(np.isclose(times, t))
    assert len(i) == 1, f"{name} has no sample at {t}"
    return values[i[0]]


# ------------------------------------------------------------------------------ controller logic
def controller(water, methane):
    system = build_system(dbench.Architecture(overrides={"link.latency_s": 0.0}), dbench.Conditions(horizon_s=60.0, **CALM), 1)
    got = []
    system.pump.receive = got.append
    c = system.controller
    c.receive(Message("water_level", "ws", water, 0.0, frozenset({"w"})))
    c.receive(Message("methane", "ms", methane, 0.0, frozenset({"m"})))
    return c, got, system.sim.scheduler


def test_controller_state_machine_hysteresis_and_methane_inhibition():
    c, got, sched = controller(2.5, 0.5)
    step = lambda: (c.decide(), sched.run(0.0))
    assert c.state == STOPPED
    step(); assert c.state == READY
    step()
    assert c.state == RUNNING and got[-1].payload is True and got[-1].tags == {"w", "m"}, "the command carries the tags of both readings"
    c.receive(Message("water_level", "ws", 1.5, 0.0)); step()
    assert c.state == RUNNING, "between low and high the pump keeps running"
    c.receive(Message("methane", "ms", 0.8, 0.0)); step()
    assert c.state == METHANE_HIGH_STOPPED and got[-1].payload is False, "inhibit at or above the level"
    c.receive(Message("methane", "ms", 0.7, 0.0)); step()
    assert c.state == METHANE_HIGH_STOPPED, "stays inhibited until methane falls to the release level"
    c.receive(Message("methane", "ms", 0.6, 0.0)); c.receive(Message("water_level", "ws", 2.5, 0.0)); step()
    assert c.state == READY, "methane released: back to Ready"
    step(); assert c.state == RUNNING and got[-1].payload is True
    c.receive(Message("water_level", "ws", 1.0, 0.0)); step()
    assert c.state == WATER_LOW_STOPPED and got[-1].payload is False
    c.receive(Message("water_level", "ws", 1.5, 0.0)); step()
    assert c.state == WATER_LOW_STOPPED, "waits for the water to reach the high level again"
    c.receive(Message("water_level", "ws", 2.0, 0.0)); step()
    assert c.state == RUNNING and got[-1].payload is True and c.transitions == 7


def test_controller_waits_in_ready_and_sends_nothing_until_both_readings_have_arrived():
    system = build_system(dbench.Architecture(), dbench.Conditions(horizon_s=60.0, **CALM), 1)
    got = []
    system.pump.receive = got.append
    c = system.controller
    c.decide(); c.receive(Message("water_level", "ws", 2.5, 0.0)); c.decide()
    system.sim.scheduler.run(1.0)
    assert c.state == READY and got == []


def test_stuck_is_a_status_flag_only():
    r = dbench.simulate(dbench.Architecture(overrides={"controller.stuck_after_s": 100.0}),
                    dbench.Conditions(horizon_s=400.0, initial_level_m=1.5, initial_methane_pct=0.3, stochastic_releases=False,
                                  inflow_mean_m3_s=0.0, inflow_std_m3_s=0.0, overrides={"sump.surge_rate_per_s": 0.0}), seed=1, record="all")
    t, stuck = r.signal("controller.stuck")
    assert stuck[-1] and not stuck[t <= 100.0].any() and set(r.signal("controller.state")[1][2:]) == {"Ready"}
    assert r.metrics["motor_energized_s"] == 0.0


# ------------------------------------------------------------ PHY-10: old information, by policy
def test_PHY10_expired_methane_reading_hold_last_versus_fail_safe_with_the_exact_boundary():
    lost = {"methane_link.message": inj(PacketLoss(1.0), 95, 400, "methane_link_lost")}
    cond = dbench.Conditions(horizon_s=600.0, **CALM)
    safe = dbench.simulate(dbench.Architecture(), cond, lost, seed=1, record="all")
    hold = dbench.simulate(dbench.Architecture(methane_stale_policy="hold_last"), cond, lost, seed=1, record="all")
    assert safe.provenance["exogenous_scenario_id"] == hold.provenance["exogenous_scenario_id"]
    for r in (safe, hold):          # last delivered sample was taken at 90 s; timeout 25 s
        assert at(r, "controller.methane_age_s", 110.0) == 20.0 and not at(r, "controller.methane_stale", 110.0), "just below: fresh"
        assert at(r, "controller.methane_age_s", 115.0) == 25.0 and at(r, "controller.methane_stale", 115.0), "equal to the timeout: expired"
        assert at(r, "controller.methane_stale", 120.0), "above"
        assert [e.time_s for e in r.events(kind="methane_reading_expired")] == [115.0]
        assert r.details["links"]["methane_link"]["dropped"] == 40
    # fail-safe: no energization on an untrusted methane reading
    assert at(safe, "controller.state", 110.0) == "Running" and at(safe, "controller.state", 115.0) == "MethaneHighStopped"
    assert not at(safe, "controller.command", 115.0)
    assert at(safe, "pump.energized", 116.0) and not at(safe, "pump.energized", 117.0), "OFF created at 115, delivered at 115.5, acts from the step starting at 116"
    assert not safe.signal("pump.energized")[1][117:495].any()
    # hold-last: the old value keeps being used, and is reported as stale, not presented as fresh
    assert at(hold, "controller.state", 300.0) == "Running" and hold.signal("pump.energized")[1][117:495].all()
    # the fault ends at 495 s: the reading of 500 s arrives, both recover
    assert [e.time_s for e in safe.events(kind="methane_reading_fresh")] == [505.0]
    assert at(safe, "controller.state", 505.0) == "Ready" and at(safe, "controller.state", 510.0) == "Running"
    assert safe.signal("pump.energized")[1][520:].all()


def test_PHY10_expired_command_at_the_pump_and_missing_zero_delayed_are_three_different_things():
    cond = dbench.Conditions(horizon_s=400.0, **CALM)
    run = lambda arch, faults: dbench.simulate(arch, cond, faults, seed=1, record="all")
    lost = {"command_link.message": inj(PacketLoss(1.0), 100, 200, "command_lost")}
    zero = {"controller.command": inj(StuckAt(False), 100, 200, "command_zero")}
    late = {"command_link.message": inj(Delay(10.0, gap="missing"), 100, 200, "command_late")}
    safe, hold = run(dbench.Architecture(), lost), run(dbench.Architecture(command_stale_policy="hold_last"), lost)
    # missing: nothing arrives; the last command (created at 95 s) expires at age 25 s under fail-safe
    age = safe.signal("pump.command_age_s")[1]
    assert age[119] == 24.0 and age[120] == 25.0, "age at the start of the steps beginning at 119 s and 120 s"
    en = safe.signal("pump.energized")[1]
    assert en[119] and not en[120] and not en[120:300].any(), "energized while the age is below 25 s, not from 25 s on"
    assert safe.signal("pump.command")[1][120:300].all(), "the last delivered command is still ON: command is not energization"
    assert [(e.kind, e.time_s) for e in safe.events(component="pump") if e.kind in ("command_expired", "command_fresh")] == [
        ("command_expired", 120.0), ("command_fresh", 301.0)]
    assert hold.signal("pump.energized")[1][120:300].all(), "hold-last: the pump keeps its last command"
    assert safe.details["links"]["command_link"]["dropped"] == 40 and safe.faults.activation("command_lost").modified_count == 40
    # zero: a command OFF is delivered and obeyed at once
    z = run(dbench.Architecture(), zero)
    assert not z.signal("pump.command")[1][102:300].any() and not z.signal("pump.energized")[1][101:300].any()
    assert z.details["links"]["command_link"]["dropped"] == 0
    # delayed: every command arrives 10 s late, still ON and younger than the timeout
    d = run(dbench.Architecture(), late)
    assert d.signal("pump.energized")[1][100:300].all() and 10.0 <= d.signal("pump.command_age_s")[1][130:290].min()
    assert d.signal("pump.command_age_s")[1][130:290].max() < 25.0
    digests = {r.digest() for r in (safe, hold, z, d)}
    assert len(digests) == 4


def test_PHY10_a_repeated_old_message_does_not_refresh_the_reading():
    frozen = {"methane_link.message": inj(Freeze(), 95, 300, "repeat_old")}
    r = dbench.simulate(dbench.Architecture(), dbench.Conditions(horizon_s=400.0, **CALM), frozen, seed=1, record="all")
    t, _ = r.signal("controller.methane_input_pct")
    assert ((t > 100) & (t < 395)).sum() == 30, "messages keep arriving during the fault"
    assert at(r, "controller.methane_stale", 115.0) and at(r, "controller.methane_age_s", 200.0) == 110.0, "but their content is the sample of 90 s"
    assert not r.signal("pump.energized")[1][117:395].any()
    assert r.faults.activation("repeat_old").observed_effect


def test_PHY10_water_reading_policy_is_separate_and_selectable():
    lost = {"water_link.message": inj(PacketLoss(1.0), 95, 300, "water_link_lost")}
    cond = dbench.Conditions(horizon_s=400.0, **CALM)
    default = dbench.simulate(dbench.Architecture(), cond, lost, seed=1, record="all")
    assert at(default, "controller.water_stale", 120.0) and not at(default, "controller.water_stale", 115.0), "timeout 30 s after the sample of 90 s"
    assert default.signal("pump.energized")[1][130:390].all(), "default for water: hold the last reading (and report it stale)"
    strict = dbench.simulate(dbench.Architecture(water_stale_policy="fail_safe_on_timeout"), cond, lost, seed=1, record="all")
    assert at(strict, "controller.state", 115.0) == "Running" and at(strict, "controller.state", 120.0) == "WaterLowStopped"
    assert not strict.signal("pump.energized")[1][125:390].any()


# ------------------------------------------------------------------- PHY-11: independent interlock
RISING = dict(horizon_s=500.0, initial_level_m=2.6, initial_methane_pct=0.3, stochastic_releases=False, inflow_std_m3_s=0.0,
              release_events=[(100.0, 300.0, 6.0)], overrides={"sump.surge_rate_per_s": 0.0})
BLIND = {"methane_link.message": inj(PacketLoss(1.0), 50, 450, "main_link_lost")}      # the controller no longer sees methane


def test_PHY11_the_interlock_cuts_the_motor_on_its_own_sensor_whatever_the_controller_commands():
    cond = dbench.Conditions(**RISING)
    without = dbench.simulate(dbench.Architecture(methane_stale_policy="hold_last"), cond, BLIND, seed=1, record="all")
    with_il = dbench.simulate(dbench.Architecture(methane_stale_policy="hold_last", methane_interlock="local"), cond, BLIND, seed=1, record="all")
    assert np.array_equal(without.signal("methane.concentration_pct")[1], with_il.signal("methane.concentration_pct")[1])
    assert without.metrics["peak_methane_pct"] > 1.5 and without.metrics["motor_energized_above_1pct_s"] > 100.0
    cmd, en = with_il.signal("pump.command")[1], with_il.signal("pump.energized")[1]
    inhibit, gate = with_il.signal("interlock.inhibit")[1], with_il.signal("interlock.gate_open")[1]
    assert (cmd & ~en & inhibit & ~gate).sum() > 100, "commanded ON, interlock inhibits, gate shut, motor without power"
    assert not (en & ~gate).any(), "the motor is never energized through a shut gate"
    assert with_il.metrics["motor_energized_above_1pct_s"] < 0.1 * without.metrics["motor_energized_above_1pct_s"]
    assert [e.kind for e in with_il.events(component="interlock") if e.kind in ("inhibit", "release")][:3] == ["inhibit", "release", "inhibit"], \
        "inhibits before its first reading (fail-safe), releases on it, inhibits again on high methane"
    # the interlock does not touch the methane, the water physics or the controller's state
    assert np.array_equal(without.signal("controller.state")[1], with_il.signal("controller.state")[1])


def test_PHY11_a_fault_on_the_gate_or_on_the_interlock_sensor_defeats_the_protection_visibly():
    cond = dbench.Conditions(**RISING)
    arch = dbench.Architecture(methane_stale_policy="hold_last", methane_interlock="local")
    reference = dbench.simulate(arch, cond, BLIND, seed=1, record="all")
    gate_stuck = dict(BLIND, **{"interlock.gate": inj(StuckAt(True), 0, 500, "gate_stuck_open")})
    r = dbench.simulate(arch, cond, gate_stuck, seed=1, record="all")
    inhibit, gate, en = (r.signal(n)[1] for n in ("interlock.inhibit", "interlock.gate_open", "pump.energized"))
    assert (inhibit & gate & en).sum() > 100, "the interlock demands a cut, the gate stays open, the motor stays energized"
    assert r.metrics["motor_energized_above_1pct_s"] > 100.0 > reference.metrics["motor_energized_above_1pct_s"]
    a = r.faults.activation("gate_stuck_open")
    assert a.activated_s == 0.0 and a.observed_effect and a.modified_count == int(inhibit.sum())
    sensor_low = dict(BLIND, **{"interlock_sensor.reading_pct": inj(StuckAt(0.1), 0, 500, "interlock_sensor_low")})
    r2 = dbench.simulate(arch, cond, sensor_low, seed=1, record="all")
    assert not r2.signal("interlock.inhibit")[1][10:].any() and r2.metrics["motor_energized_above_1pct_s"] > 100.0
    t, v = r2.signal("interlock.sensor_reading_pct")
    assert np.allclose(v[t < 500.0], 0.1)
    enable_stuck = dict(BLIND, **{"interlock.enable": inj(StuckAt(True), 0, 500, "enable_stuck")})
    assert dbench.simulate(arch, cond, enable_stuck, seed=1).metrics["motor_energized_above_1pct_s"] > 100.0


def test_PHY11_interlock_expired_reading_is_fail_safe_by_default_and_hold_last_when_selected():
    lost = {"interlock_sensor.reading_pct": inj(PacketLoss(1.0), 95, 300, "interlock_reading_lost")}
    cond = dbench.Conditions(horizon_s=400.0, **CALM)
    safe = dbench.simulate(dbench.Architecture(methane_interlock="local"), cond, lost, seed=1, record="all")
    age = safe.signal("interlock.input_age_s")[1]
    assert np.isnan(age[:10]).all() and not safe.signal("interlock.gate_open")[1][:10].any(), "no reading yet: gate shut"
    assert age[114] == 24.0 and age[115] == 25.0
    gate = safe.signal("interlock.gate_open")[1]
    assert gate[114] and not gate[115] and not gate[115:395].any(), "expired at 25 s: gate shut although methane is low"
    assert not safe.signal("pump.energized")[1][115:395].any() and safe.signal("pump.command")[1][115:395].all()
    hold = dbench.simulate(dbench.Architecture(methane_interlock="local", interlock_stale_policy="hold_last"), cond, lost, seed=1, record="all")
    assert hold.signal("interlock.gate_open")[1][115:395].all() and hold.signal("pump.energized")[1][115:395].all()


def test_PHY11_interlock_has_its_own_sensor_variant_noise_and_explicit_hysteresis():
    cond = dbench.Conditions(horizon_s=600.0)
    r = dbench.simulate(dbench.Architecture(methane_interlock="local", methane_sensor="basic", interlock_sensor="precise"), cond, seed=3, record="all")
    tm, vm = r.signal("methane_sensor.reading_pct")
    ti, vi = r.signal("interlock_sensor.reading_pct")
    assert np.allclose(np.diff(tm), 10.0) and np.allclose(np.diff(ti), 5.0), "independent sampling"
    common = np.isin(ti, tm)
    assert not np.array_equal(vi[common], vm), "same methane, independent noise"
    truth = r.signal("methane.concentration_pct")[1][(ti[common] - 1).astype(int)]
    assert np.abs(vi[common] - truth).max() < 0.06 and np.abs(vm - truth).max() < 0.3
    comp = r.architecture["components"]
    assert comp["architecture.interlock_inhibit_pct"] == 0.9 and comp["architecture.interlock_hysteresis_pct"] == 0.2
    assert comp["architecture.interlock_release_pct"] == pytest.approx(0.7)
    wide = dbench.Architecture(methane_interlock="local", interlock_inhibit_pct=0.9, interlock_hysteresis_pct=0.5)
    assert wide.interlock_release_pct == pytest.approx(0.4) and wide.architecture_id != dbench.Architecture(methane_interlock="local").architecture_id
    with pytest.raises(dbench.InvalidArchitecture):
        dbench.Architecture(interlock_inhibit_pct=0.3, interlock_hysteresis_pct=0.5)


def test_every_threshold_policy_and_variant_is_in_the_result():
    arch = dbench.Architecture(methane_interlock="local", comm_topology="shared", water_stale_policy="fail_safe_on_timeout", water_high_m=2.2,
                           overrides={"pump.tau_down_s": 3.0})
    r = dbench.simulate(arch, dbench.Conditions(horizon_s=60.0), seed=1)
    assert r.architecture["choices"] == arch.choices() and r.architecture["architecture_id"] == arch.architecture_id
    comp = r.architecture["components"]
    for key, value in {"architecture.water_high_m": 2.2, "architecture.methane_timeout_s": 25.0, "architecture.water_timeout_s": 30.0,
                       "architecture.command_timeout_s": 25.0, "architecture.interlock_timeout_s": 25.0,
                       "architecture.water_stale_policy": "fail_safe_on_timeout", "architecture.methane_stale_policy": "fail_safe_on_timeout",
                       "pump.tau_down_s": 3.0, "pump.tau_up_s": 5.0, "pump.shutoff_head_m": 12.0, "pump.static_head_m": 4.0,
                       "ventilation.nominal_flow_m3_s": 0.9, "interlock.response_delay_s": 0.0}.items():
        assert comp[key] == value, key
    env = r.conditions["parameters"]
    assert env["station.volume_m3"] == 300.0 and env["methane.background_m3_s"] == 0.0045 and env["methane.release_volume_cap_m3"] == 4.5
