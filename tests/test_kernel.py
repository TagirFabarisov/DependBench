"""Kernel: explicit event order, timing of physical samples, named random streams, the record-list trace.
Acceptance: PHY-12 (simultaneous-event ordering and sample age, independent of construction order)."""
import numpy as np
import pytest

import riskcps as rc
from riskcps.core import (COMMIT, DECISION, DELIVERY, FAULT_CLOCK, PHYSICS, SENSING, Scheduler, Simulation, Trace, fault_seed,
                          stream, stream_name)


def test_events_at_the_same_instant_run_by_priority_whatever_the_order_they_were_scheduled_in():
    for order in ([PHYSICS, SENSING, DECISION, DELIVERY, FAULT_CLOCK, COMMIT], [COMMIT, FAULT_CLOCK, DELIVERY, DECISION, SENSING, PHYSICS],
                  [DECISION, COMMIT, PHYSICS, FAULT_CLOCK, SENSING, DELIVERY]):
        s, seen = Scheduler(), []
        for p in order:
            s.at(1.0, lambda p=p: seen.append(p), priority=p)
        s.run(1.0)
        assert seen == [FAULT_CLOCK, DELIVERY, DECISION, SENSING, PHYSICS, COMMIT]


def test_same_priority_keeps_scheduling_order_and_time_never_runs_backwards():
    s, seen = Scheduler(), []
    s.at(2.0, lambda: seen.append("b"))
    s.at(1.0, lambda: seen.append("a"))
    s.at(2.0, lambda: seen.append("c"))
    s.at(0.5, lambda: s.at(0.1, lambda: seen.append("late")))      # scheduled in the past: runs now, not earlier
    s.run(1.5)
    assert seen == ["late", "a"] and s.t == 1.5
    s.run(3.0)
    assert seen == ["late", "a", "b", "c"] and s.t == 3.0 and s.pending == 0


def test_periodic_events_have_no_accumulated_rounding_and_stop_after_count():
    s, times = Scheduler(), []
    s.every(0.1, lambda: times.append(s.t), start=0.0, count=1001)
    s.run(1000.0)
    assert len(times) == 1001 and times == [k * 0.1 for k in range(1001)]
    h = s.at(2000.0, lambda: times.append("x"))
    s.cancel(h)
    s.run(3000.0)
    assert "x" not in times


def test_named_streams_are_reproducible_and_in_disjoint_namespaces():
    a = Simulation(seed=3).rng("water_sensor.noise").random()
    assert a == Simulation(seed=3).rng("water_sensor.noise").random()
    assert a != Simulation(seed=3).rng("methane_sensor.noise").random() and a != Simulation(seed=4).rng("water_sensor.noise").random()
    assert stream_name("riskcps-v2", "component", "water_sensor.noise") == "riskcps.component.water_sensor.noise"
    assert stream_name("riskcps-v2", "environment", "inflow") == "riskcps.environment.inflow"
    assert stream_name("legacy-2026", "environment", "inflow") == "sump.inflow"
    assert stream(5, "riskcps-v2", "environment", "inflow").random() == stream(5, "riskcps-v2", "environment", "inflow").random()
    # the fault injector's root seed is derived, so it differs from the execution seed and from every other seed's
    seeds = [fault_seed(s) for s in range(200)]
    assert len(set(seeds)) == 200 and all(fs != s for s, fs in enumerate(seeds)) and fault_seed(7) == fault_seed(7)


def test_trace_queries():
    tr = Trace()
    tr.record(0.0, "s", "physical", "level", 1.0)
    tr.record(1.0, "s", "physical", "level", 1.1, {"f"})
    tr.record(1.0, "p", "actuation", "on", True, {"f"})
    assert tr.series("s", "level") == [(0.0, 1.0), (1.0, 1.1)]
    assert [r.component for r in tr.select(tagged="f")] == ["s", "p"]
    assert list(tr.first_tagged("f")) == ["s", "p"] and tr.components() == ["s", "p"]


QUIET = dict(inflow_std_m3_s=0.0, stochastic_releases=False, initial_level_m=2.5, initial_methane_pct=0.3,
             overrides={"sump.surge_rate_per_s": 0.0})


def test_PHY12_a_sensor_reads_the_state_committed_at_its_sampling_instant():
    """Default timing: the sample taken at t is the state at t. Legacy timing: it is the state one step earlier."""
    noise_free = {"water_sensor.noise_std_m": 0.0}
    r = rc.simulate(rc.Architecture(water_sensor="precise", overrides=noise_free), rc.Conditions(horizon_s=300.0, **QUIET), seed=1, record="all")
    t, reading = r.signal("water_sensor.reading_m")
    grid, level = r.signal("sump.level_m")
    assert r.times["timing"] == "commit_then_sense" and list(t[:3]) == [5.0, 10.0, 15.0]
    assert all(reading[i] == level[int(round(ti)) - 1] for i, ti in enumerate(t)), "reading at t equals the level labelled t"
    old = rc.simulate(rc.Architecture.legacy(water_sensor="precise", overrides=noise_free),
                      rc.Conditions(profile="legacy_2026", horizon_s=300.0, **QUIET), seed=1, record="all")
    t, reading = old.signal("water_sensor.reading_m")
    level = old.signal("sump.level_m")[1]
    assert old.times["timing"] == "legacy_one_step_lag"
    assert all(reading[i] == level[int(round(ti)) - 2] for i, ti in enumerate(t)), "legacy: the level of one step earlier"


def test_PHY12_a_command_delivered_at_T_acts_on_the_step_that_starts_at_T():
    """Fault clock, delivery, decision, sensing, physics: a decision at T whose command arrives at T (zero latency)
    energizes the motor for the step (T, T + dt], labelled T + dt, never for an earlier one."""
    for dt in (1.0, 0.5):
        r = rc.simulate(rc.Architecture(overrides={"link.latency_s": 0.0}), rc.Conditions(horizon_s=120.0, physics_dt_s=dt, **QUIET),
                        seed=1, record="all")
        ts, state = r.signal("controller.state")
        t_run = float(ts[np.flatnonzero(state == "Running")[0]])
        grid, energized = r.signal("pump.energized")
        first = float(grid[np.flatnonzero(energized)[0]])
        assert t_run == 15.0 and first == t_run + dt
        e = [x for x in r.events(component="pump", kind="energized")]
        assert e and e[0].time_s == first


def test_PHY12_event_order_is_the_same_for_every_architecture_variant():
    """Readings are sampled at the same instants with the same values whatever else exists in the system."""
    cond = rc.Conditions(horizon_s=600.0)
    base = rc.simulate(rc.Architecture(), cond, seed=2, record=["methane_sensor.reading_pct"]).signal("methane_sensor.reading_pct")
    for arch in (rc.Architecture(methane_interlock="local"), rc.Architecture(comm_topology="shared", link="slow"),
                 rc.Architecture(water_sensor="precise", pump="large")):
        t, v = rc.simulate(arch, cond, seed=2, record=["methane_sensor.reading_pct"]).signal("methane_sensor.reading_pct")
        assert np.array_equal(t, base[0]) and np.array_equal(v, base[1])


def test_physics_step_must_not_exceed_the_controller_period():
    with pytest.raises(rc.InvalidConditions, match="controller period"):
        rc.simulate(conditions=rc.Conditions(horizon_s=100.0, physics_dt_s=10.0), seed=1)
