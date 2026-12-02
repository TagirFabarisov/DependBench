"""The connections to external libraries shown in examples 13 to 16 (docs/INTEGRATIONS.md).

For each library: the example runs from a clean process and prints what it is meant to show (the structure of the
output, not stochastic numbers); without the library it prints one line and ends normally; and one direct check of
the connection that does not go through the example file. A test is skipped when its library is not installed.
Every objective, reward and requirement used below is defined in this file, for the test only.
"""
import math
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
HORIZON_S = 900.0
CONDITIONS = {"scenario": "high_methane", "horizon_s": HORIZON_S}

# example -> (the modules it needs, phrases its output must contain)
INTEGRATIONS = {
    "13_reinforcement_learning_library.py": (
        ("gymnasium", "stable_baselines3"),
        ["versions: stable-baselines3", "gymnasium check_env passed for DesignEnv(action_form='dict')",
         "gymnasium check_env passed for DesignEnv(action_form='flat')", "training loop finished: PPO, 32 steps",
         "run identifiers seen through info during training", "querying the policy after training",
         "design-time selection of an architecture, not run-time control", "illustrative numbers"]),
    "14_optimisation_library.py": (
        ("optuna",),
        ["versions: optuna", "decisions declared to Optuna: 16", "study with one objective", "study with two objectives",
         "rejected before any execution", "must be below methane_inhibit_pct", "run ids", "say nothing about which architecture is better"]),
    "15_temporal_logic_monitor.py": (
        ("rtamt",),
        ["versions: rtamt", "requirement of this example, in signal temporal logic: always((methane >= 1.0) implies",
         "per step (step_end)", "per step (step_interval)", "event-sampled", "robustness of the requirement",
         "fault-free execution", "execution with the fault", "describe these executions only"]),
    "16_pandas_and_networkx.py": (
        ("pandas", "networkx"),
        ["versions: pandas", "DataFrame of the sweep: 24 rows", "not a verdict", "same run identifier True",
         "time-indexed DataFrame: 1200 rows", "CSV files written", "NetworkX graph of the architecture: 13 components",
         "reachable from the point", "difference observed", "Reachability is structural possibility", "not proof of cause"]),
}
LAST_LINE = "defined in this file; replace them with your own. DependBench defines no"


def _need(modules):
    for m in modules:
        pytest.importorskip(m)


