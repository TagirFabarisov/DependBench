"""Native FIBlock-Python connection: FI-01 .. FI-06 and ten end-to-end scenarios."""
import importlib.metadata
import os
import subprocess
import sys

import fiblock
import numpy as np
import pytest
from fiblock import (Bias, BitFlip, Campaign, ConstantTime, Delay, Deterministic, Drift, FailureProbability, FailureRate, FaultInjector,
                     Freeze, Gain, InfiniteTime, MeanTimeToRepair, Never, Noise, Once, PacketLoss, StuckAt, Trigger)

import dependbench as dbench
from dependbench.core import Simulation, fault_seed
from dependbench.faults import FAMILIES, prepare_campaign

SHORT = dbench.Conditions(horizon_s=60.0)
HOUR = dbench.Conditions(horizon_s=3600.0)


def _fresh_python(code, hash_seed):
    """Output of ``code`` run in a new Python process that differs from this one only in its hash seed. The child keeps
    the environment of this process: on Windows a Python process cannot start without the system's own variables."""
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONHASHSEED": str(hash_seed)})
    assert done.returncode == 0, f"the second Python process failed: {done.stderr[-2000:]}"
    return done.stdout.strip()


def inj(fault, onset, duration, name=None):
    return FaultInjector(fault, Deterministic(float(onset)), ConstantTime(float(duration)), name=name)


def architecture_for(point_id):
    return dbench.Architecture(comm_topology="shared" if point_id.startswith("sensor_link") else "independent",
                           methane_interlock="local" if point_id.startswith("interlock") else "none")


ALL_POINTS = {p.id: p for p in dbench.injection_points()}


# ------------------------------------------------------------------------------- catalogue (FI-01)
def test_FI01_point_catalogue_is_typed_stable_and_read_off_the_wiring():
    ids = [p.id for p in dbench.injection_points()]
    assert ids == [p.id for p in dbench.injection_points(dbench.Architecture(methane_interlock="local", comm_topology="shared"))], "stable order"
    assert len(ids) == len(set(ids)) == 27
    required = {"methane_sensor.input_pct", "methane_sensor.reading_pct", "water_sensor.input_m", "water_sensor.reading_m",
                "water_link.message", "water_link.payload_m", "methane_link.message", "methane_link.payload_pct",
                "controller.water_input_m", "controller.methane_input_pct", "controller.command", "command_link.message",
                "command_link.payload", "pump.command_received", "interlock_sensor.reading_pct", "interlock.sensor_input_pct",
                "interlock.enable", "interlock.gate", "pump.capacity_m3_s", "pump.power_available", "ventilation.request_m3_s",
                "ventilation.available", "ventilation.actual_m3_s"}
    assert required <= set(ids)
    for p in ALL_POINTS.values():
        assert p.value_kind in FAMILIES and p.allowed_fault_families == FAMILIES[p.value_kind] and p.writable
        assert (p.unit is None) == (p.value_kind != "float"), p.id
    default = {p.id for p in dbench.injection_points() if p.active_in_architecture}
    assert not any(i.startswith(("interlock", "sensor_link")) for i in default) and "water_link.message" in default
    full = {p.id for p in dbench.injection_points(dbench.Architecture(methane_interlock="local", comm_topology="shared")) if p.active_in_architecture}
    assert {"interlock.gate", "sensor_link.message", "sensor_link.water_payload_m"} <= full and "water_link.message" not in full
    for arch in (dbench.Architecture(), dbench.Architecture(methane_interlock="local", comm_topology="shared")):
        g = dbench.graph(arch)
        on_edges = {pid for e in g["edges"] for pid in e["fault_point_ids"]}
        active = {p.id for p in dbench.injection_points(arch) if p.active_in_architecture}
        assert on_edges == active == set(g["injection_points"]), "every point lies on an edge of the built system, and only those"


