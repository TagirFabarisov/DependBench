"""Messages: what travels between components, with the time the content was created
and the names of the injected faults whose error has reached it.

``t_sent`` is the time the content was created (a sensor's sampling instant, a
controller's decision instant). It travels unchanged through links, delays and
repetitions, so a receiver can tell how old the information is whatever happened
on the way. ``tags`` is the provenance chain: a reading altered by a fault carries
the fault's name; a decision computed from it inherits the name; so does the
command, the pump's state and the water level it drives.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, FrozenSet

NO_TAGS: FrozenSet[str] = frozenset()


@dataclass(frozen=True)
class Message:
    kind: str                       # "water_level", "methane", "command"
    source: str                     # sending component
    payload: Any
    t_sent: float                   # creation (sampling / decision) time, s
    tags: FrozenSet[str] = field(default_factory=frozenset)

    def with_tags(self, more) -> "Message":
        return self if not more else Message(self.kind, self.source, self.payload, self.t_sent, self.tags | frozenset(more))

    def with_payload(self, payload, more=()) -> "Message":
        return Message(self.kind, self.source, payload, self.t_sent, self.tags | frozenset(more))
