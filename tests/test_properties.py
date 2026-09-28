from riskcps.core import Trace
from riskcps.properties import FailSafeShutdown, FloodProtection, MethaneSafety, NonStuck, PumpReactivity


def make_trace(levels, methane, pump_on_at):
    tr = Trace()
    for t, (h, m) in enumerate(zip(levels, methane)):
        tr.record(float(t), "methane", "physical", "concentration", m)
        tr.record(float(t), "sump", "physical", "level", h)
    for t, on in pump_on_at:
        tr.record(float(t), "pump", "actuation", "on", on)
    return tr


def test_methane_safety_counts_samples_with_pump_on_above_critical():
    tr = make_trace([1] * 10, [0.5, 0.5, 1.2, 1.3, 0.9, 0.5, 1.5, 0.5, 0.5, 0.5], [(0, True), (6, False)])
    v = MethaneSafety(1.0).evaluate(tr)
    assert not v.satisfied and v.first_violation == 2.0 and v.violation_duration == 2.0 and abs(v.margin + 0.3) < 1e-9


def test_flood_protection_margin():
    tr = make_trace([1.0, 2.0, 2.9, 2.5], [0] * 4, [])
    v = FloodProtection(3.0).evaluate(tr)
    assert v.satisfied and abs(v.margin - 0.1) < 1e-9
    v2 = FloodProtection(2.0).evaluate(tr)
    assert not v2.satisfied and v2.first_violation == 2.0


def test_pump_reactivity_measures_delay_from_demand_onset():
    levels = [1] * 5 + [2.5] * 20
    tr = make_trace(levels, [0.2] * 25, [(15, True)])
    v = PumpReactivity(water_high=2.0, methane_safe=0.6, deadline=5.0).evaluate(tr)
    assert not v.satisfied and v.detail["worst_delay"] == 10.0 and v.detail["instances"] == 1
    ok = PumpReactivity(2.0, 0.6, 12.0).evaluate(tr)
    assert ok.satisfied and ok.margin == 2.0


def test_fail_safe_shutdown_measures_delay_until_pump_off():
    levels = [2.0] * 5 + [0.5] * 20          # water goes low at t=5 while the pump runs
    tr = make_trace(levels, [0.2] * 25, [(0, True), (13, False)])
    v = FailSafeShutdown(water_low=1.0, methane_unsafe=0.8, deadline=5.0).evaluate(tr)
    assert not v.satisfied and v.detail["worst_delay"] == 8.0 and v.detail["instances"] == 1
    ok = FailSafeShutdown(1.0, 0.8, 10.0).evaluate(tr)
    assert ok.satisfied and ok.margin == 2.0
    tr2 = make_trace([2.0] * 10, [0.2] * 5 + [1.5] * 5, [(0, True), (7, False)])
    assert FailSafeShutdown(1.0, 0.8, 1.0).evaluate(tr2).detail["worst_delay"] == 2.0, "methane unsafe at t=5, off at t=7"


def test_non_stuck_reads_the_controller_flag():
    tr = Trace()
    for t in range(10):
        tr.record(float(t), "controller", "control", "state", "Ready")
        tr.record(float(t), "controller", "control", "stuck", t >= 8)
    v = NonStuck().evaluate(tr)
    assert not v.satisfied and v.first_violation == 8.0 and v.detail["longest_stay_in_one_state"] == 9.0
