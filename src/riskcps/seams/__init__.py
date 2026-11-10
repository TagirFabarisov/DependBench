"""Deprecated location of the SEAMS 2027 study code. Kept so that existing imports
(``riskcps.seams``, ``riskcps.seams.adapter``, ``riskcps.seams.properties`` ...) continue to work.

The study now lives in :mod:`riskcps.studies.seams2027` and the requirement monitors in
:mod:`riskcps.requirements`; executions run through :func:`riskcps.simulate` with the ``legacy_2026``
physics unless another profile is requested.
"""
import sys as _sys
import warnings as _warnings

from ..requirements import seams_p1_p5 as properties
from ..requirements import stl
from ..studies import seams2027 as _study
from ..studies.seams2027 import adapter, architecture, campaign, design, evaluate as _evaluate_module, reward, scenarios

_warnings.warn("riskcps.seams is deprecated: use riskcps.studies.seams2027 (study) and riskcps.requirements (monitors)",
               DeprecationWarning, stacklevel=2)

for _name, _module in {"properties": properties, "stl": stl, "adapter": adapter, "architecture": architecture,
                       "campaign": campaign, "design": design, "evaluate": _evaluate_module, "reward": reward,
                       "scenarios": scenarios}.items():
    _sys.modules[__name__ + "." + _name] = _module

globals().update({_k: getattr(_study, _k) for _k in _study.__all__})
__all__ = list(_study.__all__)
