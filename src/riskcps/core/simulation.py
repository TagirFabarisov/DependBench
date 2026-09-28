"""The simulation: one scheduler, one trace, one set of injection hooks, one seed."""
from __future__ import annotations

import hashlib
from typing import Dict, List, Optional

import numpy as np

from .hooks import InjectionHooks
from .scheduler import Scheduler
from .trace import Trace


def _key(name: str) -> int:
    return int.from_bytes(hashlib.sha256(name.encode()).digest()[:8], "little")


class Simulation:
    """Holds the clock, the components, the trace and the random streams.

    Every stochastic process draws from its own stream, derived from the
    simulation seed and the process name, so adding a component does not
    change another's draws. A fault injector attached through ``hooks``
    is advanced by the clock and consulted at the declared injection points.
    """

    def __init__(self, seed: int, t0: float = 0.0):
        self.seed = int(seed)
        self.scheduler = Scheduler(t0)
        self.trace = Trace()
        self.hooks = InjectionHooks()
        self.components: Dict[str, object] = {}
        self._rngs: Dict[str, np.random.Generator] = {}
        self.scheduler.on_time_advance(self.hooks.advance)

    # ----------------------------------------------------------------- members
    def register(self, component) -> None:
        if component.name in self.components:
            raise ValueError(f"duplicate component name {component.name!r}")
        self.components[component.name] = component

    def rng(self, stream: str) -> np.random.Generator:
        if stream not in self._rngs:
            self._rngs[stream] = np.random.default_rng(np.random.SeedSequence([self.seed, _key(stream)]))
        return self._rngs[stream]

    def attach_injector(self, injector) -> None:
        """Attach a fault injector (e.g. a FIBlock Campaign); it is advanced with the clock."""
        self.hooks.attach(injector)

    def injection_points(self) -> List[str]:
        return self.hooks.points()

    # ----------------------------------------------------------------- running
    @property
    def t(self) -> float:
        return self.scheduler.t

    def run(self, until: float) -> Trace:
        self.scheduler.run(until)
        return self.trace
