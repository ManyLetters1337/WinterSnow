# -*- coding: utf-8 -*-
"""
Snow-clearing vehicles, drawn procedurally with QPainter every frame (wheels and tracks turn, beacons
flash, exhaust puffs rise, reindeer gallop, Christmas lights twinkle).

Designs: truck, crawler (tracked tractor), sleigh (Santa's sleigh with a plow), blower (rotary snow
blower), tractor (vintage farm tractor). Every design has a festive edition: Christmas lights plus a
trailer (or sled) carrying a decorated tree.

Geometry is in "units" (1 unit = 1 px at 100 % size), side view, facing right. The sprite is returned
as a premultiplied-BGRA numpy array that SnowSim alpha-composites onto the snow layer. Qt is imported
lazily so this module can be imported without Qt (for the constants).
"""
import math
import numpy as np

HEIGHT_U = 152
MARGIN_U = 6

COLORS = {"orange": "#f28c1b", "yellow": "#f4c430", "red": "#d93a3a",
          "green": "#2f9e5a", "blue": "#2f7fd6"}
PALETTES = {
    "classic": ["#ff453a", "#30d158", "#ffd60a", "#0a84ff", "#ff9f0a"],
    "warm": ["#ffe0a8", "#ffc873", "#ffd9a0"],
    "cool": ["#d6ecff", "#9fd0ff", "#bfe3ff"],
}
# body: sprite width of the vehicle; tip: x of the blade tip (the clearing point); tow: (x, y) tow hook
DESIGNS = {
    "truck":   dict(label="Snowplow truck",  body=172, tip=172, color="orange", tkind="wheels", tow=(8, 30)),
    "crawler": dict(label="Tracked tractor", body=182, tip=182, color="yellow", tkind="sled",   tow=(6, 24)),
    "sleigh":  dict(label="Santa's sleigh",  body=212, tip=98,  color="red",    tkind="sled",   tow=(4, 20)),
    "blower":  dict(label="Snow blower",     body=188, tip=179, color="blue",   tkind="wheels", tow=(6, 30)),
    "tractor": dict(label="Vintage tractor", body=174, tip=174, color="green",  tkind="wheels", tow=(10, 24)),
}
TRAILER_LEN = {"wheels": 144, "sled": 134}


def extents(design, trailer, scale):
    """(behind_px, ahead_px): how far the vehicle reaches behind / in front of its blade tip."""
    d = DESIGNS[design]
    T = TRAILER_LEN[d["tkind"]] if trailer else 0
    return (d["tip"] + T + MARGIN_U) * scale, (d["body"] - d["tip"] + MARGIN_U) * scale


