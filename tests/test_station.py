import pytest
from fiblock import Campaign, ConstantTime, Deterministic, FaultInjector, Gain, StuckAt

from riskcps import StationConfig, build_station, run_station

CFG = StationConfig()


def test_station_declares_injection_points_in_all_four_domains():
    sim = build_station(CFG, seed=1)
    pts = set(sim.injection_points())
    assert {"water_sensor.reading", "methane_sensor.reading", "controller.command", "pump.capacity",
            "link.water_sensor->controller", "link.methane_sensor->controller", "link.controller->pump"} <= pts


def test_nominal_run_seed_1_meets_all_properties_and_is_reproducible():
    _, trace, verdicts = run_station(CFG, seed=1, until=7200)
    assert all(v.satisfied for v in verdicts), [str(v) for v in verdicts]
    _, trace2, _ = run_station(CFG, seed=1, until=7200)
    assert trace.series("sump", "level") == trace2.series("sump", "level")
    _, trace3, _ = run_station(CFG, seed=2, until=7200)
    assert trace.series("sump", "level") != trace3.series("sump", "level")


def test_nominal_control_keeps_water_in_band_most_of_the_time():
    _, trace, _ = run_station(CFG, seed=1, until=7200)
    levels = [v for _, v in trace.series("sump", "level")]
    in_band = sum(0.8 <= h <= 2.4 for h in levels) / len(levels)
    assert in_band > 0.9


def test_stuck_low_methane_sensor_propagates_to_the_sump_and_violates_safety():
    # place the fault so that it covers a real methane excursion of this seed's nominal run
    _, nominal, _ = run_station(CFG, seed=1, until=7200)
    t_high = next(t for t, m in nominal.series("methane", "concentration") if m > CFG.methane_critical and t > 600)
    start = t_high - 300.0
    camp = Campaign({"methane_sensor.reading": FaultInjector(StuckAt(0.2), Deterministic(start), ConstantTime(900.0), name="stuck")}, seed=1)
    _, trace, verdicts = run_station(CFG, seed=1, until=7200, injector=camp)
    safety = next(v for v in verdicts if v.property == "methane_safety")
    assert not safety.satisfied and start <= safety.first_violation < start + 900
    chain = list(trace.first_tagged("stuck"))
    assert chain == ["methane_sensor", "link.methane_sensor->controller", "controller", "link.controller->pump", "pump", "sump"]
    times = [r.t for r in trace.first_tagged("stuck").values()]
    assert times == sorted(times) and start <= times[0] < start + CFG.methane_sensor.period, "first tagged record is the first sample after activation"
    tagged_levels = trace.select("sump", "level", tagged="stuck")
    assert tagged_levels and max(r.t for r in tagged_levels) < start + 900 + 20, \
        "once the fault ends and a clean command arrives, the level no longer carries the tag"


def test_stuck_low_water_sensor_leads_to_flooding_with_the_chain_recorded():
    camp = Campaign({"water_sensor.reading": FaultInjector(StuckAt(0.5), Deterministic(600.0), ConstantTime(5400.0), name="stuck_water")}, seed=1)
    _, trace, verdicts = run_station(CFG, seed=1, until=7200, injector=camp)
    flood = next(v for v in verdicts if v.property == "flood_protection")
    assert not flood.satisfied
    assert list(trace.first_tagged("stuck_water"))[:3] == ["water_sensor", "link.water_sensor->controller", "controller"]
    assert "sump" in trace.first_tagged("stuck_water")


def test_pump_seizure_is_a_capacity_fault_and_tags_the_level():
    camp = Campaign({"pump.capacity": FaultInjector(Gain(0.0), Deterministic(1000.0), ConstantTime(3000.0), name="seized")}, seed=1)
    _, trace, verdicts = run_station(CFG, seed=1, until=7200, injector=camp)
    on_while_seized = [r for r in trace.select("pump", "outflow") if 1000 <= r.t < 4000 and r.value > 0]
    assert not on_while_seized
    assert list(trace.first_tagged("seized")) == ["pump", "sump"]
    flood = next(v for v in verdicts if v.property == "flood_protection")
    assert not flood.satisfied
