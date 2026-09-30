"""Experiment setup: seed and duration, the Fault Injection (FI) Campaign builder, the campaign cards, Run."""
from __future__ import annotations

import ast
import html
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from ..station import StationConfig
from ..viewer.campaign_builder import FaultSpec, catalogue
from ..viewer.labels import ACTIVATION_MODES, DURATION_MODES, FAULT_TYPES, TARGETS, target_label, targets_by_group
from ..viewer.presentation import Field, fault_card, fault_types_for, field_label, options, parameter_fields

NOTE_STYLE = "color:#607d8b; font-size:11px;"


def _note(text: str = "") -> QLabel:
    lbl = QLabel(text)
    lbl.setWordWrap(True)
    lbl.setStyleSheet(NOTE_STYLE)
    return lbl


def _parse(text: str):
    text = text.strip()
    if text == "":
        return None
    try:
        return ast.literal_eval(text)
    except Exception:
        return text


class FaultCardWidget(QFrame):
    """One fault of the campaign as a readable card with Edit / Duplicate / Remove."""

    def __init__(self, index: int, spec: FaultSpec, advanced: bool, owner: "CampaignPanel"):
        super().__init__()
        self.index = index
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet("QFrame { background: #fafafa; border: 1px solid #cfd8dc; border-radius: 6px; }"
                           "QLabel { border: none; background: transparent; }")
        card = fault_card(spec, spec.name or f"F{index + 1}", advanced)
        rows = "".join(f"<tr><td style='color:#607d8b;padding-right:10px'>{html.escape(r['label'])}</td>"
                       f"<td>{html.escape(r['value'])}</td></tr>" for r in card["rows"])
        text = f"<b>{html.escape(card['title'])}</b><table style='font-size:12px'>{rows}</table>"
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lbl = QLabel(text)
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(lbl)
        if advanced:
            raw = QLabel(card["raw"])
            raw.setWordWrap(True)
            raw.setStyleSheet("color:#607d8b; font-family: Menlo, monospace; font-size:11px;")
            raw.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lay.addWidget(raw)
        buttons = QHBoxLayout()
        for name, fn in [("Edit", owner.edit_fault), ("Duplicate", owner.duplicate_fault), ("Remove", owner.remove_fault)]:
            b = QPushButton(name)
            b.setFlat(True)
            b.setStyleSheet("QPushButton { color:#1565c0; border:none; }")
            b.clicked.connect(lambda _=False, fn=fn, i=index: fn(i))
            buttons.addWidget(b)
        buttons.addStretch(1)
        lay.addLayout(buttons)


