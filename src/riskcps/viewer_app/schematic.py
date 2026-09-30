"""The station schematic as a Qt graphics scene: vector, resizable, clickable.

Same drawing conventions as the matplotlib schematic (``riskcps.viewer.schematic``):
an open tank for the sump, a dotted region for the mine atmosphere, instrument
bubbles for the sensors (LT, AT), a double-bordered block for the controller,
dashed signal lines with a small node for each communication link, a pump
symbol with its motor on the pipe. Every fault-capable element is clickable
and emits the component's name; the status map of a propagation chain recolours
the elements. Not an editor: nothing can be moved.
"""
from __future__ import annotations

from typing import Callable, Dict, Optional

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem,
                               QGraphicsPolygonItem, QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem,
                               QGraphicsTextItem, QGraphicsView)

from ..viewer.labels import COMPONENTS, STATUS_LABELS, TARGETS, component_label
from ..viewer.schematic import DOMAIN_COLOUR, STYLES, WATER

# scene coordinates: x 0..1400, y 0..640 (y grows downwards)
FAULT_CAPABLE = sorted({t.component for t in TARGETS.values()})


def _pen(colour: str, width: float, dashed: bool = False) -> QPen:
    pen = QPen(QColor(colour), width)
    pen.setCapStyle(Qt.RoundCap)
    if dashed:
        pen.setStyle(Qt.DashLine)
    return pen


def _brush(colour: str, hatch: Optional[str] = None) -> QBrush:
    b = QBrush(QColor(colour))
    if hatch:
        b.setStyle(Qt.BDiagPattern)
        b.setColor(QColor(colour).darker(140))
    return b


