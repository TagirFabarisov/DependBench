"""Research-facing workflows added in version 0.4.0: one component vocabulary, plain-data fault descriptions,
the enriched structure graph, alignment and export, comparison of two executions, sweeps, and a controller
supplied by the user. Nothing here evaluates an execution against a requirement."""
import json
import pickle

import numpy as np
import pytest
from fiblock import Bias, Campaign, ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench
from dependbench.adapters.dse import DesignEncoding

ARCH = dbench.Architecture(methane_interlock="local", methane_stale_policy="hold_last")
GASSY = dbench.Conditions(scenario="high_methane")
LOSS = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(2400.0), ConstantTime(600.0), name="loss")}


@pytest.fixture(scope="module")
def pair():
    return dbench.simulate_pair(ARCH, LOSS, GASSY, seed=23, record="all")


# ------------------------------------------------------------------------------- one vocabulary
def test_every_signal_event_point_and_reached_component_maps_to_a_node_of_the_graph(pair):
    nominal, faulty = pair
    g = dbench.graph(ARCH)
    nodes = {n["id"] for n in g["nodes"]}
    assert {info.source for info in faulty.registry.values()} <= nodes
    assert {e.node for e in faulty.events()} <= nodes, "every event belongs to a node of the structure graph"
    assert {dbench.node_of(e.component) for e in faulty.events()} == {e.node for e in faulty.events()}
    for arch in (ARCH, dbench.Architecture(comm_topology="shared"), dbench.Architecture(comm_topology="shared", methane_interlock="local")):
        built = {n["id"] for n in dbench.graph(arch)["nodes"]}
        active = [p for p in dbench.injection_points(arch) if p.active_in_architecture]
        assert all(p.source in built and p.destination in built for p in active), "a point lies between components that were built"
    shared = {p.id: p for p in dbench.injection_points(dbench.Architecture(comm_topology="shared"))}
    assert shared["methane_sensor.reading_pct"].destination == "sensor_link" and shared["controller.water_input_m"].source == "sensor_link"
    assert set(faulty.faults.affected_nodes("loss")) <= nodes and dbench.node_of("controller") == "supervisory_controller"
    assert dbench.node_of("supervisory_controller") == "supervisory_controller" and g["component_nodes"] == dbench.COMPONENT_NODES
    by_node = faulty.events(node="supervisory_controller")
    assert by_node and by_node == faulty.events(component="controller")
    assert faulty.events(node="pump_motor") == faulty.events(component="pump")


# -------------------------------------------------------------------- plain-data fault descriptions
def test_a_stored_fault_description_runs_again_through_every_execution_function(pair):
    nominal, faulty = pair
    spec = json.loads(json.dumps(faulty.faults.campaign_spec))          # as it would come back from a file
    again = dbench.simulate(ARCH, GASSY, spec, seed=23, record="all")
    assert again.digest == faulty.digest and again.run_id == faulty.run_id
    n2, f2 = dbench.simulate_pair(ARCH, spec, GASSY, seed=23, record="all")
    assert f2.digest == faulty.digest and n2.digest == nominal.digest
    many = dbench.simulate_many(ARCH, [23], GASSY, spec, record="all")
    assert many[0].digest == faulty.digest
    own = Campaign(LOSS, seed=5).spec()                                 # a description written with FIBlock directly
    assert dbench.simulate(ARCH, GASSY, own, seed=23).faults.names() == ["loss"]
    with pytest.raises(dbench.InvalidFaultConfiguration, match="could not be rebuilt"):
        dbench.simulate(ARCH, GASSY, {"fiblock": "0.3.0", "points": {"methane_link.message": [{"kind": "NoSuchThing"}]}}, seed=1)


def test_the_digest_can_be_read_or_called(pair):
    nominal, faulty = pair
    assert nominal.digest == nominal.digest() and isinstance(nominal.digest, str) and nominal.digest != faulty.digest
    assert pickle.loads(pickle.dumps(nominal)).digest == nominal.digest


