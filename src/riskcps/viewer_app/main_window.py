"""The main window: experiment setup on the left, the system view on the right, results below."""
from __future__ import annotations

import datetime as dt
import os
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QFileDialog, QLabel, QMainWindow, QMenu, QMessageBox, QSplitter, QVBoxLayout, QWidget)

from ..station import StationConfig
from ..viewer.experiment import run_experiment
from ..viewer.labels import TARGETS, target_label
from ..viewer.stats import multi_seed
from .campaign_panel import CampaignPanel
from .results import ResultsPanel
from .schematic import SchematicScene, SchematicView
from .worker import Worker

INTRO = ("RiskCPS models an underground pump station: a <b>sump</b> collecting water, a <b>pump</b> draining it, "
         "a mine atmosphere in which <b>methane</b> accumulates, a <b>water-level sensor</b> and a <b>methane sensor</b> "
         "reporting over communication links to a <b>supervisory pump controller</b>, which sends its on/off command to "
         "the pump. The controller pumps when the water requires it and the methane permits it. Inflow, methane bursts "
         "and initial conditions are random and set by the run seed. "
         "<b>Click a component</b> to inject a fault there, build a campaign, run, and inspect the signals, the "
         "propagation of each fault and the safety and dependability properties.")


class MainWindow(QMainWindow):
    def __init__(self, config: Optional[StationConfig] = None):
        super().__init__()
        self.config = config or StationConfig()
        self.setWindowTitle("RiskCPS — Mine Pump Case Study")
        self.resize(1500, 950)
        self.scene = SchematicScene(self)
        self.campaign = CampaignPanel(self.config)
        self.results = ResultsPanel(self.scene)
        self._worker: Optional[Worker] = None
        self._build()
        self.scene.on_component_clicked(self._component_clicked)
        self.campaign.run_requested.connect(self.run_experiment)
        self.campaign.campaign_changed.connect(lambda: self.statusBar().showMessage(
            f"{len(self.campaign.specs)} fault(s) in the campaign" if self.campaign.specs else "Fault-free / nominal experiment"))
        self.results.statistics_requested.connect(self.run_statistics)
        self.statusBar().showMessage("Ready. Click a component on the schematic or build a fault on the left, then run.")

    def _build(self):
        central = QSplitter(Qt.Horizontal)
        central.addWidget(self.campaign)
        right = QSplitter(Qt.Vertical)
        system = QWidget()
        sl = QVBoxLayout(system)
        sl.setContentsMargins(6, 4, 6, 0)
        self.intro = QLabel(INTRO)
        self.intro.setWordWrap(True)
        self.intro.setStyleSheet("background:#eef3f8; padding:8px; border-radius:6px; font-size:12px;")
        sl.addWidget(self.intro)
        self.system_view = SchematicView(self.scene)
        sl.addWidget(self.system_view, 1)
        right.addWidget(system)
        right.addWidget(self.results)
        right.setSizes([480, 470])
        central.addWidget(right)
        central.setSizes([470, 1030])
        self.setCentralWidget(central)

        file_menu = self.menuBar().addMenu("&File")
        save = QAction("Save experiment…", self); save.setShortcut("Ctrl+S"); save.triggered.connect(self.save_experiment)
        file_menu.addAction(save)
        quit_ = QAction("Quit", self); quit_.setShortcut("Ctrl+Q"); quit_.triggered.connect(self.close)
        file_menu.addAction(quit_)
        view = self.menuBar().addMenu("&View")
        self.advanced_action = QAction("Advanced / technical view", self, checkable=True)
        self.advanced_action.setToolTip("Show internal identifiers (injection points, FIBlock class names, raw trace variables)")
        self.advanced_action.toggled.connect(self.set_advanced)
        view.addAction(self.advanced_action)
        self.intro_action = QAction("Show case-study introduction", self, checkable=True, checked=True)
        self.intro_action.toggled.connect(self.intro.setVisible)
        view.addAction(self.intro_action)
        help_menu = self.menuBar().addMenu("&Help")
        about = QAction("About this case study", self); about.triggered.connect(self.about)
        help_menu.addAction(about)

    # ------------------------------------------------------------------ interactions
    def _component_clicked(self, component: str):
        points = [p for p, t in TARGETS.items() if t.component == component]
        if not points:
            self.statusBar().showMessage(f"No fault can be injected at this element.")
            return
        if len(points) == 1:
            self.campaign.select_target(points[0])
            self.statusBar().showMessage(f"Target selected: {target_label(points[0])}. Choose the fault on the left.")
            return
        menu = QMenu(self)
        for p in points:
            menu.addAction(f"Inject fault: {target_label(p)}", lambda p=p: self.campaign.select_target(p))
        menu.exec(self.cursor().pos())

    def set_advanced(self, on: bool):
        self.campaign.set_advanced(on)
        self.results.set_advanced(on)

    def about(self):
        QMessageBox.information(self, "RiskCPS — Mine Pump Case Study", INTRO.replace("<b>", "").replace("</b>", ""))

    # ------------------------------------------------------------------ running
    def run_experiment(self):
        if self._worker is not None and self._worker.isRunning():
            return
        specs = list(self.campaign.specs)
        seed, hours, compare = self.campaign.seed.value(), self.campaign.hours.value(), self.campaign.compare.isChecked()
        self.campaign.set_running(True, "running…")
        self.statusBar().showMessage("Running the experiment…")

        def job(progress):
            return run_experiment(specs, seed, hours * 3600.0, self.config, compare=compare, progress=progress)

        self._worker = Worker(job, self)
        self._worker.progress.connect(lambda i, n: self.campaign.set_running(True, f"running {i}/{n}…"))
        self._worker.done.connect(self._experiment_done)
        self._worker.failed.connect(self._failed)
        self._worker.start()

    def _experiment_done(self, exp):
        self.campaign.set_running(False, f"done: {len(exp.trace)} trace records")
        self.results.show_experiment(exp)
        self.results.tabs.setCurrentIndex(0)
        self.statusBar().showMessage("Experiment finished. See the Overview.")

    def _failed(self, text: str):
        self.campaign.set_running(False, "failed")
        self.results.set_statistics_running(False)
        QMessageBox.critical(self, "Run failed", text)

    def run_statistics(self, params: dict):
        if self._worker is not None and self._worker.isRunning():
            return
        specs = list(self.campaign.specs)
        seeds = list(range(params["first_seed"], params["first_seed"] + params["n"]))
        until = params["hours"] * 3600.0
        self.results.set_statistics_running(True)
        self.campaign.set_running(True, "running statistics…")

        def job(progress):
            return multi_seed(specs, seeds, until, self.config, progress)

        self._worker = Worker(job, self)
        self._worker.progress.connect(self.results.statistics_progress)
        self._worker.done.connect(lambda stats: self._statistics_done(stats, specs))
        self._worker.failed.connect(self._failed)
        self._worker.start()

    def _statistics_done(self, stats, specs):
        from ..viewer.campaign_builder import named
        self.results.set_statistics_running(False)
        self.campaign.set_running(False, "")
        self.results.show_statistics(stats, named(specs))
        self.statusBar().showMessage(f"Statistics over {stats['runs']} runs finished.")

    # ------------------------------------------------------------------ saving
    def save_experiment(self):
        exp = self.results.experiment
        if exp is None:
            QMessageBox.information(self, "Save experiment", "Run an experiment first.")
            return
        default = os.path.join(os.getcwd(), "test_runs")
        folder = QFileDialog.getExistingDirectory(self, "Choose a folder for this experiment", default)
        if not folder:
            return
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        target = os.path.join(folder, f"experiment_seed{exp.seed}_{stamp}")
        exp.save(target)
        with open(os.path.join(target, "README.md"), "w") as f:
            f.write("# Saved RiskCPS experiment\n\n`analysis/` holds the report and figures for people; `machine/` holds "
                    "run.json (seed, duration, fault specifications, FIBlock campaign specification, verdicts, propagation "
                    "chains) and the trace(s) as CSV. `run.json` is sufficient to reproduce the experiment with "
                    "`riskcps.viewer.run_experiment`.\n")
        self.statusBar().showMessage(f"Saved to {target}")
