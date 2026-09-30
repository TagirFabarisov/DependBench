"""Build FIBlock campaigns from plain fault specifications.

The catalogue lists what can be chosen: the station's injection points, and
FIBlock's registered fault types, fault events and fault effects with their
parameters. A :class:`FaultSpec` is the plain record of one choice; a list of
them becomes a real ``fiblock.Campaign``.
"""
from __future__ import annotations

import dataclasses
import inspect
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..station import StationConfig, build_station


def _parameters_of(cls) -> Dict[str, Any]:
    """Constructor parameters of a class with their defaults (no default → None)."""
    out: Dict[str, Any] = {}
    if dataclasses.is_dataclass(cls):
        for f in dataclasses.fields(cls):
            if f.init:
                out[f.name] = None if f.default is dataclasses.MISSING else f.default
        return out
    for p in inspect.signature(cls.__init__).parameters.values():
        if p.name == "self" or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            continue
        out[p.name] = None if p.default is inspect.Parameter.empty else p.default
    return out


def catalogue(config: Optional[StationConfig] = None) -> Dict[str, Any]:
    """What the viewer offers: injection points, fault types, events, effects."""
    import fiblock
    from fiblock import FaultEffect, FaultEvent, FaultType, registry

    sim = build_station(config or StationConfig(), seed=0)
    types, events, effects = {}, {}, {}
    for name, cls in registry().items():
        if isinstance(cls, type) and issubclass(cls, FaultType):
            types[name] = _parameters_of(cls)
        elif isinstance(cls, type) and issubclass(cls, FaultEvent):
            events[name] = _parameters_of(cls)
        elif isinstance(cls, type) and issubclass(cls, FaultEffect):
            effects[name] = _parameters_of(cls)
    return {"points": sim.injection_points(), "types": types, "events": events, "effects": effects,
            "fiblock_version": fiblock.__version__}


@dataclass
class FaultSpec:
    """One fault to inject: where, what, when, how long. Plain data, saved with the run."""
    point: str
    fault_type: str
    fault_params: Dict[str, Any] = field(default_factory=dict)
    event: str = "Deterministic"
    event_params: Dict[str, Any] = field(default_factory=dict)
    effect: str = "ConstantTime"
    effect_params: Dict[str, Any] = field(default_factory=dict)
    name: Optional[str] = None          # the injector's name in FIBlock and the tag in the trace (F1, F2, ... when None)
    title: Optional[str] = None         # a person's short title for the fault, e.g. "Methane sensor stuck low"

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "FaultSpec":
        return cls(**d)

    def describe(self, raw: bool = False) -> str:
        """One readable line; ``raw=True`` gives the internal identifiers instead."""
        if raw:
            fp = ", ".join(f"{k}={v}" for k, v in self.fault_params.items())
            ep = ", ".join(f"{k}={v}" for k, v in self.event_params.items())
            xp = ", ".join(f"{k}={v}" for k, v in self.effect_params.items())
            return f"{self.name or self.fault_type}: {self.fault_type}({fp}) on {self.point}, {self.event}({ep}), {self.effect}({xp})"
        from .labels import (ACTIVATION_MODES, DURATION_MODES, FAULT_TYPES, describe_params, option_label, target_label)
        what = option_label(FAULT_TYPES, self.fault_type).lower()
        wp = describe_params(FAULT_TYPES, self.fault_type, self.fault_params)
        when = option_label(ACTIVATION_MODES, self.event).lower()
        ep = describe_params(ACTIVATION_MODES, self.event, self.event_params)
        how_long = option_label(DURATION_MODES, self.effect).lower()
        xp = describe_params(DURATION_MODES, self.effect, self.effect_params)
        head = f"{self.name}: " if self.name else ""
        return (f"{head}{target_label(self.point)} — {what}" + (f" ({wp})" if wp else "") + f". Activation: {when}"
                + (f", {ep}" if ep else "") + f". Duration: {how_long}" + (f", {xp}" if xp else "") + ".")


def named(specs: List[FaultSpec]) -> List[FaultSpec]:
    """The same specifications with a short name (F1, F2, ...) where none was given."""
    return [sp if sp.name else dataclasses.replace(sp, name=f"F{i + 1}") for i, sp in enumerate(specs)]


def build_campaign(specs: List[FaultSpec], seed: int):
    """Turn fault specifications into a real fiblock Campaign."""
    import fiblock
    from fiblock import Campaign, FaultInjector

    points: Dict[str, list] = {}
    for i, sp in enumerate(specs):
        fault = getattr(fiblock, sp.fault_type)(**sp.fault_params)
        event = getattr(fiblock, sp.event)(**sp.event_params)
        effect = getattr(fiblock, sp.effect)(**sp.effect_params)
        name = sp.name or f"{sp.fault_type}@{sp.point}#{i}"
        points.setdefault(sp.point, []).append(FaultInjector(fault, event, effect, name=name))
    return Campaign(points, seed=seed)