# ------------------------------------------------------------------------------- structure graph
def test_graph_nodes_carry_parameters_decisions_signals_and_points_and_edges_carry_signals():
    for arch in (dbench.Architecture(), ARCH, dbench.Architecture(comm_topology="shared", methane_interlock="local")):
        g = dbench.graph(arch)
        assert g["schema"] == "dependbench-graph-2" and json.loads(json.dumps(g)) == g
        registry = dbench.signal_registry(arch)
        nodes = {n["id"]: n for n in g["nodes"]}
        assert sorted(s for n in nodes.values() for s in n["signals"]) == sorted(registry), "each signal is listed under exactly one node"
        assert all(s in registry for e in g["edges"] for s in e["signals"])
        active = {p.id for p in dbench.injection_points(arch) if p.active_in_architecture}
        assert {p for n in nodes.values() for p in n["injection_points"]} == active
        assert {p for e in g["edges"] for p in e["fault_point_ids"]} <= active
        attached = {k for n in nodes.values() for k in n["parameters"]}
        built = dbench.simulate(arch, dbench.Conditions(horizon_s=60.0), seed=1)
        component_values = {k for k in built.architecture["components"] if not k.startswith("architecture.")}
        assert component_values <= attached | {"interlock_sensor.noise_std_pct", "interlock_sensor.period_s", "interlock.response_delay_s"}
        decisions = {k for n in nodes.values() for k in n["decisions"]}
        assert {"pump", "link", "water_high_m", "methane_stale_policy", "command_timeout_s"} <= decisions
    ctrl = {n["id"]: n for n in dbench.graph(ARCH)["nodes"]}["supervisory_controller"]
    assert ctrl["component"] == "controller" and ctrl["decisions"]["methane_inhibit_pct"] == 0.8 and ctrl["parameters"]["controller.period_s"] == 5.0
    assert "controller.state" in ctrl["signals"] and "controller.command" in ctrl["injection_points"]
    bigger = dbench.graph(dbench.Architecture(), conditions={"overrides": {"station.volume_m3": 400.0}})
    assert {n["id"]: n for n in bigger["nodes"]}["methane_zone"]["parameters"]["station.volume_m3"] == 400.0
    nx = pytest.importorskip("networkx")
    G = dbench.to_networkx(dbench.graph(ARCH))
    assert G.number_of_nodes() == 15 and G.number_of_edges() == 16 and "pump_motor" in nx.descendants(G, "methane_link")
    assert G.nodes["sump"]["kind"] == "physical" and "sump.level_m" in G.nodes["sump"]["signals"]


# --------------------------------------------------------------------------- alignment and export
def test_alignment_keeps_missing_new_and_stale_apart(pair, tmp_path):
    nominal, faulty = pair
    grid = dbench.step_grid(faulty)
    assert grid[0] == 1.0 and grid[-1] == 7200.0 and len(grid) == 7200
    a = dbench.align_signal(faulty, "controller.methane_input_pct")
    t, v = faulty.signal("controller.methane_input_pct")
    assert not a["has_value"][0] and np.isnan(a["value"][0]), "nothing delivered yet is a missing observation, not a zero"
    first = int(np.searchsorted(grid, t[0]))
    assert a["has_value"][first] and a["new"][first] and a["value"][first] == v[0]
    assert a["new"].sum() == len(t), "each delivered sample is new exactly once"
    during = (grid > 2420) & (grid < 2990)
    assert not a["new"][during].any() and np.all(np.diff(a["age_s"][during]) == 1.0), "while messages are lost the held value only ages"
    i = int(np.searchsorted(grid, 2600.0))
    assert a["value"][i] == v[np.searchsorted(t, 2600.0, side="right") - 1] and a["age_s"][i] == 2600.0 - t[np.searchsorted(t, 2600.0, side="right") - 1]
    level = dbench.align_signal(faulty, "sump.level_m")
    assert np.array_equal(level["value"], faulty.signal("sump.level_m")[1]) and level["new"].all() and not level["age_s"].any()
    coarse = dbench.aligned(faulty, ["sump.level_m", "pump.energized"], grid=np.arange(60.0, 7201.0, 60.0))
    assert len(coarse["time_s"]) == 120 and coarse["sump.level_m"][0] == faulty.signal("sump.level_m")[1][59]
    assert coarse["pump.energized"].dtype.kind == "f" and set(np.unique(coarse["pump.energized"])) <= {0.0, 1.0}
    state = dbench.align_signal(faulty, "controller.state", states={"Stopped": 0, "Ready": 1, "Running": 2, "WaterLowStopped": 3, "MethaneHighStopped": 4})
    assert set(np.unique(state["value"][state["has_value"]])) <= {0.0, 1.0, 2.0, 3.0, 4.0}
    default = dbench.align_signal(faulty, "controller.state")
    assert default["codes"] == {"Stopped": 0.0, "Ready": 1.0, "Running": 2.0, "WaterLowStopped": 3.0, "MethaneHighStopped": 4.0}, \
        "text states get the same numbers in every execution"
    with pytest.raises(dbench.InvalidConditions, match="gives no number"):
        dbench.align_signal(faulty, "controller.state", states={"Ready": 1})
    text = dbench.align_signal(faulty, "controller.state", numeric=False)
    assert text["value"][0] == "" and "Running" in set(text["value"])
    cols = dbench.aligned(faulty, status=True)
    assert "controller.water_input_m.age_s" in cols and "sump.level_m.age_s" not in cols and all(len(c) == 7200 for c in cols.values())
    with pytest.raises(dbench.SignalNotRecorded):
        dbench.aligned(dbench.simulate(seed=1), ["sump.level_m"])
    with pytest.raises(dbench.InvalidConditions, match="increasing"):
        dbench.align_signal(faulty, "sump.level_m", grid=[3.0, 2.0])
    rows = dbench.metrics_table([nominal, faulty], labels=[{"what": "nominal"}, {"what": "faulty"}])
    assert rows[1]["what"] == "faulty" and rows[1]["faults"] == "loss@methane_link.message" and rows[0]["role"] == "nominal"
    assert rows[0]["architecture.pump"] == "standard" and rows[0]["water_removed_m3"] == nominal.metrics["water_removed_m3"]
    ft = dbench.fault_table([nominal, faulty])
    assert len(ft) == 1 and ft[0]["activated_s"] == 2400.0 and ft[0]["effective"] and ft[0]["modified_count"] == 60
    ev = dbench.events_table(faulty, fault="loss")
    assert len(ev) == 60 and ev[0]["node"] == "methane_link" and ev[0]["kind"] == "dropped"
    path = dbench.write_csv(rows, tmp_path / "runs.csv")
    lines = path.read_text().splitlines()
    assert lines[0].startswith("what,run_id,seed") and len(lines) == 3
    dbench.write_csv(coarse, tmp_path / "signals.csv")
    assert (tmp_path / "signals.csv").read_text().splitlines()[0] == "time_s,sump.level_m,pump.energized"
    pd = pytest.importorskip("pandas")
    frame = dbench.to_frame(cols, index="time_s")
    assert frame.shape[0] == 7200 and frame.index.name == "time_s" and isinstance(dbench.to_frame(rows), pd.DataFrame)


