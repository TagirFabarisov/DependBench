"""SEAMS case-study layer with the simulator: designs, graphs, instantiation, the
pump's physical response, fault injection, matched executions, requirements,
reward, records and campaigns."""
import json

import numpy as np
import pytest

pytest.importorskip("networkx", reason="the SEAMS study package needs NetworkX (pip install riskcps[study])")

import riskcps as rc
from riskcps.seams import (FAULT_CATALOGUE, OPERATING_SCENARIOS, RECORD_VERSION, REQUIREMENTS, VARIANTS, Design, architecture_cost,
                           build_graph, default_design, evaluate, exploration_fault_plan, fault_locations,
                           fault_scenario, nominal_faulty_pair, qualification_campaign, qualify, rank_fault_locations,
                           reach, stability_pair, workload_pair)
from riskcps.seams.properties import P3, P4
from riskcps.station import StationConfig, run_station

NOMINAL = OPERATING_SCENARIOS["nominal"]
BASE = default_design()
ALT = default_design(comm_topology="shared", methane_interlock="local")


def test_original_station_still_runs():
    sim, trace, verdicts = run_station(StationConfig(), seed=1, until=600.0)
    assert len(trace) > 0 and len(verdicts) == 5
    en, op = trace.series("pump", "energized"), trace.series("pump", "operating")
    assert en and [v for _, v in en] == [v for _, v in op]    # no response delay by default: operating = energized


def test_legacy_pump_physical_response_lags_the_electrical_state():
    """Legacy profile only: full flow starts 5 s after energization and lasts 15 s after de-energization."""
    r = rc.simulate(default_design(pump_model="standard").to_architecture("legacy_2026"), rc.Conditions(profile="legacy_2026"),
                    seed=1, record=["pump.energized", "pump.hydraulic_active", "pump.discharge_m3_s"])
    en, act = r.signal("pump.energized")[1], r.signal("pump.hydraulic_active")[1]
    rise = int(np.flatnonzero(en[1:] & ~en[:-1])[0]) + 1
    assert not act[rise:rise + 5].any() and act[rise + 5]                 # delivering 5 s after being energized
    fall = int(np.flatnonzero(~en[1:] & en[:-1])[0]) + 1
    assert act[fall:fall + 15].all() and not act[fall + 15]               # 15 s of flow after de-energizing
    assert float(act.sum()) - float(en.sum()) > 0                         # the plateau the default profile no longer has


def test_designs_validate_and_identify():
    assert BASE.design_id != ALT.design_id
    assert BASE.subspace_id == "comm_topology=independent|methane_interlock=none"
    assert "interlock_inhibit" not in BASE.active_parameters and "interlock_inhibit" in ALT.active_parameters
    with pytest.raises(ValueError):
        BASE.with_parameter("water_low", 2.5)
    with pytest.raises(ValueError):
        default_design(comm_topology="mesh")


def test_architecture_costs_follow_the_structure():
    base, shared, interlock = architecture_cost(BASE), architecture_cost(default_design(comm_topology="shared")), architecture_cost(ALT)
    assert shared["links"] < base["links"] and shared["components"] == base["components"]    # one link fewer
    assert interlock["components"] > base["components"]                                       # interlock + its sensor
    assert "interlock" in interlock["items"] and "interlock_sensor" in interlock["items"]
    assert architecture_cost(default_design(water_sensor_model="precise"))["total"] > base["total"]
    assert architecture_cost(default_design(link_model="slow"))["total"] < base["total"]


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
    """Every fault location of the study's graph is an injection point of the system that is actually built."""
    for design in (BASE, ALT):
        points = rc.injection_points(design.to_architecture("legacy_2026"), "legacy_2026")
        earlier_names = {alias for p in points if p.active_in_architecture for alias in p.aliases} | {
            p.id for p in points if p.active_in_architecture}
        assert set(fault_locations(build_graph(design))) <= earlier_names