def candidates(kind):
    ok_value = {"float": 0.5, "boolean": True}
    out = [("Bias", Bias(0.1)), ("Drift", Drift(0.001)), ("Noise", Noise(0.01)), ("Gain", Gain(0.9)), ("Freeze", Freeze()),
           ("Delay", Delay(5.0, gap="hold")), ("BitFlip", BitFlip(1))]
    if kind != "message":
        out += [("StuckAt", StuckAt(ok_value[kind])), ("PacketLoss", PacketLoss(1.0, substitute=ok_value[kind]))]
    else:
        out += [("StuckAt", StuckAt(1.0)), ("PacketLoss", PacketLoss(1.0))]
    return out


@pytest.mark.parametrize("point_id", sorted(ALL_POINTS))
def test_FI01_every_point_accepts_the_supported_fault_families_and_rejects_the_others_before_running(point_id):
    info, arch = ALL_POINTS[point_id], architecture_for(point_id)
    for family, fault in candidates(info.value_kind):
        faults = {point_id: inj(fault, 10, 30, "f")}
        if family in info.allowed_fault_families:
            r = dbench.simulate(arch, SHORT, faults, seed=1)
            assert r.faults.activation("f").activated_s == 10.0 and r.faults.activation("f").point == point_id
        else:
            with pytest.raises(dbench.UnsupportedFaultAtPoint) as e:
                dbench.simulate(arch, SHORT, faults, seed=1)
            assert point_id in str(e.value) and type(fault).__name__ in str(e.value) and "Supported fault types" in str(e.value)
    # a value that cannot be absent: loss needs a substitute, a delay must hold
    for fault in (PacketLoss(1.0), Delay(5.0, gap="missing")):
        if info.value_kind == "message":
            continue
        if info.allows_missing:
            dbench.simulate(arch, SHORT, {point_id: inj(fault, 10, 30)}, seed=1)
        else:
            with pytest.raises(dbench.UnsupportedFaultAtPoint, match="absent"):
                dbench.simulate(arch, SHORT, {point_id: inj(fault, 10, 30)}, seed=1)
    wrong = StuckAt("high") if info.value_kind == "float" else StuckAt(0.5)
    with pytest.raises(dbench.UnsupportedFaultAtPoint):
        dbench.simulate(arch, SHORT, {point_id: inj(wrong, 10, 30)}, seed=1)


# ------------------------------------------------------------------------- FI-02 and scenarios 2, 3
def test_FI02_numeric_fault_on_a_payload_works_and_on_a_message_is_rejected_before_the_run():
    payload = {"methane_link.payload_pct": inj(Bias(0.5), 600, 600, "payload_bias")}
    nominal, faulty = dbench.simulate_pair(None, payload, HOUR, seed=3, record="all")
    tn, vn = nominal.signal("controller.methane_input_pct")
    tf, vf = faulty.signal("controller.methane_input_pct")
    inside = (tn > 600) & (tn < 1200)
    assert np.array_equal(tn, tf) and np.allclose(vf[inside] - vn[inside], 0.5) and np.array_equal(vf[~inside], vn[~inside])
    assert np.array_equal(nominal.signal("methane_sensor.reading_pct")[1], faulty.signal("methane_sensor.reading_pct")[1]), "the sensor itself is untouched"
    delivered = [e for e in faulty.events(kind="received_methane") if 600 < e.time_s < 1200]
    assert delivered and all(e.caused_by == ("payload_bias",) for e in delivered), "tags survive the rebuilt message"
    with pytest.raises(dbench.UnsupportedFaultAtPoint) as e:
        dbench.simulate(None, HOUR, {"methane_link.message": inj(Bias(0.5), 600, 600)}, seed=3)
    assert "methane_link.payload_pct" in str(e.value) and "message" in str(e.value) and not isinstance(e.value.__cause__, TypeError)


