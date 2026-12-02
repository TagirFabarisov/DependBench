"""The simulation kernel: one scheduler, one seed, named random streams, the components.

Every stochastic process draws from its own stream, derived from the seed and the stream's name through
SHA-256, so the draws are the same in every process and adding a component never changes another's draws.
Names live in disjoint namespaces: ``riskcps.environment.*`` for exogenous inputs, ``riskcps.component.*`` for
component noise (the prefix is the exemplar's former name, kept so that the streams are those of earlier versions); the fault injector receives a root seed of its own (:func:`fault_seed`), so its streams
can never coincide with a simulator stream.
"""
from __future__ import annotations

import hashlib
from typing import Dict

import numpy as np

from ..version import IDENTITY_PREFIX
from .scheduler import Scheduler

# The identifier of the random-number scheme, and the prefix of the stream names from which every random stream is
# derived, keep the exemplar's former name: changing either would change every random realisation.
RNG_SCHEMA = "riskcps-v2"


def _key(name: str) -> int:
    return int.from_bytes(hashlib.sha256(name.encode("utf-8")).digest()[:8], "little")


def stream_name(role: str, name: str) -> str:
    return f"{IDENTITY_PREFIX}.{role}.{name}"


def stream(seed: int, role: str, name: str) -> np.random.Generator:
    """The generator of one named stream under ``seed`` (``role``: "environment" or "component")."""
    return np.random.default_rng(np.random.SeedSequence([int(seed), _key(stream_name(role, name))]))


def fault_seed(seed: int) -> int:
    """Root seed handed to the fault injector for an execution with ``seed``."""
    return int(np.random.SeedSequence([int(seed), _key("fiblock.campaign")]).generate_state(1, dtype=np.uint64)[0] >> 1)


class Simulation:
    def __init__(self, seed: int, t0: float = 0.0):
        self.seed = int(seed)
        self.scheduler = Scheduler(t0)
        self.components: Dict[str, object] = {}
        self._rngs: Dict[str, np.random.Generator] = {}

    def register(self, component) -> None:
        if component.name in self.components:
            raise ValueError(f"duplicate component name {component.name!r}")
        self.components[component.name] = component

    def rng(self, name: str, role: str = "component") -> np.random.Generator:
        key = stream_name(role, name)
        if key not in self._rngs:
            self._rngs[key] = np.random.default_rng(np.random.SeedSequence([self.seed, _key(key)]))
        return self._rngs[key]

    @property
    def t(self) -> float:
        return self.scheduler.t

    def run(self, until: float) -> None:
        self.scheduler.run(until)
