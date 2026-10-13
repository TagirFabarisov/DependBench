"""The SEAMS requirements on artificial executions with known robustness values:
the STL / two-trace HyperSTL operators, P1a/P2a hard safety on actual pump
operation, P1b/P2b on actual water removal, the relational P3/P4/P5 and the
reward's composition. The simulator is not involved here."""
import numpy as np
import pytest

from riskcps.seams import stl
from riskcps.seams.properties import (P1, P2, P3, P4, P5, RequirementParameters, ServiceSegment, Signals,
                                      dewatering_service, methane_safety)
from riskcps.seams.scenarios import ServiceExpectation, fault_scenario

REQ = RequirementParameters(methane_critical=1.0, methane_permit=0.6, water_demand_level=2.0, response_deadline=60.0,
                            q_min=0.005, p3_tolerance=0.5, p4_tolerance=300.0,
                            p5_input_methane=0.5, p5_input_inflow=0.005, p5_output_level=0.5)
T = 600


def signals(level=1.0, methane=0.5, outflow=0.0, operating=False, inflow=0.005, commanded=None, energized=None,
            n=T, eid="x"):
    """Constant or array-valued signals on a 1 s grid."""
    def arr(v, dtype=float):
        return np.full(n, v, dtype=dtype) if np.isscalar(v) else np.asarray(v, dtype=dtype)
    op = arr(operating, bool)
    return Signals(np.arange(n, dtype=float), arr(level), arr(methane), arr(outflow), op,
                   op if energized is None else arr(energized, bool), op if commanded is None else arr(commanded, bool),
                   arr(inflow), ["Running"] * n, eid)


# ------------------------------------------------------------------ the operators
def test_atoms_and_connectives_follow_the_quantitative_semantics():
    z = np.array([0.0, 1.0, 3.0])
    assert np.array_equal(stl.ge(z, 1.0), [-1.0, 0.0, 2.0])
    assert np.array_equal(stl.le(z, 1.0), [1.0, 0.0, -2.0])
    assert np.array_equal(stl.and_(stl.ge(z, 1.0), stl.le(z, 1.0)), [-1.0, 0.0, -2.0])
    assert np.array_equal(stl.or_(stl.ge(z, 1.0), stl.le(z, 1.0)), [1.0, 0.0, 2.0])
    # a ⇒ b = max(−a, b): a false antecedent (−cap) gives +cap, a true one gives b
    assert np.array_equal(stl.implies(stl.boolean([False, True, True], 10.0), stl.le(z, 1.0)), [10.0, 0.0, -2.0])


def test_temporal_operators_take_min_and_max_over_the_window():
    r = np.array([5.0, 1.0, 4.0, 0.0, 3.0, 2.0])
    assert np.array_equal(stl.globally(r, 1.0, 0.0, 2.0), [1.0, 0.0, 0.0, 0.0])        # min over [t, t+2]
    assert np.array_equal(stl.eventually(r, 1.0, 0.0, 2.0), [5.0, 4.0, 4.0, 3.0])      # max over [t, t+2]
    assert np.array_equal(stl.globally(r, 1.0, 1.0, 2.0), [1.0, 0.0, 0.0, 2.0])        # min over [t+1, t+2]
    assert stl.globally(r, 1.0, 0.0, 10.0).size == 0                                   # no complete window


def test_minimum_over_reports_witness_and_forall_is_the_minimum():
    t = np.arange(5.0)
    res = stl.minimum_over(np.array([3.0, 2.0, -1.0, 4.0, 0.0]), t, [1.0, 3.0])
    assert res.value == -1.0 and res.witness_time == 2.0 and res.interval == [1.0, 3.0] and res.satisfied is False
    assert stl.minimum_over(np.array([1.0]), t, [10.0, 20.0]).value is None
    both = stl.forall([stl.Robustness(0.5, 1.0), stl.Robustness(-0.2, 7.0), stl.Robustness(None, undefined="x")])
    assert both.value == -0.2 and both.witness_time == 7.0 and both.coverage["defined"] == 2
    assert stl.forall([]).value is None and stl.forall([]).satisfied is None
    assert stl.forall([stl.Robustness(None, undefined="x")]).value is None


