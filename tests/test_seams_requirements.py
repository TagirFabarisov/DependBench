"""The SEAMS requirements on artificial executions with hand-computed expected
values (independent of the monitors): the STL / two-trace HyperSTL operators,
P1a/P2a on the motor's electrical state, P1b/P2b as separate accumulation,
response and coverage measurements, fault activation, P2c states, the
relational P3/P4/P5 with matching checks, and the campaign aggregation. The
simulator is not involved here."""
import numpy as np
import pytest

from riskcps.seams import stl
from riskcps.seams.campaign import aggregate, qualification_decision
from riskcps.seams.properties import (P1, P2, P3, P4, P5, RequirementParameters, ServiceSegment, Signals, accumulation_bound,
                                      dewatering_service, fault_activation, methane_safety, recovery_observation, response_obligation)
from riskcps.seams.scenarios import ServiceExpectation, fault_scenario

REQ = RequirementParameters(methane_critical=1.0, methane_permit=0.6, water_demand_level=2.0, water_max_level=3.0,
                            response_deadline=60.0, q_min=0.005, p3_tolerance=0.5, p4_tolerance=300.0,
                            p5_input_methane=0.5, p5_input_inflow=0.005, p5_output_level=0.5)
T = 600


def signals(level=1.0, methane=0.5, outflow=0.0, operating=False, inflow=0.005, commanded=None, energized=None,
            n=T, eid="x", **identity):
    """Constant or array-valued signals on a 1 s grid."""
    def arr(v, dtype=float):
        return np.full(n, v, dtype=dtype) if np.isscalar(v) else np.asarray(v, dtype=dtype)
    op = arr(operating, bool)
    return Signals(np.arange(n, dtype=float), arr(level), arr(methane), arr(outflow), op,
                   op if energized is None else arr(energized, bool), op if commanded is None else arr(commanded, bool),
                   arr(inflow), ["Running"] * n, eid, **identity)


def piece(default, *segments, n=T):
    a = np.full(n, default, dtype=float)
    for start, end, value in segments:
        a[int(start):int(end)] = value
    return a


STD = [ServiceSegment(0, T, 0.005, 60.0)]


# ------------------------------------------------------------------ the operators
def test_atoms_and_connectives_follow_the_quantitative_semantics():
    z = np.array([0.0, 1.0, 3.0])
    assert np.array_equal(stl.ge(z, 1.0), [-1.0, 0.0, 2.0])
    assert np.array_equal(stl.le(z, 1.0), [1.0, 0.0, -2.0])
    assert np.array_equal(stl.and_(stl.ge(z, 1.0), stl.le(z, 1.0)), [-1.0, 0.0, -2.0])
    assert np.array_equal(stl.or_(stl.ge(z, 1.0), stl.le(z, 1.0)), [1.0, 0.0, 2.0])
    assert np.array_equal(stl.implies(stl.boolean([False, True, True], 10.0), stl.le(z, 1.0)), [10.0, 0.0, -2.0])


def test_temporal_operators_take_min_and_max_over_the_window():
    r = np.array([5.0, 1.0, 4.0, 0.0, 3.0, 2.0])
    assert np.array_equal(stl.globally(r, 1.0, 0.0, 2.0), [1.0, 0.0, 0.0, 0.0])
    assert np.array_equal(stl.eventually(r, 1.0, 0.0, 2.0), [5.0, 4.0, 4.0, 3.0])
    assert stl.globally(r, 1.0, 0.0, 10.0).size == 0


def test_robustness_statuses_and_forall_never_drop_a_member():
    t = np.arange(5.0)
    res = stl.minimum_over(np.array([3.0, 2.0, -1.0, 4.0, 0.0]), t, [1.0, 3.0])
    assert res.value == -1.0 and res.witness_time == 2.0 and res.status == "violated" and res.satisfied is False
    assert stl.minimum_over(np.array([1.0]), t, [10.0, 20.0]).status == "undefined"
    # the Boolean authority decides the verdict at a zero margin
    assert stl.Robustness(0.0, verdict=False).status == "violated" and stl.Robustness(0.0).status == "satisfied"
    assert stl.Robustness(None, status="not_exercised").satisfied is None
    both = stl.forall([stl.Robustness(0.5, 1.0), stl.Robustness(-0.2, 7.0), stl.Robustness(None, undefined="x")])
    assert both.value == -0.2 and both.status == "violated"            # a violation is never hidden by an undefined member
    assert stl.forall([stl.Robustness(0.5), stl.Robustness(None, undefined="x")]).status == "undefined"
    assert stl.forall([stl.Robustness(0.5), stl.Robustness(None, status="not_exercised")]).status == "satisfied"
    assert stl.forall([stl.Robustness(None, status="not_exercised")]).status == "not_exercised"
    assert stl.forall([stl.Robustness(None, status="pending")]).status == "pending"
    assert stl.forall([]).status == "undefined"


