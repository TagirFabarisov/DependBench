"""Optional visualisation of DependBench executions, in three layers.

    from dependbench import viz

    viz.plot_execution(result)                    # layer 1: static pictures (dependbench.viz.plots)
    viz.plot_pair(nominal, faulty)
    viz.plot_timeline(dbench.compare(nominal, faulty))
    viz.plot_across_seeds(results, "sump.level_m")
    viz.plot_sweep(sweep, "peak_water_level_m")
    viz.draw_schematic(architecture)              # layer 2: the architecture as built (dependbench.viz.schematic)
    viz.draw_schematic(comparison=c, time_s=2600.0)
    viz.panel()                                   # layer 3: an interactive panel for a notebook (dependbench.viz.notebook)
    viz.show(nominal, faulty)

The layers draw what the ordinary interfaces return (``dbench.simulate``, ``dbench.simulate_pair``, ``dbench.run_sweep``,
``dbench.compare``, ``dbench.graph``) and run nothing in any other way. The rest of the package never imports this one, so
simulation without a display is unaffected. Layers 1 and 2 need matplotlib, layer 3 also ipywidgets; each is
imported only when a function that needs it is called, and :class:`dependbench.MissingOptionalDependency` says what
to install when it is absent.

No picture presents a verdict, a requirement, a measure of dependability or a statement of cause. Four things are kept
apart in every picture and legend: a fault being *active*; a fault *directly modifying* a value at its injection
point; behaviour *observed to differ* between two executions; and components *reachable* along the connections of
the architecture. See ``docs/VISUALISATION.md``.
"""
from __future__ import annotations

from typing import Any

# the functions of each layer, by the module that defines them; a module is imported at first use
_WHERE = {
    "plot_execution": "plots", "plot_pair": "plots", "plot_across_seeds": "plots", "plot_sweep": "plots", "plot_timeline": "plots",
    "difference_spans": "plots", "PANELS": "plots", "GROUPS": "plots",
    "draw_schematic": "schematic", "status_at": "schematic", "values_at": "schematic", "STATUS_LABELS": "schematic",
    "panel": "notebook", "show": "notebook", "Panel": "notebook",
}

__all__ = sorted(_WHERE) + ["plots", "schematic", "notebook"]


def __getattr__(name: str) -> Any:
    import importlib
    if name in ("plots", "schematic", "notebook"):
        return importlib.import_module(f"{__name__}.{name}")
    if name in _WHERE:
        return getattr(importlib.import_module(f"{__name__}.{_WHERE[name]}"), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | set(__all__))