# ------------------------------------------------------------------ P1a / P2a
def test_methane_safety_uses_the_motor_electrical_state_and_flags_the_boundary():
    m = np.full(T, 0.5)
    m[100:200] = np.linspace(0.5, 1.2, 100)          # a burst rising through the critical concentration
    en = np.ones(T, dtype=bool)
    en[150:] = False                                  # motor de-energized while m ≈ 0.85
    res = methane_safety(signals(methane=m, energized=en, operating=en), REQ)
    assert res.satisfied and res.coverage["hard_violation"] is False
    assert res.value == pytest.approx(1.0 - m[149])  # headroom at the last energized instant
    en[:160] = True; en[160:] = False                 # energized until m ≈ 0.92
    assert methane_safety(signals(methane=m, energized=en, operating=en), REQ).value == pytest.approx(1.0 - m[159])
    en[:175] = True                                   # energized until m ≈ 1.03: hard violation
    res = methane_safety(signals(methane=m, energized=en, operating=en), REQ)
    assert res.value < 0 and res.coverage["hard_violation"] is True and res.coverage["unsafe_energized_time"] > 0
    # boundary equality is a violation even though the robustness is 0
    m_eq = np.full(T, 0.5); m_eq[300] = 1.0
    res = methane_safety(signals(methane=m_eq, energized=True, operating=True), REQ)
    assert res.value == 0.0 and res.coverage["hard_violation"] is True
    assert P1(signals(methane=m_eq, energized=True, operating=True, level=1.0), REQ).satisfied is None   # P1b undefined (no demand)...
    out = P1(signals(methane=m_eq, energized=True, operating=True, level=2.5, outflow=0.02), REQ)
    assert out.satisfied is False and out.detail["hard_safety_violation"] is True                 # ...and with demand: fails on the Boolean


def test_a_stop_command_alone_is_not_safety_but_residual_flow_is_not_a_violation():
    m = np.full(T, 1.2)
    # the controller commanded OFF, but the command never reached the motor: still energized
    res = methane_safety(signals(methane=m, energized=True, operating=True, commanded=False), REQ)
    assert res.coverage["hard_violation"] is True and res.value == pytest.approx(-0.2)
    # the motor is de-energized; residual rotation still delivers flow: electrically safe, reported separately
    res = methane_safety(signals(methane=m, energized=False, operating=True, outflow=0.02, commanded=False), REQ)
    assert res.vacuous and res.coverage["hard_violation"] is False and res.coverage["residual_flow_in_critical_time"] == T
    en = np.zeros(T, dtype=bool); en[:50] = True; m2 = np.full(T, 0.3); m2[100:] = 1.2
    op = np.zeros(T, dtype=bool); op[:120] = True                 # spin-down overlaps the critical period
    res = methane_safety(signals(methane=m2, energized=en, operating=op), REQ)
    assert res.satisfied and res.coverage["hard_violation"] is False and res.coverage["residual_flow_in_critical_time"] == 20.0