def test_fault_injected_at_graph_location_reaches_components():
    f = fault_scenario("methane_sensor.reading", "sensor_bias", 600, 900, fault_value=-0.5)
    rec = evaluate(BASE, NOMINAL, f, seed=1, until=2400.0)
    assert rec.fault["fault_id"] == f.fault_id and rec.fault["fault_type"] == "sensor_bias" and rec.fault["fault_value"] == -0.5
    assert rec.fault["fault_event"] == {"kind": "Deterministic", "time": 600.0} and rec.fault["fault_effect"]["duration"] == 900.0
    assert rec.fault_evidence["reached"]["methane_sensor"] == 600.0
    assert {"controller", "pump", "sump"} <= set(rec.fault_evidence["realised_reach"])
    with pytest.raises(ValueError):
        fault_scenario("pump.capacity", "sensor_bias", 0, 10)


def test_matched_pair_shares_the_environmental_realisation_and_the_grid():
    f = fault_scenario("water_sensor.reading", "sensor_dropout", 1000, 500)
    nom, inj, p4 = nominal_faulty_pair(BASE, NOMINAL, f, seed=2)
    assert np.array_equal(nom._signals.t, inj._signals.t)
    assert np.array_equal(nom._signals.methane, inj._signals.methane)
    assert np.array_equal(nom._signals.inflow, inj._signals.inflow)
    assert np.array_equal(nom._signals.level[:1000], inj._signals.level[:1000])
    assert nom.pair_key == inj.pair_key and p4.margin is not None
    assert p4.detail["traces"] == [nom.execution_id, inj.execution_id]
    assert inj.paired_with == [nom.execution_id] and nom.paired_with == [inj.execution_id]
    # the same realisation identifier also gives the same environment to a structurally different design
    other = evaluate(ALT, NOMINAL, None, seed=2)
    assert np.array_equal(nom._signals.methane, other._signals.methane)
    # a pair from different realisations is not matched: P4 undefined
    other_real = evaluate(BASE, NOMINAL, None, seed=3)
    assert P4(other_real._signals, inj._signals, f).margin is None


def test_safety_is_judged_on_the_motor_electrical_state_in_the_simulator():
    stuck_on = fault_scenario("controller.command", "command_stuck_on", 1800, 3600)
    _, base_f, _ = nominal_faulty_pair(BASE, OPERATING_SCENARIOS["high_methane"], stuck_on, seed=1)
    _, alt_f, _ = nominal_faulty_pair(ALT, OPERATING_SCENARIOS["high_methane"], stuck_on, seed=1)
    s = base_f._signals
    assert np.any(~s.energized & s.operating)                                # spin-down: flow after de-energization
    assert base_f.metrics["unsafe_energized_time"] > 100 and base_f.hard_safety_violation
    assert base_f.properties["P2"]["detail"]["components"]["P2a"]["coverage"]["hard_violation"] is True
    assert alt_f.metrics["unsafe_energized_time"] < base_f.metrics["unsafe_energized_time"]   # the interlock cuts the motor
    assert alt_f.properties["P2"]["detail"]["components"]["P2a"]["value"] > base_f.properties["P2"]["detail"]["components"]["P2a"]["value"]
    # P2a, P2b and the recovery observation are reported separately
    d = base_f.properties["P2"]["detail"]
    assert {"P2a", "P2b_response", "P2b_accumulation"} == set(d["components"]) and "recovery" in d and "service_expectation" not in d
    assert base_f.fault["service"]["effective_in_qualification"] is False          # catalogue metadata travels inert
    assert d["activation"]["recorded"] == {"onset": 1800.0, "end": 5400.0, "activations": 1, "deactivations": 1} and d["activation"]["activated"]
    assert d["recovery"]["state"] in ("never_interrupted", "recovered_before_fault_end", "recovered_after_fault_end",
                                      "not_recovered_within_horizon", "fault_active_at_horizon", "not_applicable_no_demand")
    # the baseline nominal execution: de-energized before the critical boundary, residual flow reported, no violation
    nominal = evaluate(BASE, NOMINAL, None, seed=1)
    c = nominal.properties["P1"]["detail"]["components"]["P1a"]["coverage"]
    assert c["hard_violation"] is False and c["unsafe_energized_time"] == 0.0 and c["residual_flow_in_critical_time"] > 0
    assert nominal.metrics["residual_flow_in_critical_time"] == c["residual_flow_in_critical_time"]


