"""What the three visualisation layers share: the optional packages (imported only when a picture is made), the
colours, the display names of the components, and the wording of everything that is said about faults and
differences.

Colours do one job each and are the same in every picture:

``INK``        true physical quantities (water level, methane concentration);
``BLUE``       the execution being looked at; in a matched pair, the execution with the fault;
``AQUA``       a second quantity in the same panel (always with a second cue: a stepped line or another marker);
``REFERENCE``  neutral grey: the fault-free execution of a matched pair;
``ACCENT``     reserved for faults: the windows in which a fault was active, and the injection point it sits on.

Blue, aqua and the orange accent are a documented triple that stays distinguishable for readers with the common
forms of colour blindness; no picture uses more than these three hues, and identity never rests on colour alone.
"""
from __future__ import annotations

import functools
from typing import Any, Dict

from ..errors import MissingOptionalDependency

INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, SURFACE = "#e6e5df", "#c3c2b7", "#ffffff"
BLUE, AQUA = "#2a78d6", "#1baf7a"
BLUE_TINT = "#d3e4f8"
REFERENCE = "#8a897f"
REFERENCE_TINT = "#eeede9"
ACCENT, ACCENT_TINT = "#eb6834", "#fbe6da"

RC: Dict[str, Any] = {
    "font.size": 8.5, "axes.labelsize": 8.5, "axes.titlesize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": AXIS, "axes.linewidth": 0.6, "axes.labelcolor": INK2, "text.color": INK, "xtick.color": INK2, "ytick.color": INK2,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "grid.linestyle": "-",
    "lines.linewidth": 1.2, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
    "legend.frameon": False, "legend.handlelength": 1.6, "legend.borderaxespad": 0.2,
    "figure.dpi": 110, "savefig.dpi": 150, "hatch.linewidth": 0.5,
}

# ---------------------------------------------------------------------------------------------- wording
# Four different things are kept apart everywhere: a fault being ACTIVE, a fault directly MODIFYING a value at its
# injection point, behaviour OBSERVED TO DIFFER between two matched executions, and components REACHABLE along the
# connections of the architecture. None of these phrases names a cause, a verdict or a measure of dependability.
WORDS: Dict[str, str] = {
    "active": "fault active",
    "active_now": "fault active at this time",
    "injected": "fault placed at this injection point, not active at this time",
    "modified": "value directly modified at the injection point",
    "modified_now": "a value was directly modified at this injection point by this time",
    "differs": "behaviour differs from the fault-free execution",
    "differs_now": "behaviour differs from the fault-free execution by this time",
    "first_difference": "first observed difference",
    "reachable": "reachable by the structure, no difference observed so far",
    "not_reachable": "not reachable by the structure from the injection point",
    "point": "injection point (no fault placed here in this execution)",
    "no_difference": "no difference observed",
    "reference": "fault-free execution",
    "faulty": "execution with the fault",
    "interval_differs": "interval in which the two executions differ",
}

# ------------------------------------------------------------------------------------ names for display
# The identifiers of the structure graph stay what they are in tables and in code; pictures use these names.
NODE_LABELS: Dict[str, str] = {
    "water_environment": "water inflow\nand surges",
    "methane_source": "methane\nreleases",
    "sump": "sump",
    "methane_zone": "mine atmosphere\n(methane)",
    "ventilation": "ventilation",
    "water_sensor": "water-level\nsensor",
    "methane_sensor": "methane\nsensor",
    "methane_interlock_sensor": "interlock's\nmethane sensor",
    "water_link": "water link",
    "methane_link": "methane link",
    "sensor_link": "shared\nsensor link",
    "command_link": "command link",
    "supervisory_controller": "supervisory\ncontroller",
    "methane_interlock_gate": "methane\ninterlock",
    "pump_motor": "pump motor",
    "pump_hydraulics": "pump\nhydraulics",
}


def node_label(node: str, one_line: bool = False) -> str:
    """The display name of a node of the structure graph."""
    text = NODE_LABELS.get(node, node.replace("_", " "))
    return text.replace("\n", " ") if one_line else text


def roles(comparison) -> Dict[str, Any]:
    """How the two executions of a comparison are called. They are "the fault-free execution" and "the execution
    with the fault" only when the first has no fault and the second has one; a pair is "matched" only when
    architecture, conditions, seed, environment and controller are the same, so that the faults are all that differs."""
    metrics = comparison.metrics.get("faults_configured") or {}
    fault_free = metrics.get("a") == 0 and bool(comparison.faults)
    different = [k for k, same in comparison.matched.items() if not same]
    reference = WORDS["reference"] if fault_free else "reference execution"
    return {"matched": not different and fault_free, "different": different, "reference": reference,
            "second": WORDS["faulty"] if fault_free else "second execution",
            "differs": WORDS["differs"] if fault_free else "behaviour differs from the reference execution",
            "differs_now": WORDS["differs_now"] if fault_free else "behaviour differs from the reference execution by this time"}


def seconds(t) -> str:
    """A time in seconds, written without needless decimals."""
    if t is None:
        return "–"
    t = float(t)
    return f"{t:.0f} s" if abs(t - round(t)) < 1e-9 else f"{t:g} s"


# ------------------------------------------------------------------------------------ optional packages
def pyplot():
    """``matplotlib.pyplot``, imported at the moment a picture is made."""
    try:
        import matplotlib.pyplot as plt
    except ImportError as e:
        raise MissingOptionalDependency("dependbench.viz needs the optional package matplotlib to draw pictures: pip install matplotlib "
                                        '(or install DependBench with the extra: pip install "/path/to/DependBench[viz]"). '
                                        "Simulation, comparison and export work without it.") from e
    return plt


def widgets():
    """``ipywidgets``, imported at the moment the notebook panel is built."""
    try:
        import ipywidgets
    except ImportError as e:
        raise MissingOptionalDependency("dependbench.viz.notebook needs the optional package ipywidgets for the interactive panel: "
                                        'pip install ipywidgets (or install DependBench with the extra: pip install "/path/to/DependBench[viz]"). '
                                        "The plotting functions of dependbench.viz.plots and dependbench.viz.schematic work without it.") from e
    return ipywidgets


def styled(function):
    """Run a drawing function with matplotlib present and with the shared look, without touching global settings."""
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        pyplot()
        import matplotlib
        with matplotlib.rc_context(RC):
            return function(*args, **kwargs)
    return wrapper