# ---------------------------------------------------------------------------------------- comparison
def test_comparison_keeps_activation_modification_divergence_and_structure_apart(pair):
    nominal, faulty = pair
    c = dbench.compare(nominal, faulty)
    assert c.matched == {"architecture": True, "conditions": True, "seed": True, "environment": True, "controller": True}
    f = c.faults["loss"]
    assert f["intervals"] == [[2400.0, 3000.0]] and f["first_modified_s"] == 2400.0 and f["modified_count"] == 60          # 1 and 2
    assert f["source_node"] == "methane_link" and f["destination_node"] == "supervisory_controller"
    assert f["tag_reached_nodes"] == {"methane_link": 2400.0}, "the tag of a lost message stops where the message was lost"
    d = {s.name: s for s in c.diverging()}                                                                                 # 3
    assert all(s.first_time_s >= 2400.0 for s in d.values()), "no difference before the fault was active"
    assert len(d["controller.methane_input_pct"].missing_in_b) == 60 and not d["controller.methane_input_pct"].additional_in_b
    assert d["controller.methane_age_s"].first_time_s == 2405.0 and d["controller.methane_stale"].first_time_s == 2415.0
    assert d["sump.level_m"].first_time_s > d["controller.command"].first_time_s > d["controller.methane_stale"].first_time_s
    assert d["sump.level_m"].max_abs_difference > 0.1 and d["pump.energized"].max_abs_difference is None
    assert "methane.concentration_pct" in c.identical() and "methane_sensor.reading_pct" in c.identical()
    assert "interlock.gate_open" in c.identical(), "what the comparison shows as unchanged is listed as such"
    order = list(c.by_node())
    assert order[0] == "supervisory_controller" and order.index("pump_motor") < order.index("water_sensor")
    s = c.structure("loss")                                                                                                # 4
    rows = {r["node"]: r for r in s["nodes"]}
    assert s["start_node"] == "methane_link" and rows["methane_link"]["connections_from_point"] == 0
    assert rows["supervisory_controller"]["connections_from_point"] == 1 and rows["sump"]["connections_from_point"] == 5
    assert rows["command_link"]["reachable"] and rows["command_link"]["divergence_first_time_s"] is None, "reachable is not the same as observed to differ"
    assert not rows["methane_interlock_gate"]["reachable"] and "neither is a proof of cause" in s["note"]
    kinds = [i["kind"] for i in c.timeline()]
    assert kinds[0] == "activation" and kinds[1] == "modification" and "divergence" in kinds and "deactivation" in kinds
    assert c.metrics["water_removed_m3"]["difference"] == pytest.approx(faulty.metrics["water_removed_m3"] - nominal.metrics["water_removed_m3"])
    json.dumps(c.to_dict())
    assert not dbench.compare(nominal, nominal).diverging() and not dbench.compare(faulty, faulty).diverging()


