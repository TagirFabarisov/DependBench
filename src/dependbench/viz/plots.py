"""Layer 1: static pictures of executions, drawn with matplotlib from ordinary results.

    import dependbench as dbench
    from dependbench.viz import plots

    result = dbench.simulate(architecture, conditions, faults, seed=23, record="all")
    fig = plots.plot_execution(result)                                  # one execution
    nominal, faulty = dbench.simulate_pair(architecture, faults, conditions, seed=23, record="all")
    fig = plots.plot_pair(nominal, faulty)                              # a matched pair, differing intervals marked
    fig = plots.plot_timeline(dbench.compare(nominal, faulty))              # activation, modification, observed difference
    fig = plots.plot_across_seeds(results, "sump.level_m")              # one signal over several executions
    fig = plots.plot_sweep(sweep, "peak_water_level_m")                 # one mark per execution of a sweep

Every function returns the matplotlib ``Figure``, accepts existing axes and a size, and never opens a window; save
with ``fig.savefig(...)``. The executions are produced by the ordinary functions (``dbench.simulate``,
``dbench.simulate_pair``, ``dbench.run_sweep``) with ``record="all"`` or with the signals of the panels wanted; nothing is
simulated here.

What the pictures say and do not say. A shaded window means that a fault was *active*. A tick in the row "value
directly modified" means that the fault changed, suppressed or delayed a value at its injection point at that
instant. A mark "the two executions differ" is an observation about two recorded traces. No picture states what
caused a difference, whether a behaviour is acceptable, or how dependable the system is; lines drawn for thresholds are
decisions of the architecture (when the controller switches), not requirements.

matplotlib is imported when a function is called, not when this module is imported.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np

from ..compare import Comparison, compare
from ..errors import InvalidConditions, SignalNotRecorded
from ..export import align_signal, step_grid
from ..result import Result
from . import _style as S
from ._style import node_label, seconds, styled

# ------------------------------------------------------------------------------------------ the panels
PANELS: Tuple[str, ...] = ("faults", "water", "methane", "interlock", "ventilation", "controller", "switching", "speed", "discharge",
                           "age_methane", "age_water", "age_command", "age_interlock", "messages")
GROUPS: Dict[str, Tuple[str, ...]] = {
    "physical": ("water", "methane", "ventilation"),
    "components": ("controller", "interlock", "switching", "speed", "discharge"),
    "communication": ("age_methane", "age_water", "age_command", "age_interlock", "messages"),
    "ages": ("age_methane", "age_water", "age_command", "age_interlock"),
    "all": PANELS,
}

# panel -> title, name of the quantity on the axis, and its series:
# (signal, text of the legend, mark in a picture of one execution, mark in a picture of a pair or None)
_LINES: Dict[str, Dict[str, Any]] = {
    "water": {"title": "Water in the sump", "quantity": "water level", "series": [
        ("sump.level_m", "true water level", "truth", "line"),
        ("water_sensor.reading_m", "reading as sent by the sensor", "sent", None),
        ("controller.water_input_m", "reading delivered to the controller", "held", "dots")]},
    "methane": {"title": "Methane in the mine atmosphere", "quantity": "methane", "series": [
        ("methane.concentration_pct", "true concentration", "truth", "line"),
        ("methane_sensor.reading_pct", "reading as sent by the sensor", "sent", None),
        ("controller.methane_input_pct", "reading delivered to the controller", "held", "dots")]},
    "interlock": {"title": "Methane as the interlock receives it", "quantity": "methane", "required": "interlock.sensor_reading_pct", "series": [
        ("methane.concentration_pct", "true concentration", "truth", "line"),
        ("interlock.sensor_reading_pct", "reading received by the interlock", "held", "dots")]},
    "ventilation": {"title": "Ventilation", "quantity": "fresh-air flow", "series": [
        ("ventilation.actual_m3_s", "air flow delivered", "truth", "line"),
        ("ventilation.request_m3_s", "air flow requested", "second", None)], "from_zero": True},
    "speed": {"title": "Pump: rotor speed as a fraction of full speed", "quantity": "rotor speed", "series": [
        ("pump.speed_fraction", "rotor speed", "main", "line")], "from_zero": True},
    "discharge": {"title": "Pump: water removed from the sump", "quantity": "discharge", "series": [
        ("pump.discharge_m3_s", "discharge", "main", "line")], "from_zero": True},
    "age_methane": {"title": "Communication: age of the methane reading at each decision of the controller", "quantity": "age", "series": [
        ("controller.methane_age_s", "age of the methane reading", "age", "age")], "from_zero": True},
    "age_water": {"title": "Communication: age of the water reading at each decision of the controller", "quantity": "age", "series": [
        ("controller.water_age_s", "age of the water reading", "age", "age")], "from_zero": True},
    "age_command": {"title": "Communication: age of the command held by the pump", "quantity": "age", "series": [
        ("pump.command_age_s", "age of the command", "age", "age")], "from_zero": True},
    "age_interlock": {"title": "Communication: age of the reading held by the interlock", "quantity": "age", "series": [
        ("interlock.input_age_s", "age of the reading", "age", "age")], "from_zero": True},
}
# rows of the panels drawn as lanes: (signal, text of the row)
_SWITCHING: List[Tuple[str, str]] = [
    ("controller.command", "controller: command ON"),
    ("pump.command", "pump: held command is ON"),
    ("interlock.gate_open", "interlock: supply gate conducting"),
    ("pump.energized", "motor energized"),
    ("pump.hydraulic_active", "pump able to deliver"),
    ("ventilation.available", "ventilation available"),
]
_EXPIRY: List[Tuple[str, str]] = [
    ("controller.methane_stale", "controller: methane reading expired"),
    ("controller.water_stale", "controller: water reading expired"),
    ("interlock.inhibit", "interlock: demands no power"),
]
_STATES = ("Stopped", "Ready", "Running", "WaterLowStopped", "MethaneHighStopped")
_REQUIRED: Dict[str, Tuple[str, ...]] = {
    "faults": (), "controller": ("controller.state",), "switching": ("pump.energized",), "messages": ("controller.methane_stale",),
}
_UNITS = {"%": "% vol.", "m3/s": "m³/s", "m3": "m³", "1": "–", None: "–"}


def _thresholds(panel: str, result: Result) -> Tuple[List[float], str]:
    """The switching thresholds of the architecture that belong to a panel, and a sentence that names them. They are
    decisions of the design (when the built-in controller or the interlock switches), not requirements."""
    c = result.architecture["choices"]
    built_in = (result.details.get("controller") or {}).get("logic", "built-in") == "built-in"
    if panel == "water" and built_in:
        return [float(c["water_high_m"]), float(c["water_low_m"])], f"controller starts pumping at {c['water_high_m']:g} m,\nstops at {c['water_low_m']:g} m"
    if panel == "methane" and built_in:
        return ([float(c["methane_inhibit_pct"]), float(c["methane_release_pct"])],
                f"controller inhibits the pump at {c['methane_inhibit_pct']:g} %,\nallows it again at {c['methane_release_pct']:g} %")
    if panel == "interlock":
        low = float(c["interlock_inhibit_pct"]) - float(c["interlock_hysteresis_pct"])
        return [float(c["interlock_inhibit_pct"]), low], f"interlock cuts the supply at {c['interlock_inhibit_pct']:g} %,\nrestores it at {low:g} %"
    return [], ""


def _required(panel: str) -> Tuple[str, ...]:
    if panel in _REQUIRED:
        return _REQUIRED[panel]
    spec = _LINES[panel]
    return (spec.get("required", spec["series"][0][0]),)


def _unit(result: Result, name: str) -> str:
    unit = result.registry[name].unit
    return _UNITS.get(unit, unit)


def _window(result: Result, t_start: Optional[float], t_end: Optional[float]) -> Tuple[float, float]:
    horizon = float(result.times["horizon_s"])
    t0 = 0.0 if t_start is None else float(t_start)
    t1 = horizon if t_end is None else float(t_end)
    if not t0 < t1:
        raise InvalidConditions(f"the time window must have t_start < t_end, got {t0} and {t1}")
    return t0, t1


def _select(results: Sequence[Result], panels) -> List[str]:
    """The panels to draw: those asked for (names of panels or of groups), or by default every panel that this
    architecture has and that was recorded."""
    first = results[0]
    explicit = panels is not None
    if panels is None:
        wanted = list(PANELS)
    else:
        wanted = []
        for p in ([panels] if isinstance(panels, str) else list(panels)):
            if p in GROUPS:
                wanted.extend(GROUPS[p])
            elif p in PANELS:
                wanted.append(p)
            else:
                raise InvalidConditions(f"unknown panel {p!r}; panels: {list(PANELS)}; groups: {list(GROUPS)}")
        wanted = list(dict.fromkeys(wanted))
    chosen, missing = [], []
    for p in wanted:
        if p == "faults":
            if any(len(r.faults) for r in results):
                chosen.append(p)
            continue
        need = _required(p)
        if not all(n in r.registry for r in results for n in need):
            continue                                        # this architecture has no such component
        if all(n in r.recorded() for r in results for n in need):
            chosen.append(p)
        else:
            missing.append((p, need))
    if missing and (explicit or not [p for p in chosen if p != "faults"]):
        names = sorted({n for _, need in missing for n in need})
        raise SignalNotRecorded(f"the panels {[p for p, _ in missing]} need signals that were not recorded: {names}. "
                                f"Run the execution with record='all' (or with record={names}); this execution was recorded with "
                                f"record={first.provenance.get('record')!r}.")
    if not chosen:
        raise InvalidConditions("nothing to draw for this selection of panels in this architecture")
    return chosen


def _have(result: Result, name: str) -> bool:
    return name in result.registry and name in result.recorded()


def _cut(result: Result, name: str, t0: float, t1: float) -> Tuple[np.ndarray, np.ndarray]:
    """The samples of a signal inside the window (for an event-sampled signal also the last one before it)."""
    t, v = result.signal(name)
    if result.registry[name].sampling == "event":
        i0 = max(int(np.searchsorted(t, t0, side="right")) - 1, 0)
    else:
        i0 = int(np.searchsorted(t, t0, side="left"))
    i1 = int(np.searchsorted(t, t1, side="right"))
    return t[i0:i1], np.asarray(v[i0:i1], dtype=float)


def _grid(result: Result, t0: float, t1: float) -> np.ndarray:
    g = step_grid(result)
    return g[(g >= t0) & (g <= t1)]


def _held(result: Result, name: str, grid: np.ndarray):
    """A Boolean or text signal as held on the step grid (False / "" before its first sample)."""
    a = align_signal(result, name, grid, numeric=False)
    return a["value"], a["has_value"]


def _bars(grid: np.ndarray, mask: np.ndarray, dt: float) -> List[Tuple[float, float]]:
    """Runs of True samples as (start, width); sample k stands for the step that ends at its time."""
    if len(grid) == 0 or not mask.any():
        return []
    idx = np.flatnonzero(mask)
    breaks = np.flatnonzero(np.diff(idx) > 1)
    starts = np.concatenate(([idx[0]], idx[breaks + 1]))
    ends = np.concatenate((idx[breaks], [idx[-1]]))
    return [(float(grid[a]) - dt, float(grid[b] - grid[a]) + dt) for a, b in zip(starts, ends)]


def _merge(spans: Iterable[Tuple[float, float]], gap: float) -> List[Tuple[float, float]]:
    """Intervals (start, end) merged where they touch or lie closer than ``gap``."""
    out: List[List[float]] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def difference_spans(comparison: Comparison, names: Iterable[str], dt: float = 1.0) -> List[Tuple[float, float]]:
    """The intervals (start, end) in which any of the named signals differs between the two executions of a
    comparison: differing samples, a value held in one execution and none in the other, and the instants of samples
    that exist in only one execution or whose values differ. An observation about two traces, nothing more."""
    spans: List[Tuple[float, float]] = []
    for name in names:
        s = comparison.signals.get(name)
        if s is None or not s.differs:
            continue
        spans.extend((a - dt, b) for a, b in s.intervals)
        spans.extend((a - dt, b) for a, b in s.presence_intervals)
        for t in (*s.missing_in_b, *s.additional_in_b, *s.changed_samples):
            spans.append((t - dt, t))
    return _merge(spans, 0.0)


def _fault_windows(result: Result, t1: float) -> List[Tuple[float, float]]:
    out = []
    for a in result.faults.activations:
        out.extend((float(s), t1 if e is None else float(e)) for s, e in a.intervals)
    return out


def _shade(ax, windows: Sequence[Tuple[float, float]]) -> None:
    for a, b in windows:
        ax.axvspan(a, b, color=S.ACCENT_TINT, lw=0, zorder=0)


def _figure(n: int, heights: Sequence[float], axes, figsize, width: float = 10.5):
    """A column of ``n`` axes sharing the time axis, or the axes supplied by the caller."""
    plt = S.pyplot()
    if axes is not None:
        axes = list(np.atleast_1d(axes).ravel()) if not hasattr(axes, "plot") else [axes]
        if len(axes) != n:
            raise InvalidConditions(f"this picture has {n} panel(s) and needs as many axes; {len(axes)} were given")
        return axes[0].figure, axes
    fig = plt.figure(figsize=figsize or (width, float(sum(heights)) + 0.7), layout="constrained")
    made = fig.subplots(n, 1, sharex=True, squeeze=False, gridspec_kw={"height_ratios": list(heights)})
    return fig, list(made[:, 0])


def _panel_title(ax, text: str) -> None:
    ax.set_title(text, loc="left", color=S.INK, fontsize=8.5, fontweight="bold", pad=3)


def _side_legend(ax, handles=None) -> None:
    kw = {} if handles is None else {"handles": handles}
    if handles is None and not ax.get_legend_handles_labels()[0]:
        return
    ax.legend(loc="upper left", bbox_to_anchor=(1.008, 1.03), **kw)


# ------------------------------------------------------------------------------------- drawing a panel
class _Run:
    """One execution in a picture: how it is drawn."""

    def __init__(self, result: Result, colour: str, label: Optional[str], width: float, z: int):
        self.result, self.colour, self.label, self.width, self.z = result, colour, label, width, z


def _draw_lines(ax, panel: str, runs: List[_Run], t0: float, t1: float, thresholds: bool) -> List[str]:
    """A panel of a physical or timing quantity. Returns the signals drawn."""
    from matplotlib.lines import Line2D
    spec = _LINES[panel]
    first = runs[0].result
    pair = len(runs) > 1
    drawn: List[str] = []
    handles = []
    for name, text, single_mark, pair_mark in spec["series"]:
        mark = pair_mark if pair else single_mark
        if mark is None or not all(_have(r.result, name) for r in runs):
            continue
        drawn.append(name)
        for run in runs:
            t, v = _cut(run.result, name, t0, t1)
            event = run.result.registry[name].sampling == "event"
            if mark == "age":                                # a point per sample: a line would fill the panel
                ax.plot(t, v, ls="none", marker="o", ms=(2.4 if run.z < 3 else 1.4) if pair else 1.4, mfc=run.colour, mec="none",
                        zorder=run.z, rasterized=True)
            elif pair:
                if mark == "line":
                    ax.plot(t, v, color=run.colour, lw=run.width, zorder=run.z, drawstyle="steps-post" if event else "default")
                else:
                    ax.plot(t, v, ls="none", marker="o", ms=2.6 if run.z < 3 else 1.9, mfc=run.colour, mec="none", zorder=run.z + 2)
            elif mark in ("truth", "main"):
                ax.plot(t, v, color=S.INK if mark == "truth" else S.BLUE, lw=1.2 if mark == "truth" else 1.0, zorder=5,
                        drawstyle="steps-post" if event else "default", label=text)
            elif mark == "sent":
                ax.plot(t, v, ls="none", marker="o", ms=2.3, mfc=S.BLUE, mec="none", zorder=4, label=text)
            else:                                            # "held", "second": a stepped line, the value kept until the next one
                if len(t):
                    t, v = np.append(t, t1), np.append(v, v[-1])
                ax.plot(t, v, color=S.AQUA, lw=0.9, zorder=3, drawstyle="steps-post", label=text + (",\nheld until the next one" if mark == "held" else ""))
        if pair and len(spec["series"]) > 1:
            handles.append(Line2D([], [], color=S.INK2, lw=1.2, label=text) if mark == "line" else
                           Line2D([], [], ls="none", marker="o", ms=3, mfc=S.INK2, mec="none", label=text))
    levels, sentence = _thresholds(panel, first) if thresholds else ([], "")
    if levels:
        for level in levels:
            ax.axhline(level, color=S.AXIS, lw=0.9, zorder=1)
        handle = Line2D([], [], color=S.AXIS, lw=0.9, label="thresholds of the architecture:\n" + sentence)
        if pair:
            handles.append(handle)
        else:
            handles = ax.get_legend_handles_labels()[0] + [handle]
    if spec.get("from_zero"):
        top = float(ax.dataLim.y1) if np.isfinite(ax.dataLim.y1) else 0.0
        ax.set_ylim(0.0, top * 1.12 if top > 0.0 else 1.0)
    if pair:
        if handles:
            _side_legend(ax, handles)
    elif len(drawn) > 1 or handles:
        _side_legend(ax, handles or None)
    ax.set_ylabel(f"{spec['quantity']} [{_unit(first, spec['series'][0][0])}]")
    _panel_title(ax, spec["title"])
    return drawn


def _lane_axis(ax, labels: Sequence[str]) -> None:
    n = len(labels)
    ax.set_yticks([n - 1 - i for i in range(n)])
    ax.set_yticklabels(labels)
    ax.set_ylim(-0.62, n - 0.38)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)


def _lane(ax, row: float, bars_per_run: List[List[Tuple[float, float]]], runs: List[_Run]) -> None:
    """One row of on-intervals: a single band for one execution, two half bands for a pair."""
    if len(runs) == 1:
        ax.broken_barh(bars_per_run[0], (row - 0.30, 0.60), facecolors=runs[0].colour, lw=0, zorder=3)
    else:
        ax.broken_barh(bars_per_run[0], (row + 0.04, 0.30), facecolors=runs[0].colour, lw=0, zorder=3)
        ax.broken_barh(bars_per_run[1], (row - 0.34, 0.30), facecolors=runs[1].colour, lw=0, zorder=3)


def _underline(ax, row: float, spans: Sequence[Tuple[float, float]]) -> None:
    if spans:
        ax.broken_barh([(a, b - a) for a, b in spans], (row - 0.50, 0.08), facecolors=S.INK, lw=0, zorder=4)


def _draw_bool_lanes(ax, rows: List[Tuple[str, str]], runs: List[_Run], grids: List[np.ndarray], dt: float,
                     comparison: Optional[Comparison], gap: float, title: str, extra=None) -> List[str]:
    """Rows of Boolean signals; ``extra`` adds rows of instants (lost messages) below them."""
    present = [(name, text) for name, text in rows if all(_have(r.result, name) for r in runs)]
    ticks = extra or []
    labels = [text for _, text in present] + [text for text, _ in ticks]
    n = len(labels)
    for i, (name, _) in enumerate(present):
        row = n - 1 - i
        bars = []
        for run, grid in zip(runs, grids):
            value, has = _held(run.result, name, grid)
            bars.append(_bars(grid, value.astype(bool) & has, dt))
        _lane(ax, row, bars, runs)
        if comparison is not None:
            _underline(ax, row, _merge(difference_spans(comparison, [name], dt), gap))
    for j, (_, times_per_run) in enumerate(ticks):
        row = n - 1 - len(present) - j
        if len(runs) == 1:
            ax.vlines(times_per_run[0], row - 0.30, row + 0.30, color=runs[0].colour, lw=0.7, zorder=3)
        else:
            ax.vlines(times_per_run[0], row + 0.04, row + 0.34, color=runs[0].colour, lw=0.7, zorder=3)
            ax.vlines(times_per_run[1], row - 0.34, row - 0.04, color=runs[1].colour, lw=0.7, zorder=3)
    _lane_axis(ax, labels)
    _panel_title(ax, title)
    return [name for name, _ in present]


def _state_names(runs: List[_Run]) -> List[str]:
    seen: List[str] = []
    for run in runs:
        for s in dict.fromkeys(run.result.signal("controller.state")[1].tolist()):
            if s not in seen:
                seen.append(s)
    known = [s for s in _STATES if s in seen or all((r.result.details.get("controller") or {}).get("logic", "built-in") == "built-in" for r in runs)]
    return known + [s for s in seen if s not in known]


def _draw_controller(ax, runs: List[_Run], grids: List[np.ndarray], dt: float, comparison: Optional[Comparison], gap: float) -> List[str]:
    """The state of the controller as a band: one row per state, filled while the controller is in it."""
    states = _state_names(runs)
    held = [_held(run.result, "controller.state", grid) for run, grid in zip(runs, grids)]
    flag = all(_have(r.result, "controller.stuck") for r in runs)
    labels = list(states) + (["status flag: long in one state"] if flag else [])
    n = len(labels)
    for i, state in enumerate(states):
        _lane(ax, n - 1 - i, [_bars(grid, (value == state) & has, dt) for (value, has), grid in zip(held, grids)], runs)
    drawn = ["controller.state"]
    if flag:
        bars = []
        for run, grid in zip(runs, grids):
            value, has = _held(run.result, "controller.stuck", grid)
            bars.append(_bars(grid, value.astype(bool) & has, dt))
        _lane(ax, 0, bars, runs)
        drawn.append("controller.stuck")
        if comparison is not None:
            _underline(ax, 0, _merge(difference_spans(comparison, ["controller.stuck"], dt), gap))
    if comparison is not None:
        spans = _merge(difference_spans(comparison, ["controller.state"], dt), gap)
        if spans:                                            # where the state differs, marked along the top of the band
            ax.broken_barh([(a, b - a) for a, b in spans], (n - 0.50, 0.08), facecolors=S.INK, lw=0, zorder=4)
    _lane_axis(ax, labels)
    _panel_title(ax, "Controller: state at each decision")
    return drawn


def _lost_messages(runs: List[_Run], t0: float, t1: float) -> List[Tuple[str, List[np.ndarray]]]:
    """Rows of instants at which a message was lost on a link or a reading was not sent, per component."""
    rows: List[Tuple[str, List[np.ndarray]]] = []
    components: List[Tuple[str, str]] = []
    for run in runs:
        for e in run.result.events():
            if e.kind in ("dropped", "reading_absent") and (e.component, e.kind) not in components:
                components.append((e.component, e.kind))
    for component, kind in components:
        times = [np.array([e.time_s for e in run.result.events(kind=kind, component=component) if t0 <= e.time_s <= t1]) for run in runs]
        what = "messages lost on the " if kind == "dropped" else "readings not sent by the "
        rows.append((what + node_label(_node(component), one_line=True), times))
    return rows


def _node(component: str) -> str:
    from ..names import node_of
    return node_of(component)


def _draw_faults(ax, result: Result, t0: float, t1: float) -> None:
    """One pair of rows per configured fault: when it was active, and when it directly modified a value."""
    labels: List[str] = []
    acts = result.faults.activations
    n = 2 * len(acts)
    for i, a in enumerate(acts):
        top, bottom = n - 1 - 2 * i, n - 2 - 2 * i
        spans = [(float(s), (t1 if e is None else float(e)) - float(s)) for s, e in a.intervals]
        ax.broken_barh(spans, (top - 0.30, 0.60), facecolors=S.ACCENT, lw=0, zorder=3)
        times = result.faults.effect_times(a.name)
        times = times[(times >= t0) & (times <= t1)]
        ax.vlines(times, bottom - 0.30, bottom + 0.30, color=S.INK2, lw=0.5, zorder=3)
        labels += [f"{a.name}: active", f"{a.name}: value directly modified"]
        ax.text(1.008, top, f"{a.fault_type} at {a.point}", transform=ax.get_yaxis_transform(), va="center", ha="left", color=S.INK2, fontsize=8)
        ax.text(1.008, bottom, f"{a.modified_count} value(s) in the whole execution" if a.modified_count else "no value modified",
                transform=ax.get_yaxis_transform(), va="center", ha="left", color=S.INK2, fontsize=8)
    _lane_axis(ax, labels)
    _panel_title(ax, "Injected faults (FIBlock): activation, and direct modification of a value at the injection point")


def _height(panel: str, runs: List[_Run]) -> float:
    pair = len(runs) > 1
    row = 0.30 if pair else 0.21
    if panel == "faults":
        return 0.34 + 0.40 * max(len(r.result.faults) for r in runs)
    if panel == "controller":
        return 0.36 + row * (len(_state_names(runs)) + 1)
    if panel == "switching":
        return 0.36 + row * sum(all(_have(r.result, n) for r in runs) for n, _ in _SWITCHING)
    if panel == "messages":
        return 0.36 + row * (sum(all(_have(r.result, n) for r in runs) for n, _ in _EXPIRY) + 2)
    if panel in ("water", "methane", "interlock"):
        return 1.75
    return 0.85 if panel.startswith("age_") else 1.05


def _draw(axes, panels: List[str], runs: List[_Run], comparison: Optional[Comparison], t0: float, t1: float, thresholds: bool) -> Dict[str, List[str]]:
    """Draw the chosen panels into the axes; returns the signals shown in each."""
    faulty = runs[-1].result
    dt = float(faulty.times["physics_dt_s"])
    grids = [_grid(r.result, t0, t1) for r in runs]
    gap = (t1 - t0) / 500.0
    windows = _fault_windows(faulty, t1)
    shown: Dict[str, List[str]] = {}
    for ax, panel in zip(axes, panels):
        _shade(ax, windows)
        if panel == "faults":
            _draw_faults(ax, faulty, t0, t1)
            shown[panel] = []
        elif panel == "controller":
            shown[panel] = _draw_controller(ax, runs, grids, dt, comparison, gap)
        elif panel == "switching":
            shown[panel] = _draw_bool_lanes(ax, _SWITCHING, runs, grids, dt, comparison, gap, "Components: commands, supply and motor (filled while true)")
        elif panel == "messages":
            shown[panel] = _draw_bool_lanes(ax, _EXPIRY, runs, grids, dt, comparison, gap,
                                            "Communication: expired readings (filled while true) and lost messages (one tick each)",
                                            extra=_lost_messages(runs, t0, t1))
        else:
            shown[panel] = _draw_lines(ax, panel, runs, t0, t1, thresholds)
            if comparison is not None:
                for a, b in _merge(difference_spans(comparison, shown[panel], dt), gap):
                    ax.axvspan(a, b, ymin=0.0, ymax=0.045, color=S.INK, lw=0, zorder=6)
        ax.set_xlim(t0, t1)
    axes[-1].set_xlabel("time [s]")
    return shown


def _note(fig, panels: List[str], shown: Dict[str, List[str]], **more) -> None:
    fig.dependbench_panels = list(panels)
    fig.dependbench_signals = {k: list(v) for k, v in shown.items()}
    for k, v in more.items():
        setattr(fig, k, v)


def _describe(result: Result) -> str:
    choices = result.architecture["choices"]
    return (f"architecture {result.architecture['architecture_id']} (sensor links: {choices.get('comm_topology')}; methane interlock: "
            f"{choices.get('methane_interlock')}), scenario {result.conditions['settings'].get('scenario')}, seed {result.provenance['seed']}")


# --------------------------------------------------------------------------------------- one execution
@styled
def plot_execution(result: Result, panels: Union[None, str, Sequence[str]] = None, t_start: Optional[float] = None,
                   t_end: Optional[float] = None, thresholds: bool = True, axes=None, figsize: Optional[Tuple[float, float]] = None,
                   title: Optional[str] = None):
    """One execution: physical processes, component behaviour and communication over time.

    ``result``      a result of ``dbench.simulate`` (or one of a pair), recorded with ``record="all"`` or with the
                    signals of the panels wanted.
    ``panels``      names of panels (``dependbench.viz.plots.PANELS``) or of groups (``"physical"``, ``"components"``,
                    ``"communication"``, ``"ages"``, ``"all"``); default: every panel this architecture has and that
                    was recorded. Panels of components that do not exist in the architecture (the interlock) are
                    left out.
    ``t_start``, ``t_end``  the time window in seconds (default: the whole execution).
    ``thresholds``  draw the switching thresholds of the architecture as thin lines (decisions of the design).
    ``axes``        one existing axes per panel, to draw into a figure of your own; ``figsize`` otherwise.

    Windows in which a fault was active are shaded in every panel; the first panel lists each fault with the
    instants at which it directly modified a value. Returns the figure; ``fig.dependbench_panels`` names its panels."""
    from matplotlib.patches import Patch
    t0, t1 = _window(result, t_start, t_end)
    chosen = _select([result], panels)
    runs = [_Run(result, S.BLUE, None, 1.2, 3)]
    fig, axs = _figure(len(chosen), [_height(p, runs) for p in chosen], axes, figsize)
    shown = _draw(axs, chosen, runs, None, t0, t1, thresholds)
    if axes is None:
        fig.suptitle(title if title is not None else "One execution\n" + _describe(result), x=0.01, ha="left", fontsize=9, color=S.INK)
        if len(result.faults):
            fig.legend(handles=[Patch(facecolor=S.ACCENT_TINT, edgecolor="none", label=S.WORDS["active"] + " (shaded in every panel)")],
                       loc="outside lower left", ncols=1)
    _note(fig, chosen, shown)
    return fig


# ----------------------------------------------------------------------------------------- a matched pair
@styled
def plot_pair(nominal: Result, faulty: Result, comparison: Optional[Comparison] = None, panels: Union[None, str, Sequence[str]] = None,
              t_start: Optional[float] = None, t_end: Optional[float] = None, thresholds: bool = True, axes=None,
              figsize: Optional[Tuple[float, float]] = None, title: Optional[str] = None):
    """Two executions in the same panels: the fault-free one in neutral grey, the one with the fault in blue.

    ``nominal``, ``faulty``  normally the two results of ``dbench.simulate_pair(..., record="all")``; any two executions
                    with the same horizon and step can be drawn (two architectures in the same environment).
    ``comparison``  ``dbench.compare(nominal, faulty)``; computed here when omitted.
    The other arguments are those of :func:`plot_execution`.

    Where the two lines coincide the executions are identical. A thin dark bar along the bottom of a panel (under a
    row, in the panels drawn as rows) marks the intervals in which the quantities of that panel differ between the
    two executions: an observation about two traces, not a statement about its cause. When the two executions are
    not a matched pair (they differ in architecture, conditions, seed or controller), the title says in what they
    differ and the legend calls them the reference execution and the second execution."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    if comparison is None:
        comparison = compare(nominal, faulty)
    t0, t1 = _window(faulty, t_start, t_end)
    chosen = _select([nominal, faulty], panels)
    names = S.roles(comparison)
    runs = [_Run(nominal, S.REFERENCE, names["reference"], 2.0, 2), _Run(faulty, S.BLUE, names["second"], 1.0, 3)]
    fig, axs = _figure(len(chosen), [_height(p, runs) for p in chosen], axes, figsize)
    shown = _draw(axs, chosen, runs, comparison, t0, t1, thresholds)
    if axes is None:
        matched = ("Matched pair (same architecture, environment and noise; only the faults differ)" if names["matched"] else
                   "Two executions, not a matched pair" + (f" (they differ in: {', '.join(names['different'])})" if names["different"] else ""))
        fig.suptitle(title if title is not None else f"{matched}\n" + _describe(faulty), x=0.01, ha="left", fontsize=9, color=S.INK)
        handles = [Line2D([], [], color=S.REFERENCE, lw=2.0, label=names["reference"]),
                   Line2D([], [], color=S.BLUE, lw=1.2, label=names["second"]),
                   Patch(facecolor=S.ACCENT_TINT, edgecolor="none", label=S.WORDS["active"]),
                   Line2D([], [], color=S.INK, lw=2.2, solid_capstyle="butt", label=S.WORDS["interval_differs"])]
        fig.legend(handles=handles, loc="outside lower left", ncols=4)
    _note(fig, chosen, shown, dependbench_comparison=comparison)
    return fig


