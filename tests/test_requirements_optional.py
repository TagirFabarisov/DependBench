"""Optional requirement monitors on finished executions. Acceptance: SCI-01 (with tests/test_seams_requirements.py and
tests/test_verification_harness.py, which hold the 134 constructed scenarios), SCI-02, PHY-11 (true motor state)."""
import numpy as np
import pytest
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss, StuckAt

import riskcps as rc
from riskcps import requirements as req

HOUR = rc.Conditions(horizon_s=3600.0)
FIELDS = {"property_id", "requirement_set", "requirement_version", "role", "context", "input_run_ids", "matched_pair_verified",
          "robustness_or_measure", "status", "reason", "coverage", "evaluation_version", "model_profile", "outcome"}


def test_requirements_are_evaluated_after_and_outside_the_simulation():
    r = rc.simulate(None, HOUR, seed=1, record=req.REQUIRED_SIGNALS)
    before = r.digest()
    records = req.evaluate(r)
    assert r.digest() == before and len(records) == 1 and set(records[0]) == FIELDS
    p1 = records[0]
    assert p1["property_id"] == "P1" and p1["role"] == "qualification_obligation" and p1["status"] in req.STATUSES
    assert p1["requirement_version"] == req.REQUIREMENTS.version == "seams-requirements-2026-10-16" and p1["input_run_ids"] == [r.run_id]
    assert p1["model_profile"]["id"] == "minepump_v2_illustrative" and p1["matched_pair_verified"] is None
    with pytest.raises(rc.SignalNotRecorded):
        req.evaluate(rc.simulate(None, HOUR, seed=1))                       # nothing is inferred from missing signals
    with pytest.raises(ValueError, match="unknown requirement set"):
        req.evaluate(r, "something_else")


def test_methane_safety_monitor_reads_the_true_concentration_and_the_actual_motor_state():
    """A gate stuck open leaves the motor energized in high methane although an OFF-equivalent protection is demanded;
    a command stuck ON with a working interlock does not. The monitor follows the motor, not the command."""
    cond = rc.Conditions(horizon_s=500.0, initial_level_m=2.6, initial_methane_pct=0.3, stochastic_releases=False, inflow_std_m3_s=0.0,
                         release_events=[(100.0, 300.0, 6.0)], overrides={"sump.surge_rate_per_s": 0.0})
    arch = rc.Architecture(methane_interlock="local")
    on = FaultInjector(StuckAt(True), Deterministic(0.0), ConstantTime(500.0), name="command_stuck_on")
    protected = rc.simulate(arch, cond, {"controller.command": on}, seed=1, record="all")
    s = req.signals_from_result(protected)
    assert s.commanded[250:400].all() and not s.energized[250:400].any() and (s.methane[250:400] >= 1.0).all()
    assert np.array_equal(s.energized, protected.signal("pump.energized")[1]) and np.array_equal(s.methane, protected.signal("methane.concentration_pct")[1])
    p2 = req.evaluate(protected)[0]
    assert p2["property_id"] == "P2" and p2["outcome"]["detail"]["components"]["P2a"]["status"] == "satisfied"
    defeated = rc.simulate(arch, cond, {"controller.command": on, "interlock.gate": FaultInjector(StuckAt(True), Deterministic(0.0), ConstantTime(500.0), name="gate")},
                           seed=1, record="all")
    out = req.evaluate(defeated, fault="command_stuck_on")[0]
    assert out["outcome"]["detail"]["components"]["P2a"]["status"] == "violated" and out["status"] == "violated"
    assert out["outcome"]["detail"]["hard_safety_violation"] is True
    with pytest.raises(ValueError, match="several faults"):
        req.evaluate(defeated)


def test_pair_relations_and_statuses_that_are_not_pass():
    lost = {"command_link.message": FaultInjector(PacketLoss(1.0), Deterministic(1200.0), ConstantTime(600.0), name="command_lost")}
    pair = rc.simulate_pair(None, lost, HOUR, seed=2, record=req.REQUIRED_SIGNALS)
    records = req.evaluate(pair, relation="nominal_faulty")
    assert [x["property_id"] for x in records] == ["P1", "P2", "P4"] and records[2]["matched_pair_verified"] is True
    assert records[2]["input_run_ids"] == [pair[0].run_id, pair[1].run_id] and records[2]["role"] == "relational_characterisation"
    low = rc.simulate(None, HOUR.replace(scenario="low_demand"), seed=2, record=req.REQUIRED_SIGNALS)
    high = rc.simulate(None, HOUR.replace(scenario="high_demand"), seed=2, record=req.REQUIRED_SIGNALS)
    p3 = req.evaluate((low, high), relation="workload")[0]
    assert p3["property_id"] == "P3" and p3["status"] in req.STATUSES and p3["matched_pair_verified"] is True
    p5 = req.evaluate((pair[0], rc.simulate(None, HOUR, seed=3, record=req.REQUIRED_SIGNALS)), relation="stability")[0]
    assert p5["property_id"] == "P5" and p5["role"] == "exploratory"
    # a fault that never activates: the obligation is not exercised, which is not "satisfied"
    never = {"command_link.message": FaultInjector(PacketLoss(1.0), Deterministic(9000.0), ConstantTime(600.0), name="too_late")}
    out = req.evaluate(rc.simulate(None, HOUR, never, seed=2, record=req.REQUIRED_SIGNALS))[0]
    assert out["status"] == "not_exercised" and out["robustness_or_measure"] is None and out["reason"]
    # executions on different designs are not a matched pair
    other = rc.simulate(rc.Architecture(pump="large"), HOUR, lost, seed=2, record=req.REQUIRED_SIGNALS)
    p4 = req.evaluate((pair[0], other), relation="nominal_faulty")[2]
    assert p4["matched_pair_verified"] is False and p4["status"] == "undefined" and p4["robustness_or_measure"] is None
    with pytest.raises(ValueError, match="relation"):
        req.evaluate(pair)
    with pytest.raises(ValueError, match="relation"):
        req.evaluate(pair[0], relation="workload")


def test_original_monitors_through_the_trace_view():
    from riskcps.compat import legacy_trace
    r = rc.simulate(None, HOUR, seed=1, record="all")
    trace = legacy_trace(r)
    verdicts = req.evaluate_original(trace, [req.MethaneSafety(1.0), req.FloodProtection(3.0), req.NonStuck()])
    assert [v.property for v in verdicts] == ["methane_safety", "flood_protection", "non_stuck"]
    energized = [v for _, v in trace.series("pump", "energized")]
    assert energized == r.signal("pump.energized")[1].tolist() and trace.series("sump", "level")[-1] == (3600.0, r.metrics["final_water_level_m"])
    assert {"ventilation", "methane", "sump", "pump", "controller", "water_sensor", "link.controller->pump"} <= set(trace.components())
    with pytest.raises(rc.SignalNotRecorded):
        legacy_trace(rc.simulate(None, HOUR, seed=1))
