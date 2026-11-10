"""Recording: what an execution keeps, and the public signal registry.

Signals are stored as columns (one list per signal, turned into arrays at the
end), never as one object per value. A *grid* signal has one value per physics
step; sample ``k`` carries the time ``(k+1)·dt`` and is either the state at that
instant (``step_end``) or the value that held during the step ending there
(``step_interval``). An *event* signal has a value whenever something happened
(a sensor sampled, a controller decided), with its own time stamps.

Recording never influences the dynamics: components compute the same state
whether or not a channel is open.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple, Union

from .errors import UnknownSignal

STEP_END, STEP_INTERVAL, EVENT = "step_end", "step_interval", "event"


@dataclass(frozen=True)
class SignalInfo:
    name: str
    unit: Optional[str]
    dtype: str            # "float" | "bool" | "str"
    source: str           # the component (graph node) that owns the signal
    sampling: str         # "step_end" | "step_interval" | "event"
    nature: str           # "physical" (true plant state) | "measured" | "control" | "electrical" | "external"
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class Recorder:
    """Collects the requested signals, the event log and the first time each fault's
    tag reached each component."""

    def __init__(self, record: Union[str, Sequence[str]] = "minimal"):
        if isinstance(record, str):
            if record not in ("minimal", "all"):
                raise ValueError("record must be 'minimal', 'all' or a list of signal names")
            self.mode, self._wanted = record, None
        else:
            self.mode, self._wanted = "selected", list(dict.fromkeys(str(n) for n in record))
        self.detail = self.mode == "all"
        self.registry: Dict[str, SignalInfo] = {}
        self._grid: Dict[str, list] = {}
        self._sparse: Dict[str, Tuple[list, list]] = {}
        self._events: List[tuple] = []
        self._reach: Dict[str, Dict[str, float]] = {}
        self._tags: Dict[str, list] = {}

    # -------------------------------------------------------------- declaration
    def _keep(self, name: str) -> bool:
        return self.mode == "all" or (self._wanted is not None and name in self._wanted)

    def grid(self, info: SignalInfo) -> Optional[Callable[[Any], None]]:
        """Declare a per-step signal; returns ``append`` if it is recorded, else ``None``."""
        self.registry[info.name] = info
        if not self._keep(info.name):
            return None
        column: list = []
        self._grid[info.name] = column
        return column.append

    def sparse(self, info: SignalInfo) -> Optional[Callable[[float, Any], None]]:
        """Declare an event-timed signal; returns ``put(t, value)`` if it is recorded, else ``None``."""
        self.registry[info.name] = info
        if not self._keep(info.name):
            return None
        times: list = []
        values: list = []
        self._sparse[info.name] = (times, values)

        def put(t, value, _t=times.append, _v=values.append):
            _t(t)
            _v(value)
        return put

    def tag_column(self, component: str) -> Optional[Callable[[FrozenSet[str]], None]]:
        """Per-step fault tags of a component's physical records (kept with ``record='all'`` only)."""
        if not self.detail:
            return None
        column: list = []
        self._tags[component] = column
        return column.append

    def check_requested(self) -> None:
        if self._wanted is None:
            return
        unknown = [n for n in self._wanted if n not in self.registry]
        if unknown:
            raise UnknownSignal(f"unknown signal(s) {unknown} for this architecture; available signals: {sorted(self.registry)}")

    # -------------------------------------------------------------------- events
    def event(self, t: float, component: str, kind: str, before=None, after=None, tags: FrozenSet[str] = frozenset()) -> None:
        """An infrequent occurrence that is always kept (state transition, release, surge, expiry, saturation)."""
        self._events.append((t, len(self._events), component, kind, before, after, tags))

    def detail_event(self, t: float, component: str, kind: str, before=None, after=None, tags: FrozenSet[str] = frozenset()) -> None:
        """A routine occurrence kept only with ``record='all'`` (every reading, message, command)."""
        if self.detail:
            self._events.append((t, len(self._events), component, kind, before, after, tags))

    def reach(self, component: str, tags: FrozenSet[str], t: float) -> None:
        for tag in tags:
            d = self._reach.get(tag)
            if d is None:
                d = self._reach[tag] = {}
            if component not in d:
                d[component] = t
