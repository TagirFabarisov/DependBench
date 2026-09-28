"""Links: how a message gets from one component to another.

``Link`` is the abstraction every sender uses: ``send(message)`` and nothing
else. What happens in between, a fixed latency, a queue, a simulated network,
is the backend's business, so a real network simulator can replace
``DirectLink`` later without touching senders or receivers. Every link offers
one injection point named after the link, where the message passes; a fault
there (delay, loss) acts on delivery, and a delivered message carries the
fault's name onward.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..core import Component, ComponentType, Message


class Link(Component):
    """Abstract link. Backends implement ``send``; the receiver must offer ``receive(message)``."""
    domain = "communication"

    def __init__(self, sim, name: str, ctype: ComponentType, receiver):
        super().__init__(sim, name, ctype)
        self.receiver = receiver
        self.point = sim.hooks.declare(name)

    def send(self, message: Message) -> None:  # pragma: no cover - abstract
        raise NotImplementedError


@dataclass(frozen=True)
class DirectLinkType(ComponentType):
    latency: float = 0.5       # seconds from send to receive


class DirectLink(Link):
    """Lightweight backend: the message arrives after a fixed latency, or not at all."""

    def __init__(self, sim, name: str, ctype: DirectLinkType, receiver):
        super().__init__(sim, name, ctype, receiver)

    def send(self, message: Message) -> None:
        injected = self.sim.hooks.apply(self.point, message)
        if injected.missing:
            self.record("dropped", message.kind, message.tags | injected.tags)
            return
        delivered: Message = injected.value          # may be an older message under a delay fault
        delivered = delivered.with_tags(injected.tags)
        self.record("sent", delivered.kind, delivered.tags)

        def deliver():
            self.record("delivered", delivered.kind, delivered.tags)
            self.receiver.receive(delivered)

        self.sim.scheduler.after(self.ctype.latency, deliver)
