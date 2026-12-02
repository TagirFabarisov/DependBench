"""The optional visualisation layers (dependbench.viz): pictures of executions, the schematic of the architecture as
built, and the notebook panel. Checked here: the pictures contain the panels that the architecture has; the
schematic draws exactly the nodes and injection points of the structure graph and marks statuses as the comparison
reports them; the wording names no cause and no verdict; the panel builds ordinary objects and its executions equal
those of a direct call; and the rest of the package stays free of the optional packages."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

matplotlib = pytest.importorskip("matplotlib")
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from fiblock import ConstantTime, Deterministic, FaultInjector, InfiniteTime, PacketLoss  # noqa: E402

import dependbench as dbench  # noqa: E402
from dependbench import viz  # noqa: E402
from dependbench.viz import plots, schematic  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ONSET, DURATION, HORIZON, SEED = 2400.0, 600.0, 3600.0, 23
# words that would turn an observation into an attribution of cause, a verdict or a measure of dependability
FORBIDDEN = re.compile(r"\b(caus\w*|because|due to|propagat\w*|leads? to|consequence\w*|verdict\w*|violat\w*|unsafe|hazard\w*|risk\w*|"
                       r"fail(ed|ure|ures|s)?|error\w*|root)\b", re.IGNORECASE)


def loss(point="methane_link.message", name="loss"):
    return {point: FaultInjector(PacketLoss(1.0), Deterministic(ONSET), ConstantTime(DURATION), name=name)}


def run_pair(architecture, faults):
    return dbench.simulate_pair(architecture, faults, dbench.Conditions(scenario="high_methane", horizon_s=HORIZON), seed=SEED, record="all")


@pytest.fixture(scope="module")
def interlocked():
    """The reference case: independent links, local interlock, the controller's methane readings lost for 600 s."""
    nominal, faulty = run_pair(dbench.Architecture(methane_interlock="local", methane_stale_policy="hold_last"), loss())
    return nominal, faulty, dbench.compare(nominal, faulty)


@pytest.fixture(scope="module")
def plain():
    """No interlock, independent links."""
    nominal, faulty = run_pair(dbench.Architecture(), loss())
    return nominal, faulty, dbench.compare(nominal, faulty)


@pytest.fixture(scope="module")
def shared():
    """Both sensors on one shared link, which loses every message for 600 s."""
    nominal, faulty = run_pair(dbench.Architecture(comm_topology="shared", methane_stale_policy="hold_last"), loss("sensor_link.message"))
    return nominal, faulty, dbench.compare(nominal, faulty)


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def texts(figure):
    """Every piece of text of a figure: titles, labels, tick labels, legends, annotations."""
    figure.canvas.draw()
    return [t.get_text() for t in figure.findobj(matplotlib.text.Text) if t.get_text().strip()]


def legend_texts(figure):
    legends = list(figure.legends) + [ax.get_legend() for ax in figure.axes if ax.get_legend() is not None]
    return [t.get_text() for legend in legends for t in legend.get_texts()]


# ------------------------------------------------------------------------------------ optional, and light
def test_VIZ01_importing_dependbench_imports_neither_matplotlib_nor_ipywidgets():
    code = ("import sys, dependbench\n"
            "assert 'dependbench.viz' not in sys.modules, 'the core imported the visualisation'\n"
            "import dependbench.viz, dependbench.viz.plots, dependbench.viz.schematic, dependbench.viz.notebook\n"
            "dependbench.simulate(seed=1, conditions={'horizon_s': 60.0})\n"
            "loaded = [m for m in ('matplotlib', 'ipywidgets', 'IPython', 'pandas') if m in sys.modules]\n"
            "assert not loaded, loaded\n"
            "print('light')\n")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0 and "light" in out.stdout, out.stderr[-2000:]


def test_VIZ02_a_missing_optional_package_is_reported_with_what_to_install(monkeypatch, plain):
    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", None)
    for call in (lambda: viz.plot_execution(plain[1]), lambda: viz.plot_timeline(plain[2]), lambda: viz.draw_schematic(dbench.Architecture()),
                 lambda: viz.plot_sweep([{"peak_water_level_m": 1.0, "architecture_label": "a0"}], "peak_water_level_m")):
        with pytest.raises(dbench.MissingOptionalDependency, match="pip install matplotlib"):
            call()
    monkeypatch.undo()
    monkeypatch.setitem(sys.modules, "ipywidgets", None)
    with pytest.raises(dbench.MissingOptionalDependency, match="pip install ipywidgets"):
        viz.panel()
    assert issubclass(dbench.MissingOptionalDependency, ImportError)


