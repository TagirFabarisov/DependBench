"""Viewer: a thin inspection layer over the station, its trace and its faults.

Nothing here changes the model. The viewer builds FIBlock campaigns from the
real ``fiblock`` registry and the station's declared injection points, runs
the existing ``run_station``, and reads the trace, the fault log and the
verdicts. ``labels`` holds the plain-language vocabulary the notebook shows
instead of internal identifiers. Plotting and widgets are optional
dependencies of this package only; the simulation core never imports them.

Since 10 November 2026 the viewers run through :func:`riskcps.simulate` (via the deprecated
``run_station`` wrapper) and show the **legacy_2026 physics**; "pump on" in their plots and verdicts
is the motor's actual electrical state. They are an optional aid for looking at executions, not a
second simulator; the default illustrative model is used through ``riskcps.simulate`` directly.
"""
from .campaign_builder import FaultSpec, build_campaign, catalogue
from .experiment import Experiment, run_experiment
from .propagation import format_chain, propagation_chain
from .signals import signal_table, station_signals
from .stats import multi_seed

__all__ = ["FaultSpec", "build_campaign", "catalogue", "Experiment", "run_experiment", "format_chain",
           "propagation_chain", "signal_table", "station_signals", "multi_seed"]