def test_comparison_tolerances_event_semantics_and_what_cannot_be_compared(pair):
    nominal, faulty = pair
    loose = dbench.compare(nominal, faulty, abs_tol=10.0)
    assert not loose.signals["sump.level_m"].differs and loose.signals["pump.energized"].differs, "a tolerance applies to numbers only"
    one = dbench.compare(nominal, faulty, tolerances={"sump.level_m": (10.0, 0.0)})
    assert not one.signals["sump.level_m"].differs and one.signals["water_sensor.reading_m"].differs
    only = dbench.compare(nominal, faulty, signals=["sump.level_m", "no.such.signal"])
    assert list(only.signals) == ["sump.level_m"] and "no.such.signal" in only.not_compared
    bias = {"methane_sensor.reading_pct": FaultInjector(Bias(0.0), Deterministic(600.0), ConstantTime(300.0), name="zero")}
    n, f = dbench.simulate_pair(ARCH, bias, seed=3, record="all")
    c = dbench.compare(n, f)
    assert c.faults["zero"]["activated"] and c.faults["zero"]["modified_count"] == 0 and not c.diverging(), \
        "active without modifying anything, and nothing differs"
    late = {"methane_sensor.reading_pct": FaultInjector(Bias(0.3), Deterministic(600.0), ConstantTime(300.0), name="bias")}
    n, f = dbench.simulate_pair(dbench.Architecture(), late, seed=3, record="all")
    c = dbench.compare(n, f)
    reading = c.signals["methane_sensor.reading_pct"]
    assert reading.changed_samples and not reading.missing_in_b and not reading.additional_in_b, "same instants, different values"
    assert reading.first_time_s == 600.0 and reading.max_abs_difference == pytest.approx(0.3)
    minimal = dbench.simulate_pair(ARCH, LOSS, GASSY, seed=23)
    c = dbench.compare(*minimal)
    assert not c.signals and all("not recorded" in why for why in c.not_compared.values()) and c.metrics["messages_dropped"]["difference"] == 60
    other = dbench.compare(nominal, dbench.simulate(dbench.Architecture(), GASSY, seed=23, record="all"))
    assert not other.matched["architecture"] and other.matched["environment"]
    assert "interlock.gate_open" in other.not_compared
    with pytest.raises(dbench.InvalidConditions, match="different horizons"):
        dbench.compare(nominal, dbench.simulate(seed=1, conditions=dbench.Conditions(horizon_s=600.0), record="all"))
    with pytest.raises(dbench.InvalidConditions, match="no configured fault"):
        dbench.compare(nominal, nominal).structure()


# -------------------------------------------------------------------------------------------- sweeps
class _Rule:
    """A controller defined by the test (module level, so that it can be sent to worker processes)."""
    name = "test rule"

    def reset(self, context):
        self.limit = context.parameters["methane_inhibit_pct"]
        self.seen = 0
        self.state = "Idle"
        self.draw = float(context.rng.random())

    def on_reading(self, kind, value, sampled_s, received_s):
        self.seen += 1

    def decide(self, obs):
        if obs.water_level_m is None or obs.methane_pct is None:
            return None
        on = obs.water_level_m > 2.0 and obs.methane_pct < self.limit and not obs.methane_expired
        self.state = "Pumping" if on else "Idle"
        return on


