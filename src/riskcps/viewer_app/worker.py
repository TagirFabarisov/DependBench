"""Run a long computation off the GUI thread and report back with signals."""
from __future__ import annotations

import traceback
from typing import Callable

from PySide6.QtCore import QThread, Signal


class Worker(QThread):
    """Runs ``fn(progress)`` in a thread; ``progress(i, n)`` may be called from inside ``fn``."""
    progress = Signal(int, int)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self):
        try:
            result = self._fn(lambda i, n: self.progress.emit(int(i), int(n)))
        except Exception:
            self.failed.emit(traceback.format_exc())
            return
        self.done.emit(result)
