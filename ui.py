# -*- coding: utf-8 -*-
"""Modern settings window for Winter Snow: sidebar navigation, cards, switches, segmented
buttons, colour swatches, dark / light theme. No dependency on snow.py (everything is injected)."""
import sys
import math

import i18n
from i18n import tr

from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, Signal, QVariantAnimation, QEasingCurve
from PySide6.QtGui import (QPainter, QColor, QPen, QPixmap, QIcon, QLinearGradient, QPainterPath,
                           QConicalGradient)
from PySide6.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QSlider, QCheckBox, QVBoxLayout,
                               QHBoxLayout, QListWidget, QStackedWidget, QScrollArea, QButtonGroup, QToolButton,
                               QGridLayout)

THEMES = {
    "dark": dict(bg="#0d1420", side="#0a101a", card="#152033", card2="#1b2a42", border="#243452",
                 text="#e8eef9", muted="#8a9ab6", accent="#5ac8fa", accent2="#4a86f7",
                 sel="#1e3357", track="#2a3a59", onaccent="#06121f"),
    "light": dict(bg="#eef3fa", side="#e3ebf6", card="#ffffff", card2="#f1f6fd", border="#d8e1ef",
                  text="#17233a", muted="#64738f", accent="#3b8df0", accent2="#2563eb",
                  sel="#d4e5fb", track="#cdd8e9", onaccent="#ffffff"),
}
CUR = dict(THEMES["dark"])      # the active theme (custom-painted widgets read it live)


def qss(t):
    return f"""
    QWidget#root {{ background:{t['bg']}; }}
    QWidget#side {{ background:{t['side']}; }}
    QWidget {{ color:{t['text']}; font-family:'Segoe UI Variable Text','Segoe UI','Inter','Helvetica Neue',sans-serif; font-size:13px; }}
    QLabel {{ background:transparent; }}
    QLabel#pageTitle {{ font-size:24px; font-weight:700; }}
    QLabel#appTitle {{ font-size:16px; font-weight:700; }}
    QLabel#cardTitle {{ font-size:15px; font-weight:600; }}
    QLabel#muted {{ color:{t['muted']}; font-size:12px; }}
    QLabel#pill {{ background:{t['card2']}; border:1px solid {t['border']}; border-radius:10px;
                  padding:2px 10px; color:{t['accent']}; font-weight:600; }}
    QListWidget#nav {{ background:transparent; border:none; outline:0; }}
    QListWidget#nav::item {{ padding:11px 14px; margin:2px 0; border-radius:10px; color:{t['muted']}; }}
    QListWidget#nav::item:hover {{ background:{t['card2']}; color:{t['text']}; }}
    QListWidget#nav::item:selected {{ background:{t['sel']}; color:{t['text']}; }}
    QFrame#card {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:14px; }}
    QFrame#divider {{ background:{t['border']}; border:none; min-height:1px; max-height:1px; }}
    QFrame#segwrap {{ background:{t['track']}; border-radius:11px; }}
    QPushButton {{ background:{t['card2']}; border:1px solid {t['border']}; border-radius:10px; padding:8px 18px; }}
    QPushButton:hover {{ border-color:{t['accent']}; }}
    QPushButton:pressed {{ background:{t['sel']}; }}
    QPushButton#primary {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {t['accent']}, stop:1 {t['accent2']});
                          border:none; color:{t['onaccent']}; font-weight:600; padding:9px 20px; }}
    QPushButton#primary:hover {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {t['accent2']}, stop:1 {t['accent']}); }}
    QPushButton#seg {{ background:transparent; border:none; border-radius:8px; padding:6px 14px; color:{t['muted']}; }}
    QPushButton#seg:hover {{ color:{t['text']}; }}
    QPushButton#seg:checked {{ background:{t['accent2']}; color:#ffffff; font-weight:600; }}
    QToolButton#design {{ background:{t['card2']}; border:2px solid {t['border']}; border-radius:12px;
                         padding:8px 6px 6px 6px; color:{t['muted']}; }}
    QToolButton#design:hover {{ border-color:{t['accent']}; color:{t['text']}; }}
    QToolButton#design:checked {{ border-color:{t['accent2']}; background:{t['sel']}; color:{t['text']}; font-weight:600; }}
    QSlider::groove:horizontal {{ height:6px; background:{t['track']}; border-radius:3px; }}
    QSlider::sub-page:horizontal {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {t['accent']}, stop:1 {t['accent2']}); border-radius:3px; }}
    QSlider::handle:horizontal {{ width:16px; height:16px; margin:-6px 0; border-radius:9px; background:#ffffff; border:2px solid {t['accent2']}; }}
    QSlider::handle:horizontal:hover {{ border-color:{t['accent']}; }}
    QScrollArea {{ background:transparent; border:none; }}
    QScrollArea > QWidget > QWidget {{ background:transparent; }}
    QScrollBar:vertical {{ width:10px; background:transparent; margin:2px; }}
    QScrollBar::handle:vertical {{ background:{t['border']}; border-radius:4px; min-height:36px; }}
    QScrollBar::handle:vertical:hover {{ background:{t['muted']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:transparent; }}
    QToolTip {{ background:{t['card']}; color:{t['text']}; border:1px solid {t['border']}; padding:4px 8px; }}
    """


