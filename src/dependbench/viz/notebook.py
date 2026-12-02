"""Layer 3: an interactive panel for a Jupyter notebook.

    from dependbench.viz import notebook

    notebook.panel()                      # configure, run, inspect
    notebook.show(nominal, faulty)        # inspect results that already exist
    notebook.show(result)

In the panel a researcher chooses the architecture (the decisions of ``dbench.design_space()``), the operating
conditions (scenario, horizon, seed) and zero or more faults (an injection point that exists in the chosen
architecture, one of the fault types that point allows, a value, a start time and a duration), runs the
execution, and inspects it: the pictures of :mod:`dependbench.viz.plots`, the schematic of
:mod:`dependbench.viz.schematic` with a time slider, and tables (fault evidence, differing signals by component,
events by component, metrics). The current pictures and tables can be written to a folder.

The panel is a thin layer. It builds ordinary objects (``dbench.Architecture``, ``dbench.Conditions``,
``fiblock.FaultInjector``) and calls ``dbench.simulate_pair`` (with faults) or ``dbench.simulate`` (without): the result
is the one the same call gives in a script, with the same digest. Everything it shows is produced by functions
that can be called directly. It can be driven from code, without a browser:

    p = notebook.panel()
    p.architecture_widgets["methane_interlock"].value = "local"
    p.add_fault(point="methane_link.message", fault_type="PacketLoss", value=1.0, start_s=2400.0, duration_s=600.0, name="loss")
    p.run()
    p.nominal, p.faulty, p.comparison, p.figures, p.tables

Like the other layers, the panel reports and compares; it presents no verdict, no requirement, no measure of dependability
and no statement of cause. Needs ipywidgets and matplotlib, imported when a panel is built.
"""
from __future__ import annotations

import html
import io
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .. import api
from ..architecture import Architecture, design_space
from ..compare import Comparison, compare
from ..conditions import Conditions
from ..errors import InvalidFaultConfiguration, DependBenchError
from ..export import events_table, fault_table, write_csv
from ..faults import PointInfo
from ..profiles import DEFAULT_PROFILE, SCENARIOS
from ..result import Result
from . import _style as S
from . import plots, schematic
from ._style import node_label

# what the value of each fault type means, and the value offered first
_FAULT_VALUES: Dict[str, Tuple[str, str]] = {
    "Bias": ("offset added to the value{unit}", "0.5"),
    "Drift": ("slope added over time{unit} per second", "0.001"),
    "Noise": ("standard deviation of the noise added{unit}", "0.1"),
    "Gain": ("factor the value is multiplied by", "0.5"),
    "StuckAt": ("the value held instead{unit}", "0"),
    "Freeze": ("no value: the last correct value is held", ""),
    "Delay": ("delay in seconds", "30"),
    "PacketLoss": ("probability that a value is lost, 0 to 1", "1.0"),
}
_VIEWS = ("matched pair", "execution with the fault", "fault-free execution")
_ONE = "the execution"
_DEFAULT_PANELS = ("faults", "water", "methane", "controller", "switching")
_TABLES = ("fault evidence", "differing signals by component", "status of the components at the chosen time", "timeline", "events", "metrics")
_ROW_LIMIT = 200


def _boolean(text: str) -> bool:
    word = str(text).strip().lower()
    if word in ("1", "true", "on", "yes", "1.0"):
        return True
    if word in ("0", "false", "off", "no", "0.0", ""):
        return False
    raise InvalidFaultConfiguration(f"{text!r} is not a Boolean value; write true or false")


def _number(text, what: str) -> float:
    try:
        return float(text)
    except (TypeError, ValueError):
        raise InvalidFaultConfiguration(f"{what}: {text!r} is not a number") from None


