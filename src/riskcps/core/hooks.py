"""Generic injection hooks: the only place where RiskCPS meets a fault injector.

A component that offers an injection point calls ``hooks.apply(point, value)``
where the value passes. With no injector attached the value comes back
unchanged. With an injector attached, the value comes back as the injector
leaves it, together with the names of the faults that changed it (the tags
that propagate downstream). The injector is any object with ``advance(t)``
and ``inject(point, value)`` returning something with ``value``, ``missing``
and ``caused_by``: FIBlock's ``Campaign`` is one, but RiskCPS does not import
FIBlock and does not know which fault types exist.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, FrozenSet, List, Optional


class _Missing:
    def __repr__(self):
        return "MISSING"

    def __bool__(self):
        return False


MISSING = _Missing()


@dataclass(frozen=True)
class Injected:
    value: Any
    missing: bool
    tags: FrozenSet[str]


class InjectionHooks:
    def __init__(self):
        self._injector = None
        self._points: List[str] = []

    def attach(self, injector) -> None:
        """Attach an injector (e.g. a FIBlock Campaign). ``None`` detaches."""
        self._injector = injector

    @property
    def injector(self):
        return self._injector

    def declare(self, point: str) -> str:
        """Components declare their injection points so they can be listed."""
        if point not in self._points:
            self._points.append(point)
        return point

    def points(self) -> List[str]:
        return list(self._points)

    def advance(self, t: float) -> None:
        if self._injector is not None:
            self._injector.advance(t)

    def apply(self, point: str, value) -> Injected:
        if self._injector is None:
            return Injected(value, False, frozenset())
        out = self._injector.inject(point, value)
        if out.missing:
            return Injected(MISSING, True, frozenset(out.caused_by))
        return Injected(out.value, False, frozenset(out.caused_by))