# ------------------------------------------------------------------------------------ several executions
def _groups(results) -> List[Tuple[Optional[str], List[Result]]]:
    if isinstance(results, Mapping):
        groups = [(str(k), list(v)) for k, v in results.items()]
    else:
        groups = [(None, list(results))]
    if not groups or any(not g for _, g in groups):
        raise InvalidConditions("plot_across_seeds needs at least one execution in every group")
    if len(groups) > 3:
        raise InvalidConditions("at most three groups of executions fit one picture; draw further groups in further pictures")
    return groups


@styled
def plot_across_seeds(results, signal: str, t_start: Optional[float] = None, t_end: Optional[float] = None, reference: Optional[str] = None,
                      axes=None, figsize: Optional[Tuple[float, float]] = None, title: Optional[str] = None):
    """One signal over several executions (several seeds): every execution as a thin line, with their median and
    their range (smallest to largest value at each time).

    ``results``    a sequence of results, e.g. from ``dbench.simulate_many(..., record=[signal])``, or a mapping
                   ``{label: sequence}`` with up to three groups (e.g. the fault-free and the faulty executions of
                   several matched pairs); each group gets its own panel on the same axes scales.
    ``signal``     a recorded signal. A numerical signal is drawn as described; an event-sampled one as the value held
                   at each time; a Boolean one as the share of executions in which it is true.
    ``reference``  the label of the group to draw in the neutral colour of the fault-free execution.
    ``axes``       one existing axes per group, to draw into a figure of your own; ``figsize`` otherwise.

    The median and the range describe the executions given; they are not an estimate for other seeds and no line
    here is a limit."""
    import warnings
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    groups = _groups(results)
    first = groups[0][1][0]
    if signal not in first.registry:
        first.signal(signal)                                 # raises UnknownSignal with the list of signals
    info = first.registry[signal]
    if info.dtype == "str":
        raise InvalidConditions(f"{signal!r} is a text signal; plot_execution shows it as a band")
    t0, t1 = _window(first, t_start, t_end)
    grid = _grid(first, t0, t1)
    fig, axs = _figure(len(groups), [2.6 if len(groups) == 1 else 2.0] * len(groups), axes, figsize, width=9.0)
    counts = []
    limits = []
    for axis, (label, members) in zip(axs, groups):
        colour = S.REFERENCE if (label is not None and label == reference) else S.BLUE
        columns = np.vstack([align_signal(r, signal, grid, numeric=True)["value"] for r in members])
        counts.append(len(members))
        if info.dtype == "bool":
            axis.plot(grid, np.nanmean(columns, axis=0), color=colour, lw=1.4, zorder=3)
            handles = [Line2D([], [], color=colour, lw=1.4, label=f"share of the {len(members)} executions")]
            axis.set_ylim(-0.03, 1.03)
        else:
            for row in columns:
                axis.plot(grid, row, color=colour, lw=0.5, alpha=0.45, zorder=2)
            with warnings.catch_warnings():                  # a time at which no execution has a value yet
                warnings.simplefilter("ignore", category=RuntimeWarning)
                low, high, median = np.nanmin(columns, axis=0), np.nanmax(columns, axis=0), np.nanmedian(columns, axis=0)
            axis.fill_between(grid, low, high, color=colour, alpha=0.10, lw=0, zorder=1)
            axis.plot(grid, median, color=colour, lw=1.8, zorder=4)
            handles = [Line2D([], [], color=colour, lw=1.8, label=f"median of the {len(members)} executions"),
                       Line2D([], [], color=colour, lw=0.5, alpha=0.7, label="each execution"),
                       Patch(facecolor=colour, alpha=0.10, edgecolor="none", label="range: smallest to largest")]
            limits.append(axis.get_ylim())
        axis.set_xlim(t0, t1)
        axis.set_ylabel("share of executions [–]" if info.dtype == "bool" else f"{info.description} [{_unit(first, signal)}]")
        _panel_title(axis, f"{signal} over {len(members)} executions" + (f": {label}" if label is not None else ""))
        axis.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.008, 1.03))
    if limits:                                               # the same scale in every panel, so that the groups can be compared by eye
        for axis in axs:
            axis.set_ylim(min(a for a, _ in limits), max(b for _, b in limits))
    axs[-1].set_xlabel("time [s]")
    if axes is None and title is not None:
        fig.suptitle(title, x=0.01, ha="left", fontsize=9, color=S.INK)
    _note(fig, ["across_seeds"] * len(groups), {"across_seeds": [signal]}, dependbench_executions=counts)
    return fig


