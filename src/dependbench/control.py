"""Connecting your own controller.

The supervisory controller of the mine-pump CPS decides, every ``controller.period_s`` seconds, whether the pump
is commanded ON or OFF. By default that decision is taken by the built-in five-state logic
(:class:`dependbench.components.cyber.Controller`). A researcher can supply the decision logic instead::

    class MyController:
        def reset(self, context):            # optional: called once at the start of every execution
            self.limit = context.parameters["methane_inhibit_pct"]
        def decide(self, obs):               # called at every decision instant
            if obs.methane_pct is None or obs.water_level_m is None:
                return None                  # send nothing
            return obs.water_level_m > 2.0 and obs.methane_pct < self.limit      # True = ON, False = OFF

    result = dependbench.simulate(controller=MyController(), seed=1)

What stays exactly as it is: the schedule (the decision instants), sensing, the links with their latencies, the
readings' ages, fault injection (including the points on the controller's inputs and on its command), the command
link, the pump's own treatment of an expired command, the independent methane interlock, the physics and the
recording. Your logic replaces *only* the mapping from what the controller has received to the command word.

Your logic sees what the controller sees, never the plant: the readings last delivered to it, when they were
sampled, and whether they have reached their time-outs. The architecture's controller-side choices (thresholds,
``methane_stale_policy``, ``water_stale_policy``, time-outs) are passed in ``context`` as information; applying
them, or something else, is up to your logic. DependBench contains no adaptation algorithm and none is implied here.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional

import numpy as np


@dataclass(frozen=True)
class ControllerContext:
    """What a controller is told once, at the start of an execution.

    ``parameters``  the controller-side settings of the architecture: ``period_s``, ``water_high_m``, ``water_low_m``,
                    ``methane_inhibit_pct``, ``methane_release_pct``, ``methane_timeout_s``, ``water_timeout_s``,
                    ``methane_stale_policy``, ``water_stale_policy``, ``stuck_after_s``.
    ``architecture``  all architecture choices, as plain data.
    ``horizon_s``, ``physics_dt_s``  the length of the execution and the physics step.
    ``rng``         a random generator of your own, derived from the execution's seed (reproducible, and independent
                    of every other stream of the simulation).
    """
    parameters: Mapping[str, Any]
    architecture: Mapping[str, Any]
    horizon_s: float
    physics_dt_s: float
    rng: np.random.Generator


@dataclass(frozen=True)
class ControllerObservation:
    """What the controller knows at a decision instant.

    ``time_s``            the decision instant.
    ``water_level_m``     the water reading last delivered to the controller (after noise, transport and any fault);
                          ``None`` until the first one has arrived.
    ``water_sampled_s``, ``water_received_s``, ``water_age_s``   when that reading was sampled, when it arrived, and
                          ``time_s - water_sampled_s``; ``None`` / NaN until the first one has arrived.
    ``water_expired``     its age has reached ``water_timeout_s``.
    ``methane_pct`` ...   the same for the methane reading.
    ``last_command``      the command word issued at the previous decision (``None`` if none was issued).
    ``decision``          the index of this decision, from 1.
    """
    time_s: float
    water_level_m: Optional[float]
    water_sampled_s: Optional[float]
    water_received_s: Optional[float]
    water_age_s: float
    water_expired: bool
    methane_pct: Optional[float]
    methane_sampled_s: Optional[float]
    methane_received_s: Optional[float]
    methane_age_s: float
    methane_expired: bool
    last_command: Optional[bool]
    decision: int


class ControllerLogic:
    """Optional base class; any object with a ``decide(observation)`` method is accepted.

    ``decide`` returns ``True`` (command ON), ``False`` (command OFF) or ``None`` (issue no command at this instant).
    Optional members: ``reset(context)`` (start of every execution), ``on_reading(kind, value, sampled_s,
    received_s)`` (a reading has just been delivered; ``kind`` is ``"water_level"`` or ``"methane"``), a text
    attribute ``state`` (recorded as the signal ``controller.state`` and in state-change events), and
    ``describe()`` returning plain data stored in the result's provenance.
    """
    name: Optional[str] = None
    state: str = "External"

    def reset(self, context: ControllerContext) -> None:      # pragma: no cover - trivial default
        pass

    def decide(self, observation: ControllerObservation) -> Optional[bool]:
        raise NotImplementedError


def controller_name(logic) -> str:
    return str(getattr(logic, "name", None) or type(logic).__qualname__)
