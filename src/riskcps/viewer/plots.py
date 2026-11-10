"""Plots for the viewer (matplotlib). The core never imports this module."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from ..core import Trace
from .labels import SIGNAL_LABELS, STATE_LABELS, component_label, property_label
from .schematic import plot_schematic  # noqa: F401  (re-exported: the schematic used to live here)
from .signals import station_signals

STATES = ["Stopped", "Ready", "Running", "WaterLowStopped", "MethaneHighStopped"]


def fault_windows(campaign) -> List[Dict[str, Any]]:
    """Activation/deactivation windows per fault, from the fault log."""
    if campaign is None:
        return []
    open_at: Dict[str, float] = {}
    windows = []
    for r in campaign.log.faults():
        if r.kind == "activation":
            open_at[r.injector] = r.time
        elif r.kind == "deactivation" and r.injector in open_at:
            windows.append({"fault": r.injector, "start": open_at.pop(r.injector), "end": r.time})
    for f, t0 in open_at.items():
        windows.append({"fault": f, "start": t0, "end": None})
    return windows


def _intervals(t: List[float], flags: List[bool], t_end: float) -> List[tuple]:
    """(start, end) intervals during which a sampled boolean signal was true."""
    out, start = [], None
    for ti, v in zip(t, flags):
        if v and start is None:
            start = ti
        elif not v and start is not None:
            out.append((start, ti))
            start = None
    if start is not None:
        out.append((start, t_end))
    return out


def _event_lane(ax, sig, campaign, verdicts, t_end: float, scale: float, fault_labels=None):
    """One strip with a row per fault (active windows), the property violations and the stuck flag."""
    rows: List[str] = []
    fault_labels = fault_labels or {}
    faults = [inj.name for inj in campaign.injectors] if campaign is not None else []
    windows = fault_windows(campaign)
    for f in faults:
        rows.append(fault_labels.get(f, f))
        y = len(rows) - 1
        spans = [(w["start"] * scale, ((w["end"] if w["end"] is not None else t_end) - w["start"]) * scale)
                 for w in windows if w["fault"] == f]
        if spans:
            ax.broken_barh(spans, (y - 0.35, 0.7), color="#ef6c00", alpha=0.8)
        else:
            ax.text(0, y, "  never activated", fontsize=7, va="center", color="grey")
    for v in verdicts or []:
        if not v.satisfied and v.first_violation is not None:
            rows.append(f"{property_label(v.property)} violated")
            y = len(rows) - 1
            if v.violation_duration > 0:
                ax.broken_barh([(v.first_violation * scale, v.violation_duration * scale)], (y - 0.35, 0.7),
                               color="black", alpha=0.6)
            ax.plot([v.first_violation * scale], [y], marker="v", color="black", ms=7, ls="none")
    if not any(not v.satisfied for v in verdicts or []):
        rows.append("no property violated")
    stuck = sig["stuck flag"]
    spans = [(a * scale, (b - a) * scale) for a, b in _intervals(stuck["t"], stuck["y"], t_end)]
    if spans:
        rows.append("controller stuck")
        ax.broken_barh(spans, (len(rows) - 1 - 0.35, 0.7), color="#795548")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(rows, fontsize=7)
    ax.set_ylim(-0.9, len(rows) - 0.4)
    ax.invert_yaxis()
    ax.set_ylabel("events", fontsize=8)
    ax.grid(alpha=0.3, axis="x")
    return len(rows)


def plot_signals(trace: Trace, campaign=None, nominal: Optional[Trace] = None, fault: Optional[str] = None,
                 verdicts=None, minutes: bool = True, fault_labels: Optional[Dict[str, str]] = None):
    """Synchronised signals of one run, with an event strip on top.

    The event strip shows when each fault was active, when a property was
    first violated and when the controller was flagged stuck. With ``fault``
    given, the samples carrying that fault's tag are marked in red on every
    signal, which shows the propagation. With ``nominal`` given (same seed,
    no faults), its curves are drawn dashed.
    """
    sig = station_signals(trace)
    nom = station_signals(nominal) if nominal is not None else None
    scale = 1 / 60.0 if minutes else 1.0
    t_end = sig["water level, true [m]"]["t"][-1] if sig["water level, true [m]"]["t"] else 0.0
    n_rows = (len(campaign.injectors) if campaign is not None else 0) + 2 + sum(1 for v in verdicts or [] if not v.satisfied)
    lane_h = 0.35 + 0.28 * n_rows
    fig, axes = plt.subplots(5, 1, figsize=(12, 9.5 + lane_h), sharex=True,
                             gridspec_kw={"height_ratios": [lane_h, 2, 2, 1.3, 1]})
    ax_e, ax_w, ax_m, ax_s, ax_p = axes

    def draw(ax, key, style, color, drawstyle="default", marker=None):
        s = sig[key]
        if not s["t"]:
            return
        ax.plot([t * scale for t in s["t"]], s["y"], style, color=color, lw=1, drawstyle=drawstyle,
                label=SIGNAL_LABELS.get(key, key), marker=marker, ms=2)
        if fault:
            tt = [t * scale for t, tags in zip(s["t"], s["tags"]) if fault in tags]
            yy = [y for y, tags in zip(s["y"], s["tags"]) if fault in tags]
            if tt:
                ax.plot(tt, yy, ".", color="red", ms=3, label=None)
        if nom is not None and nom[key]["t"]:
            n = nom[key]
            ax.plot([t * scale for t in n["t"]], n["y"], "--", color=color, lw=0.8, alpha=0.6, drawstyle=drawstyle,
                    label=None)

    _event_lane(ax_e, sig, campaign, verdicts, t_end, scale, fault_labels)
    draw(ax_w, "water level, true [m]", "-", "tab:blue")
    draw(ax_w, "water level, sensed [m]", "", "tab:cyan", marker=".")
    draw(ax_m, "methane, true [%]", "-", "tab:red")
    draw(ax_m, "methane, sensed [%]", "", "tab:orange", marker=".")
    st = sig["controller state"]
    if st["t"]:
        ax_s.plot([t * scale for t in st["t"]], [STATES.index(v) if v in STATES else -1 for v in st["y"]],
                  drawstyle="steps-post", color="tab:purple", lw=1)
        if fault:
            tt = [t * scale for t, tags in zip(st["t"], st["tags"]) if fault in tags]
            yy = [STATES.index(v) if v in STATES else -1 for v, tags in zip(st["y"], st["tags"]) if fault in tags]
            ax_s.plot(tt, yy, ".", color="red", ms=3)
        if nom is not None and nom["controller state"]["t"]:
            n = nom["controller state"]
            ax_s.plot([t * scale for t in n["t"]], [STATES.index(v) if v in STATES else -1 for v in n["y"]],
                      "--", drawstyle="steps-post", color="tab:purple", lw=0.8, alpha=0.6)
        ax_s.set_yticks(range(len(STATES)))
        ax_s.set_yticklabels([STATE_LABELS.get(s, s) for s in STATES], fontsize=7)
    draw(ax_p, "controller command", "-", "tab:green", drawstyle="steps-post")
    draw(ax_p, "pump on", "-", "tab:olive", drawstyle="steps-post")
    ax_p.set_ylim(-0.1, 1.2)
    ax_p.set_yticks([0, 1]); ax_p.set_yticklabels(["off", "on"], fontsize=7)
    ax_w.set_ylabel("water level [m]"); ax_m.set_ylabel("methane [% vol]"); ax_s.set_ylabel("controller state")
    ax_p.set_ylabel("command / motor energized")
    ax_p.set_xlabel("time [min]" if minutes else "time [s]")
    for w in fault_windows(campaign):
        end = w["end"] if w["end"] is not None else t_end
        for ax in (ax_w, ax_m, ax_s, ax_p):
            ax.axvspan(w["start"] * scale, end * scale, color="grey", alpha=0.08)
    extra = []
    if fault:
        extra.append(Line2D([], [], ls="none", marker=".", color="red", label=f"carries {(fault_labels or {}).get(fault, 'fault ' + fault)}"))
    if nom is not None:
        extra.append(Line2D([], [], ls="--", color="grey", label="same seed without faults"))
    for ax in (ax_w, ax_m, ax_p):
        h, l = ax.get_legend_handles_labels()
        ax.legend(h + (extra if ax is ax_w else []), l + ([e.get_label() for e in extra] if ax is ax_w else []),
                  loc="upper right", fontsize=7)
        ax.grid(alpha=0.3)
    ax_s.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def plot_reach(stats: Dict[str, Any], fault_labels: Optional[Dict[str, str]] = None):
    """Probability that each fault's error reached each component, over the seeds of a multi-seed run."""
    faults = stats["faults"]
    fault_labels = fault_labels or {}
    comps = list(next(iter(stats["reach_probability"].values())).keys()) if faults else []
    fig, ax = plt.subplots(figsize=(10, 2.6 + 0.4 * len(faults)))
    k = max(1, len(faults))
    for i, f in enumerate(faults):
        vals = [stats["reach_probability"][f][c] for c in comps]
        ax.bar([x + i * 0.8 / k for x in range(len(comps))], vals, width=0.8 / k, label=fault_labels.get(f, f))
    ax.set_xticks([x + 0.4 - 0.4 / k for x in range(len(comps))])
    ax.set_xticklabels([component_label(c) for c in comps], rotation=25, ha="right", fontsize=7)
    ax.set_ylim(0, 1.05); ax.set_ylabel("fraction of runs"); ax.grid(alpha=0.3, axis="y")
    ax.set_title(f"How often the fault's error reached each component ({stats['runs']} runs)", fontsize=9)
    ax.legend(fontsize=7)
    fig.tight_layout()
    return fig