def _rows_of(table) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """Rows and, when they can be found, the units of the metrics."""
    units: Dict[str, str] = {}
    if hasattr(table, "table") and hasattr(table, "cases"):                 # a dependbench.Sweep
        rows = table.table()
        try:
            done = next(c.index for c in table.cases if c.status == "done")
            units = dict(table.result(done).metric_units)
        except Exception:                                                   # summaries only: the units are not stored
            units = {}
    elif isinstance(table, Mapping):
        keys = list(table)
        n = len(table[keys[0]]) if keys else 0
        rows = [{k: table[k][i] for k in keys} for i in range(n)]
    else:
        rows = [dict(r) for r in table]
    return rows, units


@styled
def plot_sweep(table, metric: str, by: str = "architecture_label", hue: Optional[str] = None, unit: Optional[str] = None, ax=None,
               figsize: Optional[Tuple[float, float]] = None, title: Optional[str] = None):
    """A metric of the executions of a sweep, one mark per execution, grouped by a label.

    ``table``   a ``dependbench.Sweep``, or rows such as ``sweep.table()`` / ``dbench.metrics_table(results)`` (a list of
                mappings), or columns (a mapping of equally long lists).
    ``metric``  the column to show (a metric of the results, e.g. ``"peak_water_level_m"``).
    ``by``      the column that names the rows of the picture (default: the label of the architecture; also
                ``"conditions_label"``, ``"faults_label"``, ``"seed"``, any column).
    ``hue``     a second column, with at most three values, shown by colour and marker; default: the role in a
                matched pair (fault-free / with the fault) when the sweep was run with ``pairs=True``.
    ``unit``    the unit of the metric when it cannot be read from the sweep.

    Every mark is one execution. Nothing is averaged, ranked or compared with a limit."""
    from matplotlib.lines import Line2D
    rows, units = _rows_of(table)
    rows = [r for r in rows if r.get("status", "done") == "done" and isinstance(r.get(metric), (int, float)) and not isinstance(r.get(metric), bool)]
    if not rows:
        raise InvalidConditions(f"no execution in this table has a numerical value of {metric!r}")
    if by not in rows[0]:
        raise InvalidConditions(f"the table has no column {by!r}; columns: {sorted(rows[0])[:40]}")
    if hue is None and any(r.get("pair_role") is not None for r in rows):
        hue = "pair_role"
    categories = list(dict.fromkeys(str(r[by]) for r in rows))
    levels = list(dict.fromkeys(r.get(hue) for r in rows)) if hue is not None else [None]
    if len(levels) > 3:
        raise InvalidConditions(f"column {hue!r} has {len(levels)} values; at most three fit one picture (colour and marker). "
                                "Select rows first, or draw one picture per value.")
    fixed = {"nominal": (S.REFERENCE, "o", S.WORDS["reference"]), "faulty": (S.BLUE, "D", S.WORDS["faulty"])}
    spare = [(S.BLUE, "o"), (S.AQUA, "D"), (S.INK2, "s")]
    looks = []
    for i, level in enumerate(levels):
        if hue == "pair_role" and level in fixed:
            looks.append(fixed[level])
        else:
            looks.append((*spare[i], "executions" if level is None else f"{hue} = {level}"))
    fig, (axis,) = _figure(1, [0.9 + 0.48 * len(categories) * max(1.0, 0.75 * len(levels))], ax, figsize, width=9.0)
    n = len(categories)
    for i, (level, (colour, marker, _)) in enumerate(zip(levels, looks)):
        centre = 0.0 if len(levels) == 1 else (0.22 - 0.44 * i / (len(levels) - 1))
        for c, category in enumerate(categories):
            values = [float(r[metric]) for r in rows if str(r[by]) == category and (hue is None or r.get(hue) == level)]
            if not values:
                continue
            spread = np.linspace(-0.07, 0.07, len(values)) if len(values) > 1 else np.zeros(1)   # side by side, in the order of the table
            axis.plot(values, (n - 1 - c) + centre + spread, ls="none", marker=marker, ms=5.0, mfc=colour, mec=S.SURFACE, mew=0.6,
                      alpha=0.9, zorder=3)
    axis.set_yticks([n - 1 - c for c in range(n)])
    axis.set_yticklabels([c.replace(", ", "\n") for c in categories])          # a label of several decisions: one per line
    axis.set_ylim(-0.6, n - 0.4)
    axis.tick_params(axis="y", length=0)
    axis.grid(axis="y", visible=False)
    shown_unit = unit if unit is not None else units.get(metric)
    axis.set_xlabel(f"{metric} [{_UNITS.get(shown_unit, shown_unit)}]" if shown_unit else metric)
    handles = [Line2D([], [], ls="none", marker=m, ms=5, mfc=c, mec=S.SURFACE, mew=0.6, label=text) for c, m, text in looks]
    heading = title if title is not None else f"{metric} by {by}: one mark per execution ({len(rows)} executions)"
    if ax is None:
        fig.suptitle(heading, x=0.01, ha="left", fontsize=9, fontweight="bold", color=S.INK)
        if hue is not None:
            fig.legend(handles=handles, loc="outside lower left", ncols=3)
    else:
        _panel_title(axis, heading)
        if hue is not None:
            axis.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.008, 1.03))
    _note(fig, ["sweep"], {"sweep": [metric]}, dependbench_executions=len(rows), dependbench_categories=categories)
    return fig


