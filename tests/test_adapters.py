"""The generic adapters: ADP-01 (plain-data DSE interface), ADP-02 (Gymnasium design selection)."""
import json
import subprocess
import sys

import numpy as np
import pytest
from fiblock import Bias, Campaign, ConstantTime, Deterministic, FaultInjector

import dependbench as dbench
from dependbench.adapters import dse

SHORT = {"scenario": "nominal", "horizon_s": 900.0}


def test_ADP01_plain_data_in_plain_data_out_through_the_public_path():
    obs = dse.evaluate(decisions={"methane_interlock": "local", "comm_topology": "independent"}, conditions=SHORT, seeds=[1, 2],
                       faults=None, record="minimal")
    d = obs.to_dict()
    assert json.loads(json.dumps(d)) == d and d["schema"] == "dependbench-dse-observation-2"
    assert set(d) == {"schema", "design", "conditions", "seeds", "runs", "metric_units", "graph", "fault_provenance", "versions", "cost"}
    arch = dbench.Architecture(methane_interlock="local")
    assert d["design"]["architecture_id"] == arch.architecture_id and d["design"]["choices"] == arch.choices()
    direct = dbench.simulate_many(arch, [1, 2], dbench.Conditions(horizon_s=900.0))
    assert [r["run_id"] for r in d["runs"]] == [r.run_id for r in direct] and [r["result_digest"] for r in d["runs"]] == [r.digest() for r in direct]
    assert [r["seed"] for r in d["runs"]] == [1, 2] and d["runs"][0]["metrics"] == dict(direct[0].metrics)
    assert d["cost"]["executions"] == 2 and d["cost"]["wall_time_s"] > 0 and d["metric_units"]["water_removed_m3"] == "m3"
    assert d["graph"] == dbench.graph(arch) and "methane_interlock_gate" in {n["id"] for n in d["graph"]["nodes"]}
    assert d["versions"]["model_profile"]["id"] == "minepump_v2_illustrative" and d["versions"]["dependbench"] == dbench.__version__
    assert d["fault_provenance"] is None and set(d["runs"][0]) == {"seed", "run_id", "result_digest", "metrics", "exogenous_scenario_id",
                                                                    "source_event_digest", "faults", "fault_seed"}
    text = json.dumps(d).lower()
    for word in ('"reward', "qualif", "pareto", "requirement", "propert", "objective"):
        assert word not in text, word
    assert [r.run_id for r in obs.results] == [r["run_id"] for r in d["runs"]], "the Result objects are there for the caller's own evaluation"
    assert dse.design_space() == dbench.design_space() and dse.evaluate(conditions=SHORT, seeds=[1]).design["choices"] == dbench.Architecture().choices()