@pytest.mark.parametrize("name", sorted(INTEGRATIONS))
def test_example_runs_and_shows_what_it_should(name):
    modules, phrases = INTEGRATIONS[name]
    _need(modules)
    source = (EXAMPLES / name).read_text()
    assert "sys.path" not in source and "dependbench.build" not in source and "dependbench.components" not in source, "public imports only"
    out = subprocess.run([sys.executable, str(EXAMPLES / name), "--quick"], capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    assert "Traceback" not in out.stderr
    for text in phrases:
        assert text in out.stdout, f"{name}: {text!r} not in the output"
    assert LAST_LINE in out.stdout.strip().splitlines()[-1], "the output ends by saying where the evaluation is defined"


@pytest.mark.parametrize("name", sorted(INTEGRATIONS))
def test_example_without_its_library_says_what_to_install_and_ends_normally(name):
    modules, _ = INTEGRATIONS[name]
    blocked = modules[-1]                                    # make the import of this module fail in the child process
    code = (f"import sys, runpy; sys.modules[{blocked!r}] = None; sys.argv = [{str(EXAMPLES / name)!r}, '--quick']; "
            f"runpy.run_path({str(EXAMPLES / name)!r}, run_name='__main__')")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    lines = out.stdout.strip().splitlines()
    assert len(lines) == 1 and "pip install" in lines[0] and "Traceback" not in out.stderr


# --------------------------------------------------------------------------------- direct checks, one per library
def _water_removed(results, info) -> float:
    """A reward for these tests only."""
    return sum(r.metrics["water_removed_m3"] for r in results) / len(results)


def test_gymnasium_checker_accepts_both_action_forms_and_a_library_trains_on_the_flat_one():
    _need(("gymnasium", "stable_baselines3"))
    from gymnasium.utils.env_checker import check_env
    from gymnasium.wrappers import RescaleAction
    from stable_baselines3 import PPO

    from dependbench.adapters.gym import DesignEnv
    bounds = {"water_removed_m3": (0.0, 100.0), "peak_methane_pct": (0.0, 5.0)}
    for form in ("dict", "flat"):
        env = DesignEnv(_water_removed, conditions=CONDITIONS, budget=4, action_form=form, observed_metrics=tuple(bounds), metric_bounds=bounds)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")                  # the checker's recommendations are not failures; errors still raise
            check_env(env, skip_render_check=True)
    flat = DesignEnv(_water_removed, conditions=CONDITIONS, budget=4, action_form="flat", observed_metrics=tuple(bounds), metric_bounds=bounds)
    assert np.all(np.isfinite(flat.observation_space.low)) and np.all(np.isfinite(flat.observation_space.high))
    env = RescaleAction(flat, min_action=np.float32(-1.0), max_action=np.float32(1.0))
    model = PPO("MlpPolicy", env, n_steps=8, batch_size=4, n_epochs=1, seed=0, verbose=0, device="cpu")
    model.learn(total_timesteps=8)
    observation, _ = env.reset(seed=3)
    action, _ = model.predict(observation, deterministic=True)
    assert env.action_space.contains(action)
    observation, reward, terminated, truncated, info = env.step(action)
    assert flat.observation_space.contains(observation) and math.isfinite(reward)
    assert (info["invalid_action"] is None) == (len(info["run_ids"]) == 1)      # executed once, or rejected and nothing executed


def test_an_optuna_study_of_three_trials_runs_on_the_declared_decisions():
    _need(("optuna",))
    import optuna

    from dependbench.adapters.dse import DesignEncoding, evaluate
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    encoding = DesignEncoding(fixed={"comm_topology": "independent", "methane_interlock": "none"})
    assert {v["kind"] for v in encoding.variables} == {"categorical", "numerical"}

    def objective(trial):
        decisions = {}
        for v in encoding.variables:
            if v["applicable_when"] and any(encoding.fixed.get(k) != x for k, x in v["applicable_when"].items()):
                continue
            decisions[v["name"]] = (trial.suggest_categorical(v["name"], v["options"]) if v["kind"] == "categorical"
                                    else trial.suggest_float(v["name"], v["low"], v["high"]))
        if encoding.violations(decisions):
            raise optuna.TrialPruned()
        observation = evaluate(dict(encoding.fixed, **decisions), CONDITIONS, seeds=[1, 2])
        trial.set_user_attr("run_ids", [run["run_id"] for run in observation.runs])
        return sum(run["metrics"]["peak_water_level_m"] for run in observation.runs) / len(observation.runs)   # for this test only

    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=0))
    study.enqueue_trial({"methane_release_pct": 0.74, "methane_inhibit_pct": 0.62})         # violates a constraint
    study.enqueue_trial({"methane_release_pct": 0.40, "methane_inhibit_pct": 0.80})
    study.optimize(objective, n_trials=3)
    states = [t.state for t in study.trials]
    assert len(states) == 3 and states[0] == optuna.trial.TrialState.PRUNED and states[1] == optuna.trial.TrialState.COMPLETE
    assert "run_ids" not in study.trials[0].user_attrs, "a rejected combination is not executed"
    assert math.isfinite(study.best_value) and len(study.best_trial.user_attrs["run_ids"]) == 2
    assert "interlock_sensor" not in study.best_trial.params, "a decision that does not apply is not asked for"


def test_the_monitor_returns_the_robustness_of_a_requirement_on_aligned_signals():
    _need(("rtamt",))
    import rtamt
    limit, bound = 1.0, 5                                    # a requirement for this test only
    spec = rtamt.StlDiscreteTimeSpecification()
    for name in ("methane", "energized", "out"):
        spec.declare_var(name, "float")
    spec.set_sampling_period(1000, "ms", 0.1)
    spec.spec = f"out = always((methane >= {limit}) implies (eventually[0:{bound}s](energized <= 0.5)))"
    spec.parse()
    faults = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(300.0), ConstantTime(1200.0), name="readings lost")}
    pair = dbench.simulate_pair(dbench.Architecture(methane_stale_policy="hold_last"), faults, {"scenario": "high_methane", "horizon_s": 1200.0},
                            seed=1, record=["methane.concentration_pct", "pump.energized"])
    values = []
    for result in pair:
        columns = dbench.aligned(result, ["methane.concentration_pct", "pump.energized"])
        methane, energized = columns["methane.concentration_pct"], columns["pump.energized"]
        assert set(np.unique(energized)) <= {0.0, 1.0} and len(methane) == len(energized) == 1200
        out = spec.evaluate({"time": columns["time_s"].tolist(), "methane": methane.tolist(), "energized": energized.tolist()})
        n = len(methane)
        direct = min(max(limit - methane[k], max(0.5 - energized[k:min(n, k + bound + 1)])) for k in range(n))
        assert math.isfinite(out[0][1]) and out[0][1] == pytest.approx(direct), "the library agrees with the formula written out"
        values.append(out[0][1])
    assert values[0] != values[1], "the two executions of this pair give different robustness values"