def make_injector(point: PointInfo, fault_type: str, value=None, start_s: float = 0.0, duration_s: Optional[float] = None,
                  name: Optional[str] = None, substitute=None):
    """An ordinary ``fiblock.FaultInjector`` from plain choices.

    ``point``       the injection point (an entry of ``dbench.injection_points(architecture)``).
    ``fault_type``  one of ``point.allowed_fault_families``.
    ``value``       the value of the fault type: offset (Bias), slope per second (Drift), standard deviation (Noise),
                    factor (Gain), value held (StuckAt; true / false at a Boolean point), delay in seconds (Delay),
                    probability of loss (PacketLoss); none for Freeze.
    ``start_s``     the time of activation (``fiblock.Deterministic``).
    ``duration_s``  how long the fault stays active (``fiblock.ConstantTime``); ``None`` or 0: until the end of the
                    execution (``fiblock.InfiniteTime``).
    ``substitute``  for PacketLoss at a point whose value cannot be absent (a physical quantity): the value that
                    replaces a lost one; for Delay at such a point the last correct value is held.

    Whether the fault fits the point is checked by DependBench when the execution starts, as for any injector."""
    import fiblock
    if fault_type not in point.allowed_fault_families:
        raise InvalidFaultConfiguration(f"fault type {fault_type!r} is not allowed at point {point.id!r}; allowed: {list(point.allowed_fault_families)}")
    boolean = point.value_kind == "boolean"
    if fault_type == "Freeze":
        fault = fiblock.Freeze()
    elif fault_type == "StuckAt":
        fault = fiblock.StuckAt(_boolean(value) if boolean else _number(value, "value held"))
    elif fault_type == "PacketLoss":
        probability = _number(1.0 if value in (None, "") else value, "probability of loss")
        if point.allows_missing or point.value_kind == "message":
            fault = fiblock.PacketLoss(probability)
        else:
            if substitute in (None, ""):
                raise InvalidFaultConfiguration(f"the value at {point.id!r} cannot be absent: give the value that replaces a lost one (substitute)")
            fault = fiblock.PacketLoss(probability, substitute=_boolean(substitute) if boolean else _number(substitute, "substitute"))
    elif fault_type == "Delay":
        fault = fiblock.Delay(_number(value, "delay"), gap="missing" if point.allows_missing else "hold")
    else:
        fault = getattr(fiblock, fault_type)(_number(value, "value"))
    lasting = fiblock.InfiniteTime() if not duration_s else fiblock.ConstantTime(float(duration_s))
    return fiblock.FaultInjector(fault, fiblock.Deterministic(float(start_s)), lasting, name=name or None)


def _html_table(rows: Sequence[Mapping[str, Any]], note: str = "") -> str:
    """Rows as a plain HTML table (no further package needed)."""
    if not rows:
        return f"<p>{html.escape(note or 'nothing to list')}</p>"
    columns: List[str] = []
    for row in rows:
        for k in row:
            if k not in columns:
                columns.append(k)

    def cell(x) -> str:
        if x is None:
            return ""
        if isinstance(x, float):
            return f"{x:.6g}"
        if isinstance(x, (list, tuple)):
            return html.escape(", ".join(str(i) for i in x))
        return html.escape(str(x))

    head = "".join(f"<th style='text-align:left;padding:2px 10px 2px 0;border-bottom:1px solid #c3c2b7'>{html.escape(str(c))}</th>" for c in columns)
    body = "".join("<tr>" + "".join(f"<td style='padding:2px 10px 2px 0;vertical-align:top'>{cell(row.get(c))}</td>" for c in columns) + "</tr>"
                   for row in rows[:_ROW_LIMIT])
    more = f"<p>{len(rows) - _ROW_LIMIT} further row(s) not shown here; the export writes all of them.</p>" if len(rows) > _ROW_LIMIT else ""
    lead = f"<p>{html.escape(note)}</p>" if note else ""
    return f"{lead}<table style='border-collapse:collapse;font-size:12px'><tr>{head}</tr>{body}</table>{more}"


