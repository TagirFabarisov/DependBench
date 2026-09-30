"""Results of an experiment in tabs: Overview, Signals, Fault propagation, Properties, Event & trace log, Statistics."""
from __future__ import annotations

import html
from typing import Any, Dict, List, Optional

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas  # noqa: E402
from PySide6.QtCore import Qt, Signal  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QProgressBar,  # noqa: E402
                               QPushButton, QScrollArea, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget,
                               QTextBrowser, QVBoxLayout, QWidget)

from ..viewer.experiment import Experiment  # noqa: E402
from ..viewer.labels import SIGNAL_LABELS, STATUS_LABELS, component_label, variable_label  # noqa: E402
from ..viewer.plots import plot_reach, plot_signals  # noqa: E402
from ..viewer.presentation import (chain_rows, fault_events, fault_title, minutes, overview, property_rows,  # noqa: E402
                                   statistics_tables, trace_rows)
from ..viewer.schematic import STYLES  # noqa: E402
from .schematic import SchematicScene, SchematicView  # noqa: E402

RESULT_COLOUR = {"SATISFIED": "#c8e6c9", "VIOLATED": "#ffcdd2"}


def _table(headers: List[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.horizontalHeader().setStretchLastSection(True)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QTableWidget.NoEditTriggers)
    t.setAlternatingRowColors(True)
    t.setWordWrap(True)
    return t


def _fill(t: QTableWidget, rows: List[List[Any]], colours: Optional[List[Optional[str]]] = None):
    t.setRowCount(0)
    t.setRowCount(len(rows))
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            item = QTableWidgetItem("" if v is None else str(v))
            if colours and colours[i]:
                item.setBackground(QColor(colours[i]))
            t.setItem(i, j, item)
    t.resizeColumnsToContents()
    for j in range(t.columnCount()):
        if t.columnWidth(j) > 520:
            t.setColumnWidth(j, 520)
    t.resizeRowsToContents()


class ResultsPanel(QWidget):
    """Shows one Experiment. The schematic scene is shared with the main system view."""
    statistics_requested = Signal(dict)     # {"n": int, "first_seed": int, "hours": float}

    def __init__(self, scene: SchematicScene, parent=None):
        super().__init__(parent)
        self.scene = scene
        self.experiment: Optional[Experiment] = None
        self.advanced = False
        self._signal_fig = None
        self._build()

    # ------------------------------------------------------------------ construction
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 6)
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Results</b>"))
        top.addSpacing(16)
        top.addWidget(QLabel("Highlight fault:"))
        self.fault_pick = QComboBox()
        self.fault_pick.setMinimumWidth(520)
        self.fault_pick.currentIndexChanged.connect(self._show_fault)
        top.addWidget(self.fault_pick)
        top.addStretch(1)
        lay.addLayout(top)
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)

        # Overview
        ov = QSplitter(Qt.Horizontal)
        self.overview = QTextBrowser()
        self.overview.setOpenExternalLinks(False)
        self.overview.setHtml("<p style='color:#607d8b'>Run an experiment to see what happened.</p>")
        ov.addWidget(self.overview)
        self.overview_view = SchematicView(self.scene)
        ov.addWidget(self.overview_view)
        ov.setSizes([500, 700])
        self.tabs.addTab(ov, "Overview")

        # Signals
        sig = QWidget(); sl = QVBoxLayout(sig); sl.setContentsMargins(0, 0, 0, 0)
        self.signal_toggles = QHBoxLayout()
        self.signal_toggles.addWidget(QLabel("Show:"))
        self._toggles: Dict[str, QCheckBox] = {}
        for key, label in SIGNAL_LABELS.items():
            if key in ("controller state", "stuck flag"):
                continue
            cb = QCheckBox(label); cb.setChecked(True)
            cb.toggled.connect(self._apply_toggles)
            self._toggles[label] = cb
            self.signal_toggles.addWidget(cb)
        self.signal_toggles.addStretch(1)
        sl.addLayout(self.signal_toggles)
        self.signal_scroll = QScrollArea(); self.signal_scroll.setWidgetResizable(True)
        self.signal_scroll.setFrameShape(QFrame.NoFrame)
        self.signal_holder = QLabel("<p style='color:#607d8b'>Run an experiment to see the signals.</p>")
        self.signal_holder.setAlignment(Qt.AlignTop)
        self.signal_scroll.setWidget(self.signal_holder)
        sl.addWidget(self.signal_scroll, 1)
        self.tabs.addTab(sig, "Signals")

        # Fault propagation
        prop = QSplitter(Qt.Vertical)
        self.prop_view = SchematicView(self.scene)
        prop.addWidget(self.prop_view)
        lower = QWidget(); ll = QVBoxLayout(lower); ll.setContentsMargins(0, 0, 0, 0)
        self.chain_title = QLabel("")
        self.chain_title.setStyleSheet("font-weight:bold")
        ll.addWidget(self.chain_title)
        self.chain = _table(["Time", "Component", "What happened", "Status"])
        ll.addWidget(self.chain, 1)
        self.chain_stop = QLabel(""); self.chain_stop.setWordWrap(True)
        self.chain_stop.setStyleSheet("padding:4px; background:#fff3e0; border-radius:4px;")
        ll.addWidget(self.chain_stop)
        prop.addWidget(lower)
        prop.setSizes([380, 320])
        self.tabs.addTab(prop, "Fault propagation")

        # Properties
        self.props = _table(["Property", "Result", "Requirement", "First violation", "Details", "Margin"])
        self.tabs.addTab(self.props, "Properties")

        # Event & trace log
        log = QWidget(); lg = QVBoxLayout(log); lg.setContentsMargins(0, 0, 0, 0)
        lg.addWidget(QLabel("<b>Fault-injection events</b>"))
        self.events = _table(["Time", "Fault", "Event", "Target"])
        self.events.setMaximumHeight(140)
        lg.addWidget(self.events)
        filters = QHBoxLayout()
        self.f_component = QComboBox(); self.f_component.addItem("all components", "")
        self.f_event = QComboBox(); self.f_event.addItem("all events", "")
        self.f_fault = QComboBox(); self.f_fault.addItem("any fault influence", "")
        self.f_from = QDoubleSpinBox(); self.f_from.setRange(0, 1e6); self.f_from.setSuffix(" min")
        self.f_to = QDoubleSpinBox(); self.f_to.setRange(0, 1e6); self.f_to.setValue(1e6); self.f_to.setSuffix(" min")
        self.f_show = QPushButton("Show records")
        self.f_show.clicked.connect(self._show_table)
        for w, lbl in [(self.f_component, "Component"), (self.f_event, "Event"), (self.f_fault, "Fault"), (self.f_from, "From"), (self.f_to, "To")]:
            filters.addWidget(QLabel(lbl)); filters.addWidget(w)
        filters.addWidget(self.f_show); filters.addStretch(1)
        lg.addLayout(filters)
        self.trace = _table(["Time", "Component", "Event", "Value", "Fault / influence"])
        lg.addWidget(self.trace, 1)
        self.trace_note = QLabel(""); self.trace_note.setStyleSheet("color:#607d8b")
        lg.addWidget(self.trace_note)
        self.tabs.addTab(log, "Event & trace log")

        # Statistics
        st = QWidget(); stl = QVBoxLayout(st); stl.setContentsMargins(0, 0, 0, 0)
        stl.addWidget(QLabel("The current campaign over many seeds. Each seed is a different realisation of the inflow, "
                             "the methane bursts, the initial conditions and any random fault activation."))
        ctl = QHBoxLayout()
        self.st_n = QSpinBox(); self.st_n.setRange(1, 100000); self.st_n.setValue(50)
        self.st_seed = QSpinBox(); self.st_seed.setRange(0, 10_000_000); self.st_seed.setValue(100)
        self.st_hours = QDoubleSpinBox(); self.st_hours.setRange(0.05, 48); self.st_hours.setValue(2.0); self.st_hours.setSuffix(" h")
        self.st_run = QPushButton("Run over seeds")
        self.st_run.clicked.connect(lambda: self.statistics_requested.emit(
            {"n": self.st_n.value(), "first_seed": self.st_seed.value(), "hours": self.st_hours.value()}))
        self.st_progress = QProgressBar(); self.st_progress.setVisible(False)
        for w, lbl in [(self.st_n, "Runs"), (self.st_seed, "First seed"), (self.st_hours, "Duration")]:
            ctl.addWidget(QLabel(lbl)); ctl.addWidget(w)
        ctl.addWidget(self.st_run); ctl.addWidget(self.st_progress, 1)
        stl.addLayout(ctl)
        self.st_split = QSplitter(Qt.Vertical)
        self.st_faults = _table(["Fault", "Activated", "Produced a data error", "Reached the controller", "Reached the pump",
                                 "Reached the sump", "Median time to sump"])
        self.st_props = _table(["Property", "Probability of violation", "Median margin", "Margin means"])
        self.st_split.addWidget(self.st_faults); self.st_split.addWidget(self.st_props)
        self.st_canvas_holder = QWidget(); QVBoxLayout(self.st_canvas_holder).setContentsMargins(0, 0, 0, 0)
        st_scroll = QScrollArea(); st_scroll.setWidgetResizable(True); st_scroll.setFrameShape(QFrame.NoFrame)
        st_scroll.setWidget(self.st_canvas_holder)
        self.st_split.addWidget(st_scroll)
        self.st_split.setSizes([140, 140, 360])
        stl.addWidget(self.st_split, 1)
        self.tabs.addTab(st, "Statistics")

    # ------------------------------------------------------------------ showing an experiment
    def show_experiment(self, exp: Experiment):
        self.experiment = exp
        self.fault_pick.blockSignals(True)
        self.fault_pick.clear()
        for f in exp.fault_names:
            self.fault_pick.addItem(fault_title(exp.spec_of(f), f), f)
        self.fault_pick.blockSignals(False)
        self.fault_pick.setEnabled(bool(exp.fault_names))
        self._show_properties()
        self._fill_filters()
        self._show_table()
        self._show_fault()

    @property
    def fault(self) -> Optional[str]:
        return self.fault_pick.currentData() if self.fault_pick.count() else None

    def _show_fault(self):
        exp = self.experiment
        if exp is None:
            return
        fault = self.fault
        status = exp.chains[fault]["status"] if fault else None
        title = f"Propagation of {fault_title(exp.spec_of(fault), fault)}" if fault else None
        self.scene.set_status(status, title)
        self._show_overview()
        self._show_signals()
        self._show_chain()

    def _show_overview(self):
        exp = self.experiment
        o = overview(exp)
        parts = [f"<p><b>Run duration:</b> {o['duration']} &nbsp; <b>Seed:</b> {o['seed']} &nbsp; "
                 f"<b>Faults injected:</b> {o['n_faults']}"
                 + ("" if o["compared"] or not o["n_faults"] else " &nbsp; <i>(no comparison run)</i>") + "</p>"]
        for f in o["faults"]:
            parts.append(f"<p><b>{html.escape(f['title'])}</b><br>" + "<br>".join(html.escape(l) for l in f["lines"]) + "</p>")
        if o["violated"]:
            parts.append("<p><b style='color:#b71c1c'>Violated:</b><br>" + "<br>".join("&nbsp;&nbsp;" + html.escape(v) for v in o["violated"]) + "</p>")
        parts.append("<p><b style='color:#2e7d32'>Satisfied:</b><br>" + "<br>".join("&nbsp;&nbsp;" + html.escape(v) for v in o["satisfied"]) + "</p>")
        parts.append(f"<p><b>Pump:</b> {html.escape(o['pump'])}</p>")
        self.overview.setHtml("<div style='font-size:13px'>" + "".join(parts) + "</div>")

    def _show_signals(self):
        exp = self.experiment
        if self._signal_fig is not None:
            plt.close(self._signal_fig)
        titles = {f: fault_title(exp.spec_of(f), f) for f in exp.fault_names}
        fig = plot_signals(exp.trace, exp.campaign, exp.nominal, self.fault, exp.verdicts, fault_labels=titles)
        self._signal_fig = fig
        canvas = FigureCanvas(fig)
        w, h = fig.get_size_inches()
        canvas.setMinimumSize(int(w * 90), int(h * 90))
        self.signal_scroll.takeWidget()
        self.signal_scroll.setWidget(canvas)
        self._apply_toggles()

    def _apply_toggles(self):
        fig = self._signal_fig
        if fig is None:
            return
        for ax in fig.axes[1:]:
            for line in ax.get_lines():
                lbl = line.get_label()
                if lbl in self._toggles:
                    line.set_visible(self._toggles[lbl].isChecked())
            leg = ax.get_legend()
            if leg is not None:
                for txt, handle in zip(leg.get_texts(), leg.legend_handles):
                    if txt.get_text() in self._toggles:
                        vis = self._toggles[txt.get_text()].isChecked()
                        handle.set_alpha(1.0 if vis else 0.2)
                        txt.set_alpha(1.0 if vis else 0.3)
        fig.canvas.draw_idle()

    def _show_chain(self):
        exp = self.experiment
        fault = self.fault
        if not fault:
            self.chain_title.setText("No fault in this campaign (fault-free run)")
            _fill(self.chain, [])
            self.chain_stop.setText("")
            return
        c = chain_rows(exp, fault)
        self.chain_title.setText(f"{c['title']} — activated at {c['activation']}" if c["activated"] else f"{c['title']} — never activated")
        rows = [[r["time"], r["label"], r["what"], STATUS_LABELS.get(r["status"], r["status"])] for r in c["rows"]]
        colours = [STYLES[r["status"]]["fc"] if r["status"] in STYLES else None for r in c["rows"]]
        _fill(self.chain, rows, colours)
        if c["stop"]:
            self.chain_stop.setText(f"STOP — {c['stop']}")
        elif c["reached_physical_state"]:
            self.chain_stop.setText("Reached the physical state: the water level followed a different course than in the comparison run."
                                    if c["compared"] else "Reached the physical state.")
        else:
            self.chain_stop.setText("")
        self.chain_stop.setVisible(bool(self.chain_stop.text()))
        if not c["compared"]:
            self.chain_stop.setText((self.chain_stop.text() + "\n" if self.chain_stop.text() else "")
                                    + "(run with the comparison box ticked to tell 'carried the error' from 'behaved differently')")
            self.chain_stop.setVisible(True)

    def _show_properties(self):
        rows = property_rows(self.experiment, self.advanced)
        _fill(self.props, [[r["property"], r["result"], r["requirement"], r["first"], r["details"], r.get("margin", "")] for r in rows],
              [RESULT_COLOUR.get(r["result"]) for r in rows])
        if self.advanced:
            for i, r in enumerate(rows):
                self.props.item(i, 0).setToolTip(str(r.get("raw", "")))

    def _fill_filters(self):
        exp = self.experiment
        for combo, entries in [(self.f_component, [(component_label(c) + (f"  [{c}]" if self.advanced else ""), c) for c in exp.trace.components()]),
                               (self.f_fault, [(fault_title(exp.spec_of(f), f), f) for f in exp.fault_names])]:
            first = combo.itemText(0)
            combo.blockSignals(True); combo.clear(); combo.addItem(first, "")
            for lbl, val in entries:
                combo.addItem(lbl, val)
            combo.blockSignals(False)
        seen = []
        for r in exp.trace.records:
            key = (r.component, r.variable)
            if r.variable not in [v for _, v in seen]:
                seen.append((variable_label(r.component, r.variable) + (f"  [{r.variable}]" if self.advanced else ""), r.variable))
        self.f_event.blockSignals(True); self.f_event.clear(); self.f_event.addItem("all events", "")
        for lbl, v in sorted(seen):
            self.f_event.addItem(lbl, v)
        self.f_event.blockSignals(False)
        _fill(self.events, [[e["time"], fault_title(exp.spec_of(e["fault"]), e["fault"]), e["event"], e["target"]]
                            for e in fault_events(exp)])

    def _show_table(self):
        exp = self.experiment
        if exp is None:
            return
        rows = trace_rows(exp, component=self.f_component.currentData() or None, variable=self.f_event.currentData() or None,
                          fault=self.f_fault.currentData() or None, t_from=self.f_from.value() * 60, t_to=self.f_to.value() * 60)
        if self.advanced:
            self.trace.setColumnCount(7)
            self.trace.setHorizontalHeaderLabels(["Time", "Component", "Event", "Value", "Fault / influence", "component id", "variable"])
            _fill(self.trace, [[r["time"], r["component"], r["event"], r["value"], r["faults"], r["component_id"], r["variable"]] for r in rows])
        else:
            self.trace.setColumnCount(5)
            self.trace.setHorizontalHeaderLabels(["Time", "Component", "Event", "Value", "Fault / influence"])
            _fill(self.trace, [[r["time"], r["component"], r["event"], r["value"], r["faults"]] for r in rows])
        self.trace_note.setText(f"{len(rows)} records shown" + (" (first 2000)" if len(rows) >= 2000 else "")
                                + f" of {len(exp.trace)} in the trace")

    # ------------------------------------------------------------------ statistics
    def set_statistics_running(self, running: bool):
        self.st_run.setEnabled(not running)
        self.st_progress.setVisible(running)
        self.st_progress.setValue(0)

    def statistics_progress(self, i: int, n: int):
        self.st_progress.setMaximum(n); self.st_progress.setValue(i)

    def show_statistics(self, stats: Dict[str, Any], specs):
        t = statistics_tables(stats, specs)
        rows = [[f["title"], f"{f['activated']:.2f}", f"{f['data_error']:.2f}", f"{f['reach'].get('Pump controller', 0):.2f}",
                 f"{f['reach'].get('Pump', 0):.2f}", f"{f['reach'].get('Sump (water)', 0):.2f}",
                 minutes(f["time_to_reach"].get("Sump (water)")) if f["time_to_reach"].get("Sump (water)") is not None else "–"]
                for f in t["faults"]]
        _fill(self.st_faults, rows)
        _fill(self.st_props, [[p["property"], f"{p['violated']:.2f}", "" if p["median_margin"] is None else f"{p['median_margin']:.3g}", p["margin_means"]]
                              for p in t["properties"]])
        lay = self.st_canvas_holder.layout()
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if t["faults"]:
            fig = plot_reach(stats, {f["name"]: f["title"] for f in t["faults"]})
            canvas = FigureCanvas(fig)
            w, h = fig.get_size_inches()
            canvas.setMinimumSize(int(w * 90), int(h * 90))
            lay.addWidget(canvas)
        self.tabs.setCurrentIndex(5)

    # ------------------------------------------------------------------ state
    def set_advanced(self, on: bool):
        self.advanced = bool(on)
        if self.experiment is not None:
            self._show_properties()
            self._fill_filters()
            self._show_table()
