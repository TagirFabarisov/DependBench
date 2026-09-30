"""The desktop case-study viewer (PySide6). Optional: ``pip install -e ".[desktop]"``.

Start it with ``riskcps-viewer`` or ``python -m riskcps.viewer_app``. It depends
on ``riskcps`` and on the viewer-neutral presentation layer in
``riskcps.viewer``; nothing in the simulator or in FIBlock depends on it.
"""
from .main_window import MainWindow

__all__ = ["MainWindow", "main"]


def main(argv=None) -> int:
    import sys
    import matplotlib
    matplotlib.use("QtAgg")            # the figures are drawn on Qt canvases inside the window
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv if argv is None else argv)
    window = MainWindow()
    window.show()
    return app.exec()