class _FaultRow:
    """The widgets of one fault: where, what, which value, from when, for how long."""

    def __init__(self, panel: "Panel", number: int):
        W = panel._W
        self.panel = panel
        small = W.Layout(width="150px")
        self.point = W.Dropdown(options=panel._point_options(), description="", layout=W.Layout(width="260px"))
        self.fault_type = W.Dropdown(options=[], layout=small)
        self.value = W.Text(value="", placeholder="value", layout=W.Layout(width="90px"))
        self.substitute = W.Text(value="", placeholder="substitute", layout=W.Layout(width="90px"))
        self.start = W.BoundedFloatText(value=0.0, min=0.0, max=1e9, step=10.0, layout=W.Layout(width="100px"))
        self.duration = W.BoundedFloatText(value=600.0, min=0.0, max=1e9, step=10.0, layout=W.Layout(width="100px"))
        self.name = W.Text(value=f"fault_{number}", layout=W.Layout(width="120px"))
        self.remove = W.Button(description="remove", layout=W.Layout(width="80px"))
        self.hint = W.HTML()
        self.box = W.VBox([W.HBox([self.point, self.fault_type, self.value, self.substitute, self.start, self.duration, self.name, self.remove]), self.hint])
        self.point.observe(lambda change: self._point_changed(), names="value")
        self.fault_type.observe(lambda change: self._type_changed(), names="value")
        self.remove.on_click(lambda button: panel.remove_fault(self))
        self._point_changed()

    def info(self) -> Optional[PointInfo]:
        return self.panel._points.get(self.point.value)

    def _point_changed(self) -> None:
        info = self.info()
        if info is None:
            return
        keep = self.fault_type.value
        self.fault_type.options = list(info.allowed_fault_families)
        self.fault_type.value = keep if keep in info.allowed_fault_families else info.allowed_fault_families[0]
        self._type_changed()

    def _type_changed(self) -> None:
        info, kind = self.info(), self.fault_type.value
        if info is None or kind is None:
            return
        meaning, first = _FAULT_VALUES.get(kind, ("value", ""))
        unit = f", in {info.unit}" if info.unit else ""
        if kind == "StuckAt" and info.value_kind == "boolean":
            meaning, first, unit = "the value held instead: true or false", "false", ""
        self.value.disabled = kind == "Freeze"
        self.value.value = first
        needs = kind == "PacketLoss" and not info.allows_missing and info.value_kind != "message"
        self.substitute.disabled = not needs
        self.substitute.value = ("false" if info.value_kind == "boolean" else "0") if needs else ""
        text = f"{info.description or info.signal}; {self.panel._place(info)}. {kind}: {meaning.format(unit=unit)}."
        if needs:
            text += " The value here cannot be absent: a lost value is replaced by the substitute."
        self.hint.value = f"<span style='color:#52514e;font-size:11px'>{html.escape(text)}</span>"

    def injector(self):
        info = self.info()
        if info is None:
            raise InvalidFaultConfiguration(f"injection point {self.point.value!r} does not exist in the chosen architecture")
        return info.id, make_injector(info, self.fault_type.value, self.value.value, self.start.value, self.duration.value, self.name.value.strip(),
                                      self.substitute.value)