def test_VIZ03_the_package_lists_its_functions_without_loading_them():
    assert {"plot_execution", "plot_pair", "plot_across_seeds", "plot_sweep", "plot_timeline", "draw_schematic", "status_at", "panel",
            "show"} <= set(viz.__all__) <= set(dir(viz))
    assert viz.plot_pair is plots.plot_pair and viz.draw_schematic is schematic.draw_schematic
    with pytest.raises(AttributeError):
        viz.no_such_function


# ------------------------------------------------------------------------------------ layer 1: pictures
def test_VIZ10_one_execution_has_the_panels_of_its_architecture(interlocked, plain, shared):
    with_interlock = viz.plot_execution(interlocked[1])
    assert with_interlock.dependbench_panels == list(plots.PANELS)
    assert len(with_interlock.axes) == len(plots.PANELS)
    without = viz.plot_execution(plain[1])
    assert without.dependbench_panels == [p for p in plots.PANELS if p not in ("interlock", "age_interlock")]
    assert "interlock.gate_open" not in without.dependbench_signals["switching"] and "interlock.gate_open" in with_interlock.dependbench_signals["switching"]
    one_link = viz.plot_execution(shared[1], panels=["faults", "physical", "messages"])
    assert one_link.dependbench_panels == ["faults", "water", "methane", "ventilation", "messages"]
    labels = [t.get_text() for t in one_link.axes[-1].get_yticklabels()]
    assert "messages lost on the shared sensor link" in labels and not any("water link" in x or "methane link" in x for x in labels)
    fault_free = viz.plot_execution(plain[0])
    assert "faults" not in fault_free.dependbench_panels and not fault_free.legends          # nothing to shade, nothing to explain


def test_VIZ11_panels_and_time_window_can_be_selected_and_axes_supplied(interlocked):
    fig = viz.plot_execution(interlocked[1], panels=["water", "controller"], t_start=2000.0, t_end=3200.0, thresholds=False)
    assert fig.dependbench_panels == ["water", "controller"] and fig.axes[0].get_xlim() == (2000.0, 3200.0)
    assert fig.axes[0].get_ylabel() == "water level [m]" and fig.axes[-1].get_xlabel() == "time [s]"
    states = [t.get_text() for t in fig.axes[1].get_yticklabels()]
    assert states[:5] == ["Stopped", "Ready", "Running", "WaterLowStopped", "MethaneHighStopped"]
    own, axes = plt.subplots(2, 1)
    assert viz.plot_execution(interlocked[1], panels=["methane", "discharge"], axes=axes) is own
    assert axes[0].get_ylabel() == "methane [% vol.]" and axes[1].get_ylabel() == "discharge [m³/s]"
    with pytest.raises(dbench.InvalidConditions, match="needs as many axes"):
        viz.plot_execution(interlocked[1], panels=["methane"], axes=axes)
    with pytest.raises(dbench.InvalidConditions, match="unknown panel"):
        viz.plot_execution(interlocked[1], panels=["pressure"])
    with pytest.raises(dbench.InvalidConditions, match="t_start < t_end"):
        viz.plot_execution(interlocked[1], t_start=100.0, t_end=50.0)


def test_VIZ12_an_execution_without_recorded_signals_says_what_to_record():
    minimal = dbench.simulate(conditions={"horizon_s": 300.0}, seed=1)
    with pytest.raises(dbench.SignalNotRecorded, match="record='all'"):
        viz.plot_execution(minimal)
    some = dbench.simulate(conditions={"horizon_s": 300.0}, seed=1, record=["sump.level_m"])
    assert viz.plot_execution(some).dependbench_panels == ["water"]                           # by default: what was recorded
    with pytest.raises(dbench.SignalNotRecorded, match="methane.concentration_pct"):
        viz.plot_execution(some, panels=["water", "methane"])


def test_VIZ13_a_matched_pair_shows_both_executions_and_where_they_differ(interlocked, plain, shared):
    nominal, faulty, comparison = interlocked
    fig = viz.plot_pair(nominal, faulty)
    assert fig.dependbench_panels == list(plots.PANELS) and fig.dependbench_comparison.diverging()
    assert legend_texts(fig)[:4] == ["fault-free execution", "execution with the fault", "fault active",
                                     "interval in which the two executions differ"]
    spans = plots.difference_spans(comparison, ["sump.level_m"])
    assert spans and spans[0][0] >= ONSET, "the water level does not differ before the fault is active"
    assert plots.difference_spans(comparison, ["methane.concentration_pct", "interlock.gate_open"]) == []
    assert viz.plot_pair(plain[0], plain[1], plain[2], panels="components").dependbench_panels == ["controller", "switching", "speed", "discharge"]
    assert "water" in viz.plot_pair(shared[0], shared[1], panels=["faults", "water", "methane"], t_start=2000.0, t_end=3400.0).dependbench_panels


