"""The monitors against traces whose outcome is known by hand, and against an actual execution.

    python -m pytest paper/tests -q
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import monitors as m  # noqa: E402


def trace(n=100, h=1.0, c=0.2, u=0):
    return np.full(n, float(h)), np.full(n, float(c)), np.full(n, float(u))


def test_quiet_trace_satisfies_everything_and_bounded_responses_are_vacuous():
    out = m.evaluate(*trace())
    assert out["p1_sat"] and out["p2_sat"] and out["p3_sat"] and out["p4_sat"]
    assert out["p3_vacuous"] and out["p4_vacuous"]
    assert out["p1_rob"] == m.K                       # motor never energized: the motor state alone decides
    assert abs(out["p2_rob"] - 2.0) < 1e-12           # 3.0 - 1.0 m


def test_p1_margin_is_the_methane_margin_while_energized():
    h, c, u = trace(u=1)
    c[40:50] = 0.7
    out = m.evaluate(h, c, u)
    assert out["p1_sat"] and abs(out["p1_rob"] - 0.3) < 1e-12
    c[45] = 1.25                                      # one sample at 1.25 % with the motor energized
    out = m.evaluate(h, c, u)
    assert not out["p1_sat"] and not out["p1_sat_direct"] and abs(out["p1_rob"] + 0.25) < 1e-12


def test_p2_flood():
    h, c, u = trace()
    h[10] = 3.0
    assert m.evaluate(h, c, u)["p2_sat"]              # at the flood level is allowed
    h[10] = 3.4
    out = m.evaluate(h, c, u)
    assert not out["p2_sat"] and abs(out["p2_rob"] + 0.4) < 1e-12


def test_p3_shutdown_within_five_seconds_and_not():
    h, c, u = trace(u=1)
    c[20:60] = 1.5
    u[25:70] = 0                                      # off 5 s after methane reached 1 %: exactly at the bound
    out = m.evaluate(h, c, u)
    assert out["p3_sat"] and out["p3_sat_direct"] and not out["p3_vacuous"]
    assert out["p3_trigger_episodes"] == 1 and out["p3_trigger_samples"] == 40 and out["p3_worst_delay_s"] == 5.0
    assert not out["p1_sat"]                          # energized at >= 1 % for five samples: P1 is violated, P3 holds
    u[25] = 1                                         # now off only after 6 s
    out = m.evaluate(h, c, u)
    assert not out["p3_sat"] and not out["p3_sat_direct"] and out["p3_worst_delay_s"] == 6.0
    assert abs(out["p3_rob"] + 0.5) < 1e-12           # methane excess at the violating instant


def test_p4_response_and_methane_excuse():
    h, c, u = trace()
    h[30:80] = 2.8
    u[60:80] = 1                                      # energized 30 s after the level reached 2.6 m: at the bound
    out = m.evaluate(h, c, u)
    assert out["p4_sat"] and out["p4_worst_delay_s"] == 30.0 and out["p4_trigger_episodes"] == 1
    u[60] = 0
    assert not m.evaluate(h, c, u)["p4_sat"]
    c[:] = 0.8                                        # methane not low: no obligation
    out = m.evaluate(h, c, u)
    assert out["p4_sat"] and out["p4_vacuous"]


def test_obligations_in_the_last_seconds_are_not_judged_but_counted():
    h, c, u = trace(u=1)
    c[97:] = 1.2                                      # methane reaches 1 % three samples before the end, motor stays on
    out = m.evaluate(h, c, u)
    assert out["p3_sat"] and out["p3_vacuous"] and out["p3_trigger_samples_unjudged_tail"] == 3
    assert not out["p1_sat"]                          # P1 has no window and is violated


def test_direct_and_rtamt_verdicts_agree_on_random_traces():
    rng = np.random.default_rng(0)
    for _ in range(60):
        n = 400
        h = 2.0 + np.cumsum(rng.normal(0, 0.05, n))
        c = np.abs(0.8 + np.cumsum(rng.normal(0, 0.03, n)))
        u = (rng.random(n) < 0.5).astype(float)
        u = np.repeat(u[::20], 20)[:n]
        out = m.evaluate(h, c, u)
        for p in ("p1", "p2", "p3", "p4"):
            assert out[f"{p}_sat"] == out[f"{p}_sat_direct"], (p, out)


def test_alignment_on_an_actual_execution_reproduces_the_metrics_of_dependbench():
    import dependbench as dbench
    from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss
    faults = {"command_link.message": FaultInjector(PacketLoss(1.0), Deterministic(2400.0), ConstantTime(1800.0), name="F2")}
    arch = dbench.Architecture(command_stale_policy="hold_last")
    seen_exposure = False
    for seed in (1, 2, 3, 4, 5, 6):
        r = dbench.simulate(arch, {"scenario": "high_methane"}, faults, seed=seed, record=m.SIGNALS)
        h, c, u = (r.signal(s)[1].astype(float) for s in m.SIGNALS)
        out = m.evaluate(h, c, u)
        exposed = float(np.count_nonzero((c >= 1.0) & (u > 0.5)))
        assert abs(exposed - r.metrics["motor_energized_above_1pct_s"]) < 1e-9
        assert abs(float(np.count_nonzero(h > 3.0)) - r.metrics["time_above_flood_level_s"]) < 1e-9
        assert abs(float(u.sum()) - r.metrics["motor_energized_s"]) < 1e-9
        assert out["p1_sat"] == (exposed == 0) and out["p2_sat"] == (r.metrics["time_above_flood_level_s"] == 0)
        seen_exposure = seen_exposure or exposed > 0
    assert seen_exposure, "the test should contain at least one execution with hazardous energization"