def mix(a, b, k):
    a, b = QColor(a), QColor(b)
    return QColor(int(a.red() + (b.red() - a.red()) * k), int(a.green() + (b.green() - a.green()) * k),
                  int(a.blue() + (b.blue() - a.blue()) * k))


# ───────────────────────────── custom controls ─────────────────────────────
class Toggle(QCheckBox):
    """iOS-style switch with a short slide animation."""

    def __init__(self, value=False):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(46, 26)
        self._pos = 1.0 if value else 0.0
        self.blockSignals(True)
        super().setChecked(value)
        self.blockSignals(False)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._tick)
        self.toggled.connect(self._start)

    def _tick(self, v):
        self._pos = float(v)
        self.update()

    def _start(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        g = QLinearGradient(0, 0, 46, 0)
        g.setColorAt(0, mix(CUR["track"], CUR["accent"], self._pos))
        g.setColorAt(1, mix(CUR["track"], CUR["accent2"], self._pos))
        p.setBrush(g)
        p.drawRoundedRect(QRectF(1, 3, 44, 20), 10, 10)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(3 + self._pos * 24, 5, 16, 16))


class Segmented(QFrame):
    changed = Signal(object)

    def __init__(self, options, value):
        super().__init__()
        self.setObjectName("segwrap")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.btns, self.value = {}, value
        for label, data in options:
            b = QPushButton(tr(label))
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, d=data: self._pick(d))
            self.group.addButton(b)
            lay.addWidget(b)
            self.btns[data] = b
        if value in self.btns:
            self.btns[value].setChecked(True)

    def _pick(self, d):
        if d != self.value:
            self.value = d
            self.changed.emit(d)

    def set_value(self, d):
        if d in self.btns:
            self.btns[d].setChecked(True)
            self._pick(d)


class Swatches(QWidget):
    changed = Signal(object)

    def __init__(self, options, value):
        super().__init__()
        self.options, self.value = options, value
        self.setFixedHeight(36)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(len(options) * 40)

    def _rect(self, i):
        return QRectF(4 + i * 40, 4, 28, 28)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i, (_n, hexc) in enumerate(self.options):
            r = self._rect(i)
            p.setPen(Qt.NoPen)
            if hexc == "auto":                          # each design's own colour
                cg = QConicalGradient(r.center(), 0)
                for k, c in enumerate(("#f28c1b", "#f4c430", "#2f9e5a", "#2f7fd6", "#d93a3a", "#f28c1b")):
                    cg.setColorAt(k / 5.0, QColor(c))
                p.setBrush(cg)
            else:
                p.setBrush(QColor(hexc))
            p.drawEllipse(r.adjusted(2, 2, -2, -2))
            if self.options[i][0] == self.value:
                p.setPen(QPen(QColor(CUR["text"]), 2))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(r)

    def mousePressEvent(self, e):
        for i, (n, _h) in enumerate(self.options):
            if self._rect(i).contains(QPointF(e.position())):
                self.set_value(n)

    def set_value(self, n):
        if n != self.value and any(o[0] == n for o in self.options):
            self.value = n
            self.update()
            self.changed.emit(n)


