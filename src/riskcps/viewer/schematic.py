"""The case-study schematic: one pump station drawn with engineering symbols.

The picture is fixed (this is not an editor). It is drawn with matplotlib so
it appears in the notebook, in exported notebooks and in saved figures.
Given a status per component (from ``propagation_chain``) the same picture
highlights where a fault was injected, which components received or computed
from erroneous data, where the physical state changed, which components
carried the error without changing their behaviour, and which were not
reached at all.

Symbols follow common process-instrumentation practice: a sensor is a circle
with a two-letter tag (LT = level transmitter, AT = analyser transmitter),
the controller is a rectangle with a double border (a shared control
function), signal lines are dashed, the pump is a circle with a triangle on
a pipe, and its motor is a circle marked M.
"""
from __future__ import annotations

from typing import Dict, Optional

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch, Patch, Polygon, Rectangle

from .labels import STATUS_LABELS

# fill, edge, line width, hatch per status
STYLES: Dict[str, dict] = {
    "not_reached": dict(fc="white", ec="#4d4d4d", lw=1.3, hatch=None),
    "origin": dict(fc="#ffcdd2", ec="#c62828", lw=3.0, hatch=None),
    "affected": dict(fc="#ffe0b2", ec="#ef6c00", lw=2.2, hatch=None),
    "consequence": dict(fc="#ef9a9a", ec="#b71c1c", lw=2.6, hatch=None),
    "tolerated": dict(fc="#fff9c4", ec="#f9a825", lw=2.2, hatch="//"),
}
WATER = "#bbdefb"
DOMAIN_COLOUR = {"physical": "#1565c0", "sensing": "#2e7d32", "control": "#6a1b9a", "communication": "#546e7a",
                 "actuation": "#827717"}

# where the "fault injected here" marker sits for each component
ANCHOR = {"water_sensor": (4.9, 2.75), "methane_sensor": (5.2, 5.15), "controller": (8.9, 4.45),
          "link.water_sensor->controller": (6.45, 2.95), "link.methane_sensor->controller": (6.6, 4.55),
          "link.controller->pump": (11.0, 3.7), "pump": (11.9, 2.9), "sump": (2.4, 3.35)}


def _style(status: Optional[Dict[str, str]], name: str, default_fc="white") -> dict:
    """Drawing style of one component given the status map (plain when unhighlighted)."""
    s = status.get(name, "not_reached") if status else "not_reached"
    st = dict(STYLES[s])
    if s == "not_reached":
        st["fc"] = default_fc
    return st