def test_relational_properties_are_defined_on_eligible_pairs_only():
    lo, hi, p3 = workload_pair(BASE, OPERATING_SCENARIOS["low_demand"], OPERATING_SCENARIOS["high_demand"], seed=1)
    assert p3.margin is not None and p3.detail["max_deficit_high"] >= p3.detail["max_deficit_low"]
    assert p3.detail["robustness"]["witness_time"] is not None and "s1" in p3.detail["signal"]
    assert p3.detail["matching"]["verified"] and p3.detail["matching"]["unverified"] == [] and p3.detail["matching"]["inflow_increase_realised"] > 1
    assert lo._signals.initial_level == hi._signals.initial_level and lo._signals.design_id == BASE.design_id
    assert P3(hi._signals, lo._signals).status == "undefined"                       # reversed direction is rejected
    assert hi.properties["P3"]["detail"]["traces"] == [lo.execution_id, hi.execution_id]
    a, b, p5 = stability_pair(BASE, NOMINAL, 1, 2)
    assert a.seed != b.seed and p5.status in ("satisfied", "violated", "not_exercised") and "eligible_fraction" in p5.detail["coverage"]
    s_a = a._signals
    late = fault_scenario("pump.capacity", "pump_seized", 1e6, 1, recovery_window=0)
    outside = P4(s_a, s_a, late)
    assert outside.margin is None and outside.satisfied is None and outside.status == "not_exercised"


def test_reward_is_separate_from_the_requirements():
    rec = evaluate(BASE, NOMINAL, None, seed=1)
    c = rec.reward_components
    assert rec.reward == pytest.approx(c["service_value"] - c["operation_cost"] - c["architecture_cost"])
    assert not any("penalt" in k or "violation" in k for k in c)
    assert c["architecture_cost"] == architecture_cost(BASE)["total"] and c["energy_kwh"] == rec.metrics["energy_kwh"]
    assert c["useful_volume_m3"] <= rec.metrics["removed_volume_m3"]
    # a record with a hard safety violation still carries its reward (qualification is a separate output)
    stuck_on = fault_scenario("controller.command", "command_stuck_on", 1800, 3600)
    _, inj, _ = nominal_faulty_pair(BASE, OPERATING_SCENARIOS["high_methane"], stuck_on, seed=1)
    assert inj.hard_safety_violation and inj.reward != 0.0


def test_record_is_complete_and_serialisable(tmp_path):
    f = fault_scenario("link.controller->pump", "link_loss", 900, 600)
    nom, rec, _ = nominal_faulty_pair(ALT, NOMINAL, f, seed=3)
    rec.save(tmp_path / "r.json")
    back = json.loads((tmp_path / "r.json").read_text())
    for key in ("record_version", "execution_id", "design_id", "subspace_id", "design", "graph_nodes", "scenario", "seed",
                "fault", "pair_key", "paired_with", "signals", "metrics", "communication", "fault_evidence", "properties",
                "hard_safety_violation", "reward", "reward_components", "requirements"):
        assert key in back
    assert back["record_version"] == RECORD_VERSION and back["requirements"]["version"] == REQUIREMENTS.version
    assert "methane_permit" in back["requirements"]["provisional"]
    assert {"P2", "P4"} <= set(back["properties"]) and "outflow" in back["signals"] and "operating" in back["signals"]
    assert back["properties"]["P4"]["detail"]["traces"] == [nom.execution_id, rec.execution_id]
    assert back["properties"]["P4"]["detail"]["robustness"]["interval"][0] == 900.0
    assert back["communication"]["link.controller->pump"]["dropped"] > 0
    assert back["fault"]["injection_point"] == "link.controller->pump" and back["design"]["variants"]["comm_topology"] == "shared"
    assert set(back["reward_components"]) >= {"total", "service_value", "operation_cost", "architecture_cost"}