def test_FI02_unknown_inactive_duplicate_and_malformed_fault_configurations_fail_before_the_run():
    with pytest.raises(dbench.UnknownInjectionPoint, match="Did you mean 'methane_sensor.reading_pct'"):
        dbench.simulate(faults={"methane_sensor.readin_pct": inj(Bias(0.1), 1, 1)}, seed=1)
    with pytest.raises(dbench.UnavailableInjectionPoint, match="interlock.gate"):
        dbench.simulate(faults={"interlock.gate": inj(StuckAt(True), 1, 1)}, seed=1)
    with pytest.raises(dbench.UnavailableInjectionPoint):
        dbench.simulate(dbench.Architecture(comm_topology="shared"), faults={"water_link.message": inj(PacketLoss(1.0), 1, 1)}, seed=1)
    with pytest.raises(dbench.InvalidFaultConfiguration, match="duplicate injector name"):
        dbench.simulate(faults={"pump.capacity_m3_s": inj(Gain(0.5), 1, 1, "x"), "controller.command": inj(StuckAt(True), 1, 1, "x")}, seed=1)
    with pytest.raises(dbench.InvalidFaultConfiguration, match="unknown injector"):
        dbench.simulate(faults={"pump.capacity_m3_s": FaultInjector(Gain(0.5), Never(), ConstantTime(5.0), trigger=Trigger(by="nobody"), name="t")}, seed=1)
    for bad in ([inj(Bias(0.1), 1, 1)], {"pump.capacity_m3_s": Bias(0.1)}, "bias"):
        with pytest.raises(dbench.InvalidFaultConfiguration):
            dbench.simulate(faults=bad, seed=1)
    r = dbench.simulate(None, SHORT, {"methane_sensor.reading_pct": inj(Bias(0.1), 10, 30, "one")}, seed=1)
    assert r.faults.activation("one").point == "methane_sensor.reading_pct"
    with pytest.raises(dbench.UnknownInjectionPoint):                      # names of earlier versions are not accepted
        dbench.simulate(None, SHORT, {"methane_sensor.reading": inj(Bias(0.1), 10, 30)}, seed=1)


# --------------------------------------------------------------------------- scenario 1, FI-03, FI-04
def test_scenario1_FI03_sensor_bias_alters_only_its_reading_and_what_follows_from_it():
    bias = {"methane_sensor.reading_pct": inj(Bias(-0.3), 1800, 600, "bias")}
    nominal, faulty = dbench.simulate_pair(None, bias, HOUR, seed=3, record="all")
    a = faulty.faults.activation("bias")
    assert (a.scheduled_s, a.activated_s, a.deactivated_s) == (1800.0, 1800.0, 2400.0) and a.observed_effect and not a.active_at_end
    assert (a.first_modified_s, a.last_modified_s, a.modified_count) == (1800.0, 2390.0, 60)
    tn, vn = nominal.signal("methane_sensor.reading_pct")
    _, vf = faulty.signal("methane_sensor.reading_pct")
    inside = (tn >= 1800) & (tn < 2400)
    assert np.allclose(vf[inside] - vn[inside], -0.3) and np.array_equal(vf[~inside], vn[~inside])
    for name in ("methane.concentration_pct", "sump.inflow_total_m3_s", "ventilation.actual_m3_s"):
        assert np.array_equal(nominal.signal(name)[1], faulty.signal(name)[1]), f"{name} is not downstream of the reading"
    assert np.array_equal(nominal.signal("water_sensor.reading_m")[1][:180], faulty.signal("water_sensor.reading_m")[1][:180])
    reached = faulty.faults.affected("bias")
    assert list(reached) == ["methane_link", "methane_sensor", "controller", "command_link", "pump", "sump"]
    assert reached["methane_sensor"] == 1800.0 and reached["controller"] == 1800.5 and reached["pump"] == 1805.5
    assert all(e.time_s >= 1800.0 for e in faulty.events(fault="bias")) and faulty.events(fault="bias")
    assert nominal.faults.names() == [] and nominal.metrics["faults_configured"] == 0
    assert (faulty.metrics["faults_configured"], faulty.metrics["faults_activated"], faulty.metrics["faults_effective"]) == (1, 1, 1)
    assert faulty.faults.campaign_spec["points"]["methane_sensor.reading_pct"][0]["fault"] == {"kind": "Bias", "value": -0.3, "relative": False}