class VehicleRenderer:
    def __init__(self):
        self.img = None
        self.key = None
        self.t = 0.0
        self.dist_u = 0.0
        self.style = "classic"
        self.pal = PALETTES["classic"]
        self.lspeed = 5

    # ───────────────────────── entry points ─────────────────────────
    def _paint(self, p, cfg):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage, QPainter, QColor
        d = DESIGNS.get(p.design, DESIGNS["truck"])
        s = cfg.plow_scale / 100.0
        trailer = bool(p.festive and cfg.plow_trailer)
        T = TRAILER_LEN[d["tkind"]] if trailer else 0
        w_u = d["body"] + T + 2 * MARGIN_U
        w, h = int(math.ceil(w_u * s)), int(math.ceil(HEIGHT_U * s))
        if self.key != (w, h):
            self.img, self.key = QImage(w, h, QImage.Format_ARGB32_Premultiplied), (w, h)
        img = self.img
        img.fill(Qt.transparent)
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing, True)
        qp.scale(s, s)
        self.t = p.t
        self.style = cfg.lights_style
        self.pal = PALETTES.get(cfg.lights_style, PALETTES["classic"])
        self.lspeed = cfg.lights_speed
        self.dist_u = p.dist / s
        gy = HEIGHT_U - 4
        ox = MARGIN_U + T
        name = cfg.plow_color if cfg.plow_color in COLORS else d["color"]
        col = QColor(COLORS[name])
        festive = bool(p.festive)
        tow = (ox + d["tow"][0], d["tow"][1])
        if trailer:
            if d["tkind"] == "wheels":
                self._trailer_wheels(qp, MARGIN_U, tow, gy)
            else:
                self._trailer_sled(qp, MARGIN_U, tow, gy)
        getattr(self, "_" + p.design)(qp, ox, gy, festive, cfg, col)
        qp.end()
        fcol, grow = int(round((ox + d["tip"]) * s)), int(round(gy * s))
        return w, h, fcol, grow

    def __call__(self, p, cfg):
        """p: Plow state (design, dir, dist, t, festive); returns (array, tip_col, ground_row)."""
        w, h, fcol, grow = self._paint(p, cfg)
        arr = np.frombuffer(self.img.constBits(), np.uint8)[:h * w * 4].reshape(h, w, 4)
        if p.dir < 0:
            arr, fcol = arr[:, ::-1], w - 1 - fcol
        return arr, fcol, grow

    def thumbnail(self, design, cfg, width, height):
        """A QPixmap preview of a design (regular edition, 100 % size) for the settings window."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QPixmap
        from types import SimpleNamespace as NS
        c = NS(plow_scale=100, plow_trailer=False, plow_color=cfg.plow_color, plow_beacon=True,
               lights_style=cfg.lights_style, lights_speed=cfg.lights_speed)
        self._paint(NS(design=design, festive=False, dir=1, t=0.35, dist=30.0), c)
        pm = QPixmap.fromImage(self.img.copy())
        self.key = None
        return pm.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    # ───────────────────────── shared building blocks ─────────────────────────
    def _outline(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QPen, QColor
        return QPen(QColor("#151b25"), 1.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

    def _wheel(self, qp, cx, cy, r, gy, lugs=0, rim="#c5cdd9"):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen
        qp.save()
        qp.setClipRect(QRectF(0, 0, 10000, gy))
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#141920"))
        qp.drawEllipse(QPointF(cx, cy), r + 3.5, r + 3.5)          # wheel arch
        qp.restore()
        ang = self.dist_u / r
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#272c35"))
        qp.drawEllipse(QPointF(cx, cy), r, r)                      # tyre
        if lugs:
            qp.setPen(QPen(QColor("#14181e"), 2.6, Qt.SolidLine, Qt.RoundCap))
            for k in range(lugs):
                a = ang + k * 2 * math.pi / lugs
                qp.drawLine(QPointF(cx + math.cos(a) * r * 0.86, cy + math.sin(a) * r * 0.86),
                            QPointF(cx + math.cos(a) * r * 1.06, cy + math.sin(a) * r * 1.06))
            qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(rim))
        qp.drawEllipse(QPointF(cx, cy), r * 0.58, r * 0.58)        # rim
        qp.setPen(QPen(QColor("#7f8998"), max(1.2, r * 0.09), Qt.SolidLine, Qt.RoundCap))
        for k in range(5):
            a = ang + k * 2 * math.pi / 5
            qp.drawLine(QPointF(cx + math.cos(a) * r * 0.14, cy + math.sin(a) * r * 0.14),
                        QPointF(cx + math.cos(a) * r * 0.54, cy + math.sin(a) * r * 0.54))
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#3a414c"))
        qp.drawEllipse(QPointF(cx, cy), r * 0.2, r * 0.2)

    def _lights(self, qp, pts, gy, spacing=8.0, sag=0.07):
        """A string of Christmas lights along waypoints [(x, y_up), ...] with a gentle sag."""
        from PySide6.QtCore import Qt, QPointF
        from PySide6.QtGui import QColor, QPen, QPainterPath
        dense = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            L = math.hypot(x1 - x0, y1 - y0)
            n = max(2, int(L / 2.0))
            for i in range(n):
                u = i / n
                dense.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u - 4 * sag * L * u * (1 - u)))
        dense.append(pts[-1])
        path = QPainterPath()
        path.moveTo(dense[0][0], gy - dense[0][1])
        for x, y in dense[1:]:
            path.lineTo(x, gy - y)
        qp.setPen(QPen(QColor("#12301c"), 1.0))
        qp.setBrush(Qt.NoBrush)
        qp.drawPath(path)
        qp.setPen(Qt.NoPen)
        acc, idx = 0.0, 0
        step_t = int(self.t * self.lspeed * 1.5)
        for i in range(1, len(dense)):
            acc += math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1])
            if acc < spacing:
                continue
            acc = 0.0
            c = QColor(self.pal[idx % len(self.pal)])
            if self.style == "classic":
                lit = 1.0 if (idx + step_t) % 3 == 0 else 0.38            # chasing lights
            else:
                lit = 0.55 + 0.45 * math.sin(self.t * self.lspeed * 1.3 + idx * 1.7)   # soft twinkle
            ctr = QPointF(dense[i][0], gy - dense[i][1])
            g = QColor(c)
            g.setAlpha(int(105 * lit))
            qp.setBrush(g)
            qp.drawEllipse(ctr, 5.2, 5.2)
            b = QColor(c)
            b.setAlpha(int(110 + 145 * lit))
            qp.setBrush(b)
            qp.drawEllipse(ctr, 2.1, 2.1)
            idx += 1

    def _puffs(self, qp, x, y):
        from PySide6.QtCore import Qt, QPointF
        from PySide6.QtGui import QColor
        qp.setPen(Qt.NoPen)
        for i in range(4):
            ph = (self.t * 0.9 + i / 4.0) % 1.0
            c = QColor("#e8eef6")
            c.setAlphaF(max(0.0, (1 - ph) * 0.55))
            qp.setBrush(c)
            qp.drawEllipse(QPointF(x - ph * 24, y - ph * 26), 2.0 + ph * 5.5, 2.0 + ph * 5.5)

    def _beacon(self, qp, X, Y, x, y, cfg):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor
        lit = (0.5 + 0.5 * math.sin(self.t * 9)) if cfg.plow_beacon else 0.25
        qp.setPen(self._outline())
        qp.setBrush(QColor("#2a313c"))
        qp.drawRoundedRect(QRectF(X(x - 7), Y(y), 14, 4), 1.5, 1.5)
        qp.setPen(Qt.NoPen)
        glow = QColor("#ffb020")
        glow.setAlphaF(0.55 * lit)
        qp.setBrush(glow)
        qp.drawEllipse(QPointF(X(x), Y(y + 3)), 11, 11)
        dome = QColor("#ffb020")
        dome.setAlphaF(0.55 + 0.45 * lit)
        qp.setBrush(dome)
        qp.drawChord(QRectF(X(x - 5), Y(y + 8), 10, 10), 0, 180 * 16)

    def _blade(self, qp, X, Y, rear, tip, h):
        """A curved steel moldboard with a hazard-striped top band and a rubber cutting edge."""
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QPolygonF
        path = QPainterPath()
        path.moveTo(X(rear + 5), Y(3))
        path.lineTo(X(tip), Y(3))
        path.quadTo(QPointF(X(tip + 5), Y(h * 0.55)), QPointF(X(tip - 8), Y(h)))
        path.lineTo(X(rear), Y(h - 2))
        path.quadTo(QPointF(X(rear + 9), Y(h * 0.52)), QPointF(X(rear + 5), Y(3)))
        g = QLinearGradient(X(rear), 0, X(tip + 4), 0)
        g.setColorAt(0, QColor("#8f9aab"))
        g.setColorAt(0.55, QColor("#d3dbe6"))
        g.setColorAt(1, QColor("#9aa5b6"))
        qp.setPen(self._outline())
        qp.setBrush(g)
        qp.drawPath(path)
        qp.save()
        qp.setClipPath(path)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#f4c430"))
        qp.drawRect(QRectF(X(rear - 6), Y(h + 3), tip - rear + 16, 17))
        qp.setBrush(QColor("#1b222c"))
        for k in range(-2, int((tip - rear) / 8) + 4):
            x = rear - 5 + k * 8
            qp.drawPolygon(QPolygonF([QPointF(X(x), Y(h - 15)), QPointF(X(x + 4), Y(h - 15)),
                                      QPointF(X(x + 10), Y(h + 3)), QPointF(X(x + 6), Y(h + 3))]))
        qp.drawRect(QRectF(X(rear + 2), Y(7), tip - rear + 6, 4))          # rubber edge
        qp.restore()

    def _wreath(self, qp, X, Y, x, y):
        from PySide6.QtCore import Qt, QPointF
        from PySide6.QtGui import QColor, QPen, QPolygonF
        qp.setPen(QPen(QColor("#1e6b38"), 3.2))
        qp.setBrush(Qt.NoBrush)
        qp.drawEllipse(QPointF(X(x), Y(y)), 5.5, 5.5)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#e53935"))
        qp.drawPolygon(QPolygonF([QPointF(X(x), Y(y - 4)), QPointF(X(x - 5), Y(y - 8)), QPointF(X(x - 4), Y(y - 3))]))
        qp.drawPolygon(QPolygonF([QPointF(X(x), Y(y - 4)), QPointF(X(x + 5), Y(y - 8)), QPointF(X(x + 4), Y(y - 3))]))
        qp.drawEllipse(QPointF(X(x), Y(y - 4)), 1.8, 1.8)

    def _window(self, qp, poly):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor, QPen, QLinearGradient
        ys = [pt[1] for pt in poly]
        g = QLinearGradient(0, min(ys), 0, max(ys))
        g.setColorAt(0, QColor("#d4efff"))
        g.setColorAt(1, QColor("#80b9e0"))
        qp.setBrush(g)
        qp.setPen(QPen(QColor("#151b25"), 1.0))
        from PySide6.QtGui import QPolygonF
        qp.drawPolygon(QPolygonF([QPointF(x, y) for x, y in poly]))

    # ───────────────────────── design: snowplow truck ─────────────────────────
    def _truck(self, qp, tx, gy, festive, cfg, col):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QPolygonF, QLinearGradient
        X = lambda x: tx + x
        Y = lambda y: gy - y
        poly = lambda pts: QPolygonF([QPointF(X(x), Y(y)) for x, y in pts])
        dark, light = col.darker(140), col.lighter(122)
        outline = self._outline()
        qp.setPen(outline)
        qp.setBrush(QColor("#5a6470"))
        qp.drawRoundedRect(QRectF(X(50), Y(100), 3.6, 42), 1.5, 1.5)          # exhaust pipe
        self._puffs(qp, X(51.8), Y(100))
        qp.setPen(outline)
        g = QLinearGradient(0, Y(68), 0, Y(36))
        g.setColorAt(0, dark.lighter(115))
        g.setColorAt(1, dark)
        qp.setBrush(g)
        qp.drawPolygon(poly([(8, 36), (12, 68), (52, 68), (56, 36)]))          # salt hopper
        qp.setBrush(QColor("#3b4350"))
        qp.drawRoundedRect(QRectF(X(10), Y(72), 44, 4.5), 2, 2)
        qp.setBrush(QColor("#394150"))
        qp.drawRoundedRect(QRectF(X(6), Y(36), 144, 18), 3, 3)                  # chassis
        g = QLinearGradient(0, Y(86), 0, Y(36))
        g.setColorAt(0, light)
        g.setColorAt(1, col)
        qp.setBrush(g)
        qp.drawPolygon(poly([(56, 36), (56, 86), (90, 86), (104, 60), (104, 36)]))   # cab
        qp.drawRoundedRect(QRectF(X(100), Y(58), 48, 22), 5, 5)                 # hood
        self._window(qp, [(X(62), Y(62)), (X(62), Y(80)), (X(87), Y(80)), (X(98), Y(62))])
        qp.setPen(QPen(QColor(0, 0, 0, 70), 1.0))
        qp.drawLine(QPointF(X(77), Y(36)), QPointF(X(77), Y(61)))
        qp.setPen(outline)
        qp.setBrush(QColor("#2a313c"))
        qp.drawRoundedRect(QRectF(X(80), Y(52), 6, 2.2), 1, 1)
        qp.setBrush(QColor("#fff3b0"))
        qp.drawRoundedRect(QRectF(X(142), Y(54), 6, 5), 1.5, 1.5)               # headlight
        qp.setBrush(QColor("#1f252f"))
        qp.drawRoundedRect(QRectF(X(139), Y(31), 13, 6), 2, 2)
        self._wheel(qp, X(40), Y(17), 17, gy)
        self._wheel(qp, X(124), Y(17), 17, gy)
        qp.setPen(QPen(QColor("#252c37"), 4.0, Qt.SolidLine, Qt.RoundCap))
        qp.drawLine(QPointF(X(146), Y(32)), QPointF(X(158), Y(18)))
        self._blade(qp, X, Y, 152, 172, 62)
        self._beacon(qp, X, Y, 80, 90, cfg)
        if festive:
            self._lights(qp, [(X(55), 36), (X(55), 86), (X(90), 86), (X(104), 60), (X(147), 60), (X(147), 40)], gy, 8.0, 0.05)
            self._lights(qp, [(X(10), 73), (X(33), 73), (X(54), 73)], gy, 8.0, 0.10)
            self._lights(qp, [(X(151), 62), (X(163), 64), (X(172), 52)], gy, 7.0, 0.08)
            self._wreath(qp, X, Y, 146, 44)

    # ───────────────────────── design: tracked tractor ─────────────────────────
    def _crawler(self, qp, ox, gy, festive, cfg, col):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QPolygonF, QLinearGradient, QPainterPath
        X = lambda x: ox + x
        Y = lambda y: gy - y
        poly = lambda pts: QPolygonF([QPointF(X(x), Y(y)) for x, y in pts])
        dark, light = col.darker(140), col.lighter(122)
        outline = self._outline()
        qp.setPen(outline)
        qp.setBrush(QColor("#5a6470"))
        qp.drawRoundedRect(QRectF(X(100), Y(92), 4, 40), 1.5, 1.5)              # exhaust stack
        qp.setBrush(QColor("#2a313c"))
        qp.drawRoundedRect(QRectF(X(98), Y(95), 8, 4), 1.5, 1.5)
        self._puffs(qp, X(104), Y(95))
        qp.setPen(outline)
        # hood
        g = QLinearGradient(0, Y(56), 0, Y(32))
        g.setColorAt(0, light)
        g.setColorAt(1, col)
        qp.setBrush(g)
        qp.drawPolygon(poly([(34, 32), (34, 52), (112, 56), (126, 46), (128, 32)]))
        qp.setBrush(QColor("#2a313c"))
        for k in range(4):                                                      # grille slots
            qp.drawRect(QRectF(X(118 + k * 2.2), Y(50), 1.2, 12))
        # cab
        g = QLinearGradient(0, Y(102), 0, Y(52))
        g.setColorAt(0, light)
        g.setColorAt(1, col)
        qp.setBrush(g)
        qp.drawPolygon(poly([(38, 52), (38, 94), (46, 102), (84, 102), (88, 94), (88, 52)]))
        self._window(qp, [(X(43), Y(58)), (X(43), Y(94)), (X(49), Y(98)), (X(80), Y(98)), (X(83), Y(94)), (X(83), Y(58))])
        qp.setPen(QPen(QColor(255, 255, 255, 90), 1.2))
        qp.drawLine(QPointF(X(52), Y(92)), QPointF(X(62), Y(62)))
        qp.setPen(outline)
        qp.setBrush(QColor("#fff3b0"))
        qp.drawRoundedRect(QRectF(X(121), Y(48), 6, 5), 1.5, 1.5)
        # tracks
        trk = QPainterPath()
        trk.addRoundedRect(QRectF(X(6), Y(34), 126, 34), 17, 17)
        qp.setBrush(QColor("#242a33"))
        qp.drawPath(trk)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#454e5a"))
        for k in range(10):                                                     # moving cleats
            xt = 22 + ((k * 11 + self.dist_u) % 100)
            xb = 22 + ((k * 11 - self.dist_u) % 100)
            qp.drawRoundedRect(QRectF(X(xt - 1.5), Y(34), 3, 3.6), 1, 1)
            qp.drawRoundedRect(QRectF(X(xb - 1.5), Y(3.6), 3, 3.6), 1, 1)
        ang = self.dist_u / 11
        qp.setBrush(QColor("#6b7482"))
        qp.drawEllipse(QPointF(X(24), Y(17)), 11, 11)                           # drive sprocket
        qp.setBrush(QColor("#9aa5b4"))
        for k in range(9):
            a = ang + k * 2 * math.pi / 9
            qp.drawEllipse(QPointF(X(24) + math.cos(a) * 11, Y(17) + math.sin(a) * 11), 1.9, 1.9)
        qp.setBrush(QColor("#6b7482"))
        qp.drawEllipse(QPointF(X(114), Y(17)), 10, 10)                          # idler
        for cx in (46, 62, 78, 94):                                             # road wheels
            qp.setBrush(QColor("#8d97a6"))
            qp.drawEllipse(QPointF(X(cx), Y(10)), 6.6, 6.6)
            a = self.dist_u / 6.6
            qp.setPen(QPen(QColor("#3a414c"), 1.6, Qt.SolidLine, Qt.RoundCap))
            qp.drawLine(QPointF(X(cx), Y(10)), QPointF(X(cx) + math.cos(a) * 4.6, Y(10) + math.sin(a) * 4.6))
            qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#3a414c"))
        for cx in (24, 114):
            qp.drawEllipse(QPointF(X(cx), Y(17)), 3.2, 3.2)
        # blade arms + hydraulic ram + blade
        qp.setPen(QPen(QColor("#252c37"), 5.0, Qt.SolidLine, Qt.RoundCap))
        qp.drawLine(QPointF(X(112), Y(24)), QPointF(X(152), Y(30)))
        qp.setPen(QPen(QColor("#aeb8c6"), 3.0, Qt.SolidLine, Qt.RoundCap))
        qp.drawLine(QPointF(X(100), Y(52)), QPointF(X(154), Y(44)))
        self._blade(qp, X, Y, 150, 182, 66)
        self._beacon(qp, X, Y, 66, 104, cfg)
        if festive:
            self._lights(qp, [(X(38), 52), (X(38), 94), (X(46), 102), (X(84), 102), (X(88), 94), (X(88), 56)], gy, 8.0, 0.05)
            self._lights(qp, [(X(36), 54), (X(80), 57), (X(112), 58), (X(128), 48)], gy, 8.0, 0.06)
            self._lights(qp, [(X(152), 68), (X(166), 70), (X(182), 62)], gy, 7.0, 0.08)
            self._wreath(qp, X, Y, 124, 40)

    # ───────────────────────── design: Santa's sleigh with a plow ─────────────────────────
    def _reindeer(self, qp, X, Y, cx, cy, phase, lead):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QPolygonF
        brown, belly = QColor("#8b5a2b"), QColor("#c79a62")
        # legs (galloping in mid-air)
        for rx, off in ((10, 0.0), (5, math.pi), (-9, math.pi * 0.7), (-14, math.pi * 1.7)):
            th = 0.95 * math.sin(phase + off)
            th2 = th - 0.9 - 0.55 * math.sin(phase + off + 1.1)
            rx0, ry0 = cx + rx, cy - 5
            kx, ky = rx0 + math.sin(th) * 9, ry0 - math.cos(th) * 9
            ex, ey = kx + math.sin(th2) * 9, ky - math.cos(th2) * 9
            qp.setPen(QPen(brown, 2.8, Qt.SolidLine, Qt.RoundCap))
            qp.drawLine(QPointF(X(rx0), Y(ry0)), QPointF(X(kx), Y(ky)))
            qp.drawLine(QPointF(X(kx), Y(ky)), QPointF(X(ex), Y(ey)))
            qp.setPen(Qt.NoPen)
            qp.setBrush(QColor("#2a1d12"))
            qp.drawEllipse(QPointF(X(ex), Y(ey)), 1.9, 1.6)
        qp.setPen(self._outline())
        qp.setBrush(QColor("#ffffff"))
        qp.drawEllipse(QPointF(X(cx - 17), Y(cy + 3)), 3.4, 2.6)               # tail
        qp.setBrush(brown)
        qp.drawEllipse(QPointF(X(cx), Y(cy)), 17, 9)                            # body
        qp.setPen(Qt.NoPen)
        qp.setBrush(belly)
        qp.drawEllipse(QPointF(X(cx + 1), Y(cy - 4)), 12, 4)
        qp.setPen(QPen(brown, 7.5, Qt.SolidLine, Qt.RoundCap))                  # neck
        qp.drawLine(QPointF(X(cx + 12), Y(cy + 3)), QPointF(X(cx + 24), Y(cy + 13)))
        qp.setPen(self._outline())
        qp.setBrush(brown)
        qp.drawEllipse(QPointF(X(cx + 29), Y(cy + 15)), 6.6, 4.6)               # head
        qp.setPen(QPen(QColor("#d8b27a"), 1.8, Qt.SolidLine, Qt.RoundCap))      # antlers
        for ax in (0, 5):
            bx = cx + 25 + ax
            qp.drawLine(QPointF(X(bx), Y(cy + 19)), QPointF(X(bx - 3), Y(cy + 35)))
            qp.drawLine(QPointF(X(bx - 1.5), Y(cy + 27)), QPointF(X(bx + 4), Y(cy + 31)))
            qp.drawLine(QPointF(X(bx - 2.4), Y(cy + 32)), QPointF(X(bx - 7), Y(cy + 35)))
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#1a1a1a"))
        qp.drawEllipse(QPointF(X(cx + 30), Y(cy + 17)), 0.9, 0.9)               # eye
        if lead:
            gl = QColor("#ff2a2a")
            gl.setAlphaF(0.35 + 0.3 * math.sin(self.t * 5))
            qp.setBrush(gl)
            qp.drawEllipse(QPointF(X(cx + 35), Y(cy + 14)), 7, 7)
        qp.setBrush(QColor("#e8281e"))
        qp.drawEllipse(QPointF(X(cx + 35), Y(cy + 14)), 2.4, 2.4)               # red nose
        qp.setPen(QPen(QColor("#c62828"), 2.4))                                 # collar
        qp.drawLine(QPointF(X(cx + 12), Y(cy + 7)), QPointF(X(cx + 13), Y(cy - 4)))

    def _sleigh(self, qp, ox, gy, festive, cfg, col):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QPolygonF, QLinearGradient, QPainterPath
        X = lambda x: ox + x
        Y = lambda y: gy - y
        poly = lambda pts: QPolygonF([QPointF(X(x), Y(y)) for x, y in pts])
        t = self.t
        gold = QColor("#e0aa28")
        # reindeer team, flying above the blade
        bob = lambda k: math.sin(t * 5 + k) * 2.0
        ph = self.dist_u * 0.09 + t * 2.0
        r1, r2 = (126, 70 + bob(0.0)), (176, 72 + bob(1.3))
        qp.setPen(QPen(QColor("#5b3a1c"), 1.4))                                 # traces
        qp.drawLine(QPointF(X(76), Y(40)), QPointF(X(r1[0] + 13), Y(r1[1] + 2)))
        qp.drawLine(QPointF(X(r1[0] + 13), Y(r1[1] + 2)), QPointF(X(r2[0] - 14), Y(r2[1] + 2)))
        self._reindeer(qp, X, Y, r1[0], r1[1], ph, False)
        self._reindeer(qp, X, Y, r2[0], r2[1], ph + 1.4, True)
        # runners
        path = QPainterPath()
        path.moveTo(X(2), Y(3))
        path.lineTo(X(72), Y(3))
        path.quadTo(QPointF(X(90), Y(3)), QPointF(X(88), Y(20)))
        qp.setPen(QPen(QColor("#151b25"), 5.0, Qt.SolidLine, Qt.RoundCap))
        qp.setBrush(Qt.NoBrush)
        qp.drawPath(path)
        qp.setPen(QPen(gold, 3.0, Qt.SolidLine, Qt.RoundCap))
        qp.drawPath(path)
        qp.setPen(QPen(QColor("#6d4a1f"), 3.0, Qt.SolidLine, Qt.RoundCap))
        for px in (16, 56):
            qp.drawLine(QPointF(X(px), Y(3)), QPointF(X(px), Y(16)))
        # gift sack
        qp.setPen(self._outline())
        qp.setBrush(QColor("#8a6a3f"))
        sack = QPainterPath()
        sack.moveTo(X(4), Y(18))
        sack.quadTo(QPointF(X(-4), Y(50)), QPointF(X(10), Y(72)))
        sack.quadTo(QPointF(X(22), Y(80)), QPointF(X(30), Y(66)))
        sack.lineTo(X(30), Y(18))
        sack.closeSubpath()
        qp.drawPath(sack)
        qp.setBrush(QColor("#d93a3a"))
        qp.drawRect(QRectF(X(10), Y(80), 9, 8))
        qp.setBrush(QColor("#2f7fd6"))
        qp.drawRect(QRectF(X(19), Y(78), 8, 7))
        qp.setPen(Qt.NoPen)
        qp.setBrush(gold)
        qp.drawRect(QRectF(X(13), Y(80), 2.2, 8))
        qp.drawRect(QRectF(X(22), Y(78), 2.2, 7))
        # sleigh body
        qp.setPen(self._outline())
        g = QLinearGradient(0, Y(52), 0, Y(14))
        g.setColorAt(0, col.lighter(120))
        g.setColorAt(1, col.darker(115))
        qp.setBrush(g)
        body = QPainterPath()
        body.moveTo(X(26), Y(16))
        body.lineTo(X(82), Y(18))
        body.quadTo(QPointF(X(88), Y(46)), QPointF(X(70), Y(54)))
        body.lineTo(X(36), Y(54))
        body.quadTo(QPointF(X(26), Y(54)), QPointF(X(26), Y(40)))
        body.closeSubpath()
        qp.drawPath(body)
        qp.setPen(QPen(gold, 2.4, Qt.SolidLine, Qt.RoundCap))
        trim = QPainterPath()
        trim.moveTo(X(28), Y(52))
        trim.lineTo(X(70), Y(52))
        trim.quadTo(QPointF(X(84), Y(46)), QPointF(X(83), Y(30)))
        qp.setBrush(Qt.NoBrush)
        qp.drawPath(trim)
        # Santa
        qp.setPen(self._outline())
        qp.setBrush(QColor("#d32f2f"))
        qp.drawRoundedRect(QRectF(X(36), Y(78), 22, 26), 8, 8)                  # torso
        qp.setBrush(QColor("#1b222c"))
        qp.drawRect(QRectF(X(36), Y(62), 22, 3.4))                              # belt
        qp.setBrush(QColor("#ffd84a"))
        qp.drawRect(QRectF(X(44), Y(63), 6, 2.6))
        qp.setBrush(QColor("#f6c9a1"))
        qp.drawEllipse(QPointF(X(49), Y(86)), 7.2, 7.2)                         # face
        qp.setBrush(QColor("#ffffff"))
        qp.drawEllipse(QPointF(X(52), Y(80)), 6.6, 6.0)                         # beard
        qp.setBrush(QColor("#d32f2f"))
        qp.drawPolygon(poly([(41, 90), (57, 90), (47, 108 + math.sin(t * 6) * 1.5)]))   # hat
        qp.setBrush(QColor("#ffffff"))
        qp.drawRect(QRectF(X(41), Y(92), 16, 4))
        qp.drawEllipse(QPointF(X(47), Y(108 + math.sin(t * 6) * 1.5)), 3.0, 3.0)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#1a1a1a"))
        qp.drawEllipse(QPointF(X(53), Y(88)), 0.9, 0.9)
        qp.setPen(QPen(QColor("#d32f2f"), 4.2, Qt.SolidLine, Qt.RoundCap))       # arm with reins
        qp.drawLine(QPointF(X(54), Y(76)), QPointF(X(68), Y(68)))
        qp.setPen(QPen(QColor("#ffffff"), 4.2, Qt.SolidLine, Qt.RoundCap))
        qp.drawPoint(QPointF(X(69), Y(67.5)))
        qp.setPen(QPen(QColor("#5b3a1c"), 1.2))
        qp.drawLine(QPointF(X(69), Y(68)), QPointF(X(r1[0] + 12), Y(r1[1] + 5)))
        # plow attachment on the runner tips
        qp.setPen(QPen(QColor("#252c37"), 3.6, Qt.SolidLine, Qt.RoundCap))
        qp.drawLine(QPointF(X(80), Y(14)), QPointF(X(88), Y(22)))
        self._blade(qp, X, Y, 86, 98, 46)
        if festive:
            self._lights(qp, [(X(28), 52), (X(70), 52), (X(84), 46), (X(83), 30)], gy, 7.0, 0.06)
            self._lights(qp, [(X(2), 62), (X(18), 90), (X(30), 70)], gy, 7.0, 0.08)
            self._lights(qp, [(X(r1[0] + 13), r1[1] + 4), (X(r2[0] - 14), r2[1] + 4)], gy, 7.0, 0.12)
            self._lights(qp, [(X(87), 48), (X(92), 50), (X(98), 44)], gy, 6.0, 0.05)

    # ───────────────────────── design: rotary snow blower ─────────────────────────
    def _blower(self, qp, ox, gy, festive, cfg, col):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QPolygonF, QLinearGradient, QPainterPath, QRadialGradient
        X = lambda x: ox + x
        Y = lambda y: gy - y
        poly = lambda pts: QPolygonF([QPointF(X(x), Y(y)) for x, y in pts])
        dark, light = col.darker(140), col.lighter(122)
        outline = self._outline()
        qp.setPen(outline)
        qp.setBrush(QColor("#5a6470"))
        qp.drawRoundedRect(QRectF(X(14), Y(100), 3.8, 38), 1.5, 1.5)            # exhaust
        self._puffs(qp, X(16), Y(100))
        qp.setPen(outline)
        qp.setBrush(QColor("#394150"))
        qp.drawRoundedRect(QRectF(X(4), Y(38), 128, 18), 3, 3)                   # chassis
        g = QLinearGradient(0, Y(66), 0, Y(38))
        g.setColorAt(0, light)
        g.setColorAt(1, col)
        qp.setBrush(g)
        qp.drawRoundedRect(QRectF(X(6), Y(66), 44, 28), 6, 6)                    # engine housing
        qp.setBrush(QColor("#2a313c"))
        for k in range(4):
            qp.drawRect(QRectF(X(12 + k * 7), Y(60), 3, 14))                     # vents
        g = QLinearGradient(0, Y(90), 0, Y(38))
        g.setColorAt(0, light)
        g.setColorAt(1, col)
        qp.setBrush(g)
        qp.drawPolygon(poly([(52, 38), (52, 90), (92, 90), (104, 70), (104, 38)]))   # cab
        self._window(qp, [(X(58), Y(62)), (X(58), Y(84)), (X(88), Y(84)), (X(98), Y(62))])
        qp.setBrush(QColor("#fff3b0"))
        qp.drawRoundedRect(QRectF(X(98), Y(52), 6, 5), 1.5, 1.5)
        self._wheel(qp, X(30), Y(19), 19, gy)
        self._wheel(qp, X(100), Y(19), 19, gy)
        # connecting frame to the rotor housing
        qp.setPen(outline)
        qp.setBrush(QColor("#2a313c"))
        qp.drawRect(QRectF(X(112), Y(40), 36, 10))
        # discharge chute (drawn before the housing so the housing overlaps its base)
        chute = QPainterPath()
        chute.moveTo(X(152), Y(44))
        chute.lineTo(X(152), Y(90))
        chute.quadTo(QPointF(X(152), Y(104)), QPointF(X(166), Y(104)))
        qp.setBrush(Qt.NoBrush)
        qp.setPen(QPen(QColor("#151b25"), 11, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        qp.drawPath(chute)
        qp.setPen(QPen(col, 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        qp.drawPath(chute)
        qp.setPen(outline)
        qp.setBrush(col.darker(125))
        qp.drawPolygon(poly([(164, 110), (182, 100), (184, 94), (164, 98)]))      # deflector hood
        # rotor housing + spinning impeller
        cx, cy = 156, 26
        g = QRadialGradient(QPointF(X(cx - 6), Y(cy + 8)), 30)
        g.setColorAt(0, QColor("#c9d1dc"))
        g.setColorAt(1, QColor("#7b8696"))
        qp.setPen(outline)
        qp.setBrush(g)
        qp.drawEllipse(QPointF(X(cx), Y(cy)), 23, 23)
        qp.setBrush(QColor("#323945"))
        qp.drawEllipse(QPointF(X(cx), Y(cy)), 18.5, 18.5)
        spin = self.t * 11 + self.dist_u * 0.03
        for k in range(4):
            a = spin + k * math.pi / 2
            bl = QPainterPath()
            bl.moveTo(X(cx) + math.cos(a) * 3, Y(cy) + math.sin(a) * 3)
            bl.quadTo(QPointF(X(cx) + math.cos(a + 0.7) * 11, Y(cy) + math.sin(a + 0.7) * 11),
                      QPointF(X(cx) + math.cos(a + 0.35) * 17.5, Y(cy) + math.sin(a + 0.35) * 17.5))
            qp.setBrush(Qt.NoBrush)
            qp.setPen(QPen(col.lighter(125), 4.6, Qt.SolidLine, Qt.RoundCap))
            qp.drawPath(bl)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#9aa5b4"))
        qp.drawEllipse(QPointF(X(cx), Y(cy)), 4.2, 4.2)
        self._beacon(qp, X, Y, 78, 90, cfg)
        if festive:
            self._lights(qp, [(X(52), 38), (X(52), 90), (X(92), 90), (X(104), 70), (X(104), 42)], gy, 8.0, 0.05)
            self._lights(qp, [(X(7), 67), (X(28), 69), (X(49), 67)], gy, 8.0, 0.09)
            self._lights(qp, [(X(152), 48), (X(152), 92), (X(166), 105), (X(180), 98)], gy, 8.0, 0.04)
            self._wreath(qp, X, Y, 132, 47)

    # ───────────────────────── design: vintage tractor ─────────────────────────
    def _tractor(self, qp, ox, gy, festive, cfg, col):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QPolygonF, QLinearGradient, QPainterPath
        X = lambda x: ox + x
        Y = lambda y: gy - y
        poly = lambda pts: QPolygonF([QPointF(X(x), Y(y)) for x, y in pts])
        dark, light = col.darker(140), col.lighter(122)
        outline = self._outline()
        # exhaust pipe + puffs
        qp.setPen(outline)
        qp.setBrush(QColor("#5a6470"))
        qp.drawRoundedRect(QRectF(X(118), Y(100), 3.8, 40), 1.5, 1.5)
        qp.setBrush(QColor("#2a313c"))
        qp.drawRoundedRect(QRectF(X(116), Y(103), 8, 4), 1.5, 1.5)
        self._puffs(qp, X(121), Y(103))
        qp.setPen(outline)
        # driver (behind the wheel)
        qp.setBrush(QColor("#2f6db0"))
        qp.drawRoundedRect(QRectF(X(26), Y(80), 17, 22), 6, 6)
        qp.setBrush(QColor("#f6c9a1"))
        qp.drawEllipse(QPointF(X(36), Y(90)), 6.6, 6.6)
        qp.setBrush(QColor("#c0392b"))
        qp.drawChord(QRectF(X(29), Y(100), 15, 13), 0, 180 * 16)
        qp.drawRect(QRectF(X(36), Y(94), 10, 2.4))                               # cap peak
        # engine + hood
        qp.setBrush(QColor("#2a313c"))
        qp.drawRoundedRect(QRectF(X(62), Y(36), 76, 14), 3, 3)
        g = QLinearGradient(0, Y(64), 0, Y(34))
        g.setColorAt(0, light)
        g.setColorAt(1, col)
        qp.setBrush(g)
        qp.drawRoundedRect(QRectF(X(68), Y(64), 72, 30), 7, 7)
        qp.setBrush(QColor("#2a313c"))
        for k in range(4):
            qp.drawRect(QRectF(X(132 + k * 2.2), Y(60), 1.1, 22))                # grille bars
        qp.setBrush(QColor("#fff3b0"))
        qp.drawEllipse(QPointF(X(141), Y(54)), 3.2, 3.2)                         # headlight
        # seat, steering column + wheel
        qp.setPen(QPen(QColor("#252c37"), 3.0, Qt.SolidLine, Qt.RoundCap))
        qp.drawLine(QPointF(X(36), Y(56)), QPointF(X(36), Y(46)))
        qp.setBrush(QColor("#3b3f48"))
        qp.drawLine(QPointF(X(64), Y(64)), QPointF(X(56), Y(78)))
        qp.setPen(QPen(QColor("#252c37"), 2.2))
        qp.setBrush(Qt.NoBrush)
        qp.drawEllipse(QPointF(X(55), Y(80)), 6.4, 2.6)
        qp.setPen(outline)
        qp.setBrush(QColor("#5a3d22"))
        qp.drawRoundedRect(QRectF(X(24), Y(60), 22, 6), 3, 3)
        # wheels (big lugged rear, small front)
        self._wheel(qp, X(44), Y(30), 30, gy, lugs=14, rim=col.lighter(115).name())
        self._wheel(qp, X(130), Y(15), 15, gy, lugs=8, rim=col.lighter(115).name())
        # fender over the rear wheel
        fen = QPainterPath()
        fen.moveTo(X(10), Y(34))
        fen.quadTo(QPointF(X(44), Y(80)), QPointF(X(80), Y(34)))
        qp.setPen(QPen(QColor("#151b25"), 6.2, Qt.SolidLine, Qt.RoundCap))
        qp.setBrush(Qt.NoBrush)
        qp.drawPath(fen)
        qp.setPen(QPen(col, 4.2, Qt.SolidLine, Qt.RoundCap))
        qp.drawPath(fen)
        # blade mount + blade
        qp.setPen(QPen(QColor("#252c37"), 4.0, Qt.SolidLine, Qt.RoundCap))
        qp.drawLine(QPointF(X(126), Y(20)), QPointF(X(152), Y(24)))
        qp.drawLine(QPointF(X(132), Y(44)), QPointF(X(154), Y(34)))
        self._blade(qp, X, Y, 150, 174, 48)
        if festive:
            self._lights(qp, [(X(68), 66), (X(104), 66), (X(140), 62)], gy, 7.0, 0.07)
            self._lights(qp, [(X(8), 36), (X(44), 76), (X(82), 36)], gy, 8.0, 0.0)
            self._lights(qp, [(X(152), 50), (X(163), 52), (X(174), 44)], gy, 7.0, 0.07)
            self._wreath(qp, X, Y, 143, 46)

    # ───────────────────────── trailers carrying the Christmas tree ─────────────────────────
    def _tree(self, qp, ox, gy, cx, deck):
        """A decorated tree (designed for a deck 30 units above the ground, shifted for other decks)."""
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QPolygonF, QLinearGradient
        dy = deck - 30
        X = lambda x: ox + x
        Y = lambda y: gy - (y + dy)
        poly = lambda pts: QPolygonF([QPointF(X(x), Y(y)) for x, y in pts])
        outline = self._outline()
        t = self.t
        qp.setPen(outline)
        qp.setBrush(QColor("#6b4423"))
        qp.drawRect(QRectF(X(cx - 4), Y(36), 8, 8))
        greens = ["#17632f", "#1f7a3d", "#27934c", "#31a85a"]
        base = [(34, 34, 66), (29, 52, 84), (23, 70, 100), (16, 86, 116)]      # half-width, bottom y, apex y
        for (hw, yb, ya), gc in zip(base, greens):
            g = QLinearGradient(0, Y(ya), 0, Y(yb))
            g.setColorAt(0, QColor(gc).lighter(115))
            g.setColorAt(1, QColor(gc))
            qp.setPen(outline)
            qp.setBrush(g)
            qp.drawPolygon(poly([(cx - hw, yb), (cx - hw * 0.45, yb - 3), (cx + hw * 0.45, yb - 3), (cx + hw, yb), (cx, ya)]))
            qp.setPen(Qt.NoPen)
            qp.setBrush(QColor(255, 255, 255, 210))
            qp.drawEllipse(QPointF(X(cx - hw * 0.82), Y(yb + 2)), 4.6, 2.0)
            qp.drawEllipse(QPointF(X(cx + hw * 0.82), Y(yb + 2)), 4.6, 2.0)
        for (ddx, ddy, cc) in [(-14, 42, "#e53935"), (12, 44, "#ffd84a"), (-8, 60, "#5ac8fa"), (15, 61, "#e53935"),
                               (-5, 78, "#ffd84a"), (7, 80, "#bf5af2"), (0, 94, "#e53935")]:
            qp.setPen(Qt.NoPen)
            qp.setBrush(QColor(cc))
            qp.drawEllipse(QPointF(X(cx + ddx), Y(ddy)), 3.0, 3.0)
            qp.setBrush(QColor(255, 255, 255, 170))
            qp.drawEllipse(QPointF(X(cx + ddx - 1), Y(ddy + 1)), 0.9, 0.9)
        self._lights(qp, [(X(cx - 30), 40 + dy), (X(cx + 28), 54 + dy), (X(cx - 24), 66 + dy), (X(cx + 22), 80 + dy),
                          (X(cx - 16), 92 + dy), (X(cx + 12), 102 + dy), (X(cx - 5), 110 + dy), (X(cx), 114 + dy)],
                     gy, 9.0, 0.06)
        pulse = 0.65 + 0.35 * math.sin(t * 4.0)
        gl = QColor("#ffd84a")
        gl.setAlphaF(0.45 * pulse)
        qp.setPen(Qt.NoPen)
        qp.setBrush(gl)
        qp.drawEllipse(QPointF(X(cx), Y(123)), 12, 12)
        pts = []
        for k in range(10):
            r = 7.5 if k % 2 == 0 else 3.2
            a = -math.pi / 2 + k * math.pi / 5
            pts.append(QPointF(X(cx) + r * math.cos(a), Y(123) + r * math.sin(a)))
        qp.setPen(QPen(QColor("#c99a12"), 0.9))
        qp.setBrush(QColor("#ffe27a"))
        qp.drawPolygon(QPolygonF(pts))

    def _presents(self, qp, ox, gy, deck):
        from PySide6.QtCore import Qt, QRectF
        from PySide6.QtGui import QColor
        X = lambda x: ox + x
        Y = lambda y: gy - y
        qp.setPen(self._outline())
        qp.setBrush(QColor("#d93a3a"))
        qp.drawRect(QRectF(X(8), Y(deck + 13), 17, 13))
        qp.setBrush(QColor("#2f7fd6"))
        qp.drawRect(QRectF(X(103), Y(deck + 8), 15, 8))
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#ffd84a"))
        qp.drawRect(QRectF(X(15), Y(deck + 13), 3, 13))
        qp.drawRect(QRectF(X(8), Y(deck + 7.5), 17, 3))
        qp.drawRect(QRectF(X(109), Y(deck + 8), 3, 8))
        qp.drawRect(QRectF(X(103), Y(deck + 13), 15, 2.5))

    def _trailer_wheels(self, qp, ox, tow, gy):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QLinearGradient
        X = lambda x: ox + x
        Y = lambda y: gy - y
        qp.setPen(QPen(QColor("#252c37"), 3.6, Qt.SolidLine, Qt.RoundCap))      # tow bar
        qp.drawLine(QPointF(X(120), Y(25)), QPointF(tow[0], gy - tow[1]))
        g = QLinearGradient(0, Y(30), 0, Y(21))
        g.setColorAt(0, QColor("#8a6139"))
        g.setColorAt(1, QColor("#5e3f24"))
        qp.setPen(self._outline())
        qp.setBrush(g)
        qp.drawRoundedRect(QRectF(X(4), Y(30), 120, 9), 2, 2)                    # deck
        self._presents(qp, ox, gy, 30)
        self._tree(qp, ox, gy, 63, 30)
        self._lights(qp, [(X(6), 22), (X(64), 22), (X(122), 22)], gy, 8.0, 0.09)
        for wx in (38, 90):
            self._wheel(qp, X(wx), Y(13), 13, gy)

    def _trailer_sled(self, qp, ox, tow, gy):
        from PySide6.QtCore import Qt, QPointF, QRectF
        from PySide6.QtGui import QColor, QPen, QLinearGradient, QPainterPath
        X = lambda x: ox + x
        Y = lambda y: gy - y
        run = QPainterPath()                                                     # runners
        run.moveTo(X(6), Y(3))
        run.lineTo(X(112), Y(3))
        run.quadTo(QPointF(X(132), Y(3)), QPointF(X(130), Y(20)))
        qp.setBrush(Qt.NoBrush)
        qp.setPen(QPen(QColor("#151b25"), 5.0, Qt.SolidLine, Qt.RoundCap))
        qp.drawPath(run)
        qp.setPen(QPen(QColor("#c9a227"), 3.0, Qt.SolidLine, Qt.RoundCap))
        qp.drawPath(run)
        qp.setPen(QPen(QColor("#6d4a1f"), 3.0, Qt.SolidLine, Qt.RoundCap))
        for px in (20, 60, 100):
            qp.drawLine(QPointF(X(px), Y(3)), QPointF(X(px), Y(14)))
        qp.setPen(QPen(QColor("#5b3a1c"), 1.8))                                  # tow rope
        qp.drawLine(QPointF(X(128), Y(18)), QPointF(tow[0], gy - tow[1]))
        g = QLinearGradient(0, Y(22), 0, Y(14))
        g.setColorAt(0, QColor("#8a6139"))
        g.setColorAt(1, QColor("#5e3f24"))
        qp.setPen(self._outline())
        qp.setBrush(g)
        qp.drawRoundedRect(QRectF(X(6), Y(22), 118, 8), 2, 2)
        self._presents(qp, ox, gy, 22)
        self._tree(qp, ox, gy, 63, 22)
        self._lights(qp, [(X(8), 15), (X(64), 15), (X(122), 15)], gy, 8.0, 0.09)