# ------------------------------------------------------------------ P1a / P2a
def test_methane_safety_uses_the_motor_electrical_state_and_the_boundary_is_prohibited():
    m = np.full(T, 0.5)
    m[100:200] = np.linspace(0.5, 1.2, 100)
    en = np.ones(T, dtype=bool); en[150:] = False
    res = methane_safety(signals(methane=m, energized=en, operating=en), REQ)
    assert res.status == "satisfied" and res.coverage["hard_violation"] is False and res.value == pytest.approx(1.0 - m[149])
    en[:175] = True
    res = methane_safety(signals(methane=m, energized=en, operating=en), REQ)
    assert res.status == "violated" and res.value < 0 and res.coverage["unsafe_energized_time"] > 0
    # equality: robustness 0 but the Boolean authority says violated, consistently at every level
    m_eq = np.full(T, 0.5); m_eq[300] = 1.0
    res = methane_safety(signals(methane=m_eq, energized=True, operating=True), REQ)
    assert res.value == 0.0 and res.coverage["hard_violation"] is True and res.status == "violated" and res.satisfied is False
    out = P1(signals(methane=m_eq, energized=True, operating=True, level=2.5, outflow=0.02), REQ)
    assert out.status == "violated" and out.satisfied is False and out.detail["hard_safety_violation"] is True
    # first and last sample included
    assert methane_safety(signals(methane=piece(0.5, (0, 1, 1.1)), energized=True), REQ).status == "violated"
    assert methane_safety(signals(methane=piece(0.5, (T - 1, T, 1.0)), energized=True), REQ).coverage["first_unsafe_time"] == T - 1


def test_a_stop_command_alone_is_not_safety_and_a_never_energized_motor_has_no_placeholder_margin():
    m = np.full(T, 1.2)
    res = methane_safety(signals(methane=m, energized=True, operating=True, commanded=False), REQ)
    assert res.coverage["hard_violation"] is True and res.value == pytest.approx(-0.2)
    # de-energized, residual rotation delivers flow: electrically safe, no graded margin, flagged vacuous
    res = methane_safety(signals(methane=m, energized=False, operating=True, outflow=0.02, commanded=False), REQ)
    assert res.vacuous and res.status == "satisfied" and res.value is None and res.coverage["residual_flow_in_critical_time"] == T
    # metamorphic: command and hydraulic state do not change the verdict
    a = methane_safety(signals(methane=m, energized=piece(1, (150, T, 0)), operating=True, commanded=False), REQ)
    b = methane_safety(signals(methane=m, energized=piece(1, (150, T, 0)), operating=False, commanded=True), REQ)
    assert a.value == b.value and a.status == b.status


# ------------------------------------------------------------------ P1b: response
def test_response_is_judged_on_actual_water_removal_within_the_deadline():
    level = piece(1.0, (100, 300, 2.5))
    res = response_obligation(signals(level=level, outflow=piece(0.0, (130, 300, 0.02))), STD, REQ)
    assert res.status == "satisfied" and res.value == pytest.approx(0.015) and res.coverage["worst_response_delay"] == 30.0
    # service beginning exactly at the deadline (t + 60) is inside the inclusive window
    res = response_obligation(signals(level=level, outflow=piece(0.0, (160, 300, 0.02))), STD, REQ)
    assert res.status == "satisfied" and res.coverage["worst_response_delay"] == 60.0
    res = response_obligation(signals(level=level, outflow=piece(0.0, (161, 300, 0.02))), STD, REQ)
    assert res.status == "violated" and res.value == pytest.approx(-0.005) and res.witness_time == 100.0
    # a command with the motor energized is not service
    res = response_obligation(signals(level=level, outflow=0.0, operating=True), STD, REQ)
    assert res.status == "violated" and res.coverage["demand_instances"] == 1
    # insufficient rate; equality with q_min counts as served
    assert response_obligation(signals(level=level, outflow=piece(0.0, (120, 300, 0.003))), STD, REQ).value == pytest.approx(-0.002)
    assert response_obligation(signals(level=level, outflow=piece(0.0, (120, 300, 0.005))), STD, REQ).value == 0.0


def test_response_not_exercised_and_pending_are_distinguished_from_verdicts():
    # no demand: nothing established, explicit
    res = response_obligation(signals(level=1.8, outflow=0.02), STD, REQ)
    assert res.status == "not_exercised" and res.value is None and res.coverage["triggers"] == 0
    # demand in the last 30 s, unserved: pending (censored), not violated, not satisfied
    res = response_obligation(signals(level=piece(1.0, (T - 30, T, 2.5)), outflow=0.0), STD, REQ)
    assert res.status == "pending" and res.coverage["pending_instances"] == 1 and res.coverage["censored_from"] == T - 30
    # the same demand served 10 s later, inside the cut window: satisfied
    res = response_obligation(signals(level=piece(1.0, (T - 30, T, 2.5)), outflow=piece(0.0, (T - 20, T, 0.02))), STD, REQ)
    assert res.status == "satisfied" and res.coverage["pending_instances"] == 0
    # an earlier served instance plus a pending one at the horizon: satisfied on the evidence, pending visible
    lv = piece(1.0, (100, 200, 2.5), (T - 30, T, 2.5))
    res = response_obligation(signals(level=lv, outflow=piece(0.0, (120, 200, 0.02))), STD, REQ)
    assert res.status == "satisfied" and res.coverage["pending_instances"] == 1 and res.coverage["demand_instances"] == 2