def test_FI03_scheduled_activated_first_modified_and_deactivated_are_four_different_instants():
    r = dbench.simulate(None, HOUR, {"methane_sensor.reading_pct": inj(Bias(0.2), 103.2, 60, "b")}, seed=1)
    a = r.faults.activation("b")
    assert (a.scheduled_s, a.activated_s, a.first_modified_s, a.last_modified_s, a.deactivated_s) == (103.2, 104.0, 110.0, 160.0, 164.0)
    assert a.intervals == ((104.0, 164.0),) and a.modified_count == 6
    t, active = r.faults.flag("b")
    assert list(t[active]) == [float(x) for x in range(104, 164)]
    t, effective = r.faults.effect_flag("b")
    assert list(t[effective]) == [110.0, 120.0, 130.0, 140.0, 150.0, 160.0] and list(r.faults.effect_times("b")) == list(t[effective])
    never = dbench.simulate(None, SHORT, {"methane_sensor.reading_pct": inj(Bias(0.2), 500, 60, "later")}, seed=1).faults.activation("later")
    assert never.scheduled_s == 500.0 and not never.activated and never.activated_s is None and not never.observed_effect, "configured is not activated"


def test_scenario4_activated_but_ineffective_faults_are_reported_as_such():
    zero = dbench.simulate(None, HOUR, {"methane_sensor.reading_pct": inj(Bias(0.0), 100.3, 50, "zero")}, seed=3)
    a = zero.faults.activation("zero")
    assert a.activated and (a.scheduled_s, a.activated_s, a.deactivated_s) == (100.3, 101.0, 151.0)
    assert a.first_modified_s is None and a.modified_count == 0 and not a.observed_effect and zero.faults.affected("zero") == {}
    assert zero.faults.flag("zero")[1].sum() == 50 and not zero.faults.effect_flag("zero")[1].any()
    assert (zero.metrics["faults_activated"], zero.metrics["faults_effective"]) == (1, 0)
    assert zero.digest() != dbench.simulate(None, HOUR, seed=3).digest() and zero.metrics["water_removed_m3"] == dbench.simulate(None, HOUR, seed=3).metrics["water_removed_m3"]
    idle = dbench.simulate(None, HOUR, {"command_link.message": inj(PacketLoss(1.0), 1, 8, "nothing_to_lose")}, seed=3)
    b = idle.faults.activation("nothing_to_lose")
    assert b.activated and b.modified_count == 0 and not b.observed_effect, "no message was sent while the loss was active"
    lost = dbench.simulate(None, HOUR, {"command_link.message": inj(PacketLoss(1.0), 100, 20, "lost")}, seed=3).faults.activation("lost")
    assert lost.modified_count == 4 and lost.observed_effect, "a suppressed message is an effect although no value appears downstream"


