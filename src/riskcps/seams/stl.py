"""A minimal quantitative STL / two-trace HyperSTL evaluator for the SEAMS
requirements. Not a general logic engine: it supports exactly what P1–P5 use,
on signals sampled on one uniform time grid.

Semantics (Nguyen et al., MEMOCODE 2017, Sect. 4; Bartocci et al., ACM TECS
2023, Sect. 2, Def. 2.2), on a finite grid where inf/sup become min/max:

    ρ(z ≥ c, t)            = z(t) − c              ρ(z ≤ c, t) = c − z(t)
    ρ(¬φ, t)               = −ρ(φ, t)
    ρ(φ ∧ ψ, t)            = min(ρ(φ, t), ρ(ψ, t))
    ρ(φ ∨ ψ, t)            = max(ρ(φ, t), ρ(ψ, t))
    ρ(φ ⇒ ψ, t)            = max(−ρ(φ, t), ρ(ψ, t))
    ρ(G_[a,b] φ, t)        = min_{s ∈ [t+a, t+b]} ρ(φ, s)
    ρ(F_[a,b] φ, t)        = max_{s ∈ [t+a, t+b]} ρ(φ, s)
    ρ(∀π. φ, T)            = min_{π ∈ T} ρ(φ, π)       (T a finite trace collection)

A Boolean atom (a condition that is true or false, without a graded distance)
is given the robustness +B where true and −B where false; B is passed
explicitly by the caller and is the cap of the resulting margin, so that a
requirement whose antecedent never holds reports +B (vacuous), which the
caller must make visible through a coverage count.

A relational (two-trace) formula is evaluated on signals of two executions
aligned on the same grid; the predicate relates the two traces' components at
the same time (the t-HyperSTL fragment: no quantifier inside temporal operators).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Sequence

import numpy as np

# ------------------------------------------------------------------ atoms and connectives
def ge(z: np.ndarray, c: float) -> np.ndarray:
    """ρ(z ≥ c) = z − c."""
    return np.asarray(z, dtype=float) - c


def le(z: np.ndarray, c: float) -> np.ndarray:
    """ρ(z ≤ c) = c − z."""
    return c - np.asarray(z, dtype=float)


def boolean(mask: np.ndarray, cap: float) -> np.ndarray:
    """Robustness of a Boolean condition: +cap where true, −cap where false."""
    return np.where(np.asarray(mask, dtype=bool), float(cap), -float(cap))


def neg(r: np.ndarray) -> np.ndarray:
    return -np.asarray(r, dtype=float)


def and_(*rs: np.ndarray) -> np.ndarray:
    return np.minimum.reduce([np.asarray(r, dtype=float) for r in rs])


def or_(*rs: np.ndarray) -> np.ndarray:
    return np.maximum.reduce([np.asarray(r, dtype=float) for r in rs])


def implies(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """ρ(a ⇒ b) = max(−ρ(a), ρ(b))."""
    return np.maximum(-np.asarray(a, dtype=float), np.asarray(b, dtype=float))


# ------------------------------------------------------------------ temporal operators
def _window(r: np.ndarray, dt: float, a: float, b: float, reduce) -> np.ndarray:
    """Apply ``reduce`` over [t+a, t+b] for every t whose whole window lies on the grid.
    Returns an array of length n − (b/dt) (the final incomplete windows are not evaluated)."""
    r = np.asarray(r, dtype=float)
    ia, ib = int(round(a / dt)), int(round(b / dt))
    if ib < ia:
        raise ValueError("empty interval")
    n = len(r) - ib
    if n <= 0:
        return np.empty(0)
    width = ib - ia + 1
    windows = np.lib.stride_tricks.sliding_window_view(r[ia:ia + n + width - 1], width)
    return reduce(windows, axis=1)


def globally(r: np.ndarray, dt: float, a: float = 0.0, b: float = 0.0) -> np.ndarray:
    """ρ(G_[a,b] φ, t) = min over [t+a, t+b], for every t with a complete window."""
    return _window(r, dt, a, b, np.min)


def eventually(r: np.ndarray, dt: float, a: float = 0.0, b: float = 0.0) -> np.ndarray:
    """ρ(F_[a,b] φ, t) = max over [t+a, t+b], for every t with a complete window."""
    return _window(r, dt, a, b, np.max)


# ------------------------------------------------------------------ results with provenance
@dataclass
class Robustness:
    """The value of a (possibly relational) formula on one execution or one pair,
    with the time at which the minimum was observed and what was covered."""
    value: Optional[float]                  # None = undefined
    witness_time: Optional[float] = None    # time of the minimum of the robustness signal
    interval: Optional[Sequence[float]] = None   # [t0, t1] over which the outer G/F was taken
    coverage: Dict[str, Any] = field(default_factory=dict)   # e.g. number of trigger instants, so vacuity is visible
    vacuous: bool = False                   # the antecedent never held: value is the cap
    undefined: Optional[str] = None         # reason when value is None

    @property
    def satisfied(self) -> Optional[bool]:
        return None if self.value is None else bool(self.value >= 0)

    def to_dict(self) -> Dict[str, Any]:
        return {"value": self.value, "satisfied": self.satisfied, "witness_time": self.witness_time,
                "interval": list(self.interval) if self.interval is not None else None,
                "coverage": self.coverage, "vacuous": self.vacuous, "undefined": self.undefined}


def minimum_over(signal: np.ndarray, t: np.ndarray, interval: Optional[Sequence[float]] = None,
                 **coverage) -> Robustness:
    """ρ(G_I φ) with I given in absolute time: the minimum of the robustness signal
    over I and the time at which it occurs. Undefined when I contains no sample."""
    signal, t = np.asarray(signal, dtype=float), np.asarray(t, dtype=float)
    n = min(len(signal), len(t))
    signal, t = signal[:n], t[:n]
    if interval is not None:
        m = (t >= interval[0]) & (t <= interval[1])
        signal, t = signal[m], t[m]
    if signal.size == 0:
        return Robustness(None, interval=interval, coverage=coverage, undefined="no sample in the interval")
    i = int(np.argmin(signal))
    return Robustness(float(signal[i]), float(t[i]), [float(t[0]), float(t[-1])], coverage)


def forall(results: Sequence[Robustness]) -> Robustness:
    """ρ(∀π. φ) over a finite collection: the minimum; undefined when the collection
    is empty or every member is undefined (never 'satisfied' by absence)."""
    defined = [r for r in results if r.value is not None]
    if not defined:
        return Robustness(None, undefined="no eligible member" if not results else "every member undefined",
                          coverage={"members": len(results), "defined": 0})
    worst = min(defined, key=lambda r: r.value)
    return Robustness(worst.value, worst.witness_time, worst.interval,
                      {"members": len(results), "defined": len(defined), "witness": worst.coverage},
                      vacuous=all(r.vacuous for r in defined))