def test_sweep_over_architectures_conditions_faults_and_seeds(tmp_path):
    grid = dbench.architecture_grid(pump=["standard", "large"], methane_stale_policy=["hold_last", "fail_safe_on_timeout"])
    assert list(grid)[0] == "pump=standard, methane_stale_policy=hold_last" and len(grid) == 4
    assert len(dbench.architecture_grid(water_low_m=[1.0, 3.0])) == 1, "a combination violating a constraint is left out"
    with pytest.raises(dbench.InvalidArchitecture):
        dbench.architecture_grid(skip_invalid=False, water_low_m=[3.0])
    short = {"nominal": {"horizon_s": 3600.0}, "gassy": {"scenario": "high_methane", "horizon_s": 3600.0}}
    sweep = dbench.run_sweep(grid, short, {"none": None, "loss": LOSS}, seeds=[1, 2], pairs=True)
    assert len(sweep) == 4 * 2 * 2 + 4 * 2 * 2 * 2 == 48 and not sweep.failed()
    rows = sweep.table()
    assert {r["pair_role"] for r in rows} == {None, "nominal", "faulty"} and rows[0]["architecture_label"] in grid
    assert all(r["status"] == "done" and "water_removed_m3" in r and "architecture.pump" in r for r in rows)
    pairs = sweep.pairs()
    assert len(pairs) == 16 and all(n.provenance["exogenous_scenario_id"] == f.provenance["exogenous_scenario_id"] for n, f in pairs)
    assert all(not len(n.faults) and f.faults.names() == ["loss"] for n, f in pairs)
    i = sweep.select(architecture="pump=large, methane_stale_policy=hold_last", conditions="gassy", faults="loss", seed=2, role="faulty")
    assert len(i) == 1 and sweep.result(i[0]).architecture["choices"]["pump"] == "large"
    same = dbench.run_sweep(grid, short, {"none": None, "loss": LOSS}, seeds=[1, 2], pairs=True, workers=4)
    assert [r.digest for r in same.results] == [r.digest for r in sweep.results], "the results do not depend on the number of processes"
    direct = dbench.simulate_pair(grid["pump=large, methane_stale_policy=hold_last"], LOSS, short["gassy"], seed=2)[1]
    assert sweep.result(i[0]).digest == direct.digest, "a sweep runs the ordinary executions"
    listed = dbench.run_sweep([dbench.Architecture(), {"pump": "large"}], dbench.Conditions(horizon_s=600.0), seeds=range(3))
    assert len(listed) == 6 and {c.architecture for c in listed.cases} == {"a0", "a1"} and {c.faults for c in listed.cases} == {"none"}
    stored = dbench.run_sweep(grid, {"short": {"horizon_s": 1200.0}}, {"loss": LOSS}, seeds=[1], pairs=True, out=tmp_path / "s", workers=2)
    assert stored.settings["executed_now"] == 8 and (tmp_path / "s" / "index.jsonl").exists() and (tmp_path / "s" / "sweep.json").exists()
    more = dbench.run_sweep(grid, {"short": {"horizon_s": 1200.0}}, {"loss": LOSS}, seeds=[1, 2], pairs=True, out=tmp_path / "s")
    assert more.settings["executed_now"] == 8 and more.settings["reused_from_disk"] == 8, "an interrupted or extended sweep runs only what is missing"
    assert more.result(0).digest == stored.result(0).digest and len(more.pairs()) == 8 and len(more.table()) == 16
    small = dbench.run_sweep(grid, {"short": {"horizon_s": 600.0}}, seeds=[1], keep="summaries")
    assert len(small.table()) == 4
    with pytest.raises(dbench.DependBenchError, match="only summaries"):
        small.result(0)
    custom = dbench.run_sweep(None, {"short": {"horizon_s": 1800.0}}, seeds=[1, 2], controller=_Rule, workers=2)
    assert {r["controller"] for r in custom.table()} == {"test rule"}
    with pytest.raises(dbench.UnknownInjectionPoint):
        dbench.run_sweep(faults={"bad": {"no.such.point": LOSS["methane_link.message"]}})
    done = []
    dbench.run_sweep(seeds=[1, 2, 3], conditions={"h": {"horizon_s": 300.0}}, progress=lambda k, n: done.append((k, n)))
    assert done == [(1, 3), (2, 3), (3, 3)]