def test_FI04_flags_and_tags_agree_with_the_fiblock_log_for_a_stochastic_fault():
    faults = {"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1.0 / 400.0), MeanTimeToRepair(90.0), name="wear")}
    r = dbench.simulate(None, dbench.Conditions(horizon_s=7200.0), faults, seed=8, record=["pump.discharge_m3_s"])
    a = r.faults.activation("wear")
    log = [(x["kind"], x["time"]) for x in r.faults.log if x["injector"] == "wear"]
    starts, ends = [t for k, t in log if k == "activation"], [t for k, t in log if k == "deactivation"]
    assert len(starts) >= 5 and [i[0] for i in a.intervals] == starts and [i[1] for i in a.intervals if i[1] is not None] == ends
    t, active = r.faults.flag("wear")
    expected = np.zeros(len(t), dtype=bool)
    for i, s in enumerate(starts):
        expected |= (t >= s) & (t < (ends[i] if i < len(ends) else np.inf))
    assert np.array_equal(active, expected) and len(t) == 7201 and t[0] == 0.0 and t[-1] == 7200.0
    times = r.faults.effect_times("wear")
    assert len(times) == a.modified_count == int(active[:-1].sum()), "the capacity passes the point once per step: every active step is modified"
    assert active[times.astype(int)].all(), "nothing is modified outside the active intervals"
    assert all(any(s <= e.time_s for s in starts) for e in r.events(fault="wear"))
    assert r.faults.to_dict()["injection_clock"] == {"period_s": 1.0, "ticks": 7201, "first_tick_s": 0.0}


# ----------------------------------------------------------------------------------- scenario 5, FI-05
def test_scenario5_FI05_onset_at_zero_and_between_ticks():
    faults = {"methane_sensor.reading_pct": [inj(Bias(0.1), 0.0, 30, "t0"), inj(Bias(0.0), 100.3, 50, "off_grid")]}
    r = dbench.simulate(None, HOUR, faults, seed=3)
    t0, off = r.faults.activation("t0"), r.faults.activation("off_grid")
    assert (t0.scheduled_s, t0.activated_s, t0.deactivated_s, t0.first_modified_s) == (0.0, 0.0, 30.0, 10.0), "active from the first instant"
    assert (off.scheduled_s, off.activated_s) == (100.3, 101.0), "first tick at or after the scheduled onset"
    half = dbench.simulate(None, dbench.Conditions(horizon_s=600.0, physics_dt_s=0.5), {"methane_sensor.reading_pct": inj(Bias(0.0), 100.3, 50, "off_grid")}, seed=3)
    assert half.faults.activation("off_grid").activated_s == 100.5 and half.times["injection_clock_period_s"] == 0.5


def test_FI05_the_injection_clock_is_fixed_failure_probability_is_per_tick_failure_rate_is_per_second():
    def activations(event, arch=None, dt=1.0, seed=5):
        r = dbench.simulate(arch, dbench.Conditions(horizon_s=7200.0, physics_dt_s=dt), {"pump.capacity_m3_s": FaultInjector(Gain(1.0), event, Once(), name="e")}, seed=seed)
        return [i[0] for i in r.faults.activation("e").intervals]
    busy = dbench.Architecture(methane_interlock="local", water_sensor="precise", methane_sensor="precise", interlock_sensor="precise", link="slow")
    for event in (FailureProbability(0.01), FailureRate(0.01)):
        assert activations(event) == activations(event, busy), "polled on the fixed clock, not once per event of the system"
    per_tick = [len(activations(FailureProbability(0.01), dt=dt, seed=s)) for dt in (1.0, 0.5) for s in range(4)]
    per_second = [len(activations(FailureRate(0.01), dt=dt, seed=s)) for dt in (1.0, 0.5) for s in range(4)]
    coarse, fine = sum(per_tick[:4]) / 4, sum(per_tick[4:]) / 4
    assert 1.6 < fine / coarse < 2.4, "a per-tick probability doubles its events when the tick is halved"
    coarse, fine = sum(per_second[:4]) / 4, sum(per_second[4:]) / 4
    assert 0.8 < fine / coarse < 1.25, "a rate per second does not depend on the tick"


# --------------------------------------------------------------------------- scenarios 6, 7; FI-06
def test_scenario6_FI06_a_campaign_object_can_be_reused_and_is_never_modified():
    campaign = Campaign({"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1.0 / 600.0), MeanTimeToRepair(120.0), name="cap")}, seed=99)
    first = dbench.simulate(None, HOUR, campaign, seed=4)
    second = dbench.simulate(None, HOUR, campaign, seed=4)
    other = dbench.simulate(None, HOUR, campaign, seed=5)
    assert first.digest() == second.digest() and first.faults.activation("cap").intervals == second.faults.activation("cap").intervals
    assert first.faults.activation("cap").intervals != other.faults.activation("cap").intervals, "fault randomness follows the execution seed"
    assert campaign.t == 0.0 and len(campaign.log) == 0 and campaign.seed == 99 and not campaign.active(), "the caller's campaign is untouched"
    assert first.faults.campaign_spec["seed_supplied_by_caller"] == 99 and first.provenance["fault_seed"] == fault_seed(4)
    pinned = [dbench.simulate(None, HOUR, campaign, seed=s, fault_seed=7).faults.activation("cap").intervals for s in (4, 5)]
    assert pinned[0] == pinned[1], "fault_seed fixes the fault realisation independently of the environment"
    campaign.advance(50.0)                       # the caller may go on using it
    assert dbench.simulate(None, HOUR, campaign, seed=4).digest() == first.digest()
    injector = inj(Gain(0.5), 100, 100, "same_object")
    a = dbench.simulate(None, HOUR, {"pump.capacity_m3_s": injector}, seed=1)
    b = dbench.simulate(None, HOUR, {"pump.capacity_m3_s": injector}, seed=1)
    assert a.digest() == b.digest() and injector.point is None and not injector.error_flag


def test_scenario7_FI06_independent_faults_a_chained_trigger_and_repair_follow_fiblock():
    faults = {"methane_sensor.reading_pct": inj(Bias(0.2), 500, 100, "first"),
              "water_sensor.reading_m": FaultInjector(Bias(0.2), Never(), ConstantTime(60.0), trigger=Trigger(by="first", delay=20.0), name="chained"),
              "pump.capacity_m3_s": inj(Gain(0.5), 510, 30, "independent"),
              "controller.command": FaultInjector(StuckAt(True), Deterministic(900.0), InfiniteTime(), name="for_ever")}
    r = dbench.simulate(None, HOUR, faults, seed=3)
    span = {a.name: (a.activated_s, a.deactivated_s) for a in r.faults.activations}
    assert span == {"first": (500.0, 600.0), "chained": (520.0, 580.0), "independent": (510.0, 540.0), "for_ever": (900.0, None)}
    assert r.faults.activation("for_ever").active_at_end and r.faults.flag("for_ever")[1][900:].all()
    simultaneous = r.faults.flag("first")[1] & r.faults.flag("chained")[1] & r.faults.flag("independent")[1]
    assert simultaneous.sum() == 20
    assert [x["source"] for x in r.faults.log if x["injector"] == "chained" and x["kind"] == "activation"] == ["trigger:first"]


def test_FI06_fault_streams_cannot_collide_with_simulator_streams():
    name = "riskcps.component.methane_sensor.noise"              # an injector named exactly like a simulator stream (former-name prefix)
    campaign, _ = prepare_campaign({"methane_sensor.reading_pct": FaultInjector(Noise(0.1), Deterministic(0.0), InfiniteTime(), name=name)},
                                   {p.id: p for p in dbench.injection_points()}, fault_seed(1))
    sensor = Simulation(1).rng("methane_sensor.noise")
    assert campaign.injectors[0].rng.normal() != sensor.normal()
    colliding = Campaign({"x": FaultInjector(Noise(0.1), Deterministic(0.0), InfiniteTime(), name=name)}, seed=1)     # what happened before: same root seed
    assert colliding.injectors[0].rng.normal() == Simulation(1).rng("methane_sensor.noise").normal()
    faults = {"methane_sensor.reading_pct": FaultInjector(Noise(0.1), Deterministic(600.0), ConstantTime(600.0), name=name)}
    nominal, faulty = dbench.simulate_pair(None, faults, HOUR, seed=1, record=["methane_sensor.reading_pct", "water_sensor.reading_m"])
    tn, vn = nominal.signal("methane_sensor.reading_pct")
    vf = faulty.signal("methane_sensor.reading_pct")[1]
    outside = (tn < 600) | (tn >= 1200)
    assert np.array_equal(vn[outside], vf[outside]), "a fault's random draws never shift the sensor's own noise"
    assert np.array_equal(nominal.signal("water_sensor.reading_m")[1][:60], faulty.signal("water_sensor.reading_m")[1][:60])


# ------------------------------------------------------------------------------------ scenarios 8, 9, 10
def test_scenario8_a_shared_link_fault_hits_both_readings_only_in_the_shared_topology():
    shared = dbench.simulate(dbench.Architecture(comm_topology="shared"), HOUR, {"sensor_link.message": inj(PacketLoss(1.0), 600, 600, "shared_link")},
                         seed=3, record="all")
    for name in ("controller.water_input_m", "controller.methane_input_pct"):
        t = shared.signal(name)[0]
        assert not ((t > 601) & (t < 1200)).any() and ((t > 1200) & (t < 1300)).any(), f"{name} stops and resumes"
    assert shared.details["links"]["sensor_link"]["dropped"] == 120
    g = dbench.graph(dbench.Architecture(comm_topology="shared"))
    assert {e["source_id"] for e in g["edges"] if e["target_id"] == "sensor_link"} == {"water_sensor", "methane_sensor"}
    with pytest.raises(dbench.UnavailableInjectionPoint):
        dbench.simulate(dbench.Architecture(), HOUR, {"sensor_link.message": inj(PacketLoss(1.0), 600, 600)}, seed=3)
    independent = dbench.simulate(dbench.Architecture(), HOUR, {"water_link.message": inj(PacketLoss(1.0), 600, 600, "water_only")}, seed=3, record="all")
    tw, tm = independent.signal("controller.water_input_m")[0], independent.signal("controller.methane_input_pct")[0]
    assert not ((tw > 601) & (tw < 1200)).any() and ((tm > 601) & (tm < 1200)).sum() == 59, "the methane reading is not affected"
    assert "methane_link" not in independent.faults.affected("water_only")


def test_scenario9_ventilation_fault_changes_methane_while_the_source_digest_is_identical():
    nominal, faulty = dbench.simulate_pair(None, {"ventilation.available": inj(StuckAt(False), 900, 900, "fan_off")},
                                       dbench.Conditions(horizon_s=3600.0, scenario="high_methane"), seed=3)
    assert nominal.provenance["source_event_digest"] == faulty.provenance["source_event_digest"]
    assert nominal.provenance["exogenous_scenario_id"] == faulty.provenance["exogenous_scenario_id"] and nominal.run_id != faulty.run_id
    assert faulty.metrics["peak_methane_pct"] > nominal.metrics["peak_methane_pct"] + 0.5
    assert faulty.metrics["methane_emitted_m3"] == nominal.metrics["methane_emitted_m3"]
    assert faulty.metrics["ventilation_air_volume_m3"] == pytest.approx(nominal.metrics["ventilation_air_volume_m3"] - 900 * 0.9)
    assert list(faulty.faults.affected("fan_off"))[:2] == ["methane_zone", "ventilation"]
    assert faulty.provenance["pair"]["role"] == "faulty" and faulty.provenance["pair"]["partner_run_id"] == nominal.run_id


def test_scenario10_fiblock_is_the_installed_package_with_one_version():
    assert importlib.metadata.version("fiblock") == fiblock.__version__
    assert tuple(int(x) for x in fiblock.__version__.split(".")[:2]) >= (0, 3), "0.3.0 corrected the repeated polling of stochastic fault events"
    assert dbench.simulate(None, SHORT, seed=1).provenance["fiblock_version"] == fiblock.__version__
    assert all(cls.__module__.startswith("fiblock.") for cls in (Bias, PacketLoss, FailureRate, Campaign)), "no fault class is defined in dependbench"
    import dependbench.faults as layer
    own = [n for n, obj in vars(layer).items() if isinstance(obj, type) and obj.__module__ == layer.__name__]
    assert sorted(own) == ["FaultActivation", "FaultBinding", "FaultResults", "PointInfo", "_Stats"]


def test_scenario1_the_same_seeded_execution_is_identical_in_another_process():
    code = ("import dependbench as dbench\nfrom fiblock import *\n"
            "f={'methane_sensor.reading_pct': FaultInjector(Bias(-0.3), Deterministic(1800.0), ConstantTime(600.0), name='bias'),"
            "'pump.capacity_m3_s': FaultInjector(Gain(0.5), FailureRate(1/600.0), MeanTimeToRepair(120.0), name='cap')}\n"
            "print(dbench.simulate(None, dbench.Conditions(horizon_s=3600.0), f, seed=3, record='all').digest())")
    outs = {_fresh_python(code, str(h))
            for h in (0, 1, 12345)}
    f = {"methane_sensor.reading_pct": inj(Bias(-0.3), 1800, 600, "bias"),
         "pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1 / 600.0), MeanTimeToRepair(120.0), name="cap")}
    local = dbench.simulate(None, HOUR, f, seed=3, record="all").digest()
    assert outs == {local}, outs