class NoWheelSlider(QSlider):
    def wheelEvent(self, e):         # don't change values while scrolling the page
        e.ignore()


# ───────────────────────────── labelled controls ─────────────────────────────
def _label(text, name=None, wrap=False):
    l = QLabel(tr(text))
    if name:
        l.setObjectName(name)
    l.setWordWrap(wrap)
    return l


class SliderControl(QWidget):
    changed = Signal(object)

    def __init__(self, title, lo, hi, scale, unit, value, desc=""):
        super().__init__()
        self.scale, self.unit = scale, tr(unit)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        top = QHBoxLayout()
        self.pill = _label("", "pill")
        top.addWidget(_label(title))
        top.addStretch(1)
        top.addWidget(self.pill)
        v.addLayout(top)
        if desc:
            v.addWidget(_label(desc, "muted", True))
        self.s = NoWheelSlider(Qt.Horizontal)
        self.s.setRange(lo, hi)
        self.s.setCursor(Qt.PointingHandCursor)
        self.s.setValue(int(round(value * scale)))
        self._fmt(self.s.value())
        self.s.valueChanged.connect(self._on)
        v.addWidget(self.s)

    def _fmt(self, iv):
        val = iv / self.scale
        txt = f"{val:.1f}" if self.scale > 1 else f"{int(val)}"
        if i18n.current() == "ru":
            txt = txt.replace(".", ",")
        self.pill.setText(txt + self.unit)

    def _on(self, iv):
        self._fmt(iv)
        self.changed.emit(iv / self.scale if self.scale > 1 else iv)

    def set_value(self, val):
        self.s.setValue(int(round(val * self.scale)))


class ToggleControl(QWidget):
    changed = Signal(object)

    def __init__(self, title, value, desc=""):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(_label(title))
        if desc:
            col.addWidget(_label(desc, "muted", True))
        h.addLayout(col, 1)
        self.t = Toggle(value)
        self.t.toggled.connect(lambda v: self.changed.emit(bool(v)))
        h.addWidget(self.t, 0, Qt.AlignVCenter)

    def set_value(self, v):
        self.t.setChecked(bool(v))


class ChoiceControl(QWidget):
    """Title + (segmented buttons | colour swatches) in one row."""
    changed = Signal(object)

    def __init__(self, title, widget, desc=""):
        super().__init__()
        self.w = widget
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        v.addWidget(_label(title))
        if desc:
            v.addWidget(_label(desc, "muted", True))
        row = QHBoxLayout()
        row.addWidget(widget)
        row.addStretch(1)
        v.addLayout(row)
        widget.changed.connect(self.changed.emit)

    def set_value(self, d):
        self.w.set_value(d)


