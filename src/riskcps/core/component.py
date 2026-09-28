"""Component types and component instances.

A *component type* is a set of parameters describing a kind of component: a
pump model with its capacity and power, a sensor model with its sampling
period and noise. A *component instance* is one such component placed in the
system under a name, wired to others. A design instantiates types at
locations; several instances may share one type. Types are plain dataclasses
so they can be listed, compared and, later, chosen by a design-space search.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any, Dict

if TYPE_CHECKING:  # pragma: no cover
    from .simulation import Simulation


@dataclass(frozen=True)
class ComponentType:
    """Base class of all component types (parameter records)."""

    def parameters(self) -> Dict[str, Any]:
        return asdict(self)

    @property
    def kind(self) -> str:
        return type(self).__name__


class Component:
    """Base class of all component instances.

    ``name`` is unique in the simulation and is used for injection points,
    random streams and trace records. ``ctype`` is the component's type.
    """

    domain: str = "generic"        # physical | sensing | control | actuation | communication

    def __init__(self, sim: "Simulation", name: str, ctype: ComponentType):
        self.sim = sim
        self.name = name
        self.ctype = ctype
        sim.register(self)

    # convenience accessors ----------------------------------------------------
    @property
    def t(self) -> float:
        return self.sim.scheduler.t

    def record(self, variable: str, value, tags=frozenset()) -> None:
        self.sim.trace.record(self.t, self.name, self.domain, variable, value, tags)

    def rng(self, stream: str = "main"):
        return self.sim.rng(f"{self.name}.{stream}")

    def __repr__(self):
        return f"{type(self).__name__}({self.name!r}, {self.ctype.kind})"