def plot_schematic(status: Optional[Dict[str, str]] = None, title: Optional[str] = None, ax=None, legend: bool = True):
    """Draw the station; with ``status`` (component → status) highlight a fault's propagation."""
    if ax is None:
        fig, ax = plt.subplots(figsize=(13, 5.8))
    else:
        fig = ax.figure
    ax.set_xlim(-0.7, 14.2)
    ax.set_ylim(-0.3, 6.1)
    ax.set_aspect("equal")
    ax.axis("off")

    def label(x, y, text, domain, size=8.5, **kw):
        ax.text(x, y, text, ha="center", va="center", fontsize=size, color=DOMAIN_COLOUR[domain], **kw)

    # ---- mine atmosphere (methane) -------------------------------------------------------------
    st = _style(status, "methane", "#f3f7fa")
    ax.add_patch(FancyBboxPatch((0.4, 3.75), 5.5, 2.05, boxstyle="round,pad=0.04", fc=st["fc"], ec="#90a4ae",
                                lw=1.2, ls=(0, (2, 2)), hatch=st["hatch"]))
    label(2.3, 5.55, "Mine atmosphere: methane concentration", "physical", 9, fontweight="bold")
    ax.annotate("", xy=(0.45, 4.5), xytext=(-0.5, 4.5), arrowprops=dict(arrowstyle="->", lw=1.2, color="#1565c0"))
    ax.text(-0.55, 4.7, "methane release\n(steady + bursts)", fontsize=7, color="#1565c0", ha="left", va="bottom")
    ax.annotate("", xy=(6.8, 5.2), xytext=(5.95, 5.2), arrowprops=dict(arrowstyle="->", lw=1.2, color="#1565c0"))
    ax.text(6.4, 5.35, "ventilation", fontsize=7, color="#1565c0", ha="center", va="bottom")

    # ---- sump (open tank with water) -------------------------------------------------------------
    st = _style(status, "sump", WATER)
    highlighted = bool(status) and status.get("sump", "not_reached") != "not_reached"
    ax.plot([0.8, 0.8, 4.0, 4.0], [3.2, 0.5, 0.5, 3.2], color="black", lw=2.5, solid_capstyle="round")
    surface = [(0.85 + i * 0.31, 2.05 + (0.06 if i % 2 else -0.06)) for i in range(11)]
    water = [(0.85, 0.55), (3.95, 0.55)] + list(reversed(surface))
    ax.add_patch(Polygon(water, closed=True, fc=st["fc"], ec=st["ec"] if highlighted else "none", lw=st["lw"],
                         hatch=st["hatch"]))
    label(1.9, 1.55, "Sump", "physical", 10, fontweight="bold")
    label(1.9, 1.2, "water level h", "physical", 7.5)
    ax.annotate("", xy=(1.4, 2.6), xytext=(-0.5, 2.6), arrowprops=dict(arrowstyle="->", lw=1.6, color="#1565c0"))
    ax.text(-0.55, 2.75, "water inflow\n(varying + surges)", fontsize=7, color="#1565c0", ha="left", va="bottom")

    # ---- pipe, pump and motor -----------------------------------------------------------------------
    ax.plot([3.2, 3.2, 11.4], [0.75, 1.0, 1.0], color="black", lw=1.6, zorder=1)     # suction pipe leaves the sump
    ax.annotate("", xy=(13.9, 1.0), xytext=(12.4, 1.0), arrowprops=dict(arrowstyle="-|>", lw=1.6, color="black"))
    ax.text(13.2, 1.2, "discharge", fontsize=7, color="#1565c0", ha="center")
    st = _style(status, "pump")
    ax.add_patch(Circle((11.9, 1.0), 0.5, fc=st["fc"], ec=st["ec"], lw=st["lw"], hatch=st["hatch"], zorder=3))
    ax.add_patch(Polygon([(11.65, 0.7), (11.65, 1.3), (12.3, 1.0)], closed=True, fc=st["ec"], ec="none", zorder=4))
    ax.plot([11.9, 11.9], [1.5, 2.15], color=st["ec"], lw=st["lw"] * 0.7, zorder=2)
    ax.add_patch(Circle((11.9, 2.45), 0.3, fc=st["fc"], ec=st["ec"], lw=st["lw"], hatch=st["hatch"], zorder=3))
    ax.text(11.9, 2.45, "M", ha="center", va="center", fontsize=8, fontweight="bold", zorder=5)
    label(11.9, 0.25, "Pump", "actuation", 10, fontweight="bold")

    # ---- sensors (instrument bubbles) -------------------------------------------------------------------
    st = _style(status, "water_sensor")
    ax.plot([4.0, 4.5], [2.2, 2.2], color="black", lw=1.2)
    ax.add_patch(Circle((4.9, 2.2), 0.4, fc=st["fc"], ec=st["ec"], lw=st["lw"], hatch=st["hatch"], zorder=3))
    ax.text(4.9, 2.2, "LT", ha="center", va="center", fontsize=9, fontweight="bold", zorder=5)
    label(4.9, 1.55, "Water level\nsensor", "sensing", 8)
    st = _style(status, "methane_sensor")
    ax.add_patch(Circle((5.2, 4.6), 0.4, fc=st["fc"], ec=st["ec"], lw=st["lw"], hatch=st["hatch"], zorder=3))
    ax.text(5.2, 4.6, "AT", ha="center", va="center", fontsize=9, fontweight="bold", zorder=5)
    label(5.2, 3.98, "Methane\nsensor", "sensing", 8)

    # ---- controller ------------------------------------------------------------------------------------
    st = _style(status, "controller")
    ax.add_patch(Rectangle((7.6, 2.5), 2.6, 1.7, fc=st["fc"], ec=st["ec"], lw=st["lw"], hatch=st["hatch"], zorder=3))
    ax.add_patch(Rectangle((7.7, 2.6), 2.4, 1.5, fc="none", ec=st["ec"], lw=0.8, zorder=4))
    label(8.9, 3.85, "Pump controller", "control", 9.5, fontweight="bold", zorder=5)
    ax.text(8.9, 3.15, "water high → run\nwater low → stop\nmethane high → inhibit", ha="center", va="center",
            fontsize=7, color="#333333", zorder=5)

    # ---- communication links (dashed signal lines with a link node) ------------------------------------------
    def link(name, x0, y0, x1, y1, nx, ny):
        st = _style(status, name)
        ax.plot([x0, x1], [y0, y1], color=st["ec"], lw=st["lw"], ls=(0, (4, 3)), zorder=2)
        ax.add_patch(FancyBboxPatch((nx - 0.33, ny - 0.17), 0.66, 0.34, boxstyle="round,pad=0.03", fc=st["fc"],
                                    ec=st["ec"], lw=st["lw"], hatch=st["hatch"], zorder=3))
        ax.text(nx, ny, "link", ha="center", va="center", fontsize=6.5, color=DOMAIN_COLOUR["communication"], zorder=5)

    link("link.water_sensor->controller", 5.3, 2.2, 7.6, 3.0, 6.45, 2.6)
    link("link.methane_sensor->controller", 5.6, 4.6, 7.6, 3.8, 6.6, 4.2)
    link("link.controller->pump", 10.2, 3.35, 11.9, 2.75, 11.0, 3.35)
    ax.text(6.5, 1.95, "readings", fontsize=7, color=DOMAIN_COLOUR["communication"], ha="center")
    ax.text(11.0, 3.62, "command", fontsize=7, color=DOMAIN_COLOUR["communication"], ha="center")

    # ---- origin marker and legend ------------------------------------------------------------------------------
    if status:
        for name, s in status.items():
            if s == "origin" and name in ANCHOR:
                x, y = ANCHOR[name]
                ax.plot([x], [y], marker="*", ms=16, color="#c62828", mec="black", zorder=6)
        if legend:
            present = [s for s in ["origin", "affected", "consequence", "tolerated", "not_reached"] if s in status.values()]
            handles = [Patch(fc=STYLES[s]["fc"], ec=STYLES[s]["ec"], lw=1.5, hatch=STYLES[s]["hatch"],
                             label=STATUS_LABELS[s]) for s in present]
            ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, -0.02), fontsize=7.5, frameon=True, ncol=3)
    elif legend:
        handles = [Line2D([], [], color=DOMAIN_COLOUR[d], lw=3, label=lbl) for d, lbl in
                   [("physical", "physical / environment"), ("sensing", "sensors"), ("control", "controller"),
                    ("communication", "communication links"), ("actuation", "pump (actuator)")]]
        ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, -0.02), fontsize=7.5, frameon=True, ncol=5)
    if title:
        ax.set_title(title, fontsize=10)
    fig.tight_layout()
    return fig