class CampaignPanel(QWidget):
    """The left-hand experiment console. Holds ``specs`` (the campaign) as plain FaultSpec objects."""
    run_requested = Signal()
    campaign_changed = Signal()
    advanced_toggled = Signal(bool)

    def __init__(self, config: Optional[StationConfig] = None, parent=None):
        super().__init__(parent)
        self.config = config or StationConfig()
        self.cat = catalogue(self.config)
        self.specs: List[FaultSpec] = []
        self.advanced = False
        self._editing: Optional[int] = None
        self._fields: List[tuple] = []          # (section, Field, widget)
        self._build()

    # ------------------------------------------------------------------ construction
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumWidth(440)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        lay = QVBoxLayout(body)
        lay.setSpacing(8)

        title = QLabel("<h3 style='margin:0'>Experiment setup</h3>")
        lay.addWidget(title)
        run_box = QGroupBox("Run")
        form = QFormLayout(run_box)
        self.seed = QSpinBox(); self.seed.setRange(0, 10_000_000); self.seed.setValue(1)
        self.hours = QDoubleSpinBox(); self.hours.setRange(0.05, 48.0); self.hours.setSingleStep(0.5); self.hours.setValue(2.0)
        self.hours.setSuffix(" h")
        self.compare = QCheckBox("Also run without the faults, for comparison")
        self.compare.setChecked(True)
        self.compare.setToolTip("Runs the same seed without any fault and, with several faults, once per fault with only that "
                                "fault removed. This is what tells 'received erroneous data' from 'behaved differently'.")
        form.addRow("Seed", self.seed)
        form.addRow("Simulation duration", self.hours)
        form.addRow(self.compare)
        lay.addWidget(run_box)

        fi = QGroupBox("Fault Injection (FI) Campaign")
        fl = QVBoxLayout(fi)
        fl.addWidget(_note("Build each fault in five steps and add it to the campaign. Clicking a component on the "
                           "schematic selects it as the target. An empty campaign is a fault-free run."))
        fl.addWidget(QLabel("<b>1. Where?</b>"))
        self.group = QComboBox(); self.target = QComboBox()
        self.groups = targets_by_group(self.cat["points"])
        self.group.addItems(list(self.groups))
        row = QHBoxLayout(); row.addWidget(self.group, 2); row.addWidget(self.target, 3); fl.addLayout(row)
        self.target_note = _note(); fl.addWidget(self.target_note)
        fl.addWidget(QLabel("<b>2. What fault?</b>"))
        self.ftype = QComboBox(); fl.addWidget(self.ftype)
        self.ftype_note = _note(); fl.addWidget(self.ftype_note)
        fl.addWidget(QLabel("<b>3. When does it activate?</b>"))
        self.event = QComboBox(); fl.addWidget(self.event)
        self.event_note = _note(); fl.addWidget(self.event_note)
        fl.addWidget(QLabel("<b>4. How long does it last?</b>"))
        self.effect = QComboBox(); fl.addWidget(self.effect)
        self.effect_note = _note(); fl.addWidget(self.effect_note)
        fl.addWidget(QLabel("<b>5. Fault parameters</b>"))
        self.params_holder = QVBoxLayout()
        self.params_holder.setContentsMargins(0, 0, 0, 0)
        fl.addLayout(self.params_holder)
        self.params_box = None
        self.name = QLineEdit(); self.name.setPlaceholderText("optional title, e.g. Methane sensor stuck low")
        fl.addWidget(self.name)
        brow = QHBoxLayout()
        self.add = QPushButton("Add to campaign"); self.add.setDefault(True)
        self.cancel = QPushButton("Cancel edit"); self.cancel.setVisible(False)
        brow.addWidget(self.add); brow.addWidget(self.cancel); brow.addStretch(1)
        fl.addLayout(brow)
        lay.addWidget(fi)

        camp = QGroupBox("Campaign")
        self.cards_layout = QVBoxLayout(camp)
        self.empty_label = _note("Fault-free / nominal experiment (no faults in the campaign)")
        self.cards_layout.addWidget(self.empty_label)
        self.clear = QPushButton("Clear campaign"); self.clear.setFlat(True)
        self.clear.setStyleSheet("QPushButton { color:#1565c0; border:none; text-align:left; }")
        self.cards_layout.addWidget(self.clear)
        lay.addWidget(camp)

        self.run = QPushButton("Run experiment")
        self.run.setStyleSheet("QPushButton { background:#2e7d32; color:white; font-weight:bold; padding:8px; border-radius:4px; }"
                               "QPushButton:disabled { background:#9e9e9e; }")
        lay.addWidget(self.run)
        self.status = _note("")
        lay.addWidget(self.status)
        lay.addStretch(1)

        for combo in (self.group, self.target, self.ftype, self.event, self.effect):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(20)
        self.group.currentIndexChanged.connect(self._fill_targets)
        self.target.currentIndexChanged.connect(self._fill_types)
        self.ftype.currentIndexChanged.connect(self._fill_params)
        self.event.currentIndexChanged.connect(self._fill_params)
        self.effect.currentIndexChanged.connect(self._fill_params)
        self.add.clicked.connect(self._on_add)
        self.cancel.clicked.connect(self._cancel_edit)
        self.clear.clicked.connect(self.clear_campaign)
        self.run.clicked.connect(self.run_requested.emit)
        self._fill_targets()
        self._fill_modes()

    # ------------------------------------------------------------------ filling the steps
    def _label(self, table, key: str) -> str:
        from ..viewer.labels import option_label
        return f"{option_label(table, key)}  [{key}]" if self.advanced else option_label(table, key)

    def _fill_targets(self):
        self.target.blockSignals(True)
        self.target.clear()
        for p in self.groups.get(self.group.currentText(), []):
            self.target.addItem(f"{target_label(p)}  [{p}]" if self.advanced else target_label(p), p)
        self.target.blockSignals(False)
        self._fill_types()

    @property
    def point(self) -> Optional[str]:
        return self.target.currentData()

    def _fill_types(self):
        p = self.point
        t = TARGETS.get(p or "")
        self.target_note.setText((t.description + (f" Units: {t.units}." if t.units else "")) if t else "")
        allowed = fault_types_for(p or "", list(self.cat["types"]), self.advanced)
        current = self.ftype.currentData()
        self.ftype.blockSignals(True)
        self.ftype.clear()
        for k in allowed:
            self.ftype.addItem(self._label(FAULT_TYPES, k), k)
        if current in allowed:
            self.ftype.setCurrentIndex(allowed.index(current))
        self.ftype.blockSignals(False)
        self._fill_params()

    def _fill_modes(self):
        for combo, table, cat in [(self.event, ACTIVATION_MODES, self.cat["events"]), (self.effect, DURATION_MODES, self.cat["effects"])]:
            keys = options(table, list(cat), self.advanced)
            current = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for k in keys:
                combo.addItem(self._label(table, k), k)
            if current in keys:
                combo.setCurrentIndex(keys.index(current))
            combo.blockSignals(False)
        self._fill_params()

    def _fill_params(self):
        if self.params_box is not None:
            self.params_holder.removeWidget(self.params_box)
            self.params_box.hide()
            self.params_box.setParent(None)
            self.params_box.deleteLater()
        self.params_box = QWidget()
        self.params = QFormLayout(self.params_box)
        self.params.setContentsMargins(0, 0, 0, 0)
        self.params.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.params_holder.addWidget(self.params_box)
        self._fields = []
        for combo, table, cat, note, section in [
                (self.ftype, FAULT_TYPES, self.cat["types"], self.ftype_note, "fault"),
                (self.event, ACTIVATION_MODES, self.cat["events"], self.event_note, "event"),
                (self.effect, DURATION_MODES, self.cat["effects"], self.effect_note, "effect")]:
            key = combo.currentData()
            if key is None:
                continue
            o = table.get(key)
            note.setText(o.description if o else "")
            for f in parameter_fields(table, key, cat.get(key, {}), self.point, self.advanced):
                w = self._widget_for(f)
                label = field_label(f, self.advanced)
                if f.description:
                    w.setToolTip(f.description)
                self.params.addRow(label, w)
                self._fields.append((section, f, w))
        self.params_box.setVisible(bool(self._fields))
        self.params_box.update()

    @staticmethod
    def _widget_for(f: Field) -> QWidget:
        if f.kind == "bool":
            w = QCheckBox(); w.setChecked(bool(f.default)); return w
        if f.kind == "choice" and f.choices:
            w = QComboBox()
            for val, lbl in f.choices.items():
                w.addItem(lbl, val)
            if f.default in f.choices:
                w.setCurrentIndex(list(f.choices).index(f.default))
            return w
        if f.kind == "int":
            w = QSpinBox(); w.setRange(-10_000_000, 10_000_000); w.setValue(0 if f.default is None else int(f.default)); return w
        if f.kind == "float":
            w = QDoubleSpinBox(); w.setDecimals(4); w.setRange(-1e9, 1e9); w.setSingleStep(0.1)
            w.setValue(0.0 if f.default is None else float(f.default))
            if f.unit:
                w.setSuffix(f" {f.unit}" if f.unit not in ("x", "probability") else "")
            return w
        w = QLineEdit(); w.setText("" if f.default is None else repr(f.default)); w.setPlaceholderText("empty = default")
        return w

    @staticmethod
    def _read(w: QWidget):
        if isinstance(w, QCheckBox):
            return w.isChecked()
        if isinstance(w, QComboBox):
            return w.currentData()
        if isinstance(w, (QSpinBox, QDoubleSpinBox)):
            return w.value()
        return _parse(w.text())

    def _read_all(self) -> Dict[str, Dict[str, Any]]:
        out: Dict[str, Dict[str, Any]] = {"fault": {}, "event": {}, "effect": {}}
        for section, f, w in self._fields:
            v = self._read(w)
            if v is None:
                continue
            out[section][f.name] = v
        return out

    def current_spec(self) -> FaultSpec:
        p = self._read_all()
        return FaultSpec(self.point, self.ftype.currentData(), p["fault"], self.event.currentData(), p["event"],
                         self.effect.currentData(), p["effect"], None, self.name.text().strip() or None)

    # ------------------------------------------------------------------ campaign editing
    def _on_add(self):
        spec = self.current_spec()
        if self._editing is None:
            self.specs.append(spec)
        else:
            self.specs[self._editing] = spec
            self._editing = None
            self.add.setText("Add to campaign"); self.cancel.setVisible(False)
        self.name.clear()
        self._show_cards()
        self.campaign_changed.emit()

    def _cancel_edit(self):
        self._editing = None
        self.add.setText("Add to campaign"); self.cancel.setVisible(False)
        self.name.clear()

    def edit_fault(self, index: int):
        self.load_spec(self.specs[index])
        self._editing = index
        self.add.setText("Update fault"); self.cancel.setVisible(True)

    def duplicate_fault(self, index: int):
        sp = self.specs[index]
        self.specs.insert(index + 1, FaultSpec(sp.point, sp.fault_type, dict(sp.fault_params), sp.event, dict(sp.event_params),
                                               sp.effect, dict(sp.effect_params), None, (sp.title + " (copy)") if sp.title else None))
        self._show_cards(); self.campaign_changed.emit()

    def remove_fault(self, index: int):
        del self.specs[index]
        if self._editing == index:
            self._cancel_edit()
        self._show_cards(); self.campaign_changed.emit()

    def clear_campaign(self):
        self.specs = []
        self._cancel_edit()
        self._show_cards(); self.campaign_changed.emit()

    def load_spec(self, sp: FaultSpec):
        """Put a specification into the form (used by Edit)."""
        self.select_target(sp.point)
        i = self.ftype.findData(sp.fault_type)
        if i >= 0:
            self.ftype.setCurrentIndex(i)
        for combo, key in [(self.event, sp.event), (self.effect, sp.effect)]:
            j = combo.findData(key)
            if j >= 0:
                combo.setCurrentIndex(j)
        self._fill_params()
        values = {"fault": sp.fault_params, "event": sp.event_params, "effect": sp.effect_params}
        for section, f, w in self._fields:
            if f.name not in values[section]:
                continue
            v = values[section][f.name]
            if isinstance(w, QCheckBox):
                w.setChecked(bool(v))
            elif isinstance(w, QComboBox):
                k = w.findData(v)
                if k >= 0:
                    w.setCurrentIndex(k)
            elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
                w.setValue(v)
            else:
                w.setText(repr(v))
        self.name.setText(sp.title or "")

    def select_target(self, point: str) -> None:
        """Preselect an injection point (from a click on the schematic)."""
        for g, pts in self.groups.items():
            if point in pts:
                self.group.setCurrentIndex(list(self.groups).index(g))
                self.target.setCurrentIndex(pts.index(point))
                return

    def _show_cards(self):
        while self.cards_layout.count() > 2:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.empty_label.setVisible(not self.specs)
        for i, sp in enumerate(self.specs):
            self.cards_layout.insertWidget(i, FaultCardWidget(i, sp, self.advanced, self))

    # ------------------------------------------------------------------ state
    def set_advanced(self, on: bool):
        self.advanced = bool(on)
        self._fill_targets()
        self._fill_modes()
        self._show_cards()
        self.advanced_toggled.emit(self.advanced)

    def set_running(self, running: bool, text: str = ""):
        for w in (self.run, self.add, self.clear, self.seed, self.hours, self.compare):
            w.setEnabled(not running)
        self.run.setText("Running…" if running else "Run experiment")
        self.status.setText(text)
