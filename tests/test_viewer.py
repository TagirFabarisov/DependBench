import pytest

for _module in ('matplotlib', 'ipywidgets', 'networkx'):
    pytest.importorskip(_module, reason="viewer tests need the optional viewer packages")

import matplotlib

matplotlib.use("Agg")

import pytest

from riskcps import StationConfig, run_station
from riskcps.viewer import (FaultSpec, build_campaign, catalogue, format_chain, multi_seed, propagation_chain,
                            run_experiment, signal_table, station_signals)
from riskcps.viewer import labels
from riskcps.viewer.plots import plot_reach, plot_signals
from riskcps.viewer.schematic import plot_schematic

CFG = StationConfig()


def test_catalogue_lists_station_points_and_fiblock_registry():
    cat = catalogue(CFG)
    assert "methane_sensor.reading" in cat["points"] and "pump.capacity" in cat["points"]
    assert {"StuckAt", "Bias", "PacketLoss", "Delay"} <= set(cat["types"])
    assert cat["types"]["Bias"] == {"value": None, "relative": False}
    assert {"Deterministic", "FailureRate", "MeanTimeToFailure"} <= set(cat["events"])
    assert {"ConstantTime", "InfiniteTime", "Once"} <= set(cat["effects"])
    assert cat["events"]["Deterministic"] == {"time": 0.0}


def test_every_catalogue_entry_has_a_plain_language_label():
    """Nothing the builder offers may appear under its internal identifier in the normal view."""
    cat = catalogue(CFG)
    for p in cat["points"]:
        assert p in labels.TARGETS, p
        assert all(ft in cat["types"] for ft in labels.TARGETS[p].fault_types)
    for table, entries in [(labels.FAULT_TYPES, cat["types"]), (labels.ACTIVATION_MODES, cat["events"]),
                           (labels.DURATION_MODES, cat["effects"])]:
        for key, params in entries.items():
            assert key in table, key
            for pname in params:
                assert pname in table[key].params, (key, pname)
    groups = labels.targets_by_group(cat["points"])
    assert set(groups) == {"Physical / actuation", "Sensing", "Control / computation", "Communication"}
    assert sum(len(v) for v in groups.values()) == len(cat["points"])
    for v in run_station(CFG, seed=1, until=60)[2]:
        assert v.property in labels.PROPERTIES


def test_fault_spec_builds_a_real_fiblock_campaign_and_describes_itself_plainly():
    import fiblock
    sp = FaultSpec("methane_sensor.reading", "StuckAt", {"value": 0.2}, "Deterministic", {"time": 600.0}, "ConstantTime", {"value": 300.0}, name="stuck")
    camp = build_campaign([sp], seed=3)
    assert isinstance(camp, fiblock.Campaign) and camp.injectors[0].name == "stuck" and isinstance(camp.injectors[0].fault, fiblock.StuckAt)
    assert FaultSpec.from_dict(sp.to_dict()) == sp
    assert "StuckAt(value=0.2) on methane_sensor.reading" in sp.describe(raw=True)
    plain = sp.describe()
    assert "Methane sensor reading" in plain and "stuck at a fixed value" in plain and "activation time 600 s" in plain
    assert "StuckAt" not in plain and "methane_sensor.reading" not in plain and "ConstantTime" not in plain


def _two_faults(seed=1, until=7200):
    _, nominal, _ = run_station(CFG, seed=seed, until=until)
    t_high = next(t for t, m in nominal.series("methane", "concentration") if m > CFG.methane_critical and t > 600)
    return [FaultSpec("methane_sensor.reading", "StuckAt", {"value": 0.2}, "Deterministic", {"time": t_high - 300}, "ConstantTime", {"value": 900.0}, name="stuck"),
            FaultSpec("link.controller->pump", "PacketLoss", {"value": 1.0}, "Deterministic", {"time": 100.0}, "ConstantTime", {"value": 60.0}, name="lost")]


def test_propagation_chain_reaches_sump_and_stops_for_tolerated_fault():
    specs = _two_faults()
    camp = build_campaign(specs, seed=1)
    _, trace, verdicts = run_station(CFG, seed=1, until=7200, injector=camp)
    chain = propagation_chain(trace, "stuck", camp)
    assert chain["reached_physical_state"] and chain["stop"] is None and chain["reached"][-1] == "sump"
    assert chain["origin"] == "methane_sensor" and chain["status"]["methane_sensor"] == "origin"
    assert chain["status"]["sump"] == "consequence" and chain["status"]["water_sensor"] == "not_reached"
    assert "reached the physical state" in format_chain(chain)
    tol = propagation_chain(trace, "lost", camp)
    assert not tol["reached_physical_state"] and tol["stop"] and "tolerated" in tol["stop"] and tol["reached"] == ["link.controller->pump"]
    assert tol["status"]["link.controller->pump"] == "origin" and tol["status"]["pump"] == "not_reached"