def test_VIZ14_two_architectures_in_one_environment_can_be_drawn_as_two_executions(plain):
    other = dbench.simulate(dbench.Architecture(pump="large"), dbench.Conditions(scenario="high_methane", horizon_s=HORIZON), seed=SEED, record="all")
    fig = viz.plot_pair(plain[0], other, panels=["water", "discharge"])
    assert any("not a matched pair (they differ in: architecture)" in t for t in texts(fig))
    assert legend_texts(fig)[:2] == ["reference execution", "second execution"], "neither of them is called fault-free"
    assert any("Matched pair" in t for t in texts(viz.plot_pair(plain[0], plain[1], panels=["water"])))


def test_VIZ15_a_signal_across_seeds(plain):
    conditions = dbench.Conditions(scenario="high_methane", horizon_s=1200.0)
    results = dbench.simulate_many(seeds=[1, 2, 3], conditions=conditions, record=["sump.level_m", "pump.energized", "controller.state"])
    fig = viz.plot_across_seeds(results, "sump.level_m")
    assert fig.dependbench_executions == [3] and len(fig.axes) == 1
    assert len(fig.axes[0].lines) == 4, "three executions and their median"
    assert fig.axes[0].get_ylabel() == "true water level [m]"
    assert legend_texts(fig) == ["median of the 3 executions", "each execution", "range: smallest to largest"]
    two = viz.plot_across_seeds({"first two": results[:2], "third": results[2:]}, "sump.level_m", reference="third")
    assert two.dependbench_executions == [2, 1] and len(two.axes) == 2 and two.axes[0].get_ylim() == two.axes[1].get_ylim()
    share = viz.plot_across_seeds(results, "pump.energized")
    assert share.axes[0].get_ylabel() == "share of executions [–]"
    with pytest.raises(dbench.InvalidConditions, match="text signal"):
        viz.plot_across_seeds(results, "controller.state")
    with pytest.raises(dbench.UnknownSignal):
        viz.plot_across_seeds(results, "sump.pressure")


def test_VIZ16_a_sweep_is_drawn_one_mark_per_execution_without_any_limit_line():
    sweep = dbench.run_sweep(architectures=dbench.architecture_grid(methane_stale_policy=["fail_safe_on_timeout", "hold_last"]),
                         conditions={"horizon_s": 900.0, "scenario": "high_methane"},
                         faults={"lost": {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(300.0), InfiniteTime(), name="loss")}},
                         seeds=[1, 2, 3], pairs=True)
    fig = viz.plot_sweep(sweep, "peak_water_level_m")
    axis = fig.axes[0]
    assert fig.dependbench_executions == len(sweep) == 12 and len(fig.dependbench_categories) == 2
    assert sum(len(line.get_xdata()) for line in axis.lines) == 12, "one mark per execution"
    assert all(line.get_linestyle() == "None" for line in axis.lines), "marks only: no mean, no threshold"
    assert axis.get_xlabel() == "peak_water_level_m [m]"
    assert legend_texts(fig) == ["fault-free execution", "execution with the fault"]
    rows = viz.plot_sweep(sweep.table(), "water_removed_m3", by="seed", hue="architecture_label", unit="m3")
    assert rows.axes[0].get_xlabel() == "water_removed_m3 [m³]" and rows.dependbench_categories == ["1", "2", "3"]
    with pytest.raises(dbench.InvalidConditions, match="no execution"):
        viz.plot_sweep(sweep, "no_such_metric")
    with pytest.raises(dbench.InvalidConditions, match="at most three"):
        viz.plot_sweep(sweep.table(), "peak_water_level_m", hue="run_id")


def test_VIZ17_the_timeline_lists_faults_then_components_in_order_of_first_difference(interlocked):
    nominal, faulty, comparison = interlocked
    fig = viz.plot_timeline(comparison)
    assert fig.dependbench_rows[:3] == ["fault loss: active", "fault loss: value directly modified", "supervisory controller"]
    assert fig.dependbench_nodes[:len(comparison.by_node())] == list(comparison.by_node())
    assert "methane_interlock_gate" in fig.dependbench_nodes and "methane_link" not in fig.dependbench_nodes, "a link has no signal to compare"
    written = texts(fig)
    assert any(t.startswith("differs since t = 2400.5 s") for t in written)
    assert any(t.startswith("no difference observed") for t in written)
    assert legend_texts(fig) == ["fault active", "value directly modified at the injection point",
                                 "behaviour differs from the fault-free execution", "first observed difference"]
    assert viz.plot_timeline(comparison, t_start=2000.0, t_end=3200.0).axes[0].get_xlim() == (2000.0, 3200.0)


# ------------------------------------------------------------------------------------ layer 2: schematic
@pytest.mark.parametrize("choices", [{}, {"methane_interlock": "local"}, {"comm_topology": "shared"},
                                     {"comm_topology": "shared", "methane_interlock": "local", "pump": "large"}])
