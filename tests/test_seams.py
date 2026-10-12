"""SEAMS case-study layer: designs, graphs, instantiation, fault injection,
paired executions, properties and records."""
import json

import numpy as np
import pytest

from riskcps.seams import (FAULT_CATALOGUE, OPERATING_SCENARIOS, Design, build_graph, build_system, default_design,
                           design_cost, evaluate, exploration_fault_plan, fault_locations, fault_scenario,
                           nominal_faulty_pair, qualification_campaign, qualify, rank_fault_locations, reach,
                           stability_pair, workload_pair)
from riskcps.seams.properties import P4
from riskcps.station import StationConfig, run_station

NOMINAL = OPERATING_SCENARIOS["nominal"]
BASE = default_design()
ALT = default_design(comm_topology="shared", methane_interlock="local")


def test_original_station_still_runs():
    sim, trace, verdicts = run_station(StationConfig(), seed=1, until=600.0)
    assert len(trace) > 0 and len(verdicts) == 5
    assert trace.series("pump", "energized")          # the pump now records whether it actually runs


def test_designs_validate_and_identify():
    assert BASE.design_id != ALT.design_id
    assert BASE.subspace_id == "comm_topology=independent|methane_interlock=none"
    assert "interlock_inhibit" not in BASE.active_parameters and "interlock_inhibit" in ALT.active_parameters
    with pytest.raises(ValueError):
        BASE.with_parameter("water_low", 2.5)
    with pytest.raises(ValueError):
        default_design(comm_topology="mesh")
    assert design_cost(ALT) > design_cost(BASE)


def test_graphs_are_structurally_different_and_typed():
    gb, ga = build_graph(BASE), build_graph(ALT)
    assert "link.water_sensor->controller" in gb and "link.sensors->controller" not in gb
    assert "link.sensors->controller" in ga and "interlock" in ga and "interlock" not in gb
    assert {d["type"] for _, _, d in ga.edges(data=True)} >= {"sensing", "information", "control", "actuation", "function"}
    assert set(fault_locations(gb)) == {"water_sensor.reading", "methane_sensor.reading", "link.water_sensor->controller",
                                        "link.methane_sensor->controller", "controller.command", "link.controller->pump",
                                        "pump.capacity"}
    assert reach(ga, "link.sensors->controller") == {"fn:drainage", "fn:methane_protection"}
    top = rank_fault_locations(ga)[0]
    assert top["point"] == "link.sensors->controller" and top["shared_dependency"] == 3


def test_graph_locations_exist_in_the_simulator():
    for design in (BASE, ALT):
        sim = build_system(design, NOMINAL, seed=1)
        assert set(fault_locations(build_graph(design))) == set(sim.injection_points())
        assert set(build_graph(design).nodes) - {"fn:drainage", "fn:methane_protection"} == set(sim.components)


def test_fault_injected_at_graph_location_reaches_components():
    f = fault_scenario("methane_sensor.reading", "sensor_bias", 600, 900, severity=-0.5)
    rec = evaluate(BASE, NOMINAL, f, seed=1, until=2400.0)
    assert rec.fault["fault_id"] == f.fault_id
    assert rec.fault_evidence["reached"]["methane_sensor"] == 600.0
    assert {"controller", "pump", "sump"} <= set(rec.fault_evidence["realised_reach"])
    with pytest.raises(ValueError):
        fault_scenario("pump.capacity", "sensor_bias", 0, 10)


def test_matched_pair_shares_the_environmental_realisation():
    f = fault_scenario("water_sensor.reading", "sensor_dropout", 1000, 500)
    nom, fau, p4 = nominal_faulty_pair(BASE, NOMINAL, f, seed=2)
    assert np.array_equal(nom._signals.methane, fau._signals.methane)
    assert np.array_equal(nom._signals.level[:1000], fau._signals.level[:1000])
    assert nom.pair_key == fau.pair_key and p4.margin is not None
    # the same seed also gives the same environment to a structurally different design
    other = evaluate(ALT, NOMINAL, None, seed=2)
    assert np.array_equal(nom._signals.methane, other._signals.methane)


def test_p1_p2_have_margins_and_p2_sees_the_interlock():
    nominal = evaluate(BASE, NOMINAL, None, seed=1)
    p1 = nominal.properties["P1"]
    assert p1["margin"] is not None and p1["detail"]["binding"] in ("safety", "flood", "reactivity")
    stuck_on = fault_scenario("controller.command", "command_stuck_on", 1800, 3600)
    _, base_f, _ = nominal_faulty_pair(BASE, OPERATING_SCENARIOS["high_methane"], stuck_on, seed=1)
    _, alt_f, _ = nominal_faulty_pair(ALT, OPERATING_SCENARIOS["high_methane"], stuck_on, seed=1)
    assert base_f.metrics["unsafe_energized_time"] > 100 and alt_f.metrics["unsafe_energized_time"] < 10
    assert base_f.properties["P2"]["margin"] < alt_f.properties["P2"]["margin"]


def test_relational_properties_are_defined_on_eligible_pairs_only():
    lo, hi, p3 = workload_pair(BASE, OPERATING_SCENARIOS["low_demand"], OPERATING_SCENARIOS["high_demand"], seed=1)
    assert p3.margin is not None and p3.detail["backlog_high"] >= p3.detail["backlog_low"]
    a, b, p5 = stability_pair(BASE, NOMINAL, 1, 2)
    assert p5.margin is not None and a.seed != b.seed
    s_a = a._signals
    outside = P4(s_a, s_a, onset=1e6, end=1e6 + 1, recovery_window=0)
    assert outside.margin is None and outside.satisfied is None


def test_record_is_complete_and_serialisable(tmp_path):
    f = fault_scenario("link.controller->pump", "link_loss", 900, 600)
    _, rec, _ = nominal_faulty_pair(ALT, NOMINAL, f, seed=3)
    rec.save(tmp_path / "r.json")
    back = json.loads((tmp_path / "r.json").read_text())
    for key in ("design_id", "subspace_id", "design", "graph_nodes", "scenario", "seed", "fault", "pair_key", "signals",
                "metrics", "communication", "fault_evidence", "properties", "reward", "design_cost"):
        assert key in back
    assert {"P2", "P4"} <= set(back["properties"]) and "level" in back["signals"]
    assert back["communication"]["link.controller->pump"]["dropped"] > 0
    assert back["fault"]["fault_id"] == f.fault_id and back["design"]["variants"]["comm_topology"] == "shared"


def test_campaigns():
    faults = qualification_campaign(ALT)
    assert len(faults) == 12 and all(FAULT_CATALOGUE[f.fault_type]["applies_to"] for f in faults)
    plan = exploration_fault_plan(ALT, budget=3, reserve_random=1, seed=0)
    assert len(plan) == 3 and plan[0].point == "link.sensors->controller"
    result = qualify(BASE, seeds=[1])
    assert set(result) >= {"q1", "q2", "qualified", "p4_per_fault", "p4_design", "records"}
    assert len(result["records"]) == 1 + len(qualification_campaign(BASE))
    assert result["qualified"] == (result["q1"] >= 0 and result["q2"] >= 0)
