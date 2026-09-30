"""The desktop viewer, driven without a display (Qt offscreen platform)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
import matplotlib  # noqa: E402

matplotlib.use("Agg")

from PySide6.QtWidgets import QApplication  # noqa: E402

from riskcps import StationConfig  # noqa: E402
from riskcps.viewer import FaultSpec, run_experiment  # noqa: E402
from riskcps.viewer_app import MainWindow  # noqa: E402

CFG = StationConfig()


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app):
    w = MainWindow(CFG)
    w.show()
    app.processEvents()
    yield w
    w.close()


def _set(panel, section, name, value):
    for sec, f, w in panel._fields:
        if sec == section and f.name == name:
            w.setValue(value)
            return
    raise KeyError((section, name))


def test_clicking_the_schematic_preselects_the_target_and_the_form_builds_a_real_spec(window):
    c = window.campaign
    window._component_clicked("methane_sensor")
    assert c.point == "methane_sensor.reading" and c.group.currentText() == "Sensing"
    assert c.target.currentText() == "Methane sensor reading"             # no identifier in the normal view
    assert [c.ftype.itemData(i) for i in range(c.ftype.count())] == TARGET_TYPES("methane_sensor.reading")
    c.ftype.setCurrentIndex(c.ftype.findData("StuckAt"))
    _set(c, "fault", "value", 0.2)
    _set(c, "event", "time", 600.0)
    _set(c, "effect", "value", 300.0)
    c.name.setText("Methane sensor stuck low")
    c._on_add()
    assert c.specs == [FaultSpec("methane_sensor.reading", "StuckAt", {"value": 0.2}, "Deterministic", {"time": 600.0},
                                 "ConstantTime", {"value": 300.0}, None, "Methane sensor stuck low")]
    window._component_clicked("link.controller->pump")
    assert c.point == "link.controller->pump"
    assert [c.ftype.itemData(i) for i in range(c.ftype.count())] == ["Delay", "PacketLoss"]
    # the station configuration is not touched by the GUI
    assert window.config == StationConfig()


def TARGET_TYPES(point):
    from riskcps.viewer.labels import TARGETS
    return list(TARGETS[point].fault_types)


def test_edit_duplicate_remove_and_advanced_view(window):
    c = window.campaign
    window._component_clicked("pump")
    c.ftype.setCurrentIndex(c.ftype.findData("Gain"))
    _set(c, "fault", "value", 0.5)
    c._on_add()
    c.duplicate_fault(0)
    assert len(c.specs) == 2 and c.specs[1].fault_params == {"value": 0.5}
    c.edit_fault(1)
    assert c.add.text() == "Update fault" and c.point == "pump.capacity" and c.ftype.currentData() == "Gain"
    _set(c, "fault", "value", 0.0)
    c._on_add()
    assert c.specs[1].fault_params == {"value": 0.0} and c.add.text() == "Add to campaign"
    c.remove_fault(0)
    assert len(c.specs) == 1
    window.advanced_action.setChecked(True)
    assert "[pump.capacity]" in c.target.currentText() and "[Gain]" in c.ftype.currentText()
    assert "FailureTimeDistribution" in [c.event.itemData(i) for i in range(c.event.count())]
    window.advanced_action.setChecked(False)
    assert "[" not in c.target.currentText()
    c.clear_campaign()
    assert c.specs == [] and c.empty_label.isVisible()


def test_results_show_an_experiment_run_through_the_same_api(window, app):
    specs = [FaultSpec("methane_sensor.reading", "StuckAt", {"value": 0.2}, "Deterministic", {"time": 411.0},
                       "ConstantTime", {"value": 900.0}, title="Methane sensor stuck low"),
             FaultSpec("link.controller->pump", "PacketLoss", {"value": 1.0}, "Deterministic", {"time": 100.0},
                       "ConstantTime", {"value": 60.0}, title="Pump command lost")]
    exp = run_experiment(specs, 1, 3600.0, CFG)
    window._experiment_done(exp)
    app.processEvents()
    r = window.results
    assert r.fault_pick.count() == 2 and r.fault_pick.itemText(0) == "F1 — Methane sensor stuck low"
    assert "Violated" in r.overview.toHtml() and "methane_sensor.reading" not in r.overview.toPlainText()
    assert r.props.rowCount() == 5 and r.props.item(0, 0).text() == "Methane safety"
    assert window.scene._status["sump"] == "consequence" and window.scene._status["methane_sensor"] == "origin"
    assert r.chain.rowCount() == 6 and r.chain.item(0, 2).text() == "Erroneous reading produced: 0.2 % CH₄"
    r.fault_pick.setCurrentIndex(1)
    app.processEvents()
    assert window.scene._status["link.controller->pump"] == "origin" and window.scene._status["pump"] == "not_reached"
    assert r.chain.rowCount() == 1 and r.chain_stop.text().startswith("STOP")
    assert r.trace.rowCount() > 0 and r.trace.columnCount() == 5
    window.advanced_action.setChecked(True)
    app.processEvents()
    assert r.trace.columnCount() == 7
    window.advanced_action.setChecked(False)


def test_worker_runs_the_experiment_off_the_gui_thread(window, app):
    c = window.campaign
    window._component_clicked("water_sensor")
    c.ftype.setCurrentIndex(c.ftype.findData("Freeze"))
    _set(c, "event", "time", 100.0)
    _set(c, "effect", "value", 200.0)
    c._on_add()
    c.hours.setValue(0.25)
    window.run_experiment()
    assert not c.run.isEnabled()
    assert window._worker.wait(60000)
    app.processEvents()
    assert c.run.isEnabled() and window.results.experiment is not None
    assert window.results.experiment.fault_names == ["F1"]
