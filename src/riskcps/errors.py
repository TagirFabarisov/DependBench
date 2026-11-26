"""Typed public errors. Every one derives from :class:`RiskCPSError`."""
from __future__ import annotations


class RiskCPSError(Exception):
    """Base class of all RiskCPS errors."""


class InvalidArchitecture(RiskCPSError, ValueError):
    """An architecture choice is unknown, out of range or inconsistent with another."""


class InvalidConditions(RiskCPSError, ValueError):
    """An operating condition is unknown, out of range or physically impossible."""


class UnknownSignal(RiskCPSError, KeyError):
    """The name is not in the signal registry of this architecture."""


class SignalNotRecorded(RiskCPSError, KeyError):
    """The signal exists but was not recorded in this execution (see ``record=``)."""


class UnknownInjectionPoint(RiskCPSError, KeyError):
    """No injection point of that name exists in any architecture."""


class UnavailableInjectionPoint(RiskCPSError, ValueError):
    """The injection point exists, but not in the selected architecture."""


class UnsupportedFaultAtPoint(RiskCPSError, TypeError):
    """The fault type cannot act on the kind of value that passes this injection point."""


class InvalidFaultConfiguration(RiskCPSError, ValueError):
    """The fault configuration is inconsistent (duplicate names, unknown trigger source, wrong container)."""


class InvalidControllerLogic(RiskCPSError):
    """The controller supplied by the user cannot be used: no ``decide`` method, or a return value that is not
    True, False or None."""


class CampaignReuseError(RiskCPSError, RuntimeError):
    """A fault campaign could not be copied for a fresh execution."""


class IncompatibleResultSchema(RiskCPSError, ValueError):
    """A saved result has a schema this version cannot read, or failed its integrity check."""


class MissingOptionalDependency(RiskCPSError, ImportError):
    """An optional package (Gymnasium) is needed for this feature."""


class SimulationError(RiskCPSError, RuntimeError):
    """An execution failed; carries the seed and the original error as context."""

    def __init__(self, message: str, seed=None):
        super().__init__(message)
        self.seed = seed