class Panel:
    """The interactive panel. Display it in a notebook (it shows itself; ``.widget`` is the ipywidgets container), or
    drive it from code: set the values of its widgets, call :meth:`add_fault`, :meth:`run`, :meth:`export`.

    After a run (or :meth:`load`): ``nominal``, ``faulty`` and ``comparison`` (with faults) or ``result`` (without),
    ``figures`` (``"signals"``, ``"schematic"``, ``"timeline"``: matplotlib figures) and ``tables`` (lists of rows)."""

    def __init__(self, nominal: Optional[Result] = None, faulty: Optional[Result] = None, record="all", profile: str = DEFAULT_PROFILE):
        self._W = W = S.widgets()
        S.pyplot()
        self.record, self.profile = record, profile
        self.nominal: Optional[Result] = None
        self.faulty: Optional[Result] = None
        self.result: Optional[Result] = None
        self.comparison: Optional[Comparison] = None
        self.figures: Dict[str, Any] = {}
        self.tables: Dict[str, List[Dict[str, Any]]] = {}
        self.fault_rows: List[_FaultRow] = []
        self._points: Dict[str, PointInfo] = {}
        self._connections: Dict[str, Tuple[str, str]] = {}
        self._quiet = False
        self._fault_count = 0

        # (a) the architecture, from the decisions of the design space
        space = design_space(profile)
        self._decisions = {d["name"]: d for d in space["decisions"]}
        self.architecture_widgets: Dict[str, Any] = {}
        style = {"description_width": "170px"}
        for d in space["decisions"]:
            layout = W.Layout(width="330px")
            if d["kind"] == "categorical":
                w = W.Dropdown(options=list(d["options"]), value=d["default"], description=d["name"], style=style, layout=layout)
            else:
                w = W.FloatText(value=float(d["default"]), description=d["name"] + (f" [{d['unit']}]" if d.get("unit") else ""), style=style, layout=layout)
            w.tooltip = d.get("description") or ""
            w.observe(lambda change: self._architecture_changed(), names="value")
            self.architecture_widgets[d["name"]] = w
        structural = [self.architecture_widgets[d["name"]] for d in space["decisions"] if d.get("structural")]
        others = [self.architecture_widgets[d["name"]] for d in space["decisions"] if not d.get("structural")]
        half = (len(others) + 1) // 2
        architecture_box = W.VBox([W.HTML("<b>Structure</b>"), W.HBox(structural), W.HTML("<b>Variants, policies and thresholds</b>"),
                                   W.HBox([W.VBox(others[:half]), W.VBox(others[half:])])])

        # (b) the operating conditions
        self.scenario = W.Dropdown(options=list(SCENARIOS), value="nominal", description="scenario", style=style, layout=W.Layout(width="330px"))
        self.horizon = W.BoundedFloatText(value=7200.0, min=10.0, max=1e7, step=600.0, description="horizon [s]", style=style, layout=W.Layout(width="330px"))
        self.seed = W.BoundedIntText(value=0, min=0, max=2 ** 31 - 1, description="seed", style=style, layout=W.Layout(width="330px"))
        conditions_box = W.VBox([self.scenario, self.horizon, self.seed])

        # (c) the faults
        self.add_fault_button = W.Button(description="add a fault", layout=W.Layout(width="120px"))
        self.add_fault_button.on_click(lambda button: self.add_fault())
        self._fault_head = W.HTML("<span style='font-size:11px;color:#52514e'>injection point (only those of the chosen architecture) · fault type "
                                  "(those the point allows) · value · substitute · start [s] · duration [s] (0 = until the end) · name</span>")
        self._fault_list = W.VBox([])
        faults_box = W.VBox([self.add_fault_button, self._fault_head, self._fault_list])

        # (d) run
        self.run_button = W.Button(description="run", button_style="primary", layout=W.Layout(width="120px"))
        self.run_button.on_click(lambda button: self._run_clicked())
        self.message = W.HTML()

        # (e) inspect
        self.view = W.Dropdown(options=list(_VIEWS), value=_VIEWS[0], description="show", layout=W.Layout(width="330px"))
        self.panel_select = W.SelectMultiple(options=list(plots.PANELS), value=list(_DEFAULT_PANELS), rows=7, description="panels",
                                             layout=W.Layout(width="330px"))
        self.window = W.FloatRangeSlider(value=(0.0, 7200.0), min=0.0, max=7200.0, step=10.0, description="time [s]", continuous_update=False,
                                         layout=W.Layout(width="520px"))
        self.time = W.FloatSlider(value=0.0, min=0.0, max=7200.0, step=5.0, description="time [s]", continuous_update=False, layout=W.Layout(width="620px"))
        self.fault_select = W.Dropdown(options=[], description="reachable from", layout=W.Layout(width="330px"))
        self.show_values = W.Checkbox(value=True, description="write the recorded values beside the components")
        self.table_select = W.Dropdown(options=list(_TABLES), value=_TABLES[0], description="table", layout=W.Layout(width="420px"))
        self.component_select = W.Dropdown(options=["all components"], value="all components", description="component", layout=W.Layout(width="330px"))
        self.images = {k: W.Image(format="png", layout=W.Layout(max_width="100%")) for k in ("signals", "schematic", "timeline")}
        self.table_html = W.HTML()
        for w in (self.view, self.panel_select, self.window):
            w.observe(lambda change: self._redraw("signals"), names="value")
        for w in (self.time, self.fault_select, self.show_values):
            w.observe(lambda change: self._redraw("schematic"), names="value")
        self.time.observe(lambda change: self._redraw("table"), names="value")
        for w in (self.table_select, self.component_select):
            w.observe(lambda change: self._redraw("table"), names="value")
        self.tabs = W.Tab(children=[
            W.VBox([W.HBox([W.VBox([self.view, self.window]), self.panel_select]), self.images["signals"]]),
            W.VBox([W.HBox([self.time, self.fault_select]), self.show_values, self.images["schematic"]]),
            W.VBox([self.images["timeline"]]),
            W.VBox([W.HBox([self.table_select, self.component_select]), self.table_html])])
        for i, text in enumerate(("Signals over time", "Schematic at a time", "Timeline of the comparison", "Tables")):
            self.tabs.set_title(i, text)

        # export
        self.export_dir = W.Text(value="dependbench_export", description="folder", layout=W.Layout(width="330px"))
        self.export_button = W.Button(description="write pictures and tables", layout=W.Layout(width="200px"))
        self.export_button.on_click(lambda button: self._export_clicked())

        self.setup = W.Accordion(children=[architecture_box, conditions_box, faults_box])
        for i, text in enumerate(("1. Architecture", "2. Operating conditions", "3. Faults (none: one execution; one or more: a matched pair)")):
            self.setup.set_title(i, text)
        self.widget = W.VBox([self.setup, W.HBox([self.run_button, self.message]), self.tabs, W.HBox([self.export_dir, self.export_button])])
        self._architecture_changed()
        if nominal is not None:
            self.load(nominal, faulty)

    # ------------------------------------------------------------------------------- display
    def _repr_mimebundle_(self, **kwargs):
        return self.widget._repr_mimebundle_(**kwargs)

    def _ipython_display_(self):
        from IPython.display import display
        display(self.widget)

    def _say(self, text: str, problem: bool = False) -> None:
        self.message.value = f"<span style='color:{'#b3261e' if problem else '#52514e'}'>{html.escape(text)}</span>"

    # ------------------------------------------------------------------------ what was chosen
    def architecture(self) -> Architecture:
        """The architecture chosen in the panel, as an ordinary :class:`dependbench.Architecture`."""
        return Architecture(**{name: w.value for name, w in self.architecture_widgets.items()})

    def conditions(self) -> Conditions:
        """The operating conditions chosen in the panel, as an ordinary :class:`dependbench.Conditions`."""
        return Conditions(profile=self.profile, scenario=self.scenario.value, horizon_s=float(self.horizon.value))

    def faults(self) -> Dict[str, List[Any]]:
        """The faults chosen in the panel: ``{injection point: [fiblock.FaultInjector, ...]}``, new objects at each call."""
        out: Dict[str, List[Any]] = {}
        for row in self.fault_rows:
            point, injector = row.injector()
            out.setdefault(point, []).append(injector)
        return out

    def _point_options(self) -> List[str]:
        return list(self._points)

    def _place(self, info: PointInfo) -> str:
        """Where an injection point lies, read off the structure graph of the chosen architecture."""
        a, b = self._connections.get(info.id, (info.source, info.destination or info.source))
        if a == b:
            return f"inside {node_label(a, True)}"
        return f"on the connection from {node_label(a, True)} to {node_label(b, True)}"

    def _architecture_changed(self) -> None:
        """Keep the panel consistent with the chosen architecture: decisions that do not apply are greyed out, and
        the fault rows offer only the injection points that exist in it."""
        if self._quiet:
            return
        chosen = {name: w.value for name, w in self.architecture_widgets.items()}
        for name, d in self._decisions.items():
            when = d.get("applicable_when") or {}
            self.architecture_widgets[name].disabled = any(chosen.get(k) != v for k, v in when.items())
        try:
            points = api.injection_points(self.architecture(), self.profile)
        except DependBenchError as e:                             # an invalid combination: say so, keep the last valid list of points
            self._say(f"{type(e).__name__}: {e}", problem=True)
            return
        self._say("")
        self._points = {p.id: p for p in points if p.active_in_architecture and p.writable}
        self._connections = {pid: (e["source_id"], e["target_id"]) for e in api.graph(self.architecture(), self.profile)["edges"]
                             for pid in (e.get("fault_point_ids") or [])}
        for row in list(self.fault_rows):
            if row.point.value not in self._points:
                self.remove_fault(row)                       # its injection point does not exist in this architecture
            else:
                keep = row.point.value
                row.point.options = self._point_options()
                row.point.value = keep

    def add_fault(self, point: Optional[str] = None, fault_type: Optional[str] = None, value=None, start_s: Optional[float] = None,
                  duration_s: Optional[float] = None, name: Optional[str] = None, substitute=None) -> _FaultRow:
        """Add a fault row (what the button "add a fault" does) and optionally set its choices."""
        self._fault_count += 1
        row = _FaultRow(self, self._fault_count)
        if point is not None:
            if point not in self._points:
                raise InvalidFaultConfiguration(f"injection point {point!r} does not exist in the chosen architecture; points: {sorted(self._points)}")
            row.point.value = point
        if fault_type is not None:
            row.fault_type.value = fault_type
        if value is not None:
            row.value.value = str(value)
        if substitute is not None:
            row.substitute.value = str(substitute)
        if start_s is not None:
            row.start.value = float(start_s)
        if duration_s is not None:
            row.duration.value = float(duration_s)
        if name is not None:
            row.name.value = name
        self.fault_rows.append(row)
        self._fault_list.children = tuple(r.box for r in self.fault_rows)
        return row

    def remove_fault(self, row: _FaultRow) -> None:
        self.fault_rows = [r for r in self.fault_rows if r is not row]
        self._fault_list.children = tuple(r.box for r in self.fault_rows)

    # ---------------------------------------------------------------------------------- run
    def run(self):
        """Run what was chosen, through the ordinary functions: ``dbench.simulate_pair`` when there is at least one fault
        (returns ``(nominal, faulty)``), ``dbench.simulate`` otherwise (returns the result). Then refresh the views."""
        architecture, conditions, faults = self.architecture(), self.conditions(), self.faults()
        if faults:
            nominal, faulty = api.simulate_pair(architecture, faults, conditions, seed=int(self.seed.value), record=self.record)
            self.load(nominal, faulty, _keep_choices=True)
            return nominal, faulty
        result = api.simulate(architecture, conditions, None, seed=int(self.seed.value), record=self.record)
        self.load(result, _keep_choices=True)
        return result

    def _run_clicked(self) -> None:
        self._say("running …")
        try:
            self.run()
        except DependBenchError as e:
            self._say(f"{type(e).__name__}: {e}", problem=True)
            return
        if self.comparison is not None:
            n = sum(s.differs for s in self.comparison.signals.values())
            self._say(f"matched pair done: {n} of {len(self.comparison.signals)} compared signals differ between the two executions")
        else:
            self._say("one execution done (no fault chosen)")

    def load(self, nominal: Result, faulty: Optional[Result] = None, _keep_choices: bool = False) -> None:
        """Show results that already exist: one execution, or a fault-free and a faulty execution (any two executions
        with the same horizon and step)."""
        self.nominal, self.faulty = (nominal, faulty) if faulty is not None else (None, None)
        self.result = nominal if faulty is None else faulty
        self.comparison = compare(nominal, faulty) if faulty is not None else None
        if not _keep_choices:
            self._adopt(self.result)
        horizon = float(self.result.times["horizon_s"])
        self._quiet = True
        try:
            self.window.max = horizon
            self.window.value = (0.0, horizon)
            names = list(self.comparison.faults) if self.comparison is not None else []
            first = min((f["intervals"][0][0] for f in self.comparison.faults.values() if f["intervals"]), default=None) if names else None
            self.time.max = horizon
            self.time.value = horizon if first is None else min(horizon, first)
            self.fault_select.options = names
            self.fault_select.value = names[0] if names else None
            self.view.options = list(_VIEWS) if faulty is not None else [_ONE]
            self.view.value = self.view.options[0]
            nodes = [n["id"] for n in api.graph(Architecture.from_dict(dict(self.result.architecture["choices"])), self.result.provenance["model_profile"]["id"])["nodes"]]
            self.component_select.options = ["all components"] + nodes
            self.component_select.value = "all components"
        finally:
            self._quiet = False
        self.refresh()

    def _adopt(self, result: Result) -> None:
        """Set the choices of the panel to those of a loaded result, as far as the panel has them."""
        self._quiet = True
        try:
            for name, value in result.architecture["choices"].items():
                w = self.architecture_widgets.get(name)
                if w is not None:
                    try:
                        w.value = value
                    except Exception:                         # a value outside what the panel offers: leave the widget as it is
                        pass
            settings = result.conditions["settings"]
            if settings.get("scenario") in self.scenario.options:
                self.scenario.value = settings["scenario"]
            self.horizon.value = float(settings.get("horizon_s", self.horizon.value))
            self.seed.value = int(result.provenance["seed"])
        finally:
            self._quiet = False
        self._architecture_changed()

    # -------------------------------------------------------------------------------- views
    def refresh(self) -> None:
        """Draw the pictures and fill the tables again from the current results and the current choices of view."""
        for what in ("signals", "schematic", "timeline", "table"):
            self._redraw(what, force=True)

    def _png(self, key: str, figure) -> None:
        plt = S.pyplot()
        buffer = io.BytesIO()
        figure.savefig(buffer, format="png", dpi=110)
        plt.close(figure)                                     # the figure stays usable for saving; it is only taken off pyplot's list
        self.figures[key] = figure
        self.images[key].value = buffer.getvalue()

    def _redraw(self, what: str, force: bool = False) -> None:
        if self.result is None or (self._quiet and not force):
            return
        try:
            if what == "signals":
                self._png("signals", self._signals_figure())
            elif what == "schematic":
                self._png("schematic", self._schematic_figure())
            elif what == "timeline":
                if self.comparison is not None:
                    self._png("timeline", plots.plot_timeline(self.comparison))
                else:
                    self.figures.pop("timeline", None)
                    self.images["timeline"].value = b""
            else:
                self._fill_tables()
        except DependBenchError as e:
            self._say(f"{type(e).__name__}: {e}", problem=True)

    def _signals_figure(self):
        chosen = [p for p in plots.PANELS if p in self.panel_select.value] or None
        t0, t1 = self.window.value
        if t1 <= t0:
            t0, t1 = 0.0, float(self.result.times["horizon_s"])
        if self.comparison is not None and self.view.value == _VIEWS[0]:
            return self._lenient(lambda panels: plots.plot_pair(self.nominal, self.faulty, self.comparison, panels=panels, t_start=t0, t_end=t1), chosen)
        result = self.nominal if (self.comparison is not None and self.view.value == _VIEWS[2]) else self.result
        return self._lenient(lambda panels: plots.plot_execution(result, panels=panels, t_start=t0, t_end=t1), chosen)

    @staticmethod
    def _lenient(draw, chosen):
        """Draw the chosen panels; where none of them can be drawn for this execution, draw those that can."""
        from ..errors import InvalidConditions
        try:
            return draw(chosen)
        except InvalidConditions:
            return draw(None)

    def _schematic_figure(self):
        t = float(self.time.value)
        values = self.result if self.show_values.value else None
        if self.comparison is not None:
            return schematic.draw_schematic(comparison=self.comparison, fault=self.fault_select.value, time_s=t, result=values)
        if values is not None:
            return schematic.draw_schematic(result=values, time_s=t)
        return schematic.draw_schematic(Architecture.from_dict(dict(self.result.architecture["choices"])))

    def _fill_tables(self) -> None:
        result, c = self.result, self.comparison
        tables: Dict[str, List[Dict[str, Any]]] = {}
        tables["fault evidence"] = fault_table([result])
        if c is not None:
            rows = []
            compared: Dict[str, int] = {}
            for s in c.signals.values():
                compared[s.node] = compared.get(s.node, 0) + 1
            by_node = c.by_node()
            for node, entry in by_node.items():
                rows.append({"component": node_label(node, True), "node": node, "behaviour": S.roles(c)["differs"].replace("behaviour ", ""),
                             "first_observed_difference_s": entry["first_time_s"], "differing_signals": entry["signals"],
                             "compared_signals": compared.get(node, 0)})
            for node, n in compared.items():
                if node not in by_node:
                    rows.append({"component": node_label(node, True), "node": node, "behaviour": S.WORDS["no_difference"],
                                 "first_observed_difference_s": None, "differing_signals": [], "compared_signals": n})
            tables["differing signals by component"] = rows
            status = schematic.status_at(c, self.fault_select.value, float(self.time.value))
            tables["status of the components at the chosen time"] = [
                {"component": node_label(node, True), "node": node, "status": status["labels"][info["status"]], "since_s": info["since_s"],
                 "connections_from_the_injection_point": info["connections_from_point"], "compared_signals": info["compared_signals"]}
                for node, info in status["nodes"].items()]
            tables["timeline"] = [{"time_s": i["time_s"], "what": {"activation": "fault becomes active", "deactivation": "fault stops being active",
                                                                   "modification": "first value directly modified at the injection point",
                                                                   "divergence": "first observed difference of a signal"}[i["kind"]],
                                   "fault": i.get("fault"), "point": i.get("point"), "signal": i.get("signal"),
                                   "component": node_label(i["node"], True) if i["kind"] == "divergence" else None} for i in c.timeline()]
            first, second = S.roles(c)["reference"].replace(" ", "_").replace("-", "_"), S.roles(c)["second"].replace(" ", "_")
            tables["metrics"] = [{"metric": k, first: v["a"], second: v["b"], "difference": v["difference"], "unit": v["unit"]}
                                 for k, v in c.metrics.items()]
        else:
            tables["metrics"] = [{"metric": k, "value": v, "unit": result.metric_units.get(k)} for k, v in result.metrics.items()]
        node = None if self.component_select.value in (None, "all components") else self.component_select.value
        tables["events"] = events_table(result, node=node)
        self.tables = tables
        chosen = self.table_select.value
        notes = {"fault evidence": "Configured, activated and effective are three different things: a fault can be active without modifying any value.",
                 "differing signals by component": "An observation about two recorded executions. It does not say what produced a difference, nor along which connections.",
                 "status of the components at the chosen time": "Status at the time of the schematic's slider. Reachability is a property of the connections only.",
                 "timeline": "In order of time; the order alone does not establish what produced what.",
                 "events": ("Events of the execution" + (" with the fault" if c is not None else "") + (f", component {node_label(node, True)}" if node else "") + "."),
                 "metrics": "Descriptive quantities of the executions; none is a judgement."}
        if chosen not in tables:
            self.table_html.value = "<p>This table needs a comparison of two executions: choose at least one fault and run.</p>"
        else:
            self.table_html.value = _html_table(tables[chosen], notes.get(chosen, ""))

    # -------------------------------------------------------------------------------- export
    def export(self, directory=None) -> List[Path]:
        """Write the current pictures (PNG) and tables (CSV) to a folder; returns the files written."""
        if self.result is None:
            raise InvalidFaultConfiguration("nothing to write yet: run an execution or load results first")
        folder = Path(directory if directory is not None else self.export_dir.value)
        folder.mkdir(parents=True, exist_ok=True)
        written: List[Path] = []
        for key, figure in self.figures.items():
            path = folder / f"{key}.png"
            figure.savefig(path, dpi=150)
            written.append(path)
        for key, rows in self.tables.items():
            if rows:
                written.append(write_csv([{k: ("; ".join(map(str, v)) if isinstance(v, (list, tuple)) else v) for k, v in row.items()} for row in rows],
                                         folder / (key.replace(" ", "_") + ".csv")))
        return written

    def _export_clicked(self) -> None:
        try:
            written = self.export()
        except (DependBenchError, OSError) as e:
            self._say(f"{type(e).__name__}: {e}", problem=True)
            return
        self._say(f"{len(written)} file(s) written to {Path(self.export_dir.value).resolve()}")


def panel(record="all", profile: str = DEFAULT_PROFILE) -> Panel:
    """A new panel: configure the architecture, the conditions and the faults, run, inspect. In a notebook the
    returned object displays itself as the widget (``.widget`` is the ipywidgets container)."""
    return Panel(record=record, profile=profile)


def show(nominal: Result, faulty: Optional[Result] = None) -> Panel:
    """A panel opened on results that already exist: ``show(result)`` for one execution, ``show(nominal, faulty)`` for
    two (a matched pair from ``dbench.simulate_pair``, or any two executions with the same horizon and step). The results
    should have been recorded with ``record="all"``."""
    return Panel(nominal, faulty)