class DesignPicker(QWidget):
    """A grid of vehicle thumbnails; the last tile is 'Random'."""
    changed = Signal(object)

    def __init__(self, thumbs, labels, value, columns=3):
        super().__init__()
        self.value = value
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.btns = {}
        items = [(k, labels.get(k, k), thumbs.get(k)) for k in thumbs] + [("random", tr("Random each time"), None)]
        for i, (key, text, pm) in enumerate(items):
            b = QToolButton()
            b.setObjectName("design")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setText(text)
            b.setMinimumWidth(150)
            if pm is not None:
                b.setIcon(QIcon(pm))
                b.setIconSize(pm.size())
            else:
                dice = QPixmap(132, 66)
                dice.fill(Qt.transparent)
                q = QPainter(dice)
                q.setRenderHint(QPainter.Antialiasing)
                q.setPen(QColor(CUR["accent"]))
                f = q.font()
                f.setPointSize(30)
                f.setBold(True)
                q.setFont(f)
                q.drawText(dice.rect(), Qt.AlignCenter, "?")
                q.end()
                b.setIcon(QIcon(dice))
                b.setIconSize(dice.size())
            b.clicked.connect(lambda _=False, k=key: self._pick(k))
            self.group.addButton(b)
            grid.addWidget(b, i // columns, i % columns)
            self.btns[key] = b
        if value in self.btns:
            self.btns[value].setChecked(True)

    def _pick(self, k):
        if k != self.value:
            self.value = k
            self.changed.emit(k)

    def set_value(self, k):
        if k in self.btns:
            self.btns[k].setChecked(True)
            self._pick(k)


class Card(QFrame):
    def __init__(self, title, subtitle=""):
        super().__init__()
        self.setObjectName("card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(20, 18, 20, 18)
        self.lay.setSpacing(14)
        self.lay.addWidget(_label(title, "cardTitle"))
        if subtitle:
            self.lay.addWidget(_label(subtitle, "muted", True))
        self.n = 0

    def add(self, w):
        if self.n:
            d = QFrame()
            d.setObjectName("divider")
            self.lay.addWidget(d)
        self.lay.addWidget(w)
        self.n += 1
        return w


def logo_pixmap(size=40):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, QColor("#5ac8fa"))
    g.setColorAt(1, QColor("#4a6cf7"))
    p.setBrush(g)
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.28, size * 0.28)
    p.setPen(QPen(QColor("white"), size * 0.07, Qt.SolidLine, Qt.RoundCap))
    c, r = size / 2, size * 0.30
    for k in range(3):
        a = k * math.pi / 3
        p.drawLine(QPointF(c - r * math.cos(a), c - r * math.sin(a)), QPointF(c + r * math.cos(a), c + r * math.sin(a)))
        for s in (-1, 1):
            bx, by = c + s * r * 0.62 * math.cos(a), c + s * r * 0.62 * math.sin(a)
            for q in (-1, 1):
                ba = a + q * math.pi / 4
                p.drawLine(QPointF(bx, by), QPointF(bx + s * r * 0.28 * math.cos(ba), by + s * r * 0.28 * math.sin(ba)))
    p.end()
    return pm


def set_dark_titlebar(widget, dark):
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(widget.winId())
        v = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):          # DWMWA_USE_IMMERSIVE_DARK_MODE (Win10 2004+ / older builds)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), 4)
    except Exception:
        pass