def test_campaigns():
    faults = qualification_campaign(ALT)
    assert len(faults) == 12 and all(FAULT_CATALOGUE[f.fault_type]["applies_to"] for f in faults)
    plan = exploration_fault_plan(ALT, budget=3, reserve_random=1, seed=0)
    assert len(plan) == 3 and plan[0].point == "link.sensors->controller"
    result = qualify(BASE, seeds=[1])
    assert set(result) >= {"campaign_version", "q1", "q2", "p1", "p2", "hard_safety_violation", "qualified", "status", "reasons", "coverage",
                           "p1_components", "p2_components", "p4_per_fault", "p4_design", "reward", "campaign", "requirements", "records"}
    assert len(result["records"]) == 1 + len(qualification_campaign(BASE))
    assert result["qualified"] == (result["status"] == "qualified") and (result["qualified"] == (not result["reasons"]))
    assert result["qualified"] == (result["p1"]["status"] == "satisfied" and result["p2"]["status"] == "satisfied"
                                   and not result["hard_safety_violation"] and result["coverage"]["faults_not_activated"] == 0)
    assert result["coverage"]["policy"] == "none" and "demand_instances" in result["coverage"]
    assert sum(result["p2"]["statuses"].values()) == len(qualification_campaign(BASE))
    assert all(v["executions"] == 1 for v in result["p1_components"].values())
    assert set(result["p4_per_fault"]) == {f.fault_id for f in qualification_campaign(BASE)}
    assert result["p4_design"]["value"] == min(v["value"] for v in result["p4_per_fault"].values())
    assert set(result["reward"]) == {"service_value", "operation_cost", "architecture_cost", "total"}


def test_generic_adapter_exports_space_graph_contexts_and_runs():
    from riskcps.seams import adapter
    space = adapter.design_space()
    names = {d["name"] for d in space["decisions"]}
    assert names == set(VARIANTS) | {"water_high", "water_low", "methane_inhibit", "methane_release", "interlock_inhibit"}
    assert next(d for d in space["decisions"] if d["name"] == "interlock_inhibit")["applicable_when"] == {"methane_interlock": "local"}
    dec = {**ALT.variants, **ALT.parameters}
    g = adapter.graph(dec)
    assert {n["id"] for n in g["nodes"]} == set(build_graph(ALT).nodes) and all("type" in e for e in g["edges"])
    assert set(g["decision_elements"]["methane_interlock"]) == {"interlock", "interlock_sensor"}
    assert g["decision_elements"]["link_model"] == [n["id"] for n in g["nodes"] if n["kind"] == "link"]
    assert adapter.is_feasible(dec) and not adapter.is_feasible({**dec, "water_low": 3.0})
    q = adapter.contexts(dec, "qualification", seeds=[1])
    assert q[0]["kind"] == "nominal" and len(q) == 1 + len(qualification_campaign(ALT)) and all("cost" in c for c in q)
    assert len(adapter.contexts(dec, "exploration", seeds=[1])) > len(q)
    runner = adapter.Runner(horizon=1200.0)
    recs, n = runner.run(dec, q[0])
    assert n == 1 and recs[0]["context"]["key"] == adapter.context_key(q[0]) and "graph" in recs[0]
    recs, n = runner.run(dec, q[1])
    assert n == 1 and len(recs) == 2 and recs[1]["properties"]["P4"]["detail"]["traces"][0] == recs[0]["execution_id"]
    assert runner.executions == 2


def test_versioned_design_spaces_and_random_designs():
    import random
    from riskcps.seams import PARAMETER_RANGES, parameter_ranges, random_design
    from riskcps.seams import adapter
    assert parameter_ranges("original")["water_high"] == (1.5, 2.6)
    assert adapter.design_space()["space"] == "original"
    rng = random.Random(0)
    for space in PARAMETER_RANGES:
        for _ in range(20):
            d = random_design(rng, space, fixed={"comm_topology": "shared"})
            r = parameter_ranges(space)
            assert d.variants["comm_topology"] == "shared"
            assert all(r[k][0] <= d.parameters[k] <= r[k][1] for k in r)
            assert d.parameters["methane_release"] < d.parameters["methane_inhibit"] and d.parameters["water_low"] < d.parameters["water_high"]
    with pytest.raises(ValueError):
        parameter_ranges("nope")