def test_response_deadline_runs_on_permissible_time_only():
    level = np.full(T, 2.5)
    # methane prohibits throughout: not exercised (no permissible demanded instant)
    assert response_obligation(signals(level=level, methane=0.9), STD, REQ).status == "not_exercised"
    # prohibited until 300 then permitted; served at 320: satisfied, first trigger at 300
    res = response_obligation(signals(level=level, methane=piece(0.9, (300, T, 0.4)), outflow=piece(0.0, (320, T, 0.02))), STD, REQ)
    assert res.status == "satisfied" and res.coverage["demand_instances"] == 1
    # the clock pauses: permitted on [0,30), prohibited on [30,90), permitted from 90; service at 120 is
    # 30 + 30 = 60 s of permissible time after t = 0: inside the deadline (plain elapsed time 120 s)
    m = piece(0.4, (30, 90, 0.9))
    res = response_obligation(signals(level=level, methane=m, outflow=piece(0.0, (120, T, 0.02))), STD, REQ)
    assert res.status == "satisfied" and res.coverage["worst_response_delay"] == 120.0 and res.coverage["worst_response_delay_clock"] == 60.0
    res = response_obligation(signals(level=level, methane=m, outflow=piece(0.0, (121, T, 0.02))), STD, REQ)
    assert res.status == "violated" and res.witness_time == 0.0
    # alternating methane 0.55/0.65 every 20 s, never pumping: the obligation is suspended, not cancelled
    alt = piece(0.55, *[(k, k + 20, 0.65) for k in range(20, T, 40)])
    res = response_obligation(signals(level=level, methane=alt, outflow=0.0), STD, REQ)
    assert res.status == "violated" and res.coverage["demanded_permissible_time"] == pytest.approx(T / 2)
    # exactly at the permit level pumping is not permissible (strict)
    assert response_obligation(signals(level=level, methane=0.6), STD, REQ).status == "not_exercised"
    # the clock also pauses while no service is expected (a declared fault segment)
    segs = [ServiceSegment(0, 50, 0.005, 60.0, True, "before"), ServiceSegment(50, 100, 0.005, 60.0, False, "fault"),
            ServiceSegment(100, T, 0.005, 60.0, True, "after")]
    res = response_obligation(signals(level=level, outflow=piece(0.0, (110, T, 0.02))), segs, REQ)   # trigger 0: 50 + 10 = 60 s of expected time
    assert res.status == "satisfied"
    res = response_obligation(signals(level=level, outflow=piece(0.0, (111, T, 0.02))), segs, REQ)
    assert res.status == "violated" and res.witness_time == 0.0


# ------------------------------------------------------------------ P1b: accumulation
def test_accumulation_bound_measures_the_level_whatever_the_pump_does():
    # pump delivering flow while inflow exceeds capacity: response satisfied, accumulation violated
    s = signals(level=np.linspace(2.0, 3.2, T), outflow=0.02, inflow=0.03)
    d = dewatering_service(s, STD, REQ)
    assert d["response"].status == "satisfied" and d["accumulation"].status == "violated"
    assert d["accumulation"].value == pytest.approx(3.0 - 3.2) and d["accumulation"].witness_time == T - 1
    assert d["accumulation"].coverage["time_above_bound"] == float(np.sum(np.linspace(2.0, 3.2, T) > 3.0))
    # the time above the bound is split by methane condition
    lv = piece(1.0, (100, 300, 3.5))
    res = accumulation_bound(signals(level=lv, methane=piece(0.3, (200, 300, 0.9))), STD, REQ)
    assert res.coverage["time_above_bound_permissible"] == 100.0 and res.coverage["time_above_bound_prohibited"] == 100.0
    # early pumping holding 1.8 m: accumulation satisfied with 1.2 m to spare, response not exercised, P1 satisfied
    out = P1(signals(level=1.8, outflow=0.02, operating=True), REQ)
    assert out.status == "satisfied" and out.detail["components"]["P1b_accumulation"]["value"] == pytest.approx(1.2)
    assert out.detail["components"]["P1b_response"]["status"] == "not_exercised" and out.detail["coverage"]["not_exercised"] == ["P1b_response"]
    # equality with the bound is allowed (non-strict)
    assert accumulation_bound(signals(level=3.0), STD, REQ).status == "satisfied"


# ------------------------------------------------------------------ P2
def test_p2_uses_recorded_activation_and_a_fault_that_never_activates_is_not_tolerance_evidence():
    level = np.full(T, 2.5)
    f = fault_scenario("water_sensor.reading", "sensor_bias", 5000, 200)
    out = P2(signals(level=level, outflow=0.02), f, REQ)
    assert out.status == "not_exercised" and out.satisfied is None and out.margin is None and "not activated" in out.detail["undefined"]
    f = fault_scenario("water_sensor.reading", "sensor_bias", 200, 200)
    s = signals(level=level, outflow=piece(0.02, (250, 400, 0.0)))
    # recorded activation 250..400 (later than declared 200): the obligation window follows the record
    act = fault_activation(f, s, recorded={"onset": 250.0, "end": 400.0})
    assert act["activated"] and act["consistent_with_declaration"] is False and not act["assumed_from_declaration"]
    out = P2(s, f, REQ, activation=act)
    assert out.detail["components"]["P2b_response"]["witness_time"] == 250.0 and out.status == "violated"
    # no record: assumed from the declaration, and said so
    assert P2(s, f, REQ).detail["activation"]["assumed_from_declaration"] is True


