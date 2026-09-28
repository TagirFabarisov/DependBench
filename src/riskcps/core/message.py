"""Messages: what travels between components, and the fault tags they carry.

Every message and every recorded state value carries ``tags``: the names of
the injected faults whose error has reached it. A sensor reading altered by a
fault gets the fault's name; a controller decision computed from that reading
inherits it; the command sent to the pump inherits it; the pump's state and
the water level it drives inherit it in turn. This is the provenance chain of
Requirement 1, carried along with the data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, FrozenSet

NO_TAGS: FrozenSet[str] = frozenset()


@dataclass(frozen=True)
class Message:
    kind: str                       # "reading", "command", ...
    source: str                     # sending component
    payload: Any
    t_sent: float
    tags: FrozenSet[str] = field(default_factory=frozenset)

    def with_tags(self, more) -> "Message":
        return Message(self.kind, self.source, self.payload, self.t_sent, self.tags | frozenset(more))