class SchematicScene(QGraphicsScene):
    """The fixed station picture. ``set_status`` recolours it for one fault's propagation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSceneRect(QRectF(0, 0, 1400, 640))
        self.setBackgroundBrush(QBrush(QColor("white")))
        self._shapes: Dict[str, list] = {c: [] for c in COMPONENTS}     # component -> filled items
        self._lines: Dict[str, list] = {c: [] for c in COMPONENTS}      # component -> stroked-only items
        self._markers: Dict[str, QGraphicsItem] = {}
        self._on_click: Optional[Callable[[str], None]] = None
        self._status: Dict[str, str] = {}
        self._legend_items: list = []
        self._draw()
        self.set_status(None)

    # ------------------------------------------------------------------ interaction
    def on_component_clicked(self, fn: Callable[[str], None]) -> None:
        self._on_click = fn

    def mousePressEvent(self, event):
        item = self.itemAt(event.scenePos(), self.views()[0].transform() if self.views() else None)
        while item is not None:
            comp = item.data(0)
            if comp:
                if self._on_click:
                    self._on_click(comp)
                event.accept()
                return
            item = item.parentItem()
        super().mousePressEvent(event)

    # ------------------------------------------------------------------ drawing helpers
    def _tag(self, item: QGraphicsItem, comp: str, filled: bool = True) -> QGraphicsItem:
        item.setData(0, comp)
        c = COMPONENTS.get(comp)
        tip = f"<b>{component_label(comp)}</b><br>{c.description if c else ''}"
        points = [t for t in TARGETS.values() if t.component == comp]
        if points:
            tip += "<br><i>Click to inject a fault: " + "; ".join(t.label for t in points) + "</i>"
            item.setCursor(Qt.PointingHandCursor)
        item.setToolTip(tip)
        (self._shapes if filled else self._lines)[comp].append(item)
        return item

    def _text(self, x, y, text, size=11, colour="#222", bold=False, centre=True, comp: Optional[str] = None):
        t = QGraphicsSimpleTextItem(text)
        f = QFont("Helvetica Neue", size)
        f.setBold(bold)
        t.setFont(f)
        t.setBrush(QBrush(QColor(colour)))
        r = t.boundingRect()
        t.setPos(x - r.width() / 2 if centre else x, y - r.height() / 2 if centre else y)
        if comp:
            t.setData(0, comp)
            t.setCursor(Qt.PointingHandCursor)
        self.addItem(t)
        return t

    def _multiline(self, x, y, lines, size=10, colour="#333", comp: Optional[str] = None, bold=False, centre=True, z=0):
        h = size * 1.5
        items = []
        for i, line in enumerate(lines):
            t = self._text(x, y + (i - (len(lines) - 1) / 2) * h, line, size, colour, bold, centre, comp)
            t.setZValue(z)
            items.append(t)
        return items

    def _arrow(self, x0, y0, x1, y1, colour="#1565c0", width=2.0, label: Optional[str] = None, label_dy=-14):
        line = QGraphicsLineItem(x0, y0, x1, y1)
        line.setPen(_pen(colour, width))
        self.addItem(line)
        dx, dy = x1 - x0, y1 - y0
        n = (dx * dx + dy * dy) ** 0.5 or 1
        ux, uy = dx / n, dy / n
        head = QPolygonF([QPointF(x1, y1), QPointF(x1 - 12 * ux + 6 * uy, y1 - 12 * uy - 6 * ux),
                          QPointF(x1 - 12 * ux - 6 * uy, y1 - 12 * uy + 6 * ux)])
        h = QGraphicsPolygonItem(head)
        h.setBrush(_brush(colour)); h.setPen(_pen(colour, 1))
        self.addItem(h)
        if label:
            self._text((x0 + x1) / 2, (y0 + y1) / 2 + label_dy, label, 9, colour)

    # ------------------------------------------------------------------ the picture
    def _draw(self):
        # mine atmosphere (methane) ------------------------------------------------------------
        atm = QGraphicsRectItem(110, 40, 560, 220)
        atm.setPen(_pen("#90a4ae", 1.5, dashed=True))
        self.addItem(atm)
        self._shapes["methane"].append(atm)
        atm.setData(0, "methane"); atm.setToolTip(f"<b>{component_label('methane')}</b><br>{COMPONENTS['methane'].description}")
        self._text(120, 58, "Mine atmosphere: methane concentration", 12, DOMAIN_COLOUR["physical"], True, centre=False)
        self._arrow(20, 150, 108, 150, label=None)
        self._multiline(50, 118, ["methane release", "(steady + bursts)"], 9, DOMAIN_COLOUR["physical"])
        self._arrow(672, 90, 760, 90)
        self._text(716, 70, "ventilation", 9, DOMAIN_COLOUR["physical"])

        # sump: open tank with water ------------------------------------------------------------
        walls = QPainterPath(QPointF(150, 300)); walls.lineTo(150, 590); walls.lineTo(470, 590); walls.lineTo(470, 300)
        w = QGraphicsPathItem(walls); w.setPen(_pen("black", 4)); self.addItem(w)
        surface = QPainterPath(QPointF(154, 586)); surface.lineTo(466, 586)
        surface.lineTo(466, 450)
        x = 466
        up = True
        while x > 154:
            x -= 26
            surface.lineTo(max(x, 154), 450 + (-6 if up else 6))
            up = not up
        surface.closeSubpath()
        water = QGraphicsPathItem(surface)
        water.setPen(Qt.NoPen); water.setBrush(_brush(WATER))
        self.addItem(water)
        self._tag(water, "sump")
        self._text(240, 520, "Sump", 13, DOMAIN_COLOUR["physical"], True, comp="sump")
        self._text(240, 548, "water level h", 9, DOMAIN_COLOUR["physical"], comp="sump")
        self._arrow(20, 400, 190, 400, width=2.5)
        self._multiline(60, 372, ["water inflow", "(varying + surges)"], 9, DOMAIN_COLOUR["physical"])

        # pipe, pump, motor -------------------------------------------------------------------------
        pipe = QPainterPath(QPointF(380, 570)); pipe.lineTo(380, 500); pipe.lineTo(380, 470); pipe.lineTo(1160, 470)
        p = QGraphicsPathItem(pipe); p.setPen(_pen("black", 3)); p.setZValue(-1); self.addItem(p)
        self._arrow(1260, 470, 1385, 470, colour="black", width=3)
        self._text(1320, 450, "discharge", 9, DOMAIN_COLOUR["physical"])
        pump = QGraphicsEllipseItem(1160, 420, 100, 100); pump.setZValue(2); self.addItem(pump)
        self._tag(pump, "pump")
        tri = QGraphicsPolygonItem(QPolygonF([QPointF(1185, 445), QPointF(1185, 495), QPointF(1240, 470)]))
        tri.setZValue(3); self.addItem(tri); self._tag(tri, "pump")
        shaft = QGraphicsLineItem(1210, 420, 1210, 360); shaft.setZValue(1); self.addItem(shaft)
        self._tag(shaft, "pump", filled=False)
        motor = QGraphicsEllipseItem(1180, 300, 60, 60); motor.setZValue(2); self.addItem(motor)
        self._tag(motor, "pump")
        self._text(1210, 330, "M", 11, "#222", True, comp="pump").setZValue(4)
        self._text(1210, 545, "Pump", 13, DOMAIN_COLOUR["actuation"], True, comp="pump")
        self._text(1210, 566, "(actuator)", 9, DOMAIN_COLOUR["actuation"], comp="pump")

        # sensors: instrument bubbles ---------------------------------------------------------------
        tap = QGraphicsLineItem(470, 400, 520, 400); tap.setPen(_pen("black", 1.5)); self.addItem(tap)
        lt = QGraphicsEllipseItem(520, 360, 80, 80); lt.setZValue(2); self.addItem(lt); self._tag(lt, "water_sensor")
        self._text(560, 400, "LT", 12, "#222", True, comp="water_sensor").setZValue(4)
        self._multiline(560, 468, ["Water-level", "sensor"], 10, DOMAIN_COLOUR["sensing"], comp="water_sensor")
        at = QGraphicsEllipseItem(560, 120, 80, 80); at.setZValue(2); self.addItem(at); self._tag(at, "methane_sensor")
        self._text(600, 160, "AT", 12, "#222", True, comp="methane_sensor").setZValue(4)
        self._multiline(600, 228, ["Methane", "sensor"], 10, DOMAIN_COLOUR["sensing"], comp="methane_sensor")

        # controller -----------------------------------------------------------------------------------
        box = QGraphicsRectItem(790, 220, 280, 180); box.setZValue(2); self.addItem(box); self._tag(box, "controller")
        inner = QGraphicsRectItem(800, 230, 260, 160); inner.setZValue(3); inner.setBrush(Qt.NoBrush); self.addItem(inner)
        self._tag(inner, "controller", filled=False)
        self._text(930, 252, "Pump controller", 13, DOMAIN_COLOUR["control"], True, comp="controller").setZValue(4)
        self._text(930, 272, "(supervisory logic)", 9, DOMAIN_COLOUR["control"], comp="controller").setZValue(4)
        self._multiline(930, 335, ["water high → run", "water low → stop", "methane high → inhibit"], 9, "#333",
                        comp="controller", z=4)

        # communication links: dashed signal lines with a node --------------------------------------------
        self._link("link.water_sensor->controller", 600, 400, 790, 330, 700, 372, "readings")
        self._link("link.methane_sensor->controller", 640, 160, 790, 270, 715, 210, "readings")
        self._link("link.controller->pump", 1070, 320, 1180, 330, 1125, 322, "command", label_dy=-26)

        # legend: domains, shown when no propagation status is set ----------------------------------------
        self._legend_domains = []
        x = 110
        for dom, txt, style in [("physical", "physical / environment", "solid"), ("sensing", "sensors (instrument bubbles)", "solid"),
                                ("control", "controller", "solid"), ("communication", "communication (dashed signal lines)", "dashed"),
                                ("actuation", "pump (actuator)", "solid")]:
            ln = QGraphicsLineItem(x, 622, x + 28, 622); ln.setPen(_pen(DOMAIN_COLOUR[dom], 3, style == "dashed")); self.addItem(ln)
            t = self._text(x + 34, 622, txt, 9, "#333", centre=False)
            t.setPos(x + 34, 622 - t.boundingRect().height() / 2)
            self._legend_domains += [ln, t]
            x += 60 + t.boundingRect().width()

    def _link(self, name, x0, y0, x1, y1, nx, ny, label, label_dy=-22):
        line = QGraphicsLineItem(x0, y0, x1, y1); line.setZValue(1); self.addItem(line)
        self._tag(line, name, filled=False)
        node = QGraphicsRectItem(nx - 32, ny - 15, 64, 30); node.setZValue(2); self.addItem(node)
        self._tag(node, name)
        self._text(nx, ny, "link", 8, DOMAIN_COLOUR["communication"], comp=name).setZValue(4)
        self._text(nx, ny + label_dy + 44, label, 9, DOMAIN_COLOUR["communication"], comp=name)

    # ------------------------------------------------------------------ status colouring
    def set_status(self, status: Optional[Dict[str, str]], title: Optional[str] = None) -> None:
        """Recolour for a propagation chain's status map; ``None`` restores the plain picture."""
        self._status = dict(status or {})
        for comp in COMPONENTS:
            st = self._status.get(comp, "not_reached")
            style = STYLES[st]
            fc = style["fc"] if st != "not_reached" else (WATER if comp == "sump" else "#f3f7fa" if comp == "methane" else "white")
            ec = style["ec"] if st != "not_reached" else ("#4d4d4d" if comp not in ("sump", "methane") else "none")
            dashed = comp.startswith("link.")
            for it in self._shapes[comp]:
                it.setBrush(_brush(fc, style["hatch"]))
                if comp == "methane":
                    it.setPen(_pen("#90a4ae", 1.5, True))
                elif comp == "sump":
                    it.setPen(_pen(style["ec"], style["lw"] * 1.5) if st != "not_reached" else QPen(Qt.NoPen))
                elif isinstance(it, QGraphicsPolygonItem):
                    it.setPen(_pen(style["ec"] if st != "not_reached" else "#4d4d4d", 1))
                else:
                    it.setPen(_pen(ec, style["lw"] * 1.5))
            for it in self._lines[comp]:
                it.setPen(_pen(ec if ec != "none" else "#4d4d4d", (style["lw"] if st != "not_reached" else 1.3) * 1.3, dashed))
        for m in self._markers.values():
            self.removeItem(m)
        self._markers = {}
        anchors = {"water_sensor": (560, 340), "methane_sensor": (600, 100), "controller": (930, 200),
                   "link.water_sensor->controller": (700, 340), "link.methane_sensor->controller": (715, 178),
                   "link.controller->pump": (1125, 290), "pump": (1210, 280), "sump": (310, 290)}
        for comp, st in self._status.items():
            if st == "origin" and comp in anchors:
                x, y = anchors[comp]
                star = QPainterPath()
                import math
                for i in range(10):
                    r = 16 if i % 2 == 0 else 7
                    a = -math.pi / 2 + i * math.pi / 5
                    pt = QPointF(x + r * math.cos(a), y + r * math.sin(a))
                    star.moveTo(pt) if i == 0 else star.lineTo(pt)
                star.closeSubpath()
                item = QGraphicsPathItem(star); item.setBrush(_brush(STYLES["origin"]["ec"])); item.setPen(_pen("black", 1))
                item.setZValue(6); item.setToolTip("fault injected here"); self.addItem(item)
                self._markers[comp] = item
        for it in self._legend_items:
            self.removeItem(it)
        self._legend_items = []
        for it in self._legend_domains:
            it.setVisible(not self._status)
        if self._status:
            present = [s for s in ["origin", "affected", "consequence", "tolerated", "not_reached"] if s in self._status.values()]
            x = 110
            for s in present:
                sw = QGraphicsRectItem(x, 614, 22, 16); sw.setBrush(_brush(STYLES[s]["fc"], STYLES[s]["hatch"]))
                sw.setPen(_pen(STYLES[s]["ec"], 1.5)); self.addItem(sw)
                t = self._text(x + 28, 622, STATUS_LABELS[s], 9, "#333", centre=False)
                t.setPos(x + 28, 622 - t.boundingRect().height() / 2)
                self._legend_items += [sw, t]
                x += 50 + t.boundingRect().width()
        if title is not None:
            if hasattr(self, "_title"):
                self.removeItem(self._title)
            self._title = self._text(700, 18, title, 11, "#222", True)
        elif hasattr(self, "_title"):
            self.removeItem(self._title)
            del self._title


class SchematicView(QGraphicsView):
    """A view that keeps the whole station visible whatever its size."""

    def __init__(self, scene: SchematicScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setMinimumHeight(180)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)

    def showEvent(self, event):
        super().showEvent(event)
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)