# ----------------------------------------------------------------------------- a controller of one's own
def test_a_user_supplied_controller_replaces_only_the_decision():
    default = dbench.simulate(ARCH, GASSY, seed=23, record="all")
    logic = _Rule()
    custom = dbench.simulate(ARCH, GASSY, seed=23, record="all", controller=logic)
    assert custom.provenance["controller"] == {"logic": "user-supplied", "name": "test rule", "description": None}
    assert default.provenance["controller"] == {"logic": "built-in"} and custom.details["controller"]["logic"] == "test rule"
    assert custom.run_id != default.run_id and dbench.simulate(seed=1, controller=None).run_id == dbench.simulate(seed=1).run_id
    assert custom.provenance["exogenous_scenario_id"] == default.provenance["exogenous_scenario_id"]
    for name in ("methane.emission_m3_s", "sump.inflow_total_m3_s", "methane_sensor.reading_pct", "interlock_sensor.reading_pct"):
        assert np.array_equal(custom.signal(name)[1], default.signal(name)[1]), f"{name}: environment and sensing are untouched"
    assert np.array_equal(custom.signal("controller.methane_age_s")[0], default.signal("controller.methane_age_s")[0]), \
        "decisions are taken at the same instants"
    assert set(custom.signal("controller.state")[1].tolist()) == {"Idle", "Pumping"} and logic.seen > 1000
    assert custom.details["controller"]["decisions"] == default.details["controller"]["decisions"] == 1440
    assert len(custom.signal("controller.methane_age_s")[0]) == 1440, "ages and expiry are still recorded"
    assert dbench.simulate(ARCH, GASSY, seed=23, record="all", controller=_Rule).digest == custom.digest, "a class is instantiated per execution"
    assert dbench.simulate(ARCH, GASSY, seed=23, record="all", controller=logic).digest == custom.digest, "reset() starts each execution afresh"
    assert 0.0 <= logic.draw < 1.0, "the controller has a reproducible random stream of its own"
    stuck_on = {"controller.command": FaultInjector(Bias(0.0), Deterministic(100.0), ConstantTime(50.0), name="x")}
    with pytest.raises(dbench.UnsupportedFaultAtPoint):
        dbench.simulate(controller=_Rule, faults=stuck_on, seed=1)                      # the command point keeps its type checks
    lost = {"controller.command": FaultInjector(PacketLoss(1.0), Deterministic(1800.0), ConstantTime(900.0), name="silence")}
    n, f = dbench.simulate_pair(ARCH, lost, GASSY, seed=23, record="all", controller=_Rule)
    assert f.faults.activation("silence").modified_count > 0 and dbench.compare(n, f).matched["controller"]
    assert f.provenance["pair"]["role"] == "faulty" and f.events(kind="command_not_sent"), "the command's injection point acts on the user's decisions too"
    interlock_only = dbench.simulate(ARCH, GASSY, seed=23, record="all", controller=type("AlwaysOn", (), {"decide": lambda self, obs: True}))
    assert interlock_only.metrics["motor_energized_above_1pct_s"] == 0.0 and interlock_only.details["interlock"]["inhibit_steps"] > 0, \
        "the independent interlock stays in force whatever the controller decides"
    silent = dbench.simulate(seed=1, controller=type("Silent", (), {"decide": lambda self, obs: None}), record="all")
    assert silent.metrics["messages_sent"] < dbench.simulate(seed=1).metrics["messages_sent"] and silent.metrics["motor_energized_s"] == 0.0
    assert len(silent.events(kind="no_command")) == 1440
    with pytest.raises(dbench.InvalidControllerLogic, match="decide"):
        dbench.simulate(controller=object())
    with pytest.raises(dbench.InvalidControllerLogic, match="must return"):
        dbench.simulate(controller=type("Bad", (), {"decide": lambda self, obs: "on"}), conditions=dbench.Conditions(horizon_s=600.0))
    with pytest.raises(dbench.InvalidControllerLogic, match="worker processes"):
        dbench.simulate_many(seeds=[1, 2], workers=2, controller=type("Local", (), {"decide": lambda self, obs: True})())
    many = dbench.simulate_many(ARCH, [1, 2, 3], GASSY, workers=2, controller=_Rule)
    assert [r.digest for r in many] == [r.digest for r in dbench.simulate_many(ARCH, [1, 2, 3], GASSY, controller=_Rule)]


def test_the_observation_is_what_the_controller_has_received_not_the_plant():
    seen = []

    class Watch:
        def decide(self, obs):
            seen.append(obs)
            return False

    r = dbench.simulate(dbench.Architecture(), dbench.Conditions(horizon_s=600.0), seed=4, record="all", controller=Watch())
    first = seen[0]
    assert first.time_s == 5.0 and first.water_level_m is None and first.methane_pct is None and np.isnan(first.methane_age_s)
    assert first.decision == 1 and first.last_command is None and seen[1].last_command is False
    later = seen[-1]
    t, v = r.signal("controller.methane_input_pct")
    assert later.methane_pct == v[-1] and later.methane_received_s == t[-1] and later.methane_sampled_s == t[-1] - 0.5
    assert later.methane_age_s == later.time_s - later.methane_sampled_s and not later.methane_expired
    true_t, true_c = r.signal("methane.concentration_pct")
    assert later.methane_pct != true_c[-1], "a reading with its noise and delay, never the true value"
    assert [o.time_s for o in seen] == list(np.arange(5.0, 601.0, 5.0))