def test_VIZ20_the_schematic_draws_exactly_the_nodes_and_points_of_the_graph(choices):
    architecture = dbench.Architecture(**choices)
    graph = dbench.graph(architecture)
    fig = viz.draw_schematic(architecture, number_points=True)
    assert sorted(fig.dependbench_nodes) == sorted(n["id"] for n in graph["nodes"])
    assert sorted(fig.dependbench_points) == sorted(graph["injection_points"])
    assert sorted(fig.dependbench_points) == sorted(p.id for p in dbench.injection_points(architecture) if p.active_in_architecture)
    written = " ".join(texts(fig))
    assert ("methane interlock present" in written) == ("interlock's" in written) == (choices.get("methane_interlock") == "local")
    assert ("sensor links shared" in written) == ("shared sensor link" in written.replace("\n", " ")) == (choices.get("comm_topology") == "shared")
    assert "zone" not in written, "components are named in the project's vocabulary"
    assert fig.dependbench_status is None and all("differs" not in t and "reachable" not in t for t in fig.dependbench_legend)
    assert viz.draw_schematic(architecture, show_points=False).dependbench_points == []


def test_VIZ21_a_node_the_layout_does_not_know_is_still_drawn(monkeypatch):
    graph = dbench.graph(dbench.Architecture())
    graph = dict(graph, nodes=list(graph["nodes"]) + [{"id": "backup_pump", "kind": "actuator", "variant": None}],
                 edges=list(graph["edges"]) + [{"source_id": "command_link", "target_id": "backup_pump", "signal": "delivered messages",
                                                "fault_point_ids": []}])
    monkeypatch.setattr(schematic, "_graph", lambda *a, **k: graph)
    assert "backup_pump" in viz.draw_schematic(dbench.Architecture()).dependbench_nodes


def test_VIZ22_status_at_a_time_follows_the_comparison(interlocked):
    nominal, faulty, comparison = interlocked
    during = viz.status_at(comparison, "loss", 2600.0)
    assert during["fault"] == "loss" and during["point"]["id"] == "methane_link.message"
    assert during["point"]["active"] and during["point"]["active_since_s"] == ONSET
    assert during["point"]["modified"] and during["point"]["modified_count"] == 21 and during["point"]["first_modified_s"] == ONSET
    nodes = during["nodes"]
    assert set(nodes) == {n["id"] for n in dbench.graph(dbench.Architecture(methane_interlock="local"))["nodes"]}
    assert nodes["supervisory_controller"]["status"] == "differs" and nodes["supervisory_controller"]["since_s"] == 2400.5
    assert nodes["methane_sensor"]["status"] == "not_reachable", "upstream of the injection point, and it does not differ"
    assert nodes["methane_interlock_gate"]["status"] == "not_reachable" and nodes["methane_interlock_sensor"]["status"] == "not_reachable"
    assert nodes["command_link"]["status"] == "reachable" and nodes["command_link"]["compared_signals"] == 0
    structure = {row["node"]: row for row in comparison.structure("loss")["nodes"]}
    for node, info in nodes.items():
        first = structure[node]["divergence_first_time_s"]
        assert info["reachable"] == structure[node]["reachable"]
        assert (info["status"] == "differs") == (first is not None and first <= 2600.0)

    before = viz.status_at(comparison, "loss", 2300.0)
    assert not before["point"]["active"] and not before["point"]["modified"] and not before["point"]["was_active"]
    assert not [n for n, info in before["nodes"].items() if info["status"] == "differs"], "nothing differs before the fault is active"
    assert before["nodes"]["supervisory_controller"]["status"] == "reachable"

    after = viz.status_at(comparison, "loss", 3300.0)
    assert not after["point"]["active"] and after["point"]["was_active"] and after["point"]["last_deactivated_s"] == ONSET + DURATION
    assert after["point"]["modified_count"] == 60
    end = viz.status_at(comparison)
    assert end["time_s"] is None and {n for n, i in end["nodes"].items() if i["status"] == "differs"} == set(comparison.by_node())


