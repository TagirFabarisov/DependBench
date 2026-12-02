"""Typed public errors. Every one derives from :class:`DependBenchError`."""
from __future__ import annotations


class DependBenchError(Exception):
    """Base class of all DependBench errors."""


class InvalidArchitecture(DependBenchError, ValueError):
    """An architecture choice is unknown, out of range or inconsistent with another."""


class InvalidConditions(DependBenchError, ValueError):
    """An operating condition is unknown, out of range or physically impossible."""


class UnknownSignal(DependBenchError, KeyError):
    """The name is not in the signal registry of this architecture."""


class SignalNotRecorded(DependBenchError, KeyError):
    """The signal exists but was not recorded in this execution (see ``record=``)."""


class UnknownInjectionPoint(DependBenchError, KeyError):
    """No injection point of that name exists in any architecture."""


class UnavailableInjectionPoint(DependBenchError, ValueError):
    """The injection point exists, but not in the selected architecture."""


class UnsupportedFaultAtPoint(DependBenchError, TypeError):
    """The fault type cannot act on the kind of value that passes this injection point."""


class InvalidFaultConfiguration(DependBenchError, ValueError):
    """The fault configuration is inconsistent (duplicate names, unknown trigger source, wrong container)."""


class InvalidControllerLogic(DependBenchError):
    """The controller supplied by the user cannot be used: no ``decide`` method, or a return value that is not
    True, False or None."""


class CampaignReuseError(DependBenchError, RuntimeError):
    """A fault campaign could not be copied for a fresh execution."""


class IncompatibleResultSchema(DependBenchError, ValueError):
    """A saved result has a schema this version cannot read, or failed its integrity check."""


class MissingOptionalDependency(DependBenchError, ImportError):
    """An optional package (Gymnasium) is needed for this feature."""


class SimulationError(DependBenchError, RuntimeError):
    """An execution failed; carries the seed and the original error as context."""

    def __init__(self, message: str, seed=None):
        super().__init__(message)
        self.seed = seed