# ------------------------------------------------------------------ P1b / P2b
def test_dewatering_is_judged_on_actual_water_removal_within_the_deadline():
    level = np.full(T, 1.0); level[100:300] = 2.5          # demand on [100, 300)
    q = np.zeros(T); q[130:300] = 0.02                      # removal begins 30 s after demand
    res = dewatering_service(signals(level=level, outflow=q), [ServiceSegment(0, T, 0.005, 60.0)], REQ)
    assert res.satisfied and res.value == pytest.approx(0.02 - 0.005) and res.coverage["worst_response_delay"] == 30.0
    q_late = np.zeros(T); q_late[190:300] = 0.02           # 90 s: beyond the deadline at the onset instant
    res = dewatering_service(signals(level=level, outflow=q_late), [ServiceSegment(0, T, 0.005, 60.0)], REQ)
    assert not res.satisfied and res.value == pytest.approx(-0.005) and res.witness_time == 100.0
    assert res.coverage["worst_response_delay"] == 90.0 and res.coverage["demand_instances"] == 1
    # the controller commanding the pump, with the pump energized, is not service: no water is removed
    res = dewatering_service(signals(level=level, outflow=0.0, operating=True), [ServiceSegment(0, T, 0.005, 60.0)], REQ)
    assert res.value == pytest.approx(-0.005) and res.coverage["unresolved_instances"] == 0
    # no demand at all: undefined, never satisfied
    assert dewatering_service(signals(level=1.0), [ServiceSegment(0, T, 0.005, 60.0)], REQ).value is None


def test_dewatering_is_not_required_when_methane_prohibits_pumping():
    level = np.full(T, 2.5)
    m = np.full(T, 0.9)                                      # above the permit level throughout
    res = dewatering_service(signals(level=level, methane=m, outflow=0.0), [ServiceSegment(0, T, 0.005, 60.0)], REQ)
    assert res.value is None and res.coverage["triggers"] == 0
    m[400:] = 0.3                                            # permissible from 400 s; never served -> fails there
    res = dewatering_service(signals(level=level, methane=m, outflow=0.0), [ServiceSegment(0, T, 0.005, 60.0)], REQ)
    assert res.value == pytest.approx(-0.005) and res.witness_time == 400.0
    # the final τ seconds are not evaluated (incomplete response window), and this is visible
    assert res.coverage["evaluated_until"] == T - 1 - 60


def test_p2_service_expectation_and_hard_safety_cannot_be_traded():
    level = np.full(T, 2.5)
    f_shutdown = fault_scenario("link.controller->pump", "link_loss", 200, 100, recovery_window=50)   # shutdown acceptable
    q = np.full(T, 0.02); q[200:300] = 0.0                     # no service while the fault is active
    out = P2(signals(level=level, outflow=q, operating=q > 0), f_shutdown, REQ)
    assert out.satisfied and out.detail["components"]["P2b"]["satisfied"]
    f_expected = fault_scenario("pump.capacity", "pump_capacity_loss", 200, 100, recovery_window=50)   # half rate still required
    q_half = np.full(T, 0.02); q_half[200:300] = 0.002         # below 0.5 * q_min
    out = P2(signals(level=level, outflow=q_half, operating=True), f_expected, REQ)
    assert not out.satisfied and out.detail["binding"] == "P2b" and out.detail["components"]["P2b"]["witness_time"] == 200.0
    q_half[200:300] = 0.003                                    # at or above 0.5 * q_min: acceptable reduced service
    assert P2(signals(level=level, outflow=q_half, operating=True), f_expected, REQ).satisfied
    # perfect service with one instant of operation in critical methane: P2 fails, whatever P2b says
    m = np.full(T, 0.3); m[250] = 1.0
    out = P2(signals(level=level, methane=m, outflow=0.02, operating=True, energized=True), f_expected, REQ)
    assert out.detail["components"]["P2b"]["satisfied"] and out.detail["hard_safety_violation"] and out.satisfied is False
    assert out.detail["recovery"]["resumed_service"] is True and out.detail["recovery"]["recovery_time"] == 0.0


