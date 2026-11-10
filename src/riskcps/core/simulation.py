"""The simulation kernel: one scheduler, one seed, named random streams, the components.

Every stochastic process draws from its own stream, derived from the seed and the
stream's name through SHA-256, so the draws are the same in every process and
adding a component never changes another's draws. Names live in disjoint
namespaces: ``riskcps.environment.*`` for exogenous inputs, ``riskcps.component.*``
for component noise, and ``fiblock.*`` for the fault injector, whose root seed is
itself derived (:func:`fault_seed`) and therefore can never coincide with a
simulator stream. The ``legacy-2026`` naming reproduces the stream names of the
pre-consolidation code for the legacy profile only.
"""
from __future__ import annotations

import hashlib
from typing import Dict

import numpy as np

from .scheduler import Scheduler

RNG_SCHEMAS = ("riskcps-v2", "legacy-2026")
_LEGACY_ENVIRONMENT = {"initial_level": "sump.initial", "inflow": "sump.inflow", "initial_methane": "methane.initial",
                       "methane_release": "methane.release"}


def _key(name: str) -> int:
    return int.from_bytes(hashlib.sha256(name.encode("utf-8")).digest()[:8], "little")


def stream_name(schema: str, role: str, name: str) -> str:
    if schema == "riskcps-v2":
        return f"riskcps.{role}.{name}"
    if schema == "legacy-2026":
        return _LEGACY_ENVIRONMENT[name] if role == "environment" else name
    raise ValueError(f"unknown random-stream schema {schema!r}")


def stream(seed: int, schema: str, role: str, name: str) -> np.random.Generator:
    """The generator of one named stream under ``seed``."""
    return np.random.default_rng(np.random.SeedSequence([int(seed), _key(stream_name(schema, role, name))]))


def fault_seed(seed: int) -> int:
    """Root seed handed to the fault injector for an execution with ``seed`` (namespace ``fiblock``)."""
    return int(np.random.SeedSequence([int(seed), _key("fiblock.campaign")]).generate_state(1, dtype=np.uint64)[0] >> 1)


class Simulation:
    def __init__(self, seed: int, rng_schema: str = "riskcps-v2", t0: float = 0.0):
        if rng_schema not in RNG_SCHEMAS:
            raise ValueError(f"unknown random-stream schema {rng_schema!r}")
        self.seed = int(seed)
        self.rng_schema = rng_schema
        self.scheduler = Scheduler(t0)
        self.components: Dict[str, object] = {}
        self._rngs: Dict[str, np.random.Generator] = {}

    def register(self, component) -> None:
        if component.name in self.components:
            raise ValueError(f"duplicate component name {component.name!r}")
        self.components[component.name] = component

    def rng(self, name: str, role: str = "component") -> np.random.Generator:
        key = stream_name(self.rng_schema, role, name)
        if key not in self._rngs:
            self._rngs[key] = np.random.default_rng(np.random.SeedSequence([self.seed, _key(key)]))
        return self._rngs[key]

    @property
    def t(self) -> float:
        return self.scheduler.t

    def run(self, until: float) -> None:
        self.scheduler.run(until)