def test_experiment_tells_carried_from_changed_behaviour():
    """A negligible sensor offset is carried to the sump but changes nothing: tolerated, not a consequence."""
    specs = _two_faults() + [FaultSpec("water_sensor.reading", "Bias", {"value": 1e-9}, "Deterministic", {"time": 600.0},
                                       "ConstantTime", {"value": 600.0}, name="tiny")]
    exp = run_experiment(specs, seed=1, until=7200, config=CFG)
    assert exp.fault_names == ["stuck", "lost", "tiny"] and set(exp.references) == set(exp.fault_names)
    tiny = exp.chains["tiny"]
    assert "sump" in tiny["reached"] and not tiny["reached_physical_state"]
    assert tiny["status"]["controller"] == "tolerated" and tiny["status"]["sump"] == "tolerated"
    assert tiny["status"]["link.water_sensor->controller"] == "affected"       # a link only carries
    assert "tolerated" in tiny["stop"]
    stuck = exp.chains["stuck"]
    assert stuck["reached_physical_state"] and stuck["status"]["controller"] == "affected"
    lines = exp.summary_lines()
    assert any("Methane sensor reading" in l and "different course" in l for l in lines)
    assert any("Water-level sensor reading" in l and "tolerated" in l for l in lines)
    assert any(l.startswith("Violated:") or l.startswith("All properties") for l in lines)
    rows = exp.verdict_rows()
    assert {r["property"] for r in rows} == {"Methane safety", "Flood protection", "Pump reactivity", "Fail-safe shutdown", "Controller not stuck"}


def test_experiment_auto_names_and_single_fault_reference_is_nominal():
    sp = FaultSpec("pump.capacity", "Gain", {"value": 0.0}, "Deterministic", {"time": 300.0}, "InfiniteTime", {})
    exp = run_experiment([sp], seed=2, until=3600, config=CFG)
    assert exp.fault_names == ["F1"] and exp.references["F1"] is exp.nominal
    assert exp.chains["F1"]["origin"] == "pump"
    nofault = run_experiment([], seed=2, until=600, config=CFG)
    assert nofault.campaign is None and nofault.chains == {} and nofault.summary_lines()[0].endswith("no faults (nominal run).")


def test_experiment_saves_report_and_data(tmp_path):
    exp = run_experiment(_two_faults(until=3600), seed=1, until=3600, config=CFG)
    folder = exp.save(str(tmp_path / "exp"))
    assert (tmp_path / "exp" / "analysis" / "REPORT.md").exists()
    assert (tmp_path / "exp" / "analysis" / "figures" / "signals.png").exists()
    assert (tmp_path / "exp" / "analysis" / "figures" / "propagation_stuck.png").exists()
    assert (tmp_path / "exp" / "machine" / "run.json").exists() and (tmp_path / "exp" / "machine" / "trace.csv").exists()


def test_plots_render_headless():
    exp = run_experiment(_two_faults(until=3600), seed=1, until=3600, config=CFG)
    assert plot_schematic() is not None
    assert plot_schematic(exp.chains["stuck"]["status"], title="x") is not None
    assert plot_signals(exp.trace, exp.campaign, exp.nominal, "stuck", exp.verdicts) is not None
    assert plot_signals(exp.trace) is not None
    s = multi_seed(exp.specs, seeds=[1, 2], until=1800.0, config=CFG)
    assert plot_reach(s) is not None
    matplotlib.pyplot.close("all")


def test_signals_and_table():
    _, trace, _ = run_station(CFG, seed=2, until=600)
    sig = station_signals(trace)
    assert sig["water level, true [m]"]["t"] and sig["controller state"]["kind"] == "categorical"
    rows = signal_table(trace, component="pump", variable="on", t_from=0, t_to=600)
    assert rows and rows[0]["component"] == "pump"


def test_multi_seed_statistics():
    specs = [FaultSpec("water_sensor.reading", "StuckAt", {"value": 0.5}, "Deterministic", {"time": 300.0}, "InfiniteTime", {}, name="ws")]
    s = multi_seed(specs, seeds=[1, 2, 3], until=3600.0, config=CFG)
    assert s["runs"] == 3 and s["activated"]["ws"] == 1.0
    assert 0.0 <= s["reach_probability"]["ws"]["sump"] <= 1.0 and s["reach_probability"]["ws"]["water_sensor"] == 1.0
    assert set(s["violation_probability"]) == {"methane_safety", "flood_protection", "pump_reactivity", "fail_safe_shutdown", "non_stuck"}


def test_widgets_build_and_read_the_form():
    pytest.importorskip("ipywidgets")
    from riskcps.viewer.widgets import CampaignBuilder, ExperimentPanel, StatisticsPanel
    b = CampaignBuilder(CFG)
    assert b.group.value == "Physical / actuation" and b.target.value == "pump.capacity"
    assert "StuckAt" not in [lbl for lbl, _ in b.target.options]          # no identifiers in the normal view
    b.group.value = "Sensing"
    b.target.value = "methane_sensor.reading"
    b.ftype.value = "StuckAt"
    b.fparams.children[0].children[0].value = 0.2
    b.eparams.children[0].children[0].value = 600.0
    b.xparams.children[0].value = 300.0
    b._on_add(None)
    assert len(b.specs) == 1 and b.specs[0] == FaultSpec("methane_sensor.reading", "StuckAt", {"value": 0.2}, "Deterministic",
                                                         {"time": 600.0}, "ConstantTime", {"value": 300.0})
    b.advanced.value = True
    assert any("[methane_sensor.reading]" in lbl for lbl, _ in b.target.options)
    assert "FailureTimeDistribution" in [v for _, v in b.event.options]
    b.advanced.value = False
    assert "FailureTimeDistribution" not in [v for _, v in b.event.options]
    p = ExperimentPanel(b, CFG)
    p.hours.value = 0.5
    p._on_run(None)
    assert p.experiment is not None and p.fault_pick.value == "F1"
    st = StatisticsPanel(b, CFG)
    st.n.value, st.hours.value = 2, 0.25
    st._on_run(None)
    assert st.stats["runs"] == 2
    matplotlib.pyplot.close("all")