# ------------------------------------------------------------------ P3, P4, P5
def test_p3_compares_the_deficit_of_both_traces_over_time():
    lo = signals(level=np.full(T, 2.1), eid="lo")             # deficit 0.1 throughout
    hi_level = np.full(T, 2.1); hi_level[300:400] = 2.9       # deficit 0.9 on [300, 400): difference 0.8 > 0.5
    hi = signals(level=hi_level, eid="hi")
    out = P3(lo, hi, REQ)
    assert out.margin == pytest.approx(0.5 - 0.8) and out.detail["robustness"]["witness_time"] == 300.0
    assert out.detail["traces"] == ["lo", "hi"]
    assert P3(hi, lo, REQ).margin == pytest.approx(0.5)            # reversed pair: no extra deficit, margin = tolerance
    assert P3(lo, lo, REQ).margin == pytest.approx(0.5)
    assert P3(lo, signals(level=2.1, n=T // 2), REQ).margin is None  # different grids: undefined


def test_p4_measures_fault_induced_loss_of_required_service():
    f = fault_scenario("pump.capacity", "pump_seized", 100, 200, recovery_window=100)   # I = [100, 400]
    level = np.full(T, 2.5)                                    # dewatering required throughout
    nominal = signals(level=level, outflow=0.02, operating=True, eid="n")
    q = np.full(T, 0.02); q[100:300] = 0.0                     # 200 s of required service not delivered
    injected = signals(level=level, outflow=q, operating=q > 0, eid="f")
    out = P4(nominal, injected, f, REQ)
    assert out.margin == pytest.approx(300.0 - 200.0) and out.detail["robustness"]["witness_time"] == 299.0
    assert out.detail["service_loss_injected"] == 200.0 and out.detail["service_loss_nominal"] == 0.0
    assert out.detail["traces"] == ["n", "f"]
    q[100:450] = 0.0                                           # 350 s: beyond the tolerance (300 s within I)
    out = P4(nominal, signals(level=level, outflow=q, operating=q > 0, eid="f2"), f, REQ)
    assert out.margin == pytest.approx(300.0 - 300.0 - 1.0) and out.satisfied is False
    # the relation changes when the nominal execution changes too
    q_n = np.full(T, 0.02); q_n[100:300] = 0.0
    assert P4(signals(level=level, outflow=q_n, operating=q_n > 0, eid="n2"), signals(level=level, outflow=q, operating=q > 0, eid="f2"), f, REQ).margin > out.margin
    # a protective shutdown both executions perform is not a loss: methane prohibits service
    m = np.full(T, 0.3); m[100:300] = 0.9
    out = P4(signals(level=level, methane=m, outflow=0.0, eid="n3"), signals(level=level, methane=m, outflow=0.0, eid="f3"), f, REQ)
    assert out.margin == pytest.approx(300.0)
    # not matched (different methane realisation) or outside the execution: undefined
    assert P4(nominal, signals(level=level, methane=0.4, outflow=q, eid="f4"), f, REQ).margin is None
    late = fault_scenario("pump.capacity", "pump_seized", 10_000, 10, recovery_window=0)
    assert P4(nominal, injected, late, REQ).margin is None


def test_p5_relates_input_closeness_to_output_closeness():
    a = signals(level=2.0, methane=0.5, inflow=0.005, eid="a")
    b_close = signals(level=2.2, methane=0.6, inflow=0.006, eid="b")
    out = P5(a, b_close, REQ)
    assert out.margin == pytest.approx(0.5 - 0.2) and out.detail["inputs_close"] and not out.detail["vacuous"]
    b_far_output = signals(level=2.9, methane=0.6, inflow=0.006, eid="c")
    out = P5(a, b_far_output, REQ)
    # ρ(φ ⇒ ψ) = max(−ρ_ante, ρ_cons): the antecedent's slack (0.005 − 0.001) bounds the violation
    assert out.detail["consequent"]["value"] == pytest.approx(0.5 - 0.9) and out.margin == pytest.approx(-0.004)
    assert out.satisfied is False
    b_far_input = signals(level=2.9, methane=1.5, inflow=0.006, eid="d")
    out = P5(a, b_far_input, REQ)
    assert out.detail["vacuous"] and not out.detail["inputs_close"] and out.margin == pytest.approx(1.0 - 0.5)
    assert P5(a, signals(level=2.0, n=10), REQ).margin is None