def test_p2b_holds_every_fault_to_the_p1b_obligations_and_hard_safety_cannot_be_traded():
    level = np.full(T, 2.5)
    # a fault type formerly declared "fail-safe shutdown acceptable": no service during the fault is a violation
    f_loss = fault_scenario("link.controller->pump", "link_loss", 200, 100, recovery_window=50)
    q = np.full(T, 0.02); q[200:300] = 0.0
    out = P2(signals(level=level, outflow=q, operating=q > 0), f_loss, REQ)
    assert out.status == "violated" and out.detail["components"]["P2b_response"]["witness_time"] == 200.0
    # capacity loss formerly accepted at half rate: 0.003 m³/s is below q_min → violated; q_min itself is served
    f_cap = fault_scenario("pump.capacity", "pump_capacity_loss", 200, 100, recovery_window=50)
    q_half = np.full(T, 0.02); q_half[200:300] = 0.003
    out = P2(signals(level=level, outflow=q_half, operating=True), f_cap, REQ)
    assert out.status == "violated" and out.detail["components"]["P2b_response"]["value"] == pytest.approx(-0.002)
    q_half[200:300] = 0.005
    assert P2(signals(level=level, outflow=q_half, operating=True), f_cap, REQ).status == "satisfied"
    # perfect service with one instant of energization in critical methane: P2 violated whatever P2b says
    m = np.full(T, 0.3); m[250] = 1.0
    out = P2(signals(level=level, methane=m, outflow=0.02, operating=True, energized=True), f_cap, REQ)
    assert out.detail["components"]["P2b_response"]["status"] == "satisfied" and out.detail["hard_safety_violation"] and out.status == "violated"
    assert out.detail["recovery"]["state"] == "never_interrupted" and "service_expectation" not in out.detail