def test_VIZ23_the_schematic_marks_the_statuses_and_says_so_in_neutral_words(interlocked):
    nominal, faulty, comparison = interlocked
    fig = viz.draw_schematic(comparison=comparison, fault="loss", time_s=2600.0, result=faulty)
    assert fig.dependbench_status == viz.status_at(comparison, "loss", 2600.0)
    assert fig.dependbench_legend[:6] == [
        "fault placed at this injection point, not active at this time",
        "fault active at this time",
        "a value was directly modified at this injection point by this time (dot in the marker)",
        "behaviour differs from the fault-free execution by this time",
        "reachable by the structure, no difference observed so far",
        "not reachable by the structure from the injection point"]
    assert "active since 2400 s" in fig.dependbench_text and "21 value(s) directly modified so far" in fig.dependbench_text
    written = texts(fig)
    assert "differs since 2400.5 s" in " ".join(written) and "no recorded signal" in " ".join(written)
    look = viz.plots.S
    assert fig.dependbench_faces["supervisory_controller"] == look.BLUE_TINT and fig.dependbench_faces["sump"] == look.BLUE_TINT
    assert fig.dependbench_faces["command_link"] == look.REFERENCE_TINT, "reachable, no difference observed"
    assert fig.dependbench_faces["methane_sensor"] == fig.dependbench_faces["methane_interlock_gate"] == look.SURFACE, "not reachable"
    early = viz.draw_schematic(comparison=comparison, time_s=2300.0)
    assert look.BLUE_TINT not in early.dependbench_faces.values(), "before the fault is active no component is marked as differing"
    assert "not active so far" in early.dependbench_text and "differs since" not in " ".join(texts(early))
    assert early.dependbench_legend == fig.dependbench_legend, "the legend does not change with the time shown"
    late = viz.draw_schematic(comparison=comparison, time_s=3300.0)
    assert "was active until 3000 s" in late.dependbench_text


def test_VIZ24_the_schematic_of_one_execution_writes_its_values(interlocked):
    nominal, faulty, comparison = interlocked
    values = viz.values_at(faulty, 2600.0)
    assert values["sump"][0].startswith("level ") and values["methane_zone"][0].startswith("methane ")
    assert values["supervisory_controller"][0] == "state Running" and "methane held" in values["supervisory_controller"][2]
    assert "(210 s ago)" in values["supervisory_controller"][2], "the reading held is the last one delivered before the loss began (at 2390.5 s)"
    assert values["methane_link"] == ["21 message(s) lost so far"]
    assert values["pump_motor"][0] in ("energized", "not energized")
    fig = viz.draw_schematic(result=faulty, time_s=2600.0)
    assert fig.dependbench_values == values and "Shown at t = 2600 s" in fig.dependbench_text and "fault loss" in fig.dependbench_text
    assert fig.dependbench_legend[1] == "fault active at this time" and fig.dependbench_status is None
    assert "Shown at the end of the execution" in viz.draw_schematic(result=nominal).dependbench_text


def test_VIZ25_two_executions_without_a_fault_are_marked_as_differing_or_not(plain):
    other = dbench.simulate(dbench.Architecture(pump="large"), dbench.Conditions(scenario="high_methane", horizon_s=HORIZON), seed=SEED, record="all")
    comparison = dbench.compare(plain[0], other)
    status = viz.status_at(comparison, time_s=HORIZON)
    assert status["point"] is None and {i["status"] for i in status["nodes"].values()} <= {"differs", "no_difference"}
    fig = viz.draw_schematic(comparison=comparison, time_s=HORIZON)
    assert fig.dependbench_legend[:2] == ["behaviour differs from the reference execution by this time", "no difference observed"]
    timeline = viz.plot_timeline(comparison)
    assert legend_texts(timeline) == ["behaviour differs from the reference execution", "first observed difference"]
    assert not any(row.startswith("fault") for row in timeline.dependbench_rows) and "pump hydraulics" in timeline.dependbench_rows
    assert not any("reachable" in t or "active" in t for t in fig.dependbench_legend), "without a fault there is nothing to be reachable from"


def test_VIZ26_no_picture_names_a_cause_a_verdict_or_a_risk(interlocked, shared):
    nominal, faulty, comparison = interlocked
    figures = [viz.plot_execution(faulty), viz.plot_pair(nominal, faulty, comparison), viz.plot_timeline(comparison),
               viz.draw_schematic(comparison=comparison, time_s=2600.0, result=faulty), viz.draw_schematic(result=faulty, time_s=3300.0),
               viz.draw_schematic(comparison=shared[2], time_s=2700.0, result=shared[1]), viz.plot_pair(shared[0], shared[1])]
    wording = list(schematic.STATUS_LABELS.values()) + list(viz.plots.S.WORDS.values())
    for figure in figures:
        wording += texts(figure)
    offending = sorted({t for t in wording if FORBIDDEN.search(t)})
    assert not offending, offending
    assert any("differs" in t for t in wording) and any("reachable by the structure" in t for t in wording)


def test_VIZ27_all_layers_work_for_a_fault_on_the_shared_link(shared):
    nominal, faulty, comparison = shared
    status = viz.status_at(comparison, "loss", 2700.0)
    assert status["point"]["id"] == "sensor_link.message" and status["point"]["active"]
    assert status["nodes"]["supervisory_controller"]["status"] == "differs"
    assert status["nodes"]["water_sensor"]["status"] in ("reachable", "differs") and status["nodes"]["methane_source"]["status"] == "not_reachable"
    fig = viz.draw_schematic(comparison=comparison, time_s=2700.0)
    assert "sensor_link" in fig.dependbench_nodes and "water_link" not in fig.dependbench_nodes and "sensor_link.message" in fig.dependbench_points