# ------------------------------------------------------------------------------ design-space encoding
def test_design_encoding_declares_decodes_encodes_and_checks_before_running():
    enc = DesignEncoding()
    assert len(enc) == 16 and enc.names[0] == "comm_topology" and enc.constraints
    kinds = {v["name"]: v for v in enc.variables}
    assert kinds["pump"]["options"] == ["standard", "large"] and kinds["water_high_m"]["low"] == 1.5 and kinds["water_high_m"]["unit"] == "m"
    assert "ventilation" not in kinds, "a decision with one option is not a variable"
    rng = np.random.default_rng(0)
    for _ in range(50):
        d = enc.sample(rng)
        assert enc.is_valid(d) and dbench.Architecture.from_dict(d)
        back = enc.decode(enc.encode(d))
        assert all(back[k] == d[k] if isinstance(d[k], str) else back[k] == pytest.approx(d[k]) for k in d)
    assert enc.decode([0.0] * 16)["pump"] == "standard" and enc.decode([1.0] * 16)["pump"] == "large" and enc.decode([2.0] * 16)["water_high_m"] == 2.6
    bad = dict(enc.decode([0.5] * 16), water_low_m=1.4, water_high_m=1.5, methane_release_pct=0.75, methane_inhibit_pct=0.6)
    assert enc.violations(bad) and "methane_release_pct" in enc.violations(bad)[0] and not enc.is_valid(bad)
    pinned = DesignEncoding(fixed={"methane_interlock": "local"}, ranges={"methane_timeout_s": (10.0, 60.0)})
    assert "methane_interlock" not in pinned.names and "methane_timeout_s" in pinned.names
    assert pinned.decode([0.5] * len(pinned))["methane_interlock"] == "local"
    assert enc.encode(dbench.Architecture()) == enc.encode(dbench.Architecture().choices())
    assert not enc.applicable("interlock_inhibit_pct", {"methane_interlock": "none"}) and enc.applicable("interlock_inhibit_pct", {"methane_interlock": "local"})
    assert enc.applicable("pump", {}) and not enc.applicable("interlock_sensor", {})
    with pytest.raises(dbench.InvalidArchitecture):
        enc.decode([0.5])


# ------------------------------------------------ faults that were given the same event or effect object
def test_two_faults_given_the_same_event_and_effect_objects_both_act():
    """A shared ``dict(event=..., effect=...)`` used to silence the second injector: the event object had already fired."""
    window = dict(event=Deterministic(600.0), effect=ConstantTime(300.0))
    shared = {"methane_sensor.reading_pct": FaultInjector(Bias(0.2), name="a", **window),
              "water_sensor.reading_m": FaultInjector(Bias(0.2), name="b", **window)}
    separate = {"methane_sensor.reading_pct": FaultInjector(Bias(0.2), Deterministic(600.0), ConstantTime(300.0), name="a"),
                "water_sensor.reading_m": FaultInjector(Bias(0.2), Deterministic(600.0), ConstantTime(300.0), name="b")}
    cond = dbench.Conditions(horizon_s=1800.0)
    # FIBlock-Python 0.3.0 keeps the one object in both injectors; later versions give each injector its own copy
    were_shared = shared["methane_sensor.reading_pct"].event is shared["water_sensor.reading_m"].event
    r, expected = dbench.simulate(None, cond, shared, seed=3, record="all"), dbench.simulate(None, cond, separate, seed=3, record="all")
    assert [(a.name, a.intervals, a.modified_count) for a in r.faults.activations] == [("a", ((600.0, 900.0),), 30), ("b", ((600.0, 900.0),), 30)]
    assert r.digest == expected.digest, "sharing the objects gives the same execution as writing them out twice"
    assert (shared["methane_sensor.reading_pct"].event is shared["water_sensor.reading_m"].event) == were_shared, "the caller's objects are left as they were"
    again = dbench.simulate(None, cond, shared, seed=3, record="all")
    assert again.digest == r.digest, "and the configuration can be used again"
    one_fault = Bias(0.1)
    same_type = {"methane_sensor.reading_pct": FaultInjector(one_fault, Deterministic(100.0), ConstantTime(100.0), name="a"),
                 "interlock_sensor.reading_pct": FaultInjector(one_fault, Deterministic(300.0), ConstantTime(100.0), name="b")}
    r = dbench.simulate(ARCH, cond, same_type, seed=3)
    assert all(a.activated and a.observed_effect for a in r.faults.activations)
    n, f = dbench.simulate_pair(None, shared, cond, seed=3)
    assert all(a.activated for a in f.faults.activations) and not len(n.faults)
    sweep = dbench.run_sweep(None, {"c": cond}, {"both": shared}, seeds=[3, 4], workers=2)
    assert all(row["faults_activated"] == 2 for row in sweep.table())