# ------------------------------------------------------------------------------------------- timeline
@styled
def plot_timeline(comparison: Comparison, t_start: Optional[float] = None, t_end: Optional[float] = None, ax=None,
                  figsize: Optional[Tuple[float, float]] = None, title: Optional[str] = None):
    """The timeline of a comparison: for each fault when it was active and when it directly modified a value at its
    injection point, and for each component when its recorded behaviour differs from the reference execution.

    ``comparison``  ``dbench.compare(nominal, faulty)``.
    ``t_start``, ``t_end``  the time window in seconds (default: from zero to the last time that appears).

    Components are ordered by the time of their first observed difference; components without any are listed below
    them. Components without a recorded signal (the links) cannot be compared and are not listed. The order in time
    is an observation: it does not show by which path, or whether through the listed components at all, a difference
    arose."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    faults = comparison.faults
    by_node = comparison.by_node()
    compared: Dict[str, List[str]] = {}
    for s in comparison.signals.values():
        compared.setdefault(s.node, []).append(s.name)
    order = [n["id"] for n in comparison.graph.get("nodes", [])]
    quiet = [n for n in order if n in compared and n not in by_node] + sorted(n for n in compared if n not in order and n not in by_node)
    nodes = list(by_node) + quiet
    last = [0.0]
    for f in faults.values():
        last += [b for _, b in f["intervals"] if b is not None] + [a for a, _ in f["intervals"]] + list(f["modification_times"][-1:])
    last += [s.last_time_s for s in comparison.signals.values() if s.last_time_s is not None]
    t0 = 0.0 if t_start is None else float(t_start)
    t1 = float(t_end) if t_end is not None else max(last) if max(last) > t0 else t0 + 1.0
    labels: List[str] = []
    notes: List[Tuple[str, str]] = []
    for name, f in faults.items():
        labels += [f"fault {name}: active", f"fault {name}: value directly modified"]
        spans = ", ".join(f"{seconds(a)} to {'the end' if b is None else seconds(b)}" for a, b in f["intervals"]) or "never active"
        notes += [(f"{f['fault_type']} at {f['point']}; active {spans}", S.INK2),
                  (f"{f['modified_count']} value(s), first at {seconds(f['first_modified_s'])}" if f["modified_count"] else "no value modified", S.INK2)]
    for n in nodes:
        labels.append(node_label(n, one_line=True))
        if n in by_node:
            notes.append((f"differs since t = {seconds(by_node[n]['first_time_s'])} ({len(by_node[n]['signals'])} of {len(compared[n])} signal(s))", S.INK2))
        else:
            notes.append((S.WORDS["no_difference"] + f" ({len(compared[n])} signal(s) compared)", S.MUTED))
    rows = len(labels)
    fig, (axis,) = _figure(1, [0.75 + 0.24 * rows], ax, figsize, width=9.0)
    gap = (t1 - t0) / 600.0
    y = rows - 1
    for name, f in faults.items():
        axis.broken_barh([(a, (t1 if b is None else b) - a) for a, b in f["intervals"]], (y - 0.30, 0.60), facecolors=S.ACCENT, lw=0, zorder=3)
        times = np.asarray(f["modification_times"], dtype=float)
        axis.vlines(times[(times >= t0) & (times <= t1)], y - 1 - 0.30, y - 1 + 0.30, color=S.INK2, lw=0.5, zorder=3)
        y -= 2
    for a, b in [(a, t1 if b is None else b) for f in faults.values() for a, b in f["intervals"]]:
        axis.axvspan(a, b, color=S.ACCENT_TINT, lw=0, zorder=0)
    for n in nodes:
        if n in by_node:
            spans = _merge(difference_spans(comparison, by_node[n]["signals"]), gap)
            axis.broken_barh([(a, max(b - a, gap)) for a, b in spans], (y - 0.16, 0.32), facecolors=S.BLUE, lw=0, zorder=3)
            axis.plot([by_node[n]["first_time_s"]], [y], ls="none", marker="o", ms=6.5, mfc=S.BLUE, mec=S.SURFACE, mew=1.2, zorder=5)
        y -= 1
    for i, (text, colour) in enumerate(notes):
        axis.text(1.008, rows - 1 - i, text, transform=axis.get_yaxis_transform(), va="center", ha="left", color=colour, fontsize=8)
    _lane_axis(axis, labels)
    for tick, n in zip(axis.get_yticklabels()[2 * len(faults):], nodes):
        if n not in by_node:
            tick.set_color(S.MUTED)
    axis.set_xlim(t0, t1)
    axis.set_xlabel("time [s]")
    names = S.roles(comparison)
    matched = "a matched pair" if names["matched"] else "two executions that are not a matched pair"
    _panel_title(axis, title if title is not None else f"Timeline of {matched}: fault activity, direct modification, and observed differences by component")
    if ax is None:
        handles = [Patch(facecolor=S.ACCENT, edgecolor="none", label=S.WORDS["active"]),
                   Line2D([], [], ls="none", marker="|", ms=8, mec=S.INK2, mew=0.8, label=S.WORDS["modified"])] if faults else []
        handles += [Patch(facecolor=S.BLUE, edgecolor="none", label=names["differs"]),
                   Line2D([], [], ls="none", marker="o", ms=6, mfc=S.BLUE, mec=S.SURFACE, mew=1.0, label=S.WORDS["first_difference"])]
        fig.legend(handles=handles, loc="outside lower left", ncols=4)
    _note(fig, ["timeline"], {"timeline": sorted(n for names in compared.values() for n in names)}, dependbench_rows=list(labels),
          dependbench_nodes=list(nodes))
    return fig