# ------------------------------------------------------------------------------- layer 3: notebook panel
@pytest.fixture()
def panel():
    pytest.importorskip("ipywidgets")
    return viz.panel()


def test_VIZ30_the_panel_offers_the_design_space_and_only_the_points_of_the_architecture(panel):
    space = dbench.design_space()
    assert list(panel.architecture_widgets) == [d["name"] for d in space["decisions"]]
    for d in space["decisions"]:
        w = panel.architecture_widgets[d["name"]]
        assert w.value == d["default"]
        if d["kind"] == "categorical":
            assert list(w.options) == list(d["options"])
    assert panel.architecture() == dbench.Architecture() and list(panel.scenario.options) == list(dbench.SCENARIOS)
    assert panel.architecture_widgets["interlock_sensor"].disabled, "no interlock chosen: its decisions do not apply"

    def offered():
        return sorted(panel._point_options())

    def active(**choices):
        return sorted(p.id for p in dbench.injection_points(dbench.Architecture(**choices)) if p.active_in_architecture)

    assert offered() == active() and "interlock.gate" not in offered() and "sensor_link.message" not in offered()
    panel.architecture_widgets["methane_interlock"].value = "local"
    assert offered() == active(methane_interlock="local") and "interlock.gate" in offered()
    assert not panel.architecture_widgets["interlock_sensor"].disabled
    row = panel.add_fault(point="interlock.gate")
    assert list(row.fault_type.options) == ["StuckAt", "Freeze", "Delay", "PacketLoss"], "the fault types a Boolean point allows"
    panel.architecture_widgets["comm_topology"].value = "shared"
    assert offered() == active(methane_interlock="local", comm_topology="shared")
    assert "sensor_link.message" in offered() and "methane_link.message" not in offered() and len(panel.fault_rows) == 1
    panel.architecture_widgets["methane_interlock"].value = "none"
    assert panel.fault_rows == [], "a fault whose injection point no longer exists is removed"
    panel.add_fault_button.click()
    row = panel.fault_rows[0]
    assert list(row.point.options) == panel._point_options()
    for point in row.point.options:
        row.point.value = point
        assert list(row.fault_type.options) == list(panel._points[point].allowed_fault_families)
    row.point.value = "sensor_link.message"
    assert list(row.fault_type.options) == ["PacketLoss", "Delay", "Freeze"] and "shared sensor link" in row.hint.value
    row.remove.click()
    assert panel.fault_rows == []


def test_VIZ31_the_panel_builds_ordinary_fiblock_injectors(panel):
    import fiblock
    panel.add_fault(point="methane_link.message", fault_type="PacketLoss", value=0.5, start_s=120.0, duration_s=60.0, name="half")
    panel.add_fault(point="methane_sensor.reading_pct", fault_type="Bias", value=0.3, start_s=10.0, duration_s=0.0, name="offset")
    panel.add_fault(point="pump.power_available", fault_type="StuckAt", value="false", start_s=5.0, name="no_power")
    panel.add_fault(point="pump.capacity_m3_s", fault_type="PacketLoss", start_s=1.0, substitute=0.0, name="capacity")
    panel.add_fault(point="water_sensor.input_m", fault_type="Delay", value=20, name="late")
    panel.add_fault(point="controller.command", fault_type="Freeze", name="held")
    faults = panel.faults()
    assert list(faults) == ["methane_link.message", "methane_sensor.reading_pct", "pump.power_available", "pump.capacity_m3_s",
                            "water_sensor.input_m", "controller.command"]
    half = faults["methane_link.message"][0]
    assert isinstance(half, fiblock.FaultInjector) and isinstance(half.fault, fiblock.PacketLoss) and half.fault.value == 0.5
    assert isinstance(half.event, fiblock.Deterministic) and half.event.time == 120.0
    assert isinstance(half.effect, fiblock.ConstantTime) and half.effect.value == 60.0 and half.name == "half"
    offset = faults["methane_sensor.reading_pct"][0]
    assert isinstance(offset.fault, fiblock.Bias) and offset.fault.value == 0.3 and isinstance(offset.effect, fiblock.InfiniteTime)
    assert faults["pump.power_available"][0].fault.value is False
    assert faults["pump.capacity_m3_s"][0].fault.substitute == 0.0 and faults["pump.capacity_m3_s"][0].fault.value == 1.0
    assert faults["water_sensor.input_m"][0].fault.gap == "hold", "a physical quantity cannot be absent"
    assert isinstance(faults["controller.command"][0].fault, fiblock.Freeze)
    assert panel.faults()["methane_link.message"][0] is not half, "new objects at each call"
    panel.horizon.value = 300.0
    nominal, faulty = panel.run()
    assert faulty.faults.names() == ["half", "offset", "no_power", "capacity", "late", "held"] and len(nominal.faults) == 0
    panel.fault_rows[1].value.value = "a lot"
    panel.run_button.click()
    assert "InvalidFaultConfiguration" in panel.message.value and "not a number" in panel.message.value