# --------------------------------------------------- quantities of one's own, computed where each execution runs
def _my_quantities(result):
    """Defined by this test (module level, so that worker processes can import it): two quantities read from signals."""
    t, level = result.signal("sump.level_m")
    t, energized = result.signal("pump.energized")
    return {"my_mean_level_m": float(level.mean()), "my_longest_run_s": float(_longest(energized))}


def _longest(flags):
    best = run = 0
    for x in flags:
        run = run + 1 if x else 0
        best = max(best, run)
    return best


def _my_pair_quantity(nominal, faulty):
    c = dbench.compare(nominal, faulty, signals=["sump.level_m"])
    s = c.signals["sump.level_m"]
    return {"my_first_level_difference_s": s.first_time_s, "my_largest_level_difference_m": s.max_abs_difference}


def test_sweep_applies_the_users_functions_to_every_execution_and_pair_in_the_worker_processes(tmp_path):
    cond = {"short": {"scenario": "high_methane", "horizon_s": 3600.0}}
    loss = {"loss": {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(1200.0), ConstantTime(600.0), name="loss")}}
    signals = ["sump.level_m", "pump.energized"]
    grid = dbench.architecture_grid(methane_stale_policy=["fail_safe_on_timeout", "hold_last"])
    serial = dbench.run_sweep(grid, cond, loss, seeds=[1, 2], pairs=True, record=signals, compute=_my_quantities, compute_pair=_my_pair_quantity)
    rows = serial.table()
    assert all("my_mean_level_m" in r and "my_longest_run_s" in r for r in rows) and len(rows) == 8
    assert all(("my_first_level_difference_s" in r) == (r["pair_role"] == "faulty") for r in rows), "pair quantities belong to the faulty row"
    direct = _my_quantities(serial.result(0))
    assert rows[0]["my_mean_level_m"] == direct["my_mean_level_m"] and len({r["my_mean_level_m"] for r in rows}) > 1
    parallel = dbench.run_sweep(grid, cond, loss, seeds=[1, 2], pairs=True, record=signals, compute=_my_quantities, compute_pair=_my_pair_quantity,
                            workers=4, keep="summaries")
    assert [{k: v for k, v in r.items()} for r in parallel.table()] == rows, "the same values whether computed in this process or in workers"
    assert parallel.settings["compute"] == "_my_quantities" and parallel.settings["compute_pair"] == "_my_pair_quantity"
    stored = dbench.run_sweep(grid, cond, loss, seeds=[1], pairs=True, record=signals, compute=_my_quantities, out=tmp_path / "s", workers=2)
    again = dbench.run_sweep(grid, cond, loss, seeds=[1], pairs=True, record=signals, compute=_my_quantities, out=tmp_path / "s")
    assert again.settings["reused_from_disk"] == 4 and [r["my_mean_level_m"] for r in again.table()] == [r["my_mean_level_m"] for r in stored.table()]
    with pytest.raises(dbench.SimulationError, match="SignalNotRecorded"):
        dbench.run_sweep(grid, cond, seeds=[1], compute=_my_quantities)                  # the signals the function needs were not recorded
    failed = dbench.run_sweep(grid, cond, seeds=[1], compute=_my_quantities, on_error="record")
    assert len(failed.failed()) == 2 and "SignalNotRecorded" in failed.failed()[0].error
    with pytest.raises(dbench.SimulationError, match="must return a mapping"):
        dbench.run_sweep(None, cond, seeds=[1], compute=lambda result: 3.0)
    with pytest.raises(dbench.InvalidConditions, match="worker processes"):
        dbench.run_sweep(grid, cond, seeds=[1, 2], workers=2, compute=lambda result: {"x": 1.0})