def test_ADP01_faults_signals_for_the_callers_evaluation_validation_and_workers():
    campaign = Campaign({"methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(300.0), ConstantTime(300.0), name="bias")}, seed=1)
    with_objects = dse.evaluate({}, SHORT, [1], faults=campaign)
    with_spec = dse.evaluate({}, SHORT, [1], faults=json.loads(json.dumps(campaign.spec())))        # FIBlock's own plain-data form
    assert with_objects.runs[0]["result_digest"] == with_spec.runs[0]["result_digest"]
    f = with_objects.to_dict()
    assert f["runs"][0]["faults"][0]["name"] == "bias" and f["runs"][0]["faults"][0]["activated"] and f["runs"][0]["faults"][0]["effective"]
    assert f["fault_provenance"]["campaign_spec"]["points"]["methane_sensor.reading_pct"][0]["name"] == "bias"
    with_signals = dse.evaluate({}, SHORT, [1, 2], record=["sump.level_m", "pump.energized"])
    level = with_signals.results[0].signal("sump.level_m")[1]
    assert len(level) == 900 and with_signals.runs[0]["metrics"] == dse.evaluate({}, SHORT, [1, 2]).runs[0]["metrics"]
    with pytest.raises(TypeError):
        dse.evaluate({}, SHORT, [1], requirements="anything")          # the adapter evaluates nothing
    with pytest.raises(dbench.InvalidArchitecture):
        dse.evaluate({"pump": "enormous"}, SHORT)
    with pytest.raises(dbench.InvalidArchitecture):
        dse.evaluate({"water_low_m": 2.5}, SHORT)
    with pytest.raises(dbench.InvalidConditions):
        dse.evaluate({}, {"scenario": "storm"})
    with pytest.raises(dbench.UnknownInjectionPoint):
        dse.evaluate({}, SHORT, [1], faults={"nowhere": FaultInjector(Bias(1.0), Deterministic(1.0), ConstantTime(1.0))})
    serial = dse.evaluate({"pump": "large"}, SHORT, [5, 3, 9, 1], workers=1)
    parallel = dse.evaluate({"pump": "large"}, SHORT, [5, 3, 9, 1], workers=2)
    assert [r["result_digest"] for r in serial.runs] == [r["result_digest"] for r in parallel.runs] and [r["seed"] for r in parallel.runs] == [5, 3, 9, 1]


def test_ADP01_the_adapter_has_no_wiring_or_physics_of_its_own():
    import inspect
    source = inspect.getsource(dse)
    assert "build_system" not in source and "components" not in source and "api.simulate_many" in source


gymnasium = pytest.importorskip("gymnasium", reason="the Gymnasium adapter needs: pip install dependbench[gym]")


def user_objective(results, info):
    """Defined here, by the user of the environment: DependBench has no objective of its own."""
    return float(np.mean([r.metrics["water_removed_m3"] for r in results]))


def make_env(**kw):
    from dependbench.adapters.gym import DesignEnv
    settings = dict(objective=user_objective, conditions={"horizon_s": 600.0}, budget=4)
    settings.update(kw)
    return DesignEnv(**settings)


def test_ADP02_environment_checker_passes():
    from gymnasium.utils.env_checker import check_env
    check_env(make_env(invalid_action="penalty"), skip_render_check=True)
    always_valid = make_env(ranges={"methane_release_pct": (0.3, 0.55)})            # every action is a valid architecture
    check_env(always_valid, skip_render_check=True)


def test_ADP02_one_step_evaluates_one_architecture_and_the_reward_is_the_users():
    from dependbench.adapters.gym import DesignEnv
    calls = []

    def objective(results, info):
        calls.append((len(results), info["executions"]))
        return -float(np.mean([r.metrics["pump_electrical_energy_kwh"] for r in results]))
    env = make_env(objective=objective, executions_per_step=2, budget=3)
    obs, info = env.reset(seed=0)
    schema = env.observation_schema()
    assert obs.shape == (len(schema),) and obs.dtype == np.float32 and not obs[:-1].any() and obs[-1] == 1.0 and info["executions"] == 0
    arch = dbench.Architecture(methane_interlock="local", pump="large", water_high_m=2.2)
    action = env.encode_architecture(arch)
    assert env.action_space.contains(action) and env.decode_action(action) == arch
    obs, reward, terminated, truncated, info = env.step(action)
    assert calls == [(2, 2)] and not terminated and not truncated and info["architecture"]["architecture_id"] == arch.architecture_id
    direct = dbench.simulate_many(arch, info["seeds"], dbench.Conditions(horizon_s=600.0))
    assert info["run_ids"] == [r.run_id for r in direct] and [r.digest() for r in info["results"]] == [r.digest() for r in direct]
    assert reward == pytest.approx(-np.mean([r.metrics["pump_electrical_energy_kwh"] for r in direct]))
    named = dict(zip(schema, obs.tolist()))
    assert named["has_design"] == 1.0 and named["design.pump"] == 1.0 and named["mask.water_removed_m3"] == 1.0
    assert named["metric.water_removed_m3"] == pytest.approx(np.mean([r.metrics["water_removed_m3"] for r in direct]), rel=1e-6)
    assert named["design.water_high_m"] == pytest.approx((2.2 - 1.5) / 1.1, rel=1e-6) and named["budget_remaining"] == pytest.approx(2 / 3)
    assert info["summaries"][0]["metrics"] == dict(direct[0].metrics) and info["total_executions"] == 2 and np.isfinite(obs).all()
    env.step(action)
    _, _, terminated, truncated, info = env.step(action)
    assert truncated and not terminated and info["total_executions"] == 6, "truncated when the budget of evaluations is used"
    with pytest.raises(TypeError, match="no reward"):
        DesignEnv(objective=None)
    import dependbench.adapters.gym as adapter
    assert [n for n in dir(adapter) if "objective" in n.lower() or "reward" in n.lower()] == [], "no built-in objective"


def test_ADP02_reset_is_reproducible_and_invalid_actions_follow_the_documented_policy():
    def episode(seed):
        env = make_env()
        env.reset(seed=seed)
        env.action_space.seed(1)
        out = []
        for _ in range(2):
            a = env.encode_architecture(dbench.random_architecture(len(out) + 3))
            o, r, _, _, info = env.step(a)
            out.append((o.tolist(), r, info["run_ids"]))
        return out
    assert episode(5) == episode(5) and episode(5) != episode(6), "reset(seed) fixes the stream of execution seeds"
    fixed = make_env(run_seeds=[1])
    fixed.reset(seed=0)
    a = fixed.encode_architecture(dbench.Architecture())
    assert fixed.step(a)[4]["run_ids"] == fixed.step(a)[4]["run_ids"]
    env = make_env(invalid_action="raise")
    env.reset(seed=0)
    invalid = env.encode_architecture(dbench.Architecture())
    invalid["methane_release_pct"] = np.array([0.74]); invalid["methane_inhibit_pct"] = np.array([0.62])
    with pytest.raises(dbench.InvalidArchitecture, match="methane_release_pct"):
        env.step(invalid)
    lenient = make_env(invalid_action="penalty", invalid_reward=-1.0)
    lenient.reset(seed=0)
    obs, reward, terminated, truncated, info = lenient.step(invalid)
    assert reward == -1.0 and "methane_release_pct" in info["invalid_action"] and info["executions"] == 0 and obs[0] == 0.0
    pinned = make_env(fixed={"methane_interlock": "local", "comm_topology": "shared"})
    chosen = dbench.Architecture(methane_interlock="local", comm_topology="shared", pump="large")
    assert "methane_interlock" not in pinned.action_space.spaces and pinned.decode_action(pinned.encode_architecture(chosen)) == chosen
    stop = make_env(terminate_when=lambda results, info: True)
    stop.reset(seed=0)
    assert stop.step(stop.encode_architecture(dbench.Architecture()))[2] is True


def test_ADP02_gymnasium_is_optional_for_the_core():
    code = ("import sys\nsys.modules['gymnasium'] = None\nimport dependbench as dbench\ndbench.simulate(conditions=dbench.Conditions(horizon_s=60.0), seed=1)\n"
            "try:\n    import dependbench.adapters.gym\nexcept dbench.MissingOptionalDependency as e:\n    print('ok', 'gymnasium' in str(e) and '[gym]' in str(e))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.stdout.strip() == "ok True", out.stdout + out.stderr


def test_ADP02_a_fault_scenario_that_does_not_apply_to_the_selected_architecture_is_treated_as_an_invalid_action():
    pytest.importorskip("gymnasium")
    from gymnasium.utils.env_checker import check_env
    from fiblock import PacketLoss
    loss = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(100.0), ConstantTime(100.0), name="loss")}
    env = make_env(faults=loss, invalid_reward=-2.0)
    env.reset(seed=0)
    obs, reward, terminated, truncated, info = env.step(env.encode_architecture(dbench.Architecture(comm_topology="shared")))
    assert reward == -2.0 and info["executions"] == 0 and "does not apply to this architecture" in info["invalid_action"]
    obs, reward, terminated, truncated, info = env.step(env.encode_architecture(dbench.Architecture()))
    assert info["invalid_action"] is None and info["executions"] >= 1
    strict = make_env(faults=loss, invalid_action="raise")
    strict.reset(seed=0)
    with pytest.raises(dbench.UnavailableInjectionPoint):
        strict.step(strict.encode_architecture(dbench.Architecture(comm_topology="shared")))
    check_env(make_env(faults=loss, action_form="flat"), skip_render_check=True)
    lean = make_env(results_in_info=False)
    lean.reset(seed=0)
    assert lean.step(lean.encode_architecture(dbench.Architecture()))[4]["results"] == []


def test_a_common_fault_scenario_gives_the_corresponding_fiblock_python_faults():
    from pathlib import Path
    from dependbench.adapters.common_faults import KINDS, SCHEMA, faults_from_common
    path = Path(__file__).resolve().parents[1] / "simulink" / "examples" / "common_fault_scenario.json"
    scenario = json.loads(path.read_text()) if path.exists() else {"schema": SCHEMA, "faults": [
        {"name": "methane readings lost", "point": "methane_link.message", "kind": "absent", "start_s": 600, "duration_s": 300},
        {"name": "methane sensor reads low", "point": "methane_sensor.reading_pct", "kind": "offset", "value": -0.3, "start_s": 1200, "duration_s": 300},
        {"name": "pump at half capacity", "point": "pump.capacity_m3_s", "kind": "forced_value", "value": 0.01, "start_s": 1800, "duration_s": 600},
        {"name": "water reading held", "point": "water_sensor.reading_m", "kind": "held_value", "start_s": 2400, "duration_s": 300}]}
    faults = faults_from_common(scenario)
    assert {type(i.fault).__name__ for injs in faults.values() for i in injs} == {"PacketLoss", "Bias", "StuckAt", "Freeze"}
    r = dbench.simulate(dbench.Architecture(), dbench.Conditions(horizon_s=3600.0), faults, seed=1)
    by = {a.name: a for a in r.faults.activations}
    assert by["methane readings lost"].intervals == ((600.0, 900.0),) and by["methane readings lost"].modified_count == 30
    assert by["methane sensor reads low"].intervals == ((1200.0, 1500.0),) and by["pump at half capacity"].intervals == ((1800.0, 2400.0),)
    assert by["water reading held"].intervals == ((2400.0, 2700.0),) and all(a.activated for a in by.values())
    assert KINDS == ("offset", "forced_value", "held_value", "absent")
    until_end = faults_from_common({"schema": SCHEMA, "faults": [{"point": "controller.command", "kind": "forced_value", "value": False, "start_s": 100}]})
    assert dbench.simulate(None, dbench.Conditions(horizon_s=600.0), until_end, seed=1).faults.activations[0].active_at_end
    for bad in ({"schema": "x", "faults": []}, {"schema": SCHEMA, "faults": [{"point": "p", "kind": "noise", "start_s": 1}]},
                {"schema": SCHEMA, "faults": [{"point": "p", "kind": "offset", "start_s": 1}]}, {"schema": SCHEMA, "faults": [{"kind": "absent"}]}):
        with pytest.raises(dbench.InvalidFaultConfiguration):
            faults_from_common(bad)


def _level(result):
    return {"my_peak_level_m": float(result.signal("sump.level_m")[1].max())}


def test_ADP02_one_step_evaluates_a_candidate_under_several_conditions_and_fault_scenarios_without_redundant_executions():
    pytest.importorskip("gymnasium")
    from gymnasium.utils.env_checker import check_env
    from fiblock import PacketLoss
    from dependbench.adapters.gym import DesignEnv
    seen = {}

    def objective(results, info):
        seen["rows"] = info["table"]
        return -float(np.mean([row["my_peak_level_m"] for row in info["table"]]))

    conditions = {"nominal": {"horizon_s": 600.0}, "gassy": {"scenario": "high_methane", "horizon_s": 600.0}}
    faults = {"none": None, "lost": {"controller.methane_input_pct": FaultInjector(PacketLoss(1.0), Deterministic(100.0), ConstantTime(300.0), name="lost")}}
    env = DesignEnv(objective, conditions=conditions, faults=faults, executions_per_step=2, budget=3, pairs=True, record=["sump.level_m"],
                    compute=_level, action_form="flat")
    env.reset(seed=0)
    arch = dbench.Architecture(methane_interlock="local")
    obs, reward, terminated, truncated, info = env.step(env.encode_architecture(arch))
    rows = seen["rows"]
    # 2 conditions x (no fault: 1 execution; fault: nominal + faulty) x 2 seeds = 12 executions, each simulated once
    assert info["executions"] == 12 == len(rows) == len(set(info["run_ids"])) + 4, "the fault-free twin of a pair has the identifier of the fault-free case"
    assert {(r["conditions_label"], r["faults_label"], r["pair_role"]) for r in rows} == {
        ("nominal", "none", None), ("gassy", "none", None), ("nominal", "lost", "nominal"), ("nominal", "lost", "faulty"),
        ("gassy", "lost", "nominal"), ("gassy", "lost", "faulty")}
    assert len({r["seed"] for r in rows}) == 2 and all(r["architecture.methane_interlock"] == "local" for r in rows)
    assert reward == -float(np.mean([r["my_peak_level_m"] for r in rows])) and env._executions == 12
    direct = dbench.run_sweep({"candidate": arch}, conditions, faults, seeds=info["seeds"], pairs=True, record=["sump.level_m"], compute=_level)
    assert [r["my_peak_level_m"] for r in direct.table()] == [r["my_peak_level_m"] for r in rows], \
        "the environment runs the same evaluation as run_sweep, so one procedure serves every search method"
    single = make_env(run_seeds=[1])
    single.reset(seed=0)
    one = single.step(single.encode_architecture(dbench.Architecture()))[4]
    assert one["executions"] == 1 and one["table"][0]["conditions_label"] == "c0" and one["results"][0].digest == dbench.simulate(
        dbench.Architecture(), single.conditions, seed=1).digest
    check_env(DesignEnv(objective, conditions=conditions, faults=faults, budget=3, record=["sump.level_m"], compute=_level, action_form="flat"),
              skip_render_check=True)


def test_architectures_are_exported_for_the_simulink_implementation(tmp_path):
    from dependbench.adapters.simulink import TRANSFER_SCHEMA, environment_for_simulink, export_transfer, load_simulink_results
    quiet = {"water_sensor.noise_std_m": 0.0}
    archs = {"default": dbench.Architecture(), "chosen": dbench.random_architecture(8).replace(overrides=quiet)}
    faults = {"schema": "dependbench-common-faults-1",
              "faults": [{"name": "lost", "point": "controller.methane_input_pct", "kind": "absent", "start_s": 300, "duration_s": 120}]}
    path = export_transfer(tmp_path / "t.json", archs, {"scenario": "high_methane", "horizon_s": 900.0}, seeds=[5, 6], faults=faults, reference=True)
    data = json.loads(path.read_text())
    assert data["schema"] == TRANSFER_SCHEMA and [a["label"] for a in data["architectures"]] == ["default", "chosen"]
    chosen = data["architectures"][1]
    assert "overrides" not in chosen["decisions"] and chosen["overrides"] == [["water_sensor.noise_std_m", 0.0]]
    assert dbench.Architecture.from_dict(dict(chosen["decisions"], overrides=dict(chosen["overrides"]))) == archs["chosen"], "nothing is lost on the way"
    assert chosen["architecture_id"] == archs["chosen"].architecture_id and data["conditions"]["scenario"] == "high_methane"
    assert data["conditions"]["overrides"] == [] and [e["seed"] for e in data["environments"]] == [5, 6]
    env = data["environments"][0]
    exo = dbench.generate_exogenous(dbench.Conditions(scenario="high_methane", horizon_s=900.0), 5)
    assert env["exogenous_scenario_id"] == exo.exogenous_scenario_id and len(env["inflow_m3_s"]) == 900 == env["n_steps"]
    assert env == environment_for_simulink({"scenario": "high_methane", "horizon_s": 900.0}, 5)
    assert len(data["reference"]) == 4 and data["reference"][0]["metrics"]["water_removed_m3"] == dbench.simulate(
        archs["default"], {"scenario": "high_methane", "horizon_s": 900.0},
        __import__("dependbench.adapters.common_faults", fromlist=["x"]).faults_from_common(faults), seed=5).metrics["water_removed_m3"]
    only = json.loads(export_transfer(tmp_path / "a.json", dbench.Architecture(pump="large")).read_text())
    assert only["conditions"] is None and only["environments"] == [] and only["architectures"][0]["decisions"]["pump"] == "large"
    with pytest.raises(dbench.InvalidFaultConfiguration):
        export_transfer(tmp_path / "bad.json", archs, faults={"schema": "dependbench-common-faults-1", "faults": [{"point": "p", "kind": "noise", "start_s": 1}]})
    with pytest.raises(dbench.InvalidConditions, match="needs seeds"):
        export_transfer(tmp_path / "bad.json", archs, reference=True)
    (tmp_path / "r.json").write_text(json.dumps({"schema": "dependbench-simulink-results-1", "rows": [{"label": "default", "seed": 5, "water_removed_m3": 1.0}]}))
    assert load_simulink_results(tmp_path / "r.json")[0]["label"] == "default"


# ------------------------------------------------------------------ the former name of the exemplar (RiskCPS)
def test_files_written_under_the_former_name_are_read_and_identifiers_are_those_of_before():
    from pathlib import Path

    from dependbench.adapters.common_faults import faults_from_common
    from dependbench.version import same_format
    assert same_format("riskcps-result-1", "dependbench-result-1") and same_format("dependbench-result-1", "dependbench-result-1")
    assert not same_format("riskcps-result-2", "dependbench-result-1") and not same_format(None, "dependbench-result-1")
    fault = {"name": "lost", "point": "methane_link.message", "kind": "absent", "start_s": 600, "duration_s": 300}
    for schema in ("riskcps-common-faults-1", "dependbench-common-faults-1"):
        assert list(faults_from_common({"schema": schema, "faults": [fault]})) == ["methane_link.message"]
    # identifiers and random realisations are computed from the same keys as before the renaming
    assert dbench.Architecture().architecture_id == "a_6a79f803df85"
    assert dbench.simulate(seed=1).provenance["exogenous_scenario_id"] == "x_1d720387791e0327"
    stored = Path(__file__).resolve().parents[1] / "paper" / "data" / "simulink" / "results_noise_free.json"
    if stored.exists():                                           # a results file written before the renaming
        from dependbench.adapters.simulink import load_simulink_results
        assert len(load_simulink_results(stored)) == 3