def test_VIZ32_running_the_panel_equals_calling_simulate_pair(panel, interlocked, tmp_path):
    panel.architecture_widgets["methane_interlock"].value = "local"
    panel.architecture_widgets["methane_stale_policy"].value = "hold_last"
    panel.scenario.value = "high_methane"
    panel.horizon.value = HORIZON
    panel.seed.value = SEED
    panel.add_fault(point="methane_link.message", fault_type="PacketLoss", value=1.0, start_s=ONSET, duration_s=DURATION, name="loss")
    panel.run_button.click()
    nominal, faulty, comparison = interlocked
    assert panel.nominal.digest() == nominal.digest() and panel.faulty.digest() == faulty.digest(), "the same executions as a direct call"
    assert panel.faulty.run_id == faulty.run_id and panel.faulty.provenance["pair"]["role"] == "faulty"
    assert "14 of 33 compared signals differ" in panel.message.value or "compared signals differ" in panel.message.value
    assert sorted(panel.figures) == ["schematic", "signals", "timeline"]
    assert all(image.value[:8] == b"\x89PNG\r\n\x1a\n" for image in panel.images.values()), "three pictures were produced"
    assert panel.figures["signals"].dependbench_panels == ["faults", "water", "methane", "controller", "switching"]
    assert set(panel.tables) == {"fault evidence", "differing signals by component", "status of the components at the chosen time", "timeline",
                                 "events", "metrics"}
    assert panel.tables["fault evidence"][0]["fault"] == "loss" and panel.tables["fault evidence"][0]["modified_count"] == 60
    by_component = {row["node"]: row for row in panel.tables["differing signals by component"]}
    assert by_component["supervisory_controller"]["first_observed_difference_s"] == 2400.5
    assert by_component["methane_interlock_gate"]["behaviour"] == "no difference observed"

    # the time slider of the schematic, the choice of panels and of the view, the tables
    assert panel.time.value == ONSET and panel.time.max == HORIZON
    before = panel.images["schematic"].value
    panel.time.value = 2600.0
    assert panel.images["schematic"].value != before and panel.figures["schematic"].dependbench_status["time_s"] == 2600.0
    status = {row["node"]: row["status"] for row in panel.tables["status of the components at the chosen time"]}
    assert status["supervisory_controller"].startswith("behaviour differs") and status["methane_interlock_gate"].startswith("not reachable")
    panel.panel_select.value = ("methane", "age_methane")
    panel.window.value = (2000.0, 3400.0)
    assert panel.figures["signals"].dependbench_panels == ["methane", "age_methane"] and panel.figures["signals"].axes[0].get_xlim() == (2000.0, 3400.0)
    panel.view.value = "fault-free execution"
    assert not hasattr(panel.figures["signals"], "dependbench_comparison")
    panel.view.value = "matched pair"
    assert panel.figures["signals"].dependbench_comparison is panel.comparison
    panel.table_select.value = "events"
    everything = len(panel.tables["events"])
    panel.component_select.value = "supervisory_controller"
    assert 0 < len(panel.tables["events"]) < everything and {row["node"] for row in panel.tables["events"]} == {"supervisory_controller"}
    assert "<table" in panel.table_html.value and "supervisory_controller" in panel.table_html.value
    shown = " ".join(str(v) for rows in panel.tables.values() for row in rows for v in (row.get("behaviour"), row.get("status"), row.get("what")) if v)
    assert not FORBIDDEN.search(shown), FORBIDDEN.search(shown)

    # export of the current pictures and tables
    panel.export_dir.value = str(tmp_path / "out")
    panel.export_button.click()
    names = sorted(p.name for p in (tmp_path / "out").iterdir())
    assert names == ["differing_signals_by_component.csv", "events.csv", "fault_evidence.csv", "metrics.csv", "schematic.png", "signals.png",
                     "status_of_the_components_at_the_chosen_time.csv", "timeline.csv", "timeline.png"]
    assert (tmp_path / "out" / "fault_evidence.csv").read_text().splitlines()[0].startswith("run_id,seed,fault,point")