# ───────────────────────────── the window ─────────────────────────────
class SettingsWindow(QWidget):
    def __init__(self, cfg, defaults, pairs, thumbs, labels, on_change, on_autostart, get_wind, on_gust,
                 on_plow, get_plow_status, on_language=None):
        super().__init__()
        self.cfg, self.defaults, self.pairs = cfg, defaults, pairs
        self.thumbs, self.labels = thumbs, labels      # labels: dict or a callable returning a dict
        self.on_language, self._on_gust, self._on_plow = on_language, on_gust, on_plow
        self.on_change, self.on_autostart = on_change, on_autostart
        self.get_wind, self.get_plow_status = get_wind, get_plow_status
        self.controls = {}
        self.setObjectName("root")
        self.setWindowIcon(QIcon(logo_pixmap(64)))
        self.resize(940, 700)
        self.setMinimumSize(800, 560)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # sidebar
        side = QWidget()
        side.setObjectName("side")
        side.setFixedWidth(220)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 18, 14, 14)
        head = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(logo_pixmap(38))
        head.addWidget(logo)
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        self.app_title = _label("", "appTitle")
        self.app_sub = _label("", "muted")
        tcol.addWidget(self.app_title)
        tcol.addWidget(self.app_sub)
        head.addLayout(tcol, 1)
        sl.addLayout(head)
        sl.addSpacing(14)
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setFocusPolicy(Qt.NoFocus)
        sl.addWidget(self.nav, 1)
        self.saved_lbl = _label("", "muted", True)
        sl.addWidget(self.saved_lbl)
        outer.addWidget(side)

        # content
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(28, 8, 28, 18)
        reset = self.reset_btn = QPushButton("")
        reset.setCursor(Qt.PointingHandCursor)
        reset.clicked.connect(self.reset)
        foot.addWidget(reset)
        foot.addStretch(1)
        close = self.done_btn = QPushButton("")
        close.setObjectName("primary")
        close.setCursor(Qt.PointingHandCursor)
        close.clicked.connect(self.hide)
        foot.addWidget(close)
        right.addLayout(foot)
        outer.addLayout(right, 1)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)

        self._retranslate_static()
        self._build_pages(on_gust, on_plow)
        self.nav.setCurrentRow(0)
        self.apply_theme(cfg.theme)

        self.live = QTimer(self)
        self.live.timeout.connect(self._refresh_live)
        self.live.start(300)

    # ── page / control helpers
    def _page(self, nav_title, title, subtitle):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(28, 26, 28, 12)
        lay.setSpacing(16)
        lay.addWidget(_label(title, "pageTitle"))
        lay.addWidget(_label(subtitle, "muted", True))
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setWidget(w)
        self.stack.addWidget(sc)
        icon, _sep, name = nav_title.partition("   ")
        self.nav.addItem(f"{icon}   {tr(name)}")
        return lay

    def _reg(self, key, ctl):
        self.controls[key] = ctl
        ctl.changed.connect(lambda v, k=key: self._set(k, v))
        return ctl

    def slider(self, card, title, key, lo, hi, scale=1, unit="", desc=""):
        return card.add(self._reg(key, SliderControl(title, lo, hi, scale, unit, getattr(self.cfg, key), desc)))

    def toggle(self, card, title, key, desc=""):
        return card.add(self._reg(key, ToggleControl(title, getattr(self.cfg, key), desc)))

    def choice(self, card, title, key, options, desc=""):
        return card.add(self._reg(key, ChoiceControl(title, Segmented(options, getattr(self.cfg, key)), desc)))

    def designs(self, card, title, key, desc=""):
        return card.add(self._reg(key, ChoiceControl(
            title, DesignPicker(self.thumbs, self.labels() if callable(self.labels) else self.labels,
                                getattr(self.cfg, key)), desc)))

    def swatches(self, card, title, key, options, desc=""):
        return card.add(self._reg(key, ChoiceControl(title, Swatches(options, getattr(self.cfg, key)), desc)))

    def _set(self, key, v):
        setattr(self.cfg, key, v)
        for a, b in self.pairs:                       # keep min <= max
            if key == a and getattr(self.cfg, a) > getattr(self.cfg, b):
                self.controls[b].set_value(v)
            if key == b and getattr(self.cfg, b) < getattr(self.cfg, a):
                self.controls[a].set_value(v)
        if key == "autostart":
            self.on_autostart(bool(v))
        if key == "theme":
            self.apply_theme(v)
        if key == "language":
            i18n.set_language(v)
            QTimer.singleShot(0, self._rebuild_pages)     # rebuild the UI in the new language
            if self.on_language:
                self.on_language()
        self.on_change()

    # ── pages
    def _build_pages(self, on_gust, on_plow):
        # Snowfall
        lay = self._page("❄   Snowfall", "Snowfall", "How much snow falls, and how fast.")
        c = Card("Amount & motion")
        self.slider(c, "Intensity", "intensity", 0, 100, 1, " %", "0 = clear sky, 100 = blizzard.")
        self.slider(c, "Density at 100 %", "density", 500, 6000, 1, "", "Snowflakes on a 1080p screen at full intensity.")
        self.slider(c, "Fall speed", "fall_speed", 20, 300, 1, " %")
        self.slider(c, "Flutter", "sway", 0, 300, 1, " %", "Side-to-side drifting of each flake.")
        lay.addWidget(c)
        lay.addStretch(1)

        # Snowflakes
        lay = self._page("✦   Snowflakes", "Snowflakes", "What the flakes look like.")
        c = Card("Appearance")
        self.choice(c, "Flake style", "flake_style",
                    [("Natural mix", "natural"), ("Soft dots", "dots"), ("Crystals", "crystals")],
                    "Natural mixes specks, fluffy clumps, six-armed crystals and blurry near flakes.")
        self.slider(c, "Smallest flake", "min_size", 5, 100, 10, " px")
        self.slider(c, "Largest flake", "max_size", 5, 100, 10, " px", "Crystal detail shows from about 6 px.")
        self.slider(c, "Opacity", "opacity", 10, 100, 1, " %")
        self.slider(c, "Blue tint", "tint", 0, 100, 1, " %")
        lay.addWidget(c)
        lay.addStretch(1)

        # Wind
        lay = self._page("≋   Wind", "Wind", "A steady breeze plus random gusts.")
        c = Card("Constant wind")
        self.slider(c, "Direction & strength", "wind", -100, 100, 1, "", "Negative blows left, positive blows right.")
        lay.addWidget(c)
        c = Card("Random wind events", "At random moments the wind picks a direction, a strength and a duration.")
        self.toggle(c, "Enable random gusts", "gusts")
        self.slider(c, "Max gust strength", "gust_strength", 5, 100, 1, " %")
        self.slider(c, "Pause between gusts – min", "gust_int_min", 2, 300, 1, " s")
        self.slider(c, "Pause between gusts – max", "gust_int_max", 2, 300, 1, " s")
        self.slider(c, "Gust duration – min", "gust_dur_min", 1, 60, 1, " s")
        self.slider(c, "Gust duration – max", "gust_dur_max", 1, 60, 1, " s")
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        b = QPushButton(tr("Blow a gust now"))
        b.setObjectName("primary")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(on_gust)
        self.wind_pill = _label("Wind: –", "pill")
        rl.addWidget(b)
        rl.addWidget(self.wind_pill)
        rl.addStretch(1)
        c.add(row)
        lay.addWidget(c)
        lay.addStretch(1)

        # Snow cover
        lay = self._page("⛰   Snow cover", "Snow cover", "How snow piles up on windows and the taskbar.")
        c = Card("Accumulation")
        self.slider(c, "Maximum pile height", "max_h", 0, 60, 1, " px", "0 turns accumulation off.")
        self.slider(c, "Unevenness of drifts", "pile_rough", 0, 100, 1, " %", "Low = smooth blanket, high = lumpy drifts.")
        self.slider(c, "Accumulation speed", "pile_speed", 10, 400, 1, " %")
        self.slider(c, "Melting speed", "melt", 0, 100, 1, " %")
        lay.addWidget(c)
        c = Card("Where snow settles")
        self.toggle(c, "On top of windows", "windows", "Piles ride along with the window and crumble off when it is moved fast.")
        self.toggle(c, "On the taskbar", "floor_pile")
        lay.addWidget(c)
        lay.addStretch(1)

        # Snowplow
        lay = self._page("🚜   Snowplow", "Snowplow", "A little vehicle clears the snow off the taskbar from time to time - across every monitor.")
        c = Card("Design", "Every design has a festive edition with Christmas lights and a trailer or sled carrying a tree.")
        self.designs(c, "Vehicle", "plow_design")
        lay.addWidget(c)
        c = Card("Schedule")
        self.toggle(c, "Enable the snowplow", "plow",
                    "It only drives out while snow is visible and the desktop isn't fully covered.")
        self.choice(c, "Edition", "plow_mode",
                    [("Auto", "auto"), ("Regular", "regular"), ("Festive", "festive"), ("Random", "random")],
                    "Auto = festive edition from December 1 to January 10.")
        self.slider(c, "Drives by every – min", "plow_int_min", 10, 1800, 1, " s")
        self.slider(c, "Drives by every – max", "plow_int_max", 10, 1800, 1, " s")
        self.slider(c, "Start when the pile is at least", "plow_min_pile", 1, 30, 1, " px",
                    "Compared with the snow on the taskbar.")
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        b = QPushButton(tr("Send the snowplow now"))
        b.setObjectName("primary")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(on_plow)
        self.plow_pill = _label("–", "pill")
        rl.addWidget(b)
        rl.addWidget(self.plow_pill)
        rl.addStretch(1)
        c.add(row)
        lay.addWidget(c)
        c = Card("Vehicle")
        self.swatches(c, "Body colour", "plow_color",
                      [("auto", "auto"), ("orange", "#f28c1b"), ("yellow", "#f4c430"), ("red", "#d93a3a"),
                       ("green", "#2f9e5a"), ("blue", "#2f7fd6")],
                      "Auto uses each design's own colour.")
        self.slider(c, "Size", "plow_scale", 50, 250, 1, " %")
        self.slider(c, "Speed", "plow_speed", 40, 600, 1, " px/s")
        self.choice(c, "Direction", "plow_dir", [("Random", "random"), ("Left → right", "ltr"), ("Right → left", "rtl")])
        self.slider(c, "Blade clears", "plow_clear", 30, 100, 1, " %", "How much of the snow the blade removes.")
        self.toggle(c, "Flashing beacon", "plow_beacon")
        lay.addWidget(c)
        c = Card("Festive edition", "The Christmas edition wears lights and pulls a trailer (or sled) with a decorated tree.")
        self.toggle(c, "Tree trailer", "plow_trailer")
        self.choice(c, "Light colours", "lights_style",
                    [("Classic", "classic"), ("Warm white", "warm"), ("Cool white", "cool")])
        self.slider(c, "Blink speed", "lights_speed", 1, 10, 1, "")
        lay.addWidget(c)
        lay.addStretch(1)

        # Interaction
        lay = self._page("🖱   Interaction", "Interaction", "How snow reacts to windows and the mouse.")
        c = Card("Windows")
        self.toggle(c, "Snow only on the bare desktop", "hide_behind_windows",
                    "Windows hide the snow; a maximized window hides all of it.")
        self.slider(c, "Crumbling when windows move", "crumble", 0, 300, 1, " %",
                    "How easily a snow cap falls off a window you drag.")
        lay.addWidget(c)
        c = Card("Mouse")
        self.toggle(c, "Snow reacts to the mouse", "mouse", "Flakes swirl away and the cursor sweeps piles clean.")
        self.slider(c, "Radius", "mouse_radius", 30, 300, 1, " px")
        self.slider(c, "Force", "mouse_force", 0, 300, 1, " %")
        lay.addWidget(c)
        lay.addStretch(1)

        # System
        lay = self._page("⚙   System", "System", "Appearance and performance.")
        c = Card("Appearance")
        self.choice(c, "Theme", "theme", [("Dark", "dark"), ("Light", "light")])
        lay.addWidget(c)
        c = Card("Language")
        self.choice(c, "Language", "language", [("Auto", "auto"), ("English", "en"), ("Русский", "ru")],
                    "Interface language. Auto follows Windows.")
        lay.addWidget(c)
        c = Card("Performance")
        self.slider(c, "Frame rate limit", "fps", 10, 60, 1, " fps", "Lower = less CPU.")
        self.toggle(c, "Switch off when the desktop is covered", "pause_when_covered",
                    "No drawing and almost no CPU while windows hide everything.")
        lay.addWidget(c)
        c = Card("Startup")
        self.toggle(c, "Start with Windows", "autostart")
        lay.addWidget(c)
        lay.addStretch(1)

    # ── language change
    def _retranslate_static(self):
        self.setWindowTitle(tr("Winter Snow"))
        self.app_title.setText(tr("Winter Snow"))
        self.app_sub.setText(tr("Desktop snowfall"))
        self.saved_lbl.setText(tr("Changes are saved automatically"))
        self.reset_btn.setText(tr("Reset to defaults"))
        self.done_btn.setText(tr("Done"))

    def _rebuild_pages(self):
        """Re-create all pages so every text is shown in the newly selected language."""
        row = max(0, self.nav.currentRow())
        self.nav.blockSignals(True)
        self.nav.clear()
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.nav.blockSignals(False)
        self.controls = {}
        self._retranslate_static()
        self._build_pages(self._on_gust, self._on_plow)
        self.nav.setCurrentRow(row)
        self.stack.setCurrentIndex(row)
        self._refresh_live()

    # ── behaviour
    def _refresh_live(self):
        if not self.isVisible():
            return
        w, active = self.get_wind()
        arrow = "→" if w > 3 else ("←" if w < -3 else "·")
        self.wind_pill.setText(tr("Wind: {arrow} {speed} px/s").format(arrow=arrow, speed=f"{abs(w):.0f}")
                               + (tr("  · gust") if active else ""))
        self.plow_pill.setText(self.get_plow_status())

    def reset(self):
        for key, ctl in self.controls.items():
            if key not in ("autostart", "language"):
                ctl.set_value(getattr(self.defaults, key))

    def apply_theme(self, name):
        CUR.clear()
        CUR.update(THEMES.get(name, THEMES["dark"]))
        self.setStyleSheet(qss(CUR))
        for w in self.findChildren(QWidget):
            if isinstance(w, (Toggle, Swatches)):
                w.update()
        set_dark_titlebar(self, name == "dark")

    def showEvent(self, e):
        super().showEvent(e)
        set_dark_titlebar(self, self.cfg.theme == "dark")
        QTimer.singleShot(0, self._refresh_live)