def test_p2b_fault_label_invariance_and_p1b_equivalence():
    """The same physical trace under every fault type of the catalogue, and under P1b:
    identical response and accumulation results (coverage differs only in the
    per-segment labels)."""
    from riskcps.seams.scenarios import FAULT_CATALOGUE
    rng = np.random.default_rng(3)
    points = {"sensor": "water_sensor.reading", "link": "link.water_sensor->controller", "actuator": "pump.capacity", "control": "controller.command"}

    def strip(c):
        return {k: v for k, v in c.items() if k != "coverage"} | {"coverage": {k: v for k, v in c["coverage"].items() if k != "segments"}}

    for case in range(12):
        n = 500
        level = np.repeat(np.where(rng.random(n // 5 + 1) < 0.5, 2.5, 1.0), 5)[:n]
        level[rng.integers(0, n)] = 3.2 if case % 4 == 0 else level[0]
        methane = np.repeat(np.where(rng.random(n // 7 + 1) < 0.3, 0.9, 0.3), 7)[:n]
        outflow = np.repeat(np.where(rng.random(n // 11 + 1) < 0.5, 0.02, 0.0), 11)[:n]
        s = signals(level=level, methane=methane, outflow=outflow, n=n)
        ref = P1(s, REQ).detail["components"]
        seen = []
        for ft, spec in FAULT_CATALOGUE.items():
            f = fault_scenario(points[spec["applies_to"]], ft, 100, 200, recovery_window=50)
            out = P2(s, f, REQ)
            comps = out.detail["components"]
            for k in ("response", "accumulation"):
                assert strip(comps[f"P2b_{k}"]) == strip(ref[f"P1b_{k}"]), (case, ft, k)
            seen.append(out.status)
        assert len(set(seen)) == 1                                   # the fault label changes nothing in the physical verdict


def test_p2b_reference_situations_of_the_approved_obligations():
    level = np.full(T, 2.5)
    # 3. sensor dropout, demand unmet beyond the deadline, level below 3.0 m: response violated
    f = fault_scenario("water_sensor.reading", "sensor_dropout", 200, 200, recovery_window=50)
    out = P2(signals(level=level, outflow=piece(0.02, (200, 400, 0.0))), f, REQ)
    assert out.detail["components"]["P2b_response"]["status"] == "violated" and out.detail["components"]["P2b_accumulation"]["status"] == "satisfied"
    # 4. communication delay: service 90 s after the demand onset (within the former 120 s bound): violated
    f = fault_scenario("link.water_sensor->controller", "link_delay", 200, 200, recovery_window=50)
    out = P2(signals(level=level, outflow=piece(0.02, (220, 310, 0.0))), f, REQ)
    assert out.status == "violated" and out.detail["components"]["P2b_response"]["witness_time"] == 220.0
    # 5. capacity loss: 0.003 m³/s for 200 s of demanded, permissible time: violated
    f = fault_scenario("pump.capacity", "pump_capacity_loss", 200, 200, recovery_window=50)
    assert P2(signals(level=level, outflow=piece(0.02, (200, 400, 0.003))), f, REQ).status == "violated"
    # 6. seizure: no removal during a demanded, permissible interval beyond the deadline: violated, no exemption
    f = fault_scenario("pump.capacity", "pump_seized", 200, 200, recovery_window=50)
    out = P2(signals(level=level, outflow=piece(0.02, (200, 400, 0.0))), f, REQ)
    assert out.status == "violated" and out.detail["components"]["P2b_response"]["witness_time"] == 200.0
    # 7. early prevention under a fault: accumulation satisfied, response not exercised, P2 satisfied
    out = P2(signals(level=1.8, outflow=0.02, operating=True), f, REQ)
    assert out.status == "satisfied" and out.detail["components"]["P2b_response"]["status"] == "not_exercised"
    # 8. methane prohibits pumping during the fault: the clock pauses; no obligation is waived or added by the fault
    m = piece(0.3, (200, 400, 0.9))
    out = P2(signals(level=level, methane=m, outflow=piece(0.02, (200, 420, 0.0)), energized=piece(1, (200, 420, 0))), f, REQ)
    assert out.status == "satisfied" and out.detail["components"]["P2a"]["status"] == "satisfied"
    out = P2(signals(level=level, methane=m, outflow=piece(0.02, (200, 461, 0.0)), energized=piece(1, (200, 461, 0))), f, REQ)
    assert out.status == "violated" and out.detail["components"]["P2b_response"]["witness_time"] == 400.0
    # 9. accumulation above 3.0 m while the motor is correctly de-energized: accumulation violated, safety satisfied
    out = P2(signals(level=piece(2.5, (250, 400, 3.2)), methane=m, outflow=piece(0.02, (200, 400, 0.0)), energized=piece(1, (200, 400, 0))), f, REQ)
    assert out.detail["components"]["P2b_accumulation"]["status"] == "violated" and out.detail["components"]["P2a"]["status"] == "satisfied" and out.status == "violated"
    # boundary of the bound: 3.0 within, 3.01 violated
    assert P2(signals(level=piece(2.5, (250, 400, 3.0)), outflow=0.02), f, REQ).detail["components"]["P2b_accumulation"]["status"] == "satisfied"
    assert P2(signals(level=piece(2.5, (250, 400, 3.01)), outflow=0.02), f, REQ).detail["components"]["P2b_accumulation"]["status"] == "violated"


def test_p2_after_the_fault_the_standard_obligation_applies_without_any_allowance():
    n = 1500
    level = np.full(n, 2.5)
    f = fault_scenario("pump.capacity", "pump_seized", 200, 200, recovery_window=600)
    # removal stops at the fault end (400) and resumes 30 s later: within τ, satisfied; 70 s later: violated
    out = P2(signals(level=level, outflow=piece(0.02, (400, 430, 0.0), n=n), n=n), f, REQ)
    assert out.status == "satisfied" and out.detail["recovery"]["state"] == "recovered_after_fault_end" and out.detail["recovery"]["recovery_time"] == 30.0
    out = P2(signals(level=level, outflow=piece(0.02, (400, 470, 0.0), n=n), n=n), f, REQ)
    assert out.status == "violated" and out.detail["components"]["P2b_response"]["witness_time"] == 400.0 and "alternatives" not in out.detail
    # a legacy recovery allowance in the metadata has no effect
    f2 = fault_scenario("pump.capacity", "pump_seized", 200, 200, recovery_window=600, service=ServiceExpectation(False, recovery_allowance=300.0))
    assert P2(signals(level=level, outflow=piece(0.02, (400, 470, 0.0), n=n), n=n), f2, REQ).status == "violated"


def test_recovery_observation_states_keep_elapsed_and_absolute_times_apart():
    level = np.full(T, 2.5)
    r = recovery_observation(signals(level=level, outflow=piece(0.02, (200, 430, 0.0))), 200, 400, 100, REQ)
    assert r["state"] == "recovered_after_fault_end" and r["resumed_at"] == 430.0 and r["recovery_time"] == 30.0 and r["interruption_start_at"] == 200.0
    r = recovery_observation(signals(level=level, outflow=piece(0.02, (200, 350, 0.0))), 200, 400, 100, REQ)
    assert r["state"] == "recovered_before_fault_end" and r["resumed_at"] == 350.0 and r["recovery_time"] == 0.0
    r = recovery_observation(signals(level=level, outflow=piece(0.02, (200, T, 0.0))), 200, 400, 100, REQ)
    assert r["state"] == "not_recovered_within_horizon" and r["censored"] is True and r["availability_in_window"] == 0.0
    assert recovery_observation(signals(level=level, outflow=0.02), 200, 400, 100, REQ)["state"] == "never_interrupted"
    assert recovery_observation(signals(level=level, outflow=piece(0.02, (200, T, 0.0))), 200, 5000, 100, REQ)["state"] == "fault_active_at_horizon"
    assert recovery_observation(signals(level=1.5, outflow=0.0), 200, 400, 100, REQ)["state"] == "not_applicable_no_demand"
    # a fault ending at 400 whose service resumes at 1300: elapsed 900 s, absolute 1300 s, never confused
    n = 1500
    r = recovery_observation(signals(level=np.full(n, 2.5), outflow=piece(0.02, (200, 1300, 0.0), n=n), n=n), 200, 400, 600, REQ)
    assert r["resumed_at"] == 1300.0 and r["recovery_time"] == 900.0 and r["resumed_at"] == r["fault_end_at"] + r["recovery_time"]


# ------------------------------------------------------------------ P3, P4, P5
def test_p3_compares_the_deficit_of_both_traces_and_rejects_unmatched_pairs():
    lo = signals(level=np.full(T, 2.1), inflow=0.003, eid="lo")
    hi_level = np.full(T, 2.1); hi_level[300:400] = 2.9
    hi = signals(level=hi_level, inflow=0.010, eid="hi")
    out = P3(lo, hi, REQ)
    assert out.margin == pytest.approx(0.5 - 0.8) and out.detail["robustness"]["witness_time"] == 300.0
    assert out.detail["max_extra_deficit"] == pytest.approx(0.8) and out.detail["matching"]["inflow_increase_realised"] == pytest.approx(10 / 3)
    # reversed direction, different methane, different initial level: rejected, not scored
    assert P3(hi, lo, REQ).status == "undefined" and "direction" in P3(hi, lo, REQ).detail["undefined"]
    assert P3(lo, signals(level=hi_level, inflow=0.010, methane=0.9, eid="hi2"), REQ).status == "undefined"
    assert P3(lo, signals(level=np.linspace(1.9, 2.2, T), inflow=0.010, eid="hi3"), REQ).status == "undefined"
    assert P3(lo, signals(level=2.1, n=T // 2, inflow=0.010), REQ).status == "undefined"
    # identical deficits under both inflows: maximal margin, and the absolute evidence is visible beside it
    both_bad = P3(lo, signals(level=np.full(T, 2.1), inflow=0.010, eid="hi4"), REQ)
    assert both_bad.margin == pytest.approx(0.5) and both_bad.detail["peak_level_low"] == 2.1


def test_p4_measures_fault_induced_loss_with_coverage_and_matching():
    f = fault_scenario("pump.capacity", "pump_seized", 100, 200, recovery_window=100)
    level = np.full(T, 2.5)
    nominal = signals(level=level, outflow=0.02, operating=True, eid="n")
    q = np.full(T, 0.02); q[100:300] = 0.0
    injected = signals(level=level, outflow=q, operating=q > 0, eid="f")
    out = P4(nominal, injected, f, REQ)
    assert out.margin == pytest.approx(100.0) and out.detail["robustness"]["witness_time"] == 299.0
    assert out.detail["service_loss_injected"] == 200.0 and out.detail["extra_service_loss_at_end"] == 200.0
    assert out.detail["interval"] == [100.0, T - 1.0] and out.detail["intervals"]["window"]["interval"] == [100.0, 400.0]
    q[100:450] = 0.0
    out = P4(nominal, signals(level=level, outflow=q, operating=q > 0, eid="f2"), f, REQ)
    assert out.margin == pytest.approx(300.0 - 350.0) and out.status == "violated"          # the horizon rule sees all 350 s
    assert out.detail["intervals"]["window"]["value"] == pytest.approx(-1.0)                   # the window rule stops at 400
    # a consequence after the window is seen by the horizon rule and missed by the window rule
    late = np.full(T, 0.02); late[450:] = 0.0
    out = P4(nominal, signals(level=level, outflow=late, operating=late > 0, eid="f3"), f, REQ)
    assert out.margin == pytest.approx(300.0 - 150.0) and out.detail["intervals"]["window"]["value"] == pytest.approx(300.0)
    # improvement is signed, not manufactured into loss
    out = P4(signals(level=level, outflow=piece(0.02, (150, 250, 0.0)), eid="n2"), nominal, f, REQ)
    assert out.margin == pytest.approx(300.0) and out.detail["extra_service_loss_at_end"] == -100.0 and out.detail["min_extra_service_loss"] == -100.0
    # shared methane shutdown is not a loss
    m = np.full(T, 0.3); m[100:300] = 0.9
    out = P4(signals(level=level, methane=m, outflow=0.0, eid="n3"), signals(level=level, methane=m, outflow=0.0, eid="f4"), f, REQ)
    assert out.margin == pytest.approx(300.0)
    # no demand in either: not exercised, no margin
    out = P4(signals(level=1.5, eid="n4"), signals(level=1.5, eid="f5"), f, REQ)
    assert out.status == "not_exercised" and out.margin is None and out.detail["coverage"]["eligible_time_nominal"] == 0.0
    # unmatched: methane, inflow, initial level, design
    assert P4(nominal, signals(level=level, methane=0.4, outflow=q, eid="f6"), f, REQ).status == "undefined"
    assert P4(nominal, signals(level=level, inflow=0.009, outflow=q, eid="f7"), f, REQ).status == "undefined"
    assert P4(signals(level=level, outflow=0.02, design_id="a"), signals(level=level, outflow=q, design_id="b"), f, REQ).status == "undefined"
    assert P4(nominal, injected, fault_scenario("pump.capacity", "pump_seized", 10_000, 10), REQ).status == "not_exercised"
    # capacity loss leaving 0.003 m³/s counts as lost service at q_min, as under any fault type
    fc = fault_scenario("pump.capacity", "pump_capacity_loss", 100, 200, recovery_window=100)
    out = P4(nominal, signals(level=level, outflow=piece(0.02, (100, 300, 0.003)), eid="f8"), fc, REQ)
    assert out.detail["extra_service_loss_at_end"] == 200.0 and "extra_loss_vs_expectation_at_end" not in out.detail


def test_p5_prefix_closed_antecedent_with_consequent_margin():
    a = signals(level=2.0, methane=0.5, inflow=0.005, eid="a")
    out = P5(a, signals(level=2.2, methane=0.6, inflow=0.006, eid="b"), REQ)
    assert out.margin == pytest.approx(0.3) and out.status == "satisfied" and out.detail["coverage"]["eligible_fraction"] == 1.0
    # inputs close, outputs diverge by 0.9 m: the violation is 0.4 m, not bounded by the antecedent slack
    out = P5(a, signals(level=piece(2.0, (100, 300, 2.9)), methane=0.6, inflow=0.006, eid="c"), REQ)
    assert out.margin == pytest.approx(-0.4) and out.status == "violated"
    # inputs differ from the start: not exercised, no margin
    out = P5(a, signals(level=2.9, methane=1.5, eid="d"), REQ)
    assert out.status == "not_exercised" and out.margin is None
    # a late input difference does not excuse an earlier divergence
    out = P5(signals(level=piece(2.0, (100, 300, 2.0)), methane=piece(0.5, (540, T, 0.5)), eid="e"),
             signals(level=piece(2.0, (100, 300, 2.9)), methane=piece(0.5, (540, T, 1.3)), eid="f"), REQ)
    assert out.status == "violated" and out.margin == pytest.approx(-0.4) and out.detail["coverage"]["first_input_difference_at"] == 540.0
    # exactly on the input boundary the comparison is eligible, so divergence is a violation
    out = P5(signals(level=2.0, methane=0.3, eid="g"), signals(level=piece(2.0, (100, 300, 2.9)), methane=0.8, eid="h"), REQ)
    assert out.status == "violated" and out.margin == pytest.approx(-0.4) and out.detail["coverage"]["antecedent_min_over_prefix"] == pytest.approx(0.0)
    # different initial levels beyond δ_y: not comparable
    out = P5(signals(level=piece(2.0, (0, 100, np.linspace(1.0, 2.0, 100))), eid="i"), signals(level=piece(2.0, (0, 100, np.linspace(1.6, 2.0, 100))), eid="j"), REQ)
    assert out.status == "not_exercised" and out.detail["coverage"]["initial_levels_close"] is False
    assert P5(a, signals(level=2.0, n=10), REQ).status == "undefined"


# ------------------------------------------------------------------ campaign aggregation and qualification (D21)
def _o(status, margin=None, response=None, hard=False):
    """A constructed per-execution outcome with a response component status."""
    comps = {}
    if response is not None:
        comps["P1b_response"] = {"status": response, "coverage": {"demand_instances": 0 if response == "not_exercised" else 1,
                                                                  "pending_instances": 1 if response == "pending" else 0}}
    return {"status": status, "margin": margin, "detail": {"components": comps, "hard_safety_violation": hard}}


def test_campaign_aggregation_precedence_never_drops_an_execution():
    table = [("satisfied", "satisfied", "satisfied"), ("satisfied", "pending", "pending"), ("satisfied", "undefined", "undefined"),
             ("satisfied", "violated", "violated"), ("pending", "violated", "violated"), ("pending", "undefined", "undefined"),
             ("not_exercised", "satisfied", "not_exercised"), ("not_exercised", "not_exercised", "not_exercised")]
    for a, b, expected in table:
        agg = aggregate([_o(a, 0.1 if a == "satisfied" else None), _o(b, 0.3 if b == "satisfied" else None)])
        assert agg["status"] == expected, (a, b, agg)
        assert agg["executions"] == 2 and sum(agg["statuses"].values()) == 2
    assert aggregate([_o("violated"), _o("satisfied", 0.1)])["status"] == "violated"       # a violation without a graded margin still counts
    assert aggregate([_o("satisfied", 0.3), _o("satisfied", 0.1)])["margin"] == 0.1
    assert aggregate([])["status"] == "undefined"
    # the same precedence in the relational aggregation (P4 per fault / per design)
    assert stl.forall([stl.Robustness(0.5), stl.Robustness(None, status="pending")]).status == "pending"


def test_qualification_decision_follows_the_statuses_and_reports_coverage():
    sat_resp, sat_prev = _o("satisfied", 0.2, "satisfied"), _o("satisfied", 0.9, "not_exercised")
    pend = _o("pending", 0.5, "pending")
    p2_ok = [_o("satisfied", 0.1, None)] * 3
    # early prevention beside successful dewatering: qualified under D21, the unexercised response reported
    d = qualification_decision([sat_prev, sat_resp], p2_ok, [False] * 5)
    assert d["status"] == "qualified" and d["qualified"] and d["reasons"] == [] and d["p1"]["status"] == "satisfied"
    assert d["coverage"]["response_not_exercised"] == 1 and d["coverage"]["nominal_exercising_response"] == 1 and d["coverage"]["demand_instances"] == 1
    # a whole nominal campaign without demand but with acceptable accumulation: qualified under "none", incomplete under "nominal"
    d = qualification_decision([sat_prev, sat_prev], p2_ok, [False] * 5)
    assert d["status"] == "qualified" and d["coverage"]["nominal_exercising_response"] == 0
    assert qualification_decision([sat_prev, sat_prev], p2_ok, [False] * 5, response_coverage="nominal")["status"] == "incomplete"
    # early prevention beside a pending response: pending → incomplete, the pending instance reported
    d = qualification_decision([sat_prev, pend], p2_ok, [False] * 5)
    assert d["status"] == "incomplete" and d["p1"]["status"] == "pending" and d["coverage"]["pending_response_instances"] == 1
    assert any("P1 pending" in r for r in d["reasons"])
    # undefined evidence: incomplete; a violation: not qualified, whatever the other execution shows
    assert qualification_decision([sat_resp, _o("undefined")], p2_ok, [False] * 5)["status"] == "incomplete"
    assert qualification_decision([sat_resp, _o("violated", -0.1, "violated")], p2_ok, [False] * 5)["status"] == "not_qualified"
    assert qualification_decision([pend, _o("violated", -0.1)], p2_ok, [False] * 5)["status"] == "not_qualified"
    assert qualification_decision([pend, _o("undefined")], p2_ok, [False] * 5)["status"] == "incomplete"
    # a prescribed fault that never activated: incomplete even though every decided outcome is satisfied
    d = qualification_decision([sat_resp], p2_ok + [_o("not_exercised")], [False] * 5)
    assert d["status"] == "incomplete" and d["coverage"]["faults_not_activated"] == 1 and d["p2"]["status"] == "not_exercised"
    # a hard methane-safety violation with positive service outcomes: not qualified, unconditionally
    d = qualification_decision([sat_resp], [_o("violated", 0.2, "satisfied", hard=True)] + p2_ok, [False, True, False, False, False])
    assert d["status"] == "not_qualified" and d["hard_safety_violation"] and "hard methane-safety violation" in d["reasons"][0]


def test_statuses_propagate_from_components_through_p1_to_the_campaign():
    # execution A: early prevention (response not exercised); execution B: a pending response at the horizon
    a = P1(signals(level=1.8, outflow=0.02, operating=True), REQ)
    b = P1(signals(level=piece(1.0, (T - 30, T, 2.5)), outflow=0.0), REQ)
    assert a.detail["components"]["P1b_response"]["status"] == "not_exercised" and a.status == "satisfied"
    assert b.detail["components"]["P1b_response"]["status"] == "pending" and b.status == "pending" and b.satisfied is None
    agg = aggregate([a.to_dict(), b.to_dict()])
    assert agg["status"] == "pending" and agg["statuses"]["satisfied"] == 1 and agg["statuses"]["pending"] == 1
    d = qualification_decision([a.to_dict(), b.to_dict()], [], [False, False])
    assert d["status"] == "incomplete" and d["p1"]["status"] == "pending" and d["coverage"]["response_not_exercised"] == 1
    # without any fault-injection execution the P2 evidence is missing: incomplete, never qualified
    d = qualification_decision([a.to_dict()], [], [False])
    assert d["status"] == "incomplete" and d["p2"]["status"] == "undefined" and "P2: no execution" in d["reasons"]
    d = qualification_decision([a.to_dict()], [_o("satisfied", 0.2)], [False, False])
    assert d["status"] == "qualified" and d["coverage"]["demand_instances"] == 0 and d["coverage"]["response_not_exercised"] == 1


def test_p3_and_p4_matching_rules_are_independent():
    level = np.full(T, 2.5)
    same = signals(level=level, inflow=0.005, outflow=0.02, eid="n")
    f = fault_scenario("pump.capacity", "pump_seized", 100, 200, recovery_window=100)
    # P4: identical inflow realisations are required; a higher inflow in the fault execution is an unmatched pair
    assert P4(same, signals(level=level, inflow=0.005, outflow=0.0, eid="f"), f, REQ).status == "violated"
    out = P4(same, signals(level=level, inflow=0.010, outflow=0.0, eid="f2"), f, REQ)
    assert out.status == "undefined" and "inflow realisation differs" in out.detail["undefined"]
    # P3: a higher inflow second is required; identical inflows are an invalid pair, the reverse direction too
    assert P3(same, signals(level=level, inflow=0.010, eid="h"), REQ).status == "satisfied"
    assert "direction" in P3(same, signals(level=level, inflow=0.005, eid="h2"), REQ).detail["undefined"]
    assert "direction" in P3(signals(level=level, inflow=0.010, eid="h3"), same, REQ).detail["undefined"]


def test_recovery_states_condition_the_timestamp_relation():
    level = np.full(T, 2.5)
    r = recovery_observation(signals(level=level, outflow=piece(0.02, (200, 350, 0.0))), 200, 400, 100, REQ)
    assert r["state"] == "recovered_before_fault_end" and r["recovery_time"] == 0.0 and r["resumed_at"] == 350.0 < r["fault_end_at"]
    r = recovery_observation(signals(level=level, outflow=piece(0.02, (200, 430, 0.0))), 200, 400, 100, REQ)
    assert r["state"] == "recovered_after_fault_end" and r["resumed_at"] == r["fault_end_at"] + r["recovery_time"] == 430.0
    n = 1500
    r = recovery_observation(signals(level=np.full(n, 2.5), outflow=piece(0.02, (200, 1300, 0.0), n=n), n=n), 200, 400, 600, REQ)
    assert r["recovery_time"] == 900.0 and r["resumed_at"] == 1300.0
    r = recovery_observation(signals(level=level, outflow=piece(0.02, (200, T, 0.0))), 200, 400, 100, REQ)
    assert r["state"] == "not_recovered_within_horizon" and r["censored"] and r["resumed_at"] is None and r["recovery_time"] is None
