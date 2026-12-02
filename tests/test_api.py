"""Public API, results, recording, persistence, reproducibility, independence of the package (API-01 .. API-04, SCI-02)."""
import json
import os
import subprocess
import sys

import numpy as np
import pytest
from fiblock import Bias, ConstantTime, Deterministic, FailureRate, FaultInjector, Gain, MeanTimeToRepair

import dependbench as dbench

HOUR = dbench.Conditions(horizon_s=3600.0)
BIAS = {"methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(1800.0), ConstantTime(600.0), name="bias")}
REQUIRED_METRICS = ("water_removed_m3", "water_incoming_m3", "pump_electrical_energy_kwh", "motor_energized_s", "peak_water_level_m",
                    "peak_methane_pct", "methane_time_above_1pct_s", "ventilation_air_volume_m3", "methane_emitted_m3",
                    "methane_exhausted_m3", "methane_mass_balance_residual_m3", "water_balance_residual_m3")


# ------------------------------------------------------------------------------------------ API-01
def _fresh_python(code, hash_seed):
    """Output of ``code`` run in a new Python process that differs from this one only in its hash seed. The child keeps
    the environment of this process: on Windows a Python process cannot start without the system's own variables."""
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONHASHSEED": str(hash_seed)})
    assert done.returncode == 0, f"the second Python process failed: {done.stderr[-2000:]}"
    return done.stdout.strip()


def test_API01_simulate_with_nothing_but_a_seed():
    r = dbench.simulate(seed=1)
    assert isinstance(r, dbench.Result) and r.schema_version == "dependbench-result-1" and r.run_id.startswith("run_")
    assert r.architecture["choices"] == dbench.Architecture().choices() and r.conditions["settings"]["scenario"] == "nominal"
    assert r.times == {"physics_dt_s": 1.0, "horizon_s": 7200.0, "n_steps": 7200, "timing": "commit_then_sense",
                       "grid": "sample k of a per-step signal carries the time (k + 1) * physics_dt_s",
                       "injection_clock_period_s": 1.0, "injection_clock_first_tick_s": 0.0}
    for name in REQUIRED_METRICS:
        assert name in r.metrics and name in r.metric_units and np.isfinite(r.metrics[name]), name
    assert r.metric_units["water_removed_m3"] == "m3" and r.metric_units["pump_electrical_energy_kwh"] == "kWh" and r.metric_units["peak_methane_pct"] == "%"
    assert not any(word in key for key in r.metrics for word in ("reward", "qualif", "P1", "satisf", "verdict"))
    p = r.provenance
    assert p["model_profile"] == {"id": "minepump_v2_illustrative", "version": "2.0", "equations_version": "2026-11-10",
                                  "provenance_status": "illustrative_not_validated"}
    assert p["seed"] == 1 and p["dependbench_version"] == dbench.__version__ and p["fault_seed"] is None and p["rng_schema"] == "riskcps-v2"
    for key in ("source_sha", "dirty_state", "fiblock_version", "python_version", "numpy_version", "architecture_id", "conditions_digest",
                "exogenous_scenario_id", "source_event_digest", "campaign_spec_digest", "rng_schema", "recording_schema_version"):
        assert key in p, key


def test_API01_the_documented_usage_runs():
    arch = dbench.Architecture(comm_topology="independent", methane_interlock="local", pump="standard", methane_sensor="basic",
                           ventilation="baseline", methane_stale_policy="fail_safe_on_timeout", command_stale_policy="fail_safe_on_timeout")
    conditions = dbench.Conditions(profile="minepump_v2_illustrative", scenario="nominal", horizon_s=7200.0, physics_dt_s=1.0)
    points, space = dbench.injection_points(arch), dbench.design_space()
    assert all(isinstance(p, dbench.PointInfo) for p in points) and json.dumps(space)
    result = dbench.simulate(architecture=arch, conditions=conditions, faults=None, seed=42, record="minimal")
    nominal, faulty = dbench.simulate_pair(arch, faults=BIAS, conditions=conditions, seed=42, record="minimal")
    repeated = dbench.simulate_many(arch, seeds=[42, 43, 44], conditions=conditions, faults=None, workers=1, record="minimal")
    assert result.digest() == nominal.digest() == repeated[0].digest() and faulty.faults.names() == ["bias"]
    assert [r.provenance["seed"] for r in repeated] == [42, 43, 44]
    exp = dbench.Experiment(arch, conditions, None, (42, 43), "minimal")
    assert [r.digest() for r in exp.run()] == [r.digest() for r in repeated[:2]]
    assert dbench.simulate({"methane_interlock": "local"}, {"horizon_s": 600.0}, seed=1).architecture["choices"]["methane_interlock"] == "local"


def test_API01_architecture_and_conditions_are_validated_immutable_and_have_stable_identities():
    a = dbench.Architecture()
    with pytest.raises(Exception):
        a.pump = "large"
    with pytest.raises(TypeError):
        dbench.Architecture(pump_size="large")
    for bad in (dict(pump="huge"), dict(water_low_m=2.5), dict(methane_release_pct=0.9), dict(water_high_m=float("nan")),
                dict(methane_timeout_s=0.0), dict(methane_inhibit_pct=150.0), dict(overrides={"pump.colour": 1.0}),
                dict(overrides={"station.volume_m3": 200.0}), dict(overrides={"pump.tau_up_s": -1.0})):
        with pytest.raises(dbench.InvalidArchitecture):
            dbench.simulate(dbench.Architecture(**bad), seed=1)
    with pytest.raises(dbench.InvalidArchitecture, match="unknown architecture choice"):
        dbench.Architecture.from_dict({"pump_size": "large"})
    for bad in (dict(scenario="storm"), dict(horizon_s=-1.0), dict(horizon_s=100.5), dict(profile="mine_v9"), dict(inflow_mean_m3_s=-0.1),
                dict(release_events=[(10.0, 0.0, 1.0)]), dict(overrides={"pump.tau_up_s": 1.0}), dict(overrides={"station.volume_m3": 0.0}),
                dict(overrides={"methane.release_volume_cap_m3": 500.0})):
        with pytest.raises(dbench.InvalidConditions):
            dbench.Conditions(**bad)
    with pytest.raises(dbench.InvalidConditions):
        dbench.simulate(seed=-1)
    with pytest.raises(dbench.InvalidConditions):
        dbench.simulate(seed=1.5)
    with pytest.raises(dbench.InvalidConditions, match="record"):
        dbench.simulate(seed=1, record="everything")
    one = dbench.Architecture(pump="large", water_high_m=2.2, overrides={"pump.tau_up_s": 6.0, "link.latency_s": 1.0})
    two = dbench.Architecture.from_dict(dict(reversed(list(one.choices().items()))))
    assert one == two and one.architecture_id == two.architecture_id and one.canonical_json() == two.canonical_json()
    assert one.architecture_id != dbench.Architecture(pump="large", water_high_m=2.2).architecture_id
    assert dbench.Architecture.from_dict(json.loads(json.dumps(one.to_dict()))) == one
    assert dbench.Conditions.from_dict(json.loads(json.dumps(HOUR.to_dict()))) == HOUR
    r1, r2 = dbench.simulate(one, HOUR, seed=1), dbench.simulate(one, HOUR, seed=2)
    assert r1.architecture["architecture_id"] == r2.architecture["architecture_id"] and r1.run_id != r2.run_id
    assert dbench.simulate(one, HOUR.replace(scenario="high_demand"), seed=1).architecture["architecture_id"] == one.architecture_id


def test_API01_design_space_graph_and_random_architecture():
    space = dbench.design_space()
    names = [d["name"] for d in space["decisions"]]
    assert json.loads(json.dumps(space)) == space and space["model_profile"] == {"id": "minepump_v2_illustrative", "version": "2.0"}
    assert {"comm_topology", "methane_interlock", "pump", "ventilation", "methane_stale_policy", "water_high_m", "methane_timeout_s"} <= set(names)
    by = {d["name"]: d for d in space["decisions"]}
    assert by["water_high_m"]["range"] == [1.5, 2.6] and by["water_high_m"]["unit"] == "m" and by["methane_timeout_s"]["range"] is None
    assert by["interlock_inhibit_pct"]["applicable_when"] == {"methane_interlock": "local"} and by["comm_topology"]["structural"]
    assert dbench.design_space(ranges={"methane_timeout_s": (10.0, 60.0)})["decisions"][names.index("methane_timeout_s")]["range"] == [10.0, 60.0]
    assert sorted(dbench.PROFILES) == ["minepump_v2_illustrative"] == [dbench.DEFAULT_PROFILE]
    with pytest.raises(dbench.InvalidConditions, match="unknown model profile"):
        dbench.design_space("legacy_2026")
    archs = [dbench.random_architecture(s) for s in range(30)]
    assert archs[3] == dbench.random_architecture(3) and len({a.architecture_id for a in archs}) == 30
    assert all(a.water_low_m < a.water_high_m and a.methane_release_pct < a.methane_inhibit_pct for a in archs)
    assert dbench.random_architecture(1, fixed={"methane_interlock": "local", "pump": "large"}).pump == "large"
    for arch in (dbench.Architecture(), dbench.Architecture(methane_interlock="local", comm_topology="shared")):
        g = dbench.graph(arch)
        ids = [n["id"] for n in g["nodes"]]
        assert json.loads(json.dumps(g)) == g and len(ids) == len(set(ids))
        assert {"water_environment", "methane_source", "ventilation", "methane_zone", "water_sensor", "methane_sensor",
                "supervisory_controller", "command_link", "pump_motor", "pump_hydraulics", "sump"} <= set(ids)
        assert all(e["source_id"] in ids and e["target_id"] in ids for e in g["edges"])
        keys = [(e["source_id"], e["target_id"], e["signal"]) for e in g["edges"]]
        assert len(keys) == len(set(keys))
        assert all(set(e) == {"source_id", "target_id", "signal", "units", "data_type", "latency_semantics", "fault_point_id",
                              "fault_point_ids", "signals", "architecture_presence_condition"} for e in g["edges"])
    none = {n["id"] for n in dbench.graph(dbench.Architecture())["nodes"]}
    assert not any("interlock" in n for n in none) and "water_link" in none and "sensor_link" not in none, "no node of a component that was not built"
    full = {n["id"] for n in dbench.graph(dbench.Architecture(methane_interlock="local", comm_topology="shared"))["nodes"]}
    assert {"methane_interlock_sensor", "methane_interlock_gate", "sensor_link"} <= full and "water_link" not in full


# ------------------------------------------------------------------------------------------ API-02
def test_API02_recording_changes_what_is_kept_never_what_happens():
    arch = dbench.Architecture(methane_interlock="local")
    faults = dict(BIAS, **{"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1 / 600.0), MeanTimeToRepair(120.0), name="cap")})
    minimal = dbench.simulate(arch, HOUR, faults, seed=5, record="minimal")
    full = dbench.simulate(arch, HOUR, faults, seed=5, record="all")
    some = dbench.simulate(arch, HOUR, faults, seed=5, record=["sump.level_m", "pump.energized", "methane_sensor.reading_pct"])
    assert minimal.metrics == full.metrics == some.metrics and minimal.run_id == full.run_id
    assert minimal.faults.digest_data() == full.faults.digest_data() == some.faults.digest_data()
    assert minimal.faults.log == full.faults.log and len(minimal.faults.log) > 2, "fault lifecycle records are kept in every mode"
    assert minimal.recorded() == [] and some.recorded() == ["methane_sensor.reading_pct", "pump.energized", "sump.level_m"]
    assert set(full.recorded()) == set(full.registry) and len(full.recorded()) >= 28
    for name in some.recorded():
        assert all(np.array_equal(a, b) for a, b in zip(some.signal(name), full.signal(name)))
    kinds = lambda r: {e.kind for e in r.events()}
    assert kinds(minimal) == kinds(some) < kinds(full) and {"state", "energized", "release_start"} <= kinds(minimal)
    assert {"reading", "sent", "delivered", "command"} <= kinds(full) - kinds(minimal)
    essential = [e for e in full.events() if e.kind in kinds(minimal)]
    assert [(e.time_s, e.component, e.kind) for e in essential] == [(e.time_s, e.component, e.kind) for e in minimal.events()]


def test_API02_unknown_or_unrecorded_signals_raise_instead_of_returning_something():
    with pytest.raises(dbench.UnknownSignal, match="pump.temperature"):
        dbench.simulate(seed=1, record=["sump.level_m", "pump.temperature"])
    with pytest.raises(dbench.UnknownSignal, match="interlock.gate_open"):
        dbench.simulate(dbench.Architecture(), seed=1, record=["interlock.gate_open"])       # exists only with the interlock
    r = dbench.simulate(conditions=dbench.Conditions(horizon_s=600.0), seed=1, record=["sump.level_m"])
    with pytest.raises(dbench.SignalNotRecorded, match="pump.energized"):
        r.signal("pump.energized")
    with pytest.raises(dbench.UnknownSignal):
        r.signal("pump.temperature")
    assert isinstance(dbench.SignalNotRecorded("x"), KeyError) and list(r.signals()) == ["sump.level_m"]
    with pytest.raises(dbench.SignalNotRecorded):
        r.signals(["sump.level_m", "pump.energized"])


# ------------------------------------------------------------------------------------------ API-03
def test_API03_signals_are_typed_read_only_arrays_with_a_public_registry():
    r = dbench.simulate(dbench.Architecture(methane_interlock="local"), dbench.Conditions(horizon_s=600.0), seed=1, record="all")
    t, level = r.signal("sump.level_m")
    assert t.dtype == np.float64 and level.dtype == np.float64 and len(t) == len(level) == 600 and t[0] == 1.0 and t[-1] == 600.0
    assert r.signal("pump.energized")[1].dtype == np.bool_ and r.signal("controller.state")[1].dtype.kind == "U"
    with pytest.raises(ValueError):
        level[0] = 99.0
    with pytest.raises(ValueError):
        t[0] = 99.0
    with pytest.raises(TypeError):
        r.metrics["water_removed_m3"] = 0.0
    reg = dbench.signal_registry(dbench.Architecture(methane_interlock="local"))
    assert set(reg) == set(r.registry) and reg["methane.concentration_pct"].nature == "physical" and reg["methane_sensor.reading_pct"].nature == "measured"
    assert reg["methane.concentration_pct"].unit == "%" and reg["sump.level_m"].sampling == "step_end" and reg["pump.energized"].sampling == "step_interval"
    assert reg["methane_sensor.reading_pct"].sampling == "event" and reg["pump.energized"].source == "pump_motor"
    assert all(i.dtype in ("float", "bool", "str") and i.description for i in reg.values())
    assert "interlock.gate_open" not in dbench.signal_registry(dbench.Architecture())
    for name in ("sump.level_m", "sump.inflow_background_m3_s", "sump.inflow_total_m3_s", "sump.surge_m3", "pump.discharge_m3_s", "pump.command",
                 "pump.energized", "pump.speed_fraction", "methane.concentration_pct", "ventilation.request_m3_s", "ventilation.actual_m3_s",
                 "ventilation.available", "interlock.inhibit", "interlock.input_age_s", "interlock.sensor_reading_pct", "interlock.gate_open"):
        assert name in reg, name
    ev = r.events()
    assert all(isinstance(e, dbench.Event) for e in ev) and [e.order for e in ev] == list(range(len(ev)))
    assert all(a.time_s <= b.time_s for a, b in zip(ev, ev[1:]))
    assert r.events(kind="state", component="controller") and all(e.before != e.after for e in r.events(kind="state"))


def test_API03_save_and_load_round_trip_without_pickle(tmp_path):
    arch = dbench.Architecture(methane_interlock="local")
    faults = dict(BIAS, **{"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1 / 600.0), MeanTimeToRepair(120.0), name="cap")})
    r = dbench.simulate(arch, HOUR, faults, seed=5, record="all")
    path = r.save(tmp_path / "run")
    assert sorted(p.name for p in path.iterdir()) == ["arrays.npz", "manifest.json"]
    manifest = json.loads((path / "manifest.json").read_text())
    assert manifest["schema_version"] == "dependbench-result-1" and manifest["signal_registry"]["sump.level_m"]["unit"] == "m"
    with np.load(path / "arrays.npz", allow_pickle=False) as data:
        assert len(data.files) > 28
    back = dbench.Result.load(path)
    assert back.digest() == r.digest() and back.run_id == r.run_id and dict(back.metrics) == dict(r.metrics)
    assert dict(back.provenance) == json.loads(json.dumps(dict(r.provenance))) and dict(back.metric_units) == dict(r.metric_units)
    for name in r.recorded():
        (t0, v0), (t1, v1) = r.signal(name), back.signal(name)
        assert v0.dtype == v1.dtype and np.array_equal(t0, t1) and np.array_equal(v0, v1, equal_nan=v0.dtype.kind == "f"), name
    assert [e.to_dict() for e in back.events()] == json.loads(json.dumps([e.to_dict() for e in r.events()]))
    for name in r.faults.names():
        assert back.faults.activation(name).intervals == r.faults.activation(name).intervals
        assert all(np.array_equal(a, b) for a, b in zip(back.faults.flag(name), r.faults.flag(name)))
        assert np.array_equal(back.faults.effect_times(name), r.faults.effect_times(name)) and back.faults.affected(name) == r.faults.affected(name)
    assert back.registry["pump.energized"] == r.registry["pump.energized"] and back.unit("sump.level_m") == "m"
    # integrity and schema
    text = (path / "manifest.json").read_text()
    (path / "manifest.json").write_text(text.replace('"seed": 5', '"seed": 6'))
    with pytest.raises(dbench.IncompatibleResultSchema, match="recorded digest"):
        dbench.Result.load(path)
    (path / "manifest.json").write_text(text.replace('"dependbench-result-1"', '"dependbench-result-2"'))
    with pytest.raises(dbench.IncompatibleResultSchema, match="dependbench-result-2"):
        dbench.Result.load(path)
    (path / "manifest.json").write_text(text)
    (path / "arrays.npz").write_bytes((path / "arrays.npz").read_bytes()[:-20])
    with pytest.raises(dbench.IncompatibleResultSchema, match="arrays.npz"):
        dbench.Result.load(path)
    with pytest.raises(dbench.IncompatibleResultSchema):
        dbench.Result.load(tmp_path / "nothing_here")
    minimal = dbench.simulate(seed=1)
    assert dbench.Result.load(minimal.save(tmp_path / "minimal")).digest() == minimal.digest()


def test_API03_typed_errors_are_exported_and_catchable_by_family():
    for name in ("InvalidArchitecture", "InvalidConditions", "UnknownSignal", "SignalNotRecorded", "UnknownInjectionPoint",
                 "UnsupportedFaultAtPoint", "IncompatibleResultSchema", "CampaignReuseError", "MissingOptionalDependency", "SimulationError"):
        assert issubclass(getattr(dbench, name), dbench.DependBenchError), name
    assert issubclass(dbench.InvalidArchitecture, ValueError) and issubclass(dbench.UnsupportedFaultAtPoint, TypeError)

    class Broken(Bias):
        def apply(self, value, ctx):
            raise RuntimeError("inside the fault")
    with pytest.raises(dbench.SimulationError, match="t = 20 s.*seed 9.*inside the fault") as e:
        dbench.simulate(None, dbench.Conditions(horizon_s=60.0), {"methane_sensor.reading_pct": FaultInjector(Broken(1.0), Deterministic(15.0), ConstantTime(10.0))}, seed=9)
    assert e.value.seed == 9 and isinstance(e.value.__cause__, RuntimeError)


# ------------------------------------------------------------------------------------------ API-04
def test_API04_pair_shares_exogenous_inputs_and_matching_is_recorded():
    nominal, faulty = dbench.simulate_pair(dbench.Architecture(), BIAS, HOUR, seed=7, record="all")
    for key in ("exogenous_scenario_id", "source_event_digest", "architecture_id", "conditions_digest", "seed"):
        assert nominal.provenance[key] == faulty.provenance[key], key
    assert nominal.provenance["pair"]["role"] == "nominal" and faulty.provenance["pair"]["varied"] == "fault configuration only"
    for name in ("sump.inflow_total_m3_s", "methane.emission_m3_s", "methane.concentration_pct"):
        assert np.array_equal(nominal.signal(name)[1], faulty.signal(name)[1])
    assert not np.array_equal(nominal.signal("controller.methane_input_pct")[1], faulty.signal("controller.methane_input_pct")[1]), \
        "what the controller receives differs"
    assert nominal.details["initial"] == faulty.details["initial"] and nominal.digest() == dbench.simulate(None, HOUR, seed=7, record="all").digest()
    # designs share the exogenous scenario of a seed; a different ventilation gives a different concentration
    other = dbench.simulate(dbench.Architecture(overrides={"ventilation.nominal_flow_m3_s": 1.8}), HOUR, seed=7, record="all")
    assert other.provenance["exogenous_scenario_id"] == nominal.provenance["exogenous_scenario_id"]
    assert np.array_equal(other.signal("methane.emission_m3_s")[1], nominal.signal("methane.emission_m3_s")[1])
    assert (other.signal("methane.concentration_pct")[1][600:] < nominal.signal("methane.concentration_pct")[1][600:]).all()
    assert dbench.simulate(None, HOUR, seed=8).provenance["exogenous_scenario_id"] != nominal.provenance["exogenous_scenario_id"]
    with pytest.raises(dbench.InvalidFaultConfiguration):
        dbench.simulate_pair(dbench.Architecture(), None, HOUR, seed=7)


def test_API04_workers_give_the_same_results_in_the_same_order():
    arch = dbench.Architecture(methane_interlock="local")
    faults = {"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1 / 600.0), MeanTimeToRepair(120.0), name="cap")}
    seeds = [11, 3, 7, 5, 2, 9, 4, 8]
    serial = dbench.simulate_many(arch, seeds, HOUR, faults, workers=1, record=["sump.level_m"])
    parallel = dbench.simulate_many(arch, seeds, HOUR, faults, workers=4, record=["sump.level_m"])
    assert [r.provenance["seed"] for r in parallel] == seeds
    assert [r.digest() for r in serial] == [r.digest() for r in parallel] and len({r.digest() for r in serial}) == len(seeds)
    assert all(np.array_equal(a.signal("sump.level_m")[1], b.signal("sump.level_m")[1]) for a, b in zip(serial, parallel))
    assert dbench.simulate_many(arch, [], HOUR) == []
    with pytest.raises(dbench.InvalidConditions):
        dbench.simulate_many(arch, [1], HOUR, workers=0)
    unpicklable = {"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(lambda t: 0.001), ConstantTime(10.0), name="cap")}
    assert len(dbench.simulate_many(arch, [1, 2], dbench.Conditions(horizon_s=120.0), unpicklable, workers=1)) == 2
    with pytest.raises(dbench.InvalidFaultConfiguration, match="workers=1"):
        dbench.simulate_many(arch, [1, 2], dbench.Conditions(horizon_s=120.0), unpicklable, workers=2)


def test_API04_a_failing_seed_is_named():
    class FailsAtSeedDependentTime(Bias):
        def apply(self, value, ctx):
            raise RuntimeError("boom")
    faults = {"methane_sensor.reading_pct": FaultInjector(FailsAtSeedDependentTime(1.0), Deterministic(15.0), ConstantTime(10.0))}
    with pytest.raises(dbench.SimulationError) as e:
        dbench.simulate_many(None, [4, 5], dbench.Conditions(horizon_s=60.0), faults)
    assert e.value.seed == 4


def test_API04_the_same_execution_in_fresh_processes_with_different_hash_seeds():
    code = "import dependbench as dbench; print(dbench.simulate(dbench.Architecture(methane_interlock='local'), dbench.Conditions(horizon_s=1800.0), seed=21, record='all').digest())"
    outs = {_fresh_python(code, h)
            for h in ("0", "7", "4242")}
    assert outs == {dbench.simulate(dbench.Architecture(methane_interlock="local"), dbench.Conditions(horizon_s=1800.0), seed=21, record="all").digest()}


def test_API04_run_identity_separates_everything_that_changes_the_execution():
    base = dbench.simulate(None, HOUR, seed=1)
    ids = {base.run_id,
           dbench.simulate(None, HOUR, seed=2).run_id,
           dbench.simulate(dbench.Architecture(pump="large"), HOUR, seed=1).run_id,
           dbench.simulate(None, HOUR.replace(scenario="high_methane"), seed=1).run_id,
           dbench.simulate(None, HOUR, BIAS, seed=1).run_id,
           dbench.simulate(None, HOUR, BIAS, seed=1, fault_seed=3).run_id,
           dbench.simulate(None, HOUR.replace(physics_dt_s=0.5), seed=1).run_id}
    assert len(ids) == 7 and dbench.simulate(None, HOUR, seed=1, record="all").run_id == base.run_id


# ------------------------------------------------------------------------------------------ SCI-02
def test_SCI02_the_package_imports_nothing_optional_and_evaluates_nothing():
    code = ("import sys, dependbench as dbench\n"
            "r = dbench.simulate(conditions=dbench.Conditions(horizon_s=300.0), seed=1, record='all')\n"
            "bad = [m for m in sys.modules if m.split('.')[0] in ('gymnasium', 'gym', 'torch', 'networkx', 'matplotlib', 'PySide6', 'pandas', 'ipywidgets', 'scipy')"
            " or m.startswith('dependbench.adapters')]\n"
            "print(bad)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.stdout.strip() == "[]", out.stdout + out.stderr
    r = dbench.simulate(conditions=dbench.Conditions(horizon_s=300.0), seed=1)
    text = json.dumps({"metrics": dict(r.metrics), "provenance": dict(r.provenance), "details": dict(r.details)}).lower()
    for word in ("reward", "qualif", "requirement", "p1", "p2", "objective", "verdict", "satisf"):
        assert f'"{word}' not in text, word
    assert not hasattr(r, "reward") and not hasattr(r, "properties") and not hasattr(r, "qualified")
    import dependbench
    doc = " ".join(dependbench.__doc__.split())
    assert "does not establish certification, regulatory compliance, or universal dependability guarantees" in doc
    assert "prescribes no requirement, no objective and no verdict" in doc


def test_removed_research_infrastructure_is_gone_from_the_package():
    """No requirement monitors, study code, reward, legacy model or earlier interfaces remain."""
    import importlib
    import pkgutil
    from pathlib import Path
    import dependbench
    modules = sorted(m.name for m in pkgutil.walk_packages(dependbench.__path__, "dependbench.") if m.name != "dependbench.adapters.gym")
    assert modules == ["dependbench.adapters", "dependbench.adapters.common_faults", "dependbench.adapters.dse", "dependbench.adapters.simulink",
                       "dependbench.api", "dependbench.architecture",
                       "dependbench.build", "dependbench.compare", "dependbench.components", "dependbench.components.cyber",
                       "dependbench.components.plant", "dependbench.conditions", "dependbench.control", "dependbench.core", "dependbench.core.message",
                       "dependbench.core.scheduler", "dependbench.core.simulation", "dependbench.errors", "dependbench.export", "dependbench.faults",
                       "dependbench.names", "dependbench.profiles", "dependbench.recording", "dependbench.result", "dependbench.sweep", "dependbench.version",
                       "dependbench.viz", "dependbench.viz._style", "dependbench.viz.notebook", "dependbench.viz.plots", "dependbench.viz.schematic"]
    for name in ("dependbench.requirements", "dependbench.studies", "dependbench.seams", "dependbench.station", "dependbench.compat", "dependbench.viewer",
                 "dependbench.viewer_app", "dependbench.properties"):
        with pytest.raises(ModuleNotFoundError):
            importlib.import_module(name)
    for name in ("StationConfig", "run_station", "LEGACY_PROFILE", "evaluate", "qualify", "reward"):
        assert not hasattr(dependbench, name), name
    assert not hasattr(dbench.Architecture, "legacy")
    with pytest.raises(dbench.InvalidConditions, match="unknown model profile"):
        dbench.Conditions(profile="legacy_2026")
    for path in Path(dependbench.__file__).parent.rglob("*.py"):
        source = path.read_text().lower()
        for word in ("legacy", "seams", "qualif", "stationconfig", "run_station", "deprecat", "p1", "hyperstl"):
            assert word not in source, f"{word!r} still appears in {path.name}"
    import subprocess, sys
    code = ("import sys, dependbench\n"
            "print(sorted(m for m in sys.modules if m.split('.')[0] in ('networkx', 'pandas', 'matplotlib', 'ipywidgets', 'gymnasium')))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.stdout.strip() == "[]", "importing dependbench imports no optional package (NetworkX and pandas only inside to_networkx / to_frame)"
