"""One simulation clock, discrete-event style, with an explicit order for events
that fall on the same instant.

Everything in RiskCPS runs off this scheduler: the fault-injection clock, message
deliveries, controller and interlock decisions, sensor sampling and the physics
step. Events due at the same time run by *priority* (smaller first) and, within
one priority, in the order they were scheduled. The priorities below are the
contract of specification 02 §2.5; the order never depends on the order in which
components were constructed.
"""
from __future__ import annotations

import heapq
import itertools
from typing import Callable, List, Optional

FAULT_CLOCK = 0      # 1. the fault injector's clock advances (activations, expiries)
DELIVERY = 10        # 2. messages due now are delivered
DECISION = 20        # 3. controller / interlock decisions on the latest delivered readings
SENSING = 30         # 4. sensors sample the last committed physical state
PHYSICS = 40         # 5. the physical state advances over the next step
COMMIT = 50          # 6. bookkeeping after the step
DEFAULT = DECISION


class Scheduler:
    def __init__(self, t0: float = 0.0):
        self.t = float(t0)
        self._queue: List[tuple] = []
        self._seq = itertools.count()
        self._cancelled = set()

    # --------------------------------------------------------------- scheduling
    def at(self, time: float, fn: Callable[[], None], priority: int = DEFAULT) -> int:
        """Run ``fn`` at ``time`` (never earlier than now). Returns a handle for ``cancel``."""
        time = max(float(time), self.t)
        handle = next(self._seq)
        heapq.heappush(self._queue, (time, priority, handle, fn))
        return handle

    def after(self, delay: float, fn: Callable[[], None], priority: int = DEFAULT) -> int:
        return self.at(self.t + float(delay), fn, priority)

    def every(self, period: float, fn: Callable[[], None], start: Optional[float] = None,
              priority: int = DEFAULT, count: Optional[int] = None) -> None:
        """Run ``fn`` at ``start`` (default: now) and then every ``period``; ``count`` limits the
        number of runs. Times are ``start + n * period`` (no accumulated rounding)."""
        period = float(period)
        if period <= 0:
            raise ValueError("period must be positive")
        first = self.t if start is None else float(start)
        n = itertools.count(1)

        def tick():
            fn()
            k = next(n)
            if count is None or k < count:
                self.at(first + k * period, tick, priority)

        if count is None or count > 0:
            self.at(first, tick, priority)

    def cancel(self, handle: int) -> None:
        self._cancelled.add(handle)

    # ----------------------------------------------------------------- running
    def run(self, until: float) -> None:
        until = float(until)
        queue, cancelled = self._queue, self._cancelled
        while queue and queue[0][0] <= until:
            time, _, handle, fn = heapq.heappop(queue)
            if cancelled and handle in cancelled:
                cancelled.discard(handle)
                continue
            self.t = time
            fn()
        if self.t < until:
            self.t = until

    @property
    def pending(self) -> int:
        return len(self._queue)
