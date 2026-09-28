"""One simulation clock, discrete-event style.

Everything in RiskCPS runs off this scheduler: physical dynamics stepped at a
fixed interval, sensors sampling at their own rates, controllers deciding at
theirs, messages arriving after a link delay. An event is a callback due at a
time; events at the same time run in the order they were scheduled, so a run
is deterministic given the same seed.
"""
from __future__ import annotations

import heapq
import itertools
from typing import Callable, List, Optional


class Scheduler:
    def __init__(self, t0: float = 0.0):
        self.t = float(t0)
        self._queue: List[tuple] = []
        self._seq = itertools.count()
        self._listeners: List[Callable[[float], None]] = []
        self._cancelled = set()

    # --------------------------------------------------------------- scheduling
    def at(self, time: float, fn: Callable[[], None]) -> int:
        """Run ``fn`` at ``time`` (never earlier than now). Returns a handle for ``cancel``."""
        time = max(float(time), self.t)
        handle = next(self._seq)
        heapq.heappush(self._queue, (time, handle, fn))
        return handle

    def after(self, delay: float, fn: Callable[[], None]) -> int:
        return self.at(self.t + float(delay), fn)

    def every(self, period: float, fn: Callable[[], None], start: Optional[float] = None) -> None:
        """Run ``fn`` at ``start`` (default: now) and then every ``period``."""
        period = float(period)
        first = self.t if start is None else float(start)

        def tick():
            fn()
            self.at(self.t + period, tick)

        self.at(first, tick)

    def cancel(self, handle: int) -> None:
        self._cancelled.add(handle)

    def on_time_advance(self, listener: Callable[[float], None]) -> None:
        """Called with the new time whenever the clock moves forward (before that time's events run)."""
        self._listeners.append(listener)

    # ----------------------------------------------------------------- running
    def run(self, until: float) -> None:
        until = float(until)
        while self._queue and self._queue[0][0] <= until:
            time, handle, fn = heapq.heappop(self._queue)
            if handle in self._cancelled:
                self._cancelled.discard(handle)
                continue
            if time > self.t:
                self.t = time
                for listener in self._listeners:
                    listener(self.t)
            fn()
        if self.t < until:
            self.t = until
            for listener in self._listeners:
                listener(self.t)

    @property
    def pending(self) -> int:
        return len(self._queue)