def test_tables_become_dataframes_and_the_structure_becomes_a_graph():
    _need(("pandas", "networkx"))
    import networkx as nx
    import pandas as pd
    faults = {"readings lost": {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(300.0), ConstantTime(HORIZON_S), name="readings lost")}}
    architectures = dbench.architecture_grid(methane_stale_policy=["fail_safe_on_timeout", "hold_last"])
    sweep = dbench.run_sweep(architectures, {"gassy": CONDITIONS}, faults, seeds=[1, 2], pairs=True)
    frame = dbench.to_frame(sweep.table())
    assert isinstance(frame, pd.DataFrame) and len(frame) == 2 * 1 * 2 * 2
    assert {"architecture_label", "faults_label", "pair_role", "run_id", "seed", "water_removed_m3"} <= set(frame.columns)
    groups = frame.groupby(["architecture_label", "pair_role"])["water_removed_m3"].describe()
    assert groups.shape[0] == 4 and (groups["count"] == 2).all()

    architecture = architectures["methane_stale_policy=hold_last"]
    names = ["sump.level_m", "pump.energized", "controller.methane_input_pct"]
    nominal, faulty = dbench.simulate_pair(architecture, faults["readings lost"], CONDITIONS, seed=1, record="all")
    signals = dbench.to_frame(dbench.aligned(faulty, names, status=True), index="time_s")
    assert signals.shape == (int(HORIZON_S), len(names) + 3) and signals.index.name == "time_s"
    assert signals.index[0] == 1.0 and signals.index[-1] == HORIZON_S
    assert signals["controller.methane_input_pct.age_s"].max() > 500.0, "the held reading grows old once readings are lost"

    graph = dbench.to_networkx(dbench.graph(architecture))
    plain = dbench.graph(architecture)
    assert isinstance(graph, nx.MultiDiGraph)
    assert graph.number_of_nodes() == len(plain["nodes"]) and graph.number_of_edges() == len(plain["edges"])
    point = next(p for p in dbench.injection_points(architecture) if p.id == "methane_link.message")
    reachable = {point.source} | nx.descendants(graph, point.source)
    assert {"supervisory_controller", "pump_motor", "sump"} <= reachable and "methane_zone" not in reachable
    observed = set(dbench.compare(nominal, faulty).by_node())
    assert observed and observed <= set(graph.nodes), "observed differences are reported on components of the same graph"


# ----------------------------------------------------------------------------------- the document's code blocks
DOCUMENT = Path(__file__).resolve().parents[1] / "docs" / "INTEGRATIONS.md"
BLOCK_NEEDS = {"stable_baselines3": ("gymnasium", "stable_baselines3"), "optuna": ("optuna",), "rtamt": ("rtamt",),
               "networkx": ("pandas", "networkx")}


def test_every_code_block_of_the_integrations_document_runs():
    if not DOCUMENT.exists():
        pytest.skip("docs/INTEGRATIONS.md is not next to the tests (running from a copy of tests/ only)")
    import importlib.util
    import re
    blocks = re.findall(r"```python\n(.*?)```", DOCUMENT.read_text(), flags=re.S)
    assert len(blocks) == 6, "one block per library, one for the common evaluation procedure, one for a controller of your own"
    for number, block in enumerate(blocks, 1):
        needs = [m for word, modules in BLOCK_NEEDS.items() if f"import {word}" in block or f"from {word}" in block for m in modules]
        if any(importlib.util.find_spec(m) is None for m in needs):
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                exec(compile(block, f"INTEGRATIONS.md block {number}", "exec"), {"__name__": "integrations_document"})
        except Exception as error:
            raise AssertionError(f"block {number} of INTEGRATIONS.md failed: {type(error).__name__}: {error}\n\n{block}") from error
    text = " ".join(DOCUMENT.read_text().split())
    assert "no requirement, no objective, no reward, no dependability measure and no verdict" in text
    assert "design-time selection, not run-time control" in text and "Neither is proof of cause" in text