def test_VIZ33_without_a_fault_the_panel_runs_one_execution(panel):
    panel.horizon.value = 600.0
    panel.seed.value = 4
    result = panel.run()
    assert isinstance(result, dbench.Result) and panel.comparison is None and panel.nominal is None
    assert result.digest() == dbench.simulate(dbench.Architecture(), dbench.Conditions(horizon_s=600.0), seed=4, record="all").digest()
    assert sorted(panel.figures) == ["schematic", "signals"] and panel.images["timeline"].value == b""
    assert list(panel.view.options) == ["the execution"] and set(panel.tables) == {"fault evidence", "metrics", "events"}
    panel.table_select.value = "timeline"
    assert "needs a comparison" in panel.table_html.value
    panel.architecture_widgets["water_low_m"].value = 5.0
    assert "InvalidArchitecture" in panel.message.value, "an invalid combination is reported in the panel"
    panel.run_button.click()
    assert "InvalidArchitecture" in panel.message.value and panel.result is result


def test_VIZ34_existing_results_can_be_opened(interlocked):
    pytest.importorskip("ipywidgets")
    nominal, faulty, comparison = interlocked
    opened = viz.show(nominal, faulty)
    assert opened.faulty is faulty and opened.comparison.diverging() and sorted(opened.figures) == ["schematic", "signals", "timeline"]
    assert opened.architecture_widgets["methane_interlock"].value == "local" and opened.seed.value == SEED and opened.horizon.value == HORIZON
    assert opened.architecture() == dbench.Architecture(methane_interlock="local", methane_stale_policy="hold_last")
    assert list(opened.fault_select.options) == ["loss"] and "interlock.gate" in opened._point_options()
    one = viz.show(faulty)
    assert one.result is faulty and one.comparison is None and "fault loss" in one.figures["schematic"].dependbench_text
    import ipywidgets
    assert isinstance(opened.widget, ipywidgets.VBox) and opened._repr_mimebundle_() is not None


# -------------------------------------------------------------------------- example, notebook, document
def test_VIZ40_the_example_writes_its_pictures(tmp_path):
    out = subprocess.run([sys.executable, str(ROOT / "examples" / "12_plots_and_schematic.py"), "--quick", "--out", str(tmp_path)],
                         capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    names = sorted(p.name for p in tmp_path.glob("*.png"))
    assert names == ["01_one_execution.png", "02_matched_pair.png", "03_architecture.png", "04_schematic_before.png", "05_schematic_during.png",
                     "06_timeline.png", "07_across_seeds.png", "08_sweep.png"]
    assert all(name in out.stdout for name in names) and "not an attribution of cause" in out.stdout
    assert all((tmp_path / name).stat().st_size > 5000 for name in names)


def test_VIZ41_the_example_ends_cleanly_without_matplotlib(tmp_path):
    code = ("import sys, runpy\nsys.modules['matplotlib'] = None\nsys.argv = ['example', '--quick', '--out', sys.argv[1]]\n"
            f"runpy.run_path({str(ROOT / 'examples' / '12_plots_and_schematic.py')!r}, run_name='__main__')\n")
    out = subprocess.run([sys.executable, "-c", code, str(tmp_path)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0 and "needs the optional package matplotlib" in out.stdout and not list(tmp_path.glob("*.png")), out.stderr[-2000:]


def test_VIZ42_the_cells_of_the_notebook_run():
    pytest.importorskip("ipywidgets")
    notebook = json.loads((ROOT / "examples" / "viewer.ipynb").read_text())
    assert notebook["nbformat"] == 4 and not any(cell.get("outputs") for cell in notebook["cells"])
    namespace = {"__name__": "viewer"}
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), "viewer.ipynb", "exec"), namespace)
    assert namespace["faulty"].digest() == namespace["p"].faulty.digest()
    assert namespace["status"]["nodes"]["supervisory_controller"]["status"] == "differs"


def test_VIZ43_the_code_of_the_document_runs_and_its_pictures_exist():
    pytest.importorskip("ipywidgets")
    text = (ROOT / "docs" / "VISUALISATION.md").read_text()
    blocks = re.findall(r"```python\n(.*?)```", text, flags=re.DOTALL)
    assert len(blocks) >= 8
    namespace = {"__name__": "document"}
    for block in blocks:
        exec(compile(block, "VISUALISATION.md", "exec"), namespace)
        plt.close("all")
    assert namespace["status"]["nodes"]["methane_interlock_gate"]["status"] == "not_reachable"
    for image in re.findall(r"\]\((img/[^)]+)\)", text):
        assert (ROOT / "docs" / image).stat().st_size < 150_000, f"{image} is missing or too large"
    for signature in re.findall(r"^`((?:plot|draw|status)_\w+)\((.*?)\)`", text, flags=re.MULTILINE):
        import inspect
        name, written = signature
        actual = [p for p in inspect.signature(getattr(viz, name)).parameters]
        assert [part.split("=")[0].strip() for part in written.split(",")] == actual, name
