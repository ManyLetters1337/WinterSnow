# -*- coding: utf-8 -*-
"""
WinterSnow — falling snow on the Windows 10 desktop (tray application).

* Snow is visible ONLY where the bare desktop is visible. Windows hide it; when the desktop is
  completely covered (e.g. a maximized window) the overlay is switched off and uses ~0 CPU.
* Snow settles on window tops and the taskbar, forming uneven drifts of varying thickness.
* A snow cap travels with its window; moved fast, it crumbles down in clumps (inertia).
* A snowplow (with a festive Christmas edition pulling a tree trailer) drives along the taskbar
  from time to time and clears the accumulated snow.
* Wind: constant wind + optional random gusts (random time, direction, strength, duration).
* Flakes come in natural shapes: soft dots, fluffy clumps, six-armed crystals, blurry bokeh.
* The mouse pushes flakes away and sweeps snow off piles.

Dependencies: pip install PySide6-Essentials numpy      Run: pythonw snow.py
Build .exe:   build.bat
"""
import os
import sys
import json
import math
import time
import tempfile
from dataclasses import dataclass, asdict, fields
from pathlib import Path

import numpy as np

import vehicle
import i18n
from i18n import tr

IS_WIN = sys.platform == "win32"

# ───────────────────────────── constants ─────────────────────────────
COL = 4                  # width of one pile column, px
CHUNK = 6.0              # mass of a crumbled clump, px²
SLOPE = 2.0              # max height difference of neighbouring columns (angle of repose)
BASE_FALL = 60.0         # base fall speed, px/s
MAX_FLAKES = 9000
MAX_DEBRIS = 8000
MAXD = 14                # biggest sprite diameter, px
NVAR = 6                 # sprite variants per size
YOUNG = 0.8              # s: freshly crumbled snow is still drawn in front of its window
MOUSE_PUSH = 520.0
MOUSE_FOLLOW = 4.0
ENUM_INTERVAL = 0.25     # s between full window-list refreshes


# ───────────────────────────── settings ─────────────────────────────
@dataclass
class Settings:
    # snowfall
    intensity: int = 60          # 0..100 %
    density: int = 3000          # flakes on a 1080p screen at 100 %
    fall_speed: int = 100        # %
    sway: int = 100              # % flutter
    # flakes
    min_size: float = 1.5        # px
    max_size: float = 4.5
    flake_style: str = "natural"  # natural | dots | crystals
    opacity: int = 100           # %
    tint: int = 0                # % bluish tint
    # wind
    wind: int = 0                # -100..100 constant wind
    gusts: bool = True           # random wind events
    gust_strength: int = 60      # % max strength of a gust
    gust_int_min: int = 8        # s between gusts
    gust_int_max: int = 40
    gust_dur_min: int = 3        # s gust duration
    gust_dur_max: int = 10
    # accumulation
    max_h: int = 25              # px (0 = no accumulation)
    pile_speed: int = 70         # %
    pile_rough: int = 70         # % unevenness of the drifts
    melt: int = 10               # % melting speed
    windows: bool = True         # snow settles on window tops
    floor_pile: bool = True      # snow settles on the taskbar
    # interaction
    hide_behind_windows: bool = True
    mouse: bool = True
    mouse_radius: int = 90
    mouse_force: int = 100       # %
    crumble: int = 100           # % how easily piles crumble off moved windows
    # snowplow
    plow: bool = True
    plow_mode: str = "auto"        # auto (festive in Dec/early Jan) | regular | festive | random
    plow_int_min: int = 90         # s between runs
    plow_int_max: int = 240
    plow_min_pile: int = 3         # px: only drive out when the taskbar pile is at least this high
    plow_speed: int = 160          # px/s
    plow_scale: int = 50           # % size
    plow_design: str = "random"    # random | truck | crawler | sleigh | blower | tractor
    plow_color: str = "auto"       # auto = each design's own colour
    plow_dir: str = "random"       # random | ltr | rtl
    plow_clear: int = 95           # % of the snow the blade removes
    plow_beacon: bool = True
    plow_trailer: bool = True      # festive edition: trailer with a Christmas tree
    lights_style: str = "classic"  # classic | warm | cool
    lights_speed: int = 5
    # performance / system
    fps: int = 30
    pause_when_covered: bool = True
    autostart: bool = False
    theme: str = "dark"
    language: str = "auto"         # auto (system) | en | ru
    version: int = 2               # settings schema (v2 introduced new defaults)


LIMITS = dict(intensity=(0, 100), density=(500, 6000), fall_speed=(20, 300), sway=(0, 300),
              min_size=(0.5, 10.0), max_size=(0.5, 10.0), opacity=(10, 100), tint=(0, 100),
              wind=(-100, 100), gust_strength=(5, 100), gust_int_min=(2, 300), gust_int_max=(2, 300),
              gust_dur_min=(1, 60), gust_dur_max=(1, 60), max_h=(0, 60), pile_speed=(10, 400),
              pile_rough=(0, 100), melt=(0, 100), mouse_radius=(30, 300), mouse_force=(0, 300),
              crumble=(0, 300), fps=(10, 60),
              plow_int_min=(10, 3600), plow_int_max=(10, 3600), plow_min_pile=(1, 30),
              plow_speed=(40, 600), plow_scale=(50, 250), plow_clear=(30, 100), lights_speed=(1, 10))
PAIRS = [("min_size", "max_size"), ("gust_int_min", "gust_int_max"), ("gust_dur_min", "gust_dur_max"),
         ("plow_int_min", "plow_int_max")]
STYLES = ("natural", "dots", "crystals")
ENUMS = dict(flake_style=STYLES, plow_mode=("auto", "regular", "festive", "random"),
             plow_color=("auto",) + tuple(vehicle.COLORS), plow_design=("random",) + tuple(vehicle.DESIGNS),
             plow_dir=("random", "ltr", "rtl"),
             lights_style=tuple(vehicle.PALETTES), theme=("dark", "light"),
             language=("auto", "en", "ru"))

CFG_PATH = Path(os.environ.get("APPDATA", str(Path.home()))) / "WinterSnow" / "settings.json"


def sanitize(cfg: Settings) -> Settings:
    for k, (lo, hi) in LIMITS.items():
        v = getattr(cfg, k)
        setattr(cfg, k, type(Settings.__dataclass_fields__[k].default)(min(hi, max(lo, v))))
    for lo, hi in PAIRS:
        if getattr(cfg, hi) < getattr(cfg, lo):
            setattr(cfg, hi, getattr(cfg, lo))
    for k, allowed in ENUMS.items():
        if getattr(cfg, k) not in allowed:
            setattr(cfg, k, Settings.__dataclass_fields__[k].default)
    return cfg


def load_settings() -> Settings:
    try:
        data = json.loads(CFG_PATH.read_text(encoding="utf-8"))
        if data.get("version", 1) < 2:        # schema v2: new default look -> drop the old saved values
            for k in ("intensity", "tint", "max_h", "pile_speed", "melt", "plow_scale", "plow_color"):
                data.pop(k, None)
            data["version"] = 2
        names = {f.name for f in fields(Settings)}
        return sanitize(Settings(**{k: v for k, v in data.items() if k in names}))
    except Exception:
        return Settings()


def save_settings(cfg: Settings):
    try:
        CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CFG_PATH.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
    except Exception:
        pass


# ───────────────────────────── Win32 ─────────────────────────────
if IS_WIN:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    dwm = ctypes.windll.dwmapi
    kernel32 = ctypes.windll.kernel32
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsZoomed.argtypes = [wintypes.HWND]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = ctypes.c_long
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.SetWindowPos.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT]
    dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]

    SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                    "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow"}

    def get_rect(hwnd):
        """Real window bounds (without Win10's invisible shadow borders)."""
        rc = wintypes.RECT()
        if dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rc), ctypes.sizeof(rc)) != 0:
            if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
                return None
        return rc.left, rc.top, rc.right, rc.bottom

    def enum_windows(own_hwnd):
        """Visible top-level windows, top of Z-order first: [(hwnd, maximized)]."""
        out = []
        cls = ctypes.create_unicode_buffer(128)
        cloaked = wintypes.DWORD()

        def cb(hwnd, _lp):
            if hwnd == own_hwnd or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            ex = user32.GetWindowLongW(hwnd, -20) & 0xFFFFFFFF
            if (ex & 0x80) and not (ex & 0x40000):          # TOOLWINDOW without APPWINDOW
                return True
            if (ex & 0x20) and (ex & 0x80000):              # click-through overlays
                return True
            if user32.GetWindowTextLengthW(hwnd) == 0:
                return True
            cloaked.value = 0
            dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
            if cloaked.value:                                # hidden UWP / other virtual desktops
                return True
            user32.GetClassNameW(hwnd, cls, 128)
            if cls.value in SKIP_CLASSES:
                return True
            r = get_rect(hwnd)
            if not r or r[2] - r[0] < 120 or r[3] - r[1] < 50:
                return True
            out.append((int(hwnd), bool(user32.IsZoomed(hwnd))))
            return True

        user32.EnumWindows(WNDENUMPROC(cb), 0)
        return out

    def cursor_pos():
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y

    def keep_topmost(hwnd):
        user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)

    def lower_priority():
        """Run below normal priority so the snow never competes with your real work."""
        try:
            kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x00004000)
        except Exception:
            pass

    def set_autostart(enabled: bool):
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        try:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    exe = sys.executable
                    if exe.lower().endswith("python.exe"):
                        exe = exe[:-10] + "pythonw.exe"
                    cmd = f'"{exe}" "{os.path.abspath(__file__)}"'
                winreg.SetValueEx(key, "WinterSnow", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, "WinterSnow")
                except FileNotFoundError:
                    pass
        finally:
            winreg.CloseKey(key)
else:
    def get_rect(hwnd): return None
    def enum_windows(own): return []
    def cursor_pos(): return (0, 0)
    def keep_topmost(hwnd): pass
    def lower_priority(): pass
    def set_autostart(enabled): pass


# ───────────────────────────── helpers ─────────────────────────────
def subtract(intervals, a, b):
    """Remove segment [a, b) from a list of intervals."""
    out = []
    for l, r in intervals:
        if b <= l or a >= r:
            out.append((l, r))
        else:
            if a > l:
                out.append((l, a))
            if b < r:
                out.append((b, r))
    return out


def vnoise(seed, n, scale):
    """Smooth 1-D value noise in [0,1]. Prefix-stable: the first samples do not depend on n."""
    pts = np.random.default_rng(seed).random(int(n // scale) + 3).astype(np.float32)
    xs = np.arange(n, dtype=np.float32) / scale
    i = xs.astype(np.int64)
    f = xs - i
    f = f * f * (3 - 2 * f)
    return pts[i] * (1 - f) + pts[i + 1] * f


def tint_mult(tint):
    t = tint / 100.0
    return 1.0 - 0.14 * t, 1.0 - 0.06 * t, 1.0       # R, G, B multipliers (bluish white)


class Env:
    """Per-frame data shared with the particles."""
    pass


# ───────────────────────────── snowflake sprites ─────────────────────────────
def _seg(X, Y, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    t = np.clip(((X - x0) * dx + (Y - y0) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
    return np.hypot(X - (x0 + t * dx), Y - (y0 + t * dy))


def _blur3(a):
    k = (0.25, 0.5, 0.25)
    p = np.pad(a, 1, mode="edge")
    a = p[1:-1, :-2] * k[0] + p[1:-1, 1:-1] * k[1] + p[1:-1, 2:] * k[2]      # horizontal
    p = np.pad(a, 1, mode="edge")
    return p[:-2, 1:-1] * k[0] + p[1:-1, 1:-1] * k[1] + p[2:, 1:-1] * k[2]   # vertical


def make_sprite(D, kind, rng):
    """Alpha map (uint8, (D+2)²) of one snowflake, anti-aliased by 6x supersampling."""
    K, SS = D + 2, 6
    N = K * SS
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    jx, jy = rng.uniform(-0.3, 0.3, 2)                      # sub-pixel jitter
    X = (xx + 0.5) / SS - K / 2 - jx
    Y = (yy + 0.5) / SS - K / 2 - jy
    R = D / 2.0
    r = np.hypot(X, Y)
    norm = True
    if kind == "dot":                                        # soft round speck
        a = np.clip((R + 0.4 - r) / (R * 0.6 + 0.5), 0, 1)
    elif kind == "fluff":                                    # irregular fluffy clump
        a = np.zeros_like(r)
        for _ in range(int(rng.integers(3, 6))):
            cx, cy = rng.normal(0, 0.22 * R, 2)
            rho = R * rng.uniform(0.45, 0.75)
            d = np.hypot(X - cx, Y - cy)
            a = np.maximum(a, np.clip((rho + 0.3 - d) / (0.7 * rho + 0.3), 0, 1))
    elif kind in ("star", "crystal"):                        # six-armed crystal
        th0 = rng.uniform(0, math.pi / 3)
        L = R * rng.uniform(0.92, 1.0)
        hw = (0.2 + 0.012 * D) if kind == "crystal" else 0.3
        d = np.full_like(r, 9.0)
        for j in range(6):
            ph = th0 + j * math.pi / 3
            ux, uy = math.cos(ph), math.sin(ph)
            d = np.minimum(d, _seg(X, Y, 0, 0, ux * L, uy * L))
            if kind == "crystal" and D >= 6:
                for s_ in ((0.5,) if D < 9 else (0.36, 0.66)):
                    px, py = ux * L * s_, uy * L * s_
                    b = L * (1 - s_) * rng.uniform(0.55, 0.8)
                    for sg in (-1, 1):
                        ba = ph + sg * math.pi / 3
                        d = np.minimum(d, _seg(X, Y, px, py, px + math.cos(ba) * b, py + math.sin(ba) * b))
        a = np.clip((hw + 0.2 - d) / 0.4, 0, 1)
        a = np.maximum(a, np.clip((hw * 2.2 + 0.15 - r) / 0.4, 0, 1))
    else:                                                    # "bokeh": out-of-focus near flake
        a = 0.42 * np.clip((R + 0.5 - r) / (R * 0.5 + 0.3), 0, 1)
        norm = False
    a = a.reshape(K, SS, K, SS).mean(axis=(1, 3))
    if kind in ("star", "crystal"):
        a = 0.75 * a + 0.25 * _blur3(a)
    if norm and a.max() > 0:
        a = a / a.max()
    gain = {"dot": 0.95, "fluff": 0.9, "star": 0.9, "crystal": 0.95, "bokeh": 1.0}[kind]
    gain *= (0.62 + 0.38 * min(1.0, D / 4.0)) * rng.uniform(0.9, 1.0)   # small = far = dimmer
    return (np.clip(a * gain, 0, 1) * 255).astype(np.uint8)


def pick_kind(style, D, rng):
    r = rng.random()
    if style == "dots":
        return "dot" if r < 0.8 else "fluff"
    if style == "crystals":
        return "crystal" if D >= 5 else ("star" if D >= 3 else "dot")
    if D <= 2:
        return "dot" if r < 0.75 else "fluff"
    if D <= 4:
        return "dot" if r < 0.35 else ("fluff" if r < 0.85 else "star")
    if D <= 7:
        return "fluff" if r < 0.4 else ("crystal" if r < 0.8 else "star")
    return "crystal" if r < 0.45 else ("fluff" if r < 0.75 else "bokeh")


class Atlas:
    """Library of snowflake sprites: MAXD sizes x NVAR variants for the chosen style."""

    def __init__(self):
        self.style = None
        self.alpha = {}
        self._cache = {}

    def ensure(self, style):
        if style == self.style:
            return
        rng = np.random.default_rng(2024)
        self.alpha = {(D, v): make_sprite(D, pick_kind(style, D, rng), rng)
                      for D in range(1, MAXD + 1) for v in range(NVAR)}
        self.style, self._cache = style, {}

    def table(self, style, W, tint):
        """key (D*NVAR+v) -> (flat offsets, uint32 premultiplied BGRA values) for a buffer of width W."""
        self.ensure(style)
        ck = (W, tint)
        if ck in self._cache:
            return self._cache[ck]
        cr, cg, cb = tint_mult(tint)
        tab = {}
        for (D, v), a in self.alpha.items():
            K = a.shape[0]
            ys, xs = np.nonzero(a > 2)
            al = a[ys, xs].astype(np.float32)
            val = ((al * cb).astype(np.uint32) | ((al * cg).astype(np.uint32) << 8) |
                   ((al * cr).astype(np.uint32) << 16) | (al.astype(np.uint32) << 24))
            tab[D * NVAR + v] = (((ys - K // 2) * W + (xs - K // 2)).astype(np.int64), val)
        self._cache = {ck: tab}
        return tab


ATLAS = Atlas()


def raster(buf32, table, W, H, ox, oy, x, y, size, var):
    """Stamp sprites into the flat uint32 view of the premultiplied BGRA buffer."""
    px = (x - ox).astype(np.int64)
    py = (y - oy).astype(np.int64)
    ok = (px >= MAXD) & (px < W - MAXD) & (py >= MAXD) & (py < H - MAXD)
    if not ok.any():
        return
    px, py = px[ok], py[ok]
    key = np.clip(np.rint(size[ok]), 1, MAXD).astype(np.int64) * NVAR + var[ok]
    base = py * W + px
    order = np.argsort(key, kind="stable")
    cuts = np.flatnonzero(np.diff(key[order])) + 1
    for grp in np.split(order, cuts):
        offs, vals = table[int(key[grp[0]])]
        buf32[base[grp][:, None] + offs[None, :]] = vals[None, :]


def blit_over(buf, spr, x, y):
    """Alpha-composite a premultiplied BGRA sprite onto the snow layer at (x, y)."""
    H, W = buf.shape[:2]
    h, w = spr.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    src = spr[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.uint16)
    reg = buf[y0:y1, x0:x1]
    out = src + reg.astype(np.uint16) * (255 - src[..., 3:4]) // 255
    reg[:] = np.minimum(out, 255).astype(np.uint8)


class Plow:
    """State of the vehicle that is currently driving (it travels across all monitors)."""
    def __init__(self, design, festive, direction, x, y, behind, ahead):
        self.design, self.festive, self.dir = design, festive, direction
        self.x, self.y = x, y                  # x = blade tip, y = ground under it
        self.behind, self.ahead = behind, ahead
        self.dist = 0.0
        self.t = 0.0


# ───────────────────────────── pile on an edge ─────────────────────────────
class Surface:
    """A horizontal edge (window top or the 'floor') where snow accumulates.
    Heights live in window coordinates, so the pile moves with the window. Each surface has its
    own static noise that makes some stretches thick (drifts) and others thin."""
    _counter = 0

    def __init__(self, left, top, width, floor=False):
        Surface._counter += 1
        self.seed = Surface._counter * 977 + 13
        self.left, self.top, self.width = float(left), float(top), int(width)
        self.h = np.zeros(max(2, -(-self.width // COL)), np.float32)
        self.vx = self.vy = 0.0
        self.vis = [(float(left), float(left + width))]   # visible parts of the edge (for landing)
        self.floor = floor
        self.cap = 0.0
        self.rough = 0.7
        self.shape = None       # drift noise per column
        self.fine = None        # fine surface noise per pixel
        self.img = None
        self.img_age = 99
        self.img_key = None
        self.dirty = True

    # --- noise
    def _shape(self, n):
        if self.shape is None or len(self.shape) < n:
            m = n + 64
            a = 0.5 * vnoise(self.seed, m, 60) + 0.3 * vnoise(self.seed + 1, m, 24) + \
                0.2 * vnoise(self.seed + 2, m, 9)
            self.shape = np.clip((a - 0.5) * 2.3 + 0.5, 0, 1).astype(np.float32)
        return self.shape[:n]

    def _fine(self, w):
        if self.fine is None or len(self.fine) < w:
            m = w + 64
            f = 0.5 * vnoise(self.seed + 5, m, 14) + 0.3 * vnoise(self.seed + 6, m, 6) + \
                0.2 * vnoise(self.seed + 7, m, 32)
            self.fine = ((f - 0.5) * 0.7).astype(np.float32)      # roughly -0.3..+0.3
        return self.fine[:w]

    # --- accumulation
    def add_many(self, xs, masses):
        if self.cap <= 0:
            return
        n = len(self.h)
        c = ((xs - self.left) // COL).astype(np.int64)
        ok = (c >= 0) & (c < n)
        if not ok.any():
            return
        c, dh = c[ok], masses[ok] / COL
        np.add.at(self.h, c, dh * 0.5)
        np.add.at(self.h, np.clip(c - 1, 0, n - 1), dh * 0.25)
        np.add.at(self.h, np.clip(c + 1, 0, n - 1), dh * 0.25)

    def relax(self, rough, dt, melt):
        """Melting, slumping of steep slopes, and a per-column capacity that varies along the
        edge — so snow piles into drifts instead of a flat line."""
        h = self.h
        self.rough = rough
        if self.cap <= 0:
            h[:] = 0
            return
        if h.max() < 0.02:
            return
        n = len(h)
        if melt > 0:
            h *= 1.0 - melt * dt
        p = np.zeros(n + 2, np.float32)
        p[1:-1] = h
        for _ in range(2):
            d = p[1:] - p[:-1]
            ex = np.sign(d) * np.maximum(np.abs(d) - SLOPE, 0) * 0.3
            p[:-1] += ex
            p[1:] -= ex
            p[0] = p[-1] = 0          # snow beyond the edge falls off
        h[:] = p[1:-1]
        capa = self.cap * ((1.0 - rough) + rough * self._shape(n))
        ex = np.maximum(h - capa, 0)
        if ex.any():                   # overflow spills sideways into neighbours
            h -= ex
            sh = ex * 0.4
            h[1:] += sh[:-1]
            h[:-1] += sh[1:]
            np.minimum(h, capa * 1.06, out=h)

    # --- crumbling
    def shed(self, f, vx, vy, debris, rng, col0=0, origin=None):
        """Break off fraction f (per column) of the pile and turn it into flying clumps."""
        k = len(f)
        h = self.h[col0:col0 + k]
        lx, ty = origin if origin else (self.left, self.top)
        f = np.clip(f * rng.uniform(0.4, 1.2, k), 0, 1)
        rem = h * f
        cnt = (rem * COL / CHUNK + rng.random(k)).astype(np.int64)
        tot = int(cnt.sum())
        hb = h.copy()
        h -= rem
        self.dirty = True
        if tot == 0:
            return
        cols = np.repeat(np.arange(k), cnt)
        x = lx + (cols + col0 + rng.random(tot)) * COL
        y = ty - rng.random(tot) * hb[cols]
        debris.spawn(x, y, vx + rng.normal(0, 35, tot), vy + rng.normal(-15, 25, tot))

    def update_rect(self, l, t, r, b, dt, debris, rng, crumble):
        w = r - l
        n_new = max(2, -(-w // COL))
        n_old = len(self.h)
        if n_new < n_old:
            self.h = self.h[:n_new].copy()
        elif n_new > n_old:
            self.h = np.concatenate([self.h, np.zeros(n_new - n_old, np.float32)])
        dx, dy = l - self.left, t - self.top
        self.vx = 0.5 * self.vx + 0.5 * dx / dt
        self.vy = 0.5 * self.vy + 0.5 * dy / dt
        speed = math.hypot(self.vx, self.vy)
        dist = math.hypot(dx, dy)
        if crumble > 0 and (speed > 100 or dist > 200) and self.h.max() > 0.1:
            rate = 0.7 * max(speed - 100, 0) / 100 * crumble          # 1/s
            f = 1 - math.exp(-rate * dt)
            if dist > 200:                                  # "teleport": snow stays behind
                f = max(f, 0.8)
            if f > 0.002:
                # clumps are born where the window WAS and keep part of its velocity
                self.shed(np.full(len(self.h), f), self.vx * 0.35, self.vy * 0.35, debris, rng)
        self.left, self.top, self.width = float(l), float(t), int(w)

    def sweep(self, env, debris, rng):
        """The cursor sweeps snow off the pile."""
        if env.mspeed < 200 or self.h.max() < 0.3:
            return
        n, R = len(self.h), env.R
        lo = max(0, int((env.mx - R - self.left) // COL))
        hi = min(n, int((env.mx + R - self.left) // COL) + 1)
        if hi <= lo:
            return
        cx = self.left + (np.arange(lo, hi) + 0.5) * COL
        cy = self.top - self.h[lo:hi] * 0.5
        s = np.clip(1 - np.hypot(cx - env.mx, cy - env.my) / R, 0, 1)
        if s.max() <= 0:
            return
        f = s * min(1.0, env.mspeed / 1500.0) * 0.5 * env.force
        self.shed(f, env.mvx * 0.4, env.mvy * 0.4, debris, rng, col0=lo)

    # --- drawing
    def _build(self, tint):
        h = self.h
        w = self.width
        xs = (np.arange(w) + 0.5) / COL - 0.5
        hp = np.interp(xs, np.arange(len(h)), h)
        # fine bumps: stronger where the snow is thick
        hp = np.maximum(hp * (1.0 + self._fine(w) * (0.4 + 0.8 * self.rough)), 0)
        if hp.max() < 0.2:
            self.img = None
            return
        mh = int(math.ceil(hp.max())) + 1
        r = np.arange(mh, dtype=np.float32)[:, None]
        depth = hp[None, :] - r                      # depth below the snow surface
        alpha = np.clip(depth, 0, 1) * (0.95 * 255)
        shade = 1.0 - 0.12 * np.clip(depth / 12.0, 0, 1)     # deeper snow is slightly bluer/darker
        base = alpha * shade
        cr, cg, cb = tint_mult(tint)
        img = np.empty((mh, w, 4), np.uint8)
        img[..., 0] = (base * cb)[::-1]
        img[..., 1] = (base * cg)[::-1]
        img[..., 2] = (base * cr)[::-1]
        img[..., 3] = alpha[::-1]
        self.img = img

    def draw(self, buf, ox, oy, tint):
        if self.h.max() < 0.2:
            return
        self.img_age += 1
        key = (self.width, tint)
        if self.dirty or self.img is None or self.img_age >= 6 or key != self.img_key:
            self._build(tint)
            self.img_age, self.img_key, self.dirty = 0, key, False
        img = self.img
        if img is None:
            return
        H, W = buf.shape[:2]
        mh, w = img.shape[:2]
        L = int(round(self.left)) - ox
        c0, c1 = max(0, -L), min(w, W - L)
        y0 = int(round(self.top)) - oy - mh
        r0, r1 = max(0, -y0), min(mh, H - y0)
        if c1 <= c0 or r1 <= r0:
            return
        reg = buf[y0 + r0:y0 + r1, L + c0:L + c1]
        np.maximum(reg, img[r0:r1, c0:c1], out=reg)


# ───────────────────────────── wind events ─────────────────────────────
class WindEvents:
    """Random gusts: random moment, direction, strength and duration."""

    def __init__(self, rng):
        self.rng = rng
        self.sched = None
        self.active = False
        self.t0 = 0.0
        self.dur = 1.0
        self.amp = 0.0
        self.value = 0.0

    def trigger(self, t, cfg):
        r = self.rng
        self.active, self.t0 = True, t
        self.dur = r.uniform(cfg.gust_dur_min, max(cfg.gust_dur_max, cfg.gust_dur_min) + 0.01)
        self.amp = float(r.choice([-1, 1])) * r.uniform(0.3, 1.0) * cfg.gust_strength * 6.0   # px/s

    def update(self, t, cfg):
        r = self.rng
        if not self.active:
            if not cfg.gusts:
                self.sched, self.value = None, 0.0
                return 0.0
            if self.sched is None:
                self.sched = t + r.uniform(cfg.gust_int_min, cfg.gust_int_max + 0.01)
            if t >= self.sched:
                self.trigger(t, cfg)
        if self.active:
            tau = (t - self.t0) / self.dur
            if tau >= 1:
                self.active = False
                self.sched = t + r.uniform(cfg.gust_int_min, cfg.gust_int_max + 0.01)
                self.value = 0.0
                return 0.0
            envl = math.sin(math.pi * tau) ** 0.8               # smooth rise and fall
            turb = 1 + 0.18 * math.sin(t * 2.3) + 0.10 * math.sin(t * 5.1)
            self.value = self.amp * envl * turb
        return self.value


# ───────────────────────────── particles ─────────────────────────────
def push_mouse(x, y, vx, vy, env, dt):
    dx, dy = x - env.mx, y - env.my
    r2 = dx * dx + dy * dy
    idx = np.flatnonzero(r2 < env.R * env.R)
    if idx.size == 0:
        return
    r = np.sqrt(r2[idx]) + 1e-3
    s = (1 - r / env.R) ** 2 * env.force
    vx[idx] += (dx[idx] / r * MOUSE_PUSH + env.mvx * MOUSE_FOLLOW) * s * dt
    vy[idx] += (dy[idx] / r * MOUSE_PUSH + env.mvy * MOUSE_FOLLOW) * s * dt


def collide(x, y, y0, mass, segs):
    """Particles that crossed an edge from above land and add their snow to the pile."""
    landed = np.zeros(x.shape, bool)
    for a, b, yt, surf in segs:
        m = (y0 <= yt) & (y > yt) & (x >= a) & (x < b) & ~landed
        if not m.any():
            continue
        idx = np.flatnonzero(m)
        landed[idx] = True
        surf.add_many(x[idx], mass[idx])
    return landed


class Flakes:
    """Regular snowflakes: fixed pool, respawn at the top."""

    def __init__(self, cap, rng):
        self.rng, self.cap, self.n, self.filled = rng, cap, 0, False
        z = lambda: np.zeros(cap, np.float32)
        self.x, self.y, self.vx, self.vy = z(), z(), z(), z()
        self.sn = z()                       # 0..1 position inside [min_size, max_size]
        self.size = np.ones(cap, np.float32)
        self.var = rng.integers(0, NVAR, cap).astype(np.int8)
        self.freq = rng.uniform(0.6, 1.6, cap).astype(np.float32)
        self.phase = rng.uniform(0, 6.283, cap).astype(np.float32)

    def set_count(self, n, env):
        n = min(n, self.cap)
        if n > self.n:
            k, sl, rng = n - self.n, slice(self.n, n), self.rng
            self.sn[sl] = rng.random(k) ** 1.8          # many small flakes, few big ones
            self.x[sl] = env.ox + rng.random(k) * env.W
            if self.filled:
                self.y[sl] = env.oy - rng.random(k) * env.H * 0.4
            else:
                self.y[sl] = env.oy + rng.random(k) * env.H
            self.vx[sl] = 0
            self.vy[sl] = BASE_FALL
            self.filled = True
        self.n = n

    def step(self, dt, t, env, segs, cfg):
        n = self.n
        if n == 0:
            return
        x, y, vx, vy = self.x[:n], self.y[:n], self.vx[:n], self.vy[:n]
        lo, hi = cfg.min_size, max(cfg.max_size, cfg.min_size)
        sn = self.sn[:n]
        size = lo + (hi - lo) * sn
        self.size[:n] = size
        fq, ph = self.freq[:n], self.phase[:n]
        sw = cfg.sway / 100.0
        fall = BASE_FALL * cfg.fall_speed / 100.0 * (0.65 + 0.9 * sn) * (1 + 0.12 * np.sin(t * fq * 1.7 + ph * 2))
        tvx = env.wind * (0.6 + 0.4 * sn) + \
            (np.sin(t * fq + ph) + 0.5 * np.sin(t * fq * 0.37 + ph * 3)) * sw * (10 + 3 * size)
        k = min(1.0, dt * 1.2)
        vx += (tvx - vx) * k
        vy += (fall - vy) * k
        if cfg.mouse:
            push_mouse(x, y, vx, vy, env, dt)
        y0 = y.copy()
        x += vx * dt
        y += vy * dt
        mass = 0.4 * size * size * (cfg.pile_speed / 100.0)
        landed = collide(x, y, y0, mass, segs)
        x[:] = env.ox + np.mod(x - env.ox, env.W)
        dead = np.flatnonzero(landed | (y > env.bottom))
        if dead.size:
            rng = self.rng
            x[dead] = env.ox + rng.random(dead.size) * env.W
            y[dead] = env.oy - 4 - rng.random(dead.size) * 40
            vx[dead] = env.wind
            vy[dead] = fall[dead]

    def draw(self, sim):
        n = self.n
        if n:
            raster(sim.buf32, sim.table, sim.env.W, sim.env.H, sim.env.ox, sim.env.oy,
                   self.x[:n], self.y[:n], self.size[:n], self.var[:n])


class Debris:
    """Clumps that crumbled off windows / were swept by the mouse. Ballistic motion."""

    def __init__(self, cap, rng):
        self.rng, self.cap = rng, cap
        self.x, self.y, self.vx, self.vy, self.age = (np.zeros(cap, np.float32) for _ in range(5))
        self.size = np.full(cap, 3.0, np.float32)
        self.var = rng.integers(0, NVAR, cap).astype(np.int8)
        self.alive = np.zeros(cap, bool)
        self.ghost = np.zeros(cap, bool)       # thrown by the plow: adds no snow when it lands

    def spawn(self, x, y, vx, vy, ghost=False):
        free = np.flatnonzero(~self.alive)
        n = min(len(x), len(free))
        if n == 0:
            return
        sel = np.arange(n) if n == len(x) else self.rng.choice(len(x), n, replace=False)
        f = free[:n]
        self.x[f], self.y[f], self.vx[f], self.vy[f] = x[sel], y[sel], vx[sel], vy[sel]
        self.size[f] = self.rng.uniform(2.4, 4.2, n)
        self.age[f] = 0
        self.ghost[f] = ghost
        self.alive[f] = True

    def step(self, dt, env, segs, cfg):
        idx = np.flatnonzero(self.alive)
        if idx.size == 0:
            return
        x, y, vx, vy = self.x[idx], self.y[idx], self.vx[idx], self.vy[idx]
        vy += 900 * dt
        vx *= (1 - 0.6 * dt)
        if cfg.mouse:
            push_mouse(x, y, vx, vy, env, dt)
        y0 = y.copy()
        x += vx * dt
        y += vy * dt
        mass = (CHUNK * cfg.pile_speed / 100.0) * (~self.ghost[idx]).astype(np.float32)
        landed = collide(x, y, y0, mass, segs)
        dead = landed | (y > env.bottom + 10) | (x < env.ox - 300) | (x > env.ox + env.W + 300)
        self.x[idx], self.y[idx], self.vx[idx], self.vy[idx] = x, y, vx, vy
        self.age[idx] += dt
        self.alive[idx[dead]] = False

    def draw(self, sim, which="all"):
        m = self.alive
        if which == "young":
            m = m & (self.age < YOUNG) & ~self.ghost
        elif which == "old":
            m = m & ((self.age >= YOUNG) | self.ghost)
        if m.any():
            raster(sim.buf32, sim.table, sim.env.W, sim.env.H, sim.env.ox, sim.env.oy,
                   self.x[m], self.y[m], self.size[m], self.var[m])


# ───────────────────────────── simulation core (no Qt / Win32) ─────────────────────────────
class SnowSim:
    def __init__(self, ox, oy, W, H, floors, cfg: Settings):
        """floors: [(x0, x1, y_floor, y_top)] — one per monitor; y_floor = top of the taskbar."""
        self.cfg = cfg
        self.rng = np.random.default_rng()
        self.buf = np.zeros((H, W, 4), np.uint8)
        self.buf32 = self.buf.view(np.uint32).reshape(-1)
        self.flakes = Flakes(MAX_FLAKES, self.rng)
        self.debris = Debris(MAX_DEBRIS, self.rng)
        self.wind_ev = WindEvents(self.rng)
        self.screens = [(x0, y0, x1, yf) for (x0, x1, yf, y0) in floors]
        self.floors = [Surface(x0, yf, x1 - x0, True) for (x0, x1, yf, y0) in floors]
        self.wsurf = {}
        self.occl = []                 # windows, top of Z-order first
        self.t = 0.0
        self.pm = None
        self.mvx = self.mvy = 0.0
        self.table, self._tkey = None, None
        self.vehicle_renderer = None
        self.plow, self.plow_next, self.plow_force = None, None, False
        e = self.env = Env()
        e.ox, e.oy, e.W, e.H = ox, oy, W, H
        e.bottom = oy + H + 30
        e.mx = e.my = -9999.0
        e.mvx = e.mvy = e.mspeed = 0.0
        e.wind = 0.0
        e.R = float(cfg.mouse_radius)
        e.force = cfg.mouse_force / 100.0
        self.area_scale = min(4.0, max(0.5, W * H / (1920 * 1080)))

    def covered(self, windows):
        """True if the union of ALL windows (whatever their Z-order) hides every monitor's desktop,
        i.e. there is no bare desktop left where snow could be seen."""
        if not self.cfg.hide_behind_windows:
            return False
        cs, tol = 8, 3
        for (x0, y0, x1, y1) in self.screens:
            w, h = x1 - x0, y1 - y0
            if w <= 0 or h <= 0:
                continue
            nx, ny = -(-w // cs), -(-h // cs)
            mask = np.zeros((ny, nx), bool)
            for wid, l, t, r, b, zoomed in windows:
                cx0 = 0 if l - tol <= x0 else -(-(l - tol - x0) // cs)
                cx1 = nx if r + tol >= x1 else (r + tol - x0) // cs
                cy0 = 0 if t - tol <= y0 else -(-(t - tol - y0) // cs)
                cy1 = ny if b + tol >= y1 else (b + tol - y0) // cs
                if cx1 > cx0 and cy1 > cy0:
                    mask[cy0:cy1, cx0:cx1] = True
            if not mask.all():
                return False
        return True

    # ── snowplow ──
    def trigger_plow(self):
        self.plow_force, self.plow_next = True, self.t

    def plow_status(self):
        if self.plow is not None:
            return tr("Driving now")
        if not self.cfg.plow:
            return tr("Switched off")
        if self.plow_next is None:
            return tr("Scheduled")
        r = self.plow_next - self.t
        return tr("Next run in %d:%02d") % (r // 60, r % 60) if r > 0 else tr("Waiting for snow…")

    def _floor_visible_len(self, f, windows):
        y = f.top - 1
        ints = [(f.left, f.left + f.width)]
        for wid, l, t, r, b, z in windows:
            if t <= y < b:
                ints = subtract(ints, l, r)
                if not ints:
                    return 0.0
        return sum(b - a for a, b in ints)

    def _ground_y(self, x):
        """Height of the taskbar edge under x (the lowest monitor edge there; nearest one in gaps)."""
        best = None
        for f in self.floors:
            if f.left <= x < f.left + f.width and (best is None or f.top > best.top):
                best = f
        if best is None:
            best = min(self.floors, key=lambda f: min(abs(x - f.left), abs(x - f.left - f.width)))
        return best.top

    def _plow_start(self):
        cfg, rng = self.cfg, self.rng
        mode = cfg.plow_mode
        if mode == "festive":
            fest = True
        elif mode == "regular":
            fest = False
        elif mode == "random":
            fest = bool(rng.random() < 0.5)
        else:                                            # auto: festive from December to Jan 10
            m, d = time.localtime()[1:3]
            fest = m == 12 or (m == 1 and d <= 10)
        design = cfg.plow_design
        if design not in vehicle.DESIGNS:
            design = list(vehicle.DESIGNS)[int(rng.integers(len(vehicle.DESIGNS)))]
        direction = {"ltr": 1, "rtl": -1}.get(cfg.plow_dir) or (1 if rng.random() < 0.5 else -1)
        behind, ahead = vehicle.extents(design, fest and cfg.plow_trailer, cfg.plow_scale / 100.0)
        left = min(f.left for f in self.floors)
        right = max(f.left + f.width for f in self.floors)
        x = left - ahead if direction > 0 else right + ahead     # starts fully off-screen
        self.plow = Plow(design, fest, direction, x, self._ground_y(x), behind, ahead)
        self.plow_force = False

    def _plow_step(self, dt, windows):
        cfg, rng = self.cfg, self.rng
        p = self.plow
        if p is None:
            if not cfg.plow or not self.floors:
                self.plow_next = None
                return
            if self.plow_next is None:
                self.plow_next = self.t + rng.uniform(cfg.plow_int_min, cfg.plow_int_max + 0.01)
            if self.t < self.plow_next:
                return
            ok = self.plow_force
            for f in self.floors:                        # drive out if any monitor has snow worth clearing
                if f.cap > 0 and float(np.percentile(f.h, 80)) >= cfg.plow_min_pile \
                        and self._floor_visible_len(f, windows) >= 200:
                    ok = True
                    break
            if ok:
                self._plow_start()
            else:
                self.plow_next = self.t + 5.0            # nothing to clear / not visible: look again soon
            return
        if not cfg.plow:
            self.plow = None
            return
        prev = p.x
        step = cfg.plow_speed * dt
        p.x += p.dir * step
        p.dist += step
        p.t += dt
        target = self._ground_y(p.x)                     # climb or drop between monitors on a gentle ramp
        p.y += max(-step * 0.9, min(step * 0.9, target - p.y))
        lo, hi = sorted((prev, p.x))
        for f in self.floors:                            # the blade sweeps every monitor it passes
            if f.cap <= 0 or f.h.max() <= 0.05 or hi < f.left or lo > f.left + f.width:
                continue
            c0 = max(0, int((lo - f.left) // COL) - 1)
            c1 = min(len(f.h), int((hi - f.left) // COL) + 2)
            if c1 <= c0:
                continue
            seg = f.h[c0:c1].copy()
            rem = seg * (cfg.plow_clear / 100.0)
            tot = float(rem.sum())
            if tot <= 0.05:
                continue
            f.h[c0:c1] = seg - rem
            f.dirty = True
            n = min(70, int(tot * COL / CHUNK * 0.7 + rng.random()))
            if n > 0:
                xs = p.x + p.dir * rng.uniform(0, 6, n)
                ys = f.top - rng.random(n) * float(seg.max())
                vx = p.dir * (cfg.plow_speed * 0.4 + rng.uniform(20, 170, n))
                vy = -rng.uniform(70, 270, n)
                self.debris.spawn(xs, ys, vx, vy, ghost=True)
        left = min(f.left for f in self.floors)
        right = max(f.left + f.width for f in self.floors)
        done = (p.x - p.behind > right) if p.dir > 0 else (p.x + p.behind < left)
        if done:
            self.plow = None
            self.plow_next = self.t + rng.uniform(cfg.plow_int_min, cfg.plow_int_max + 0.01)

    def trigger_gust(self):
        self.wind_ev.trigger(self.t, self.cfg)

    def step(self, dt, windows, cursor):
        """windows: [(id, l, t, r, b, maximized)] top of Z-order first; cursor: (x, y) px."""
        cfg, env, rng = self.cfg, self.env, self.rng
        self.t += dt
        self.occl = windows
        env.R = float(cfg.mouse_radius)
        env.force = cfg.mouse_force / 100.0
        if self.pm is None:
            self.pm = cursor
        self.mvx = 0.5 * self.mvx + 0.5 * float(np.clip((cursor[0] - self.pm[0]) / dt, -3000, 3000))
        self.mvy = 0.5 * self.mvy + 0.5 * float(np.clip((cursor[1] - self.pm[1]) / dt, -3000, 3000))
        self.pm = cursor
        env.mx, env.my, env.mvx, env.mvy = cursor[0], cursor[1], self.mvx, self.mvy
        env.mspeed = math.hypot(self.mvx, self.mvy)
        ambient = (12 * math.sin(self.t * 0.35) + 6 * math.sin(self.t * 0.93)) * (cfg.sway / 100.0)
        env.wind = cfg.wind * 1.2 + ambient + self.wind_ev.update(self.t, cfg)

        alive = set()
        if cfg.windows:
            for wid, l, t, r, b, zoomed in windows:
                if zoomed:
                    continue
                alive.add(wid)
                s = self.wsurf.get(wid)
                if s is None:
                    s = self.wsurf[wid] = Surface(l, t, r - l)
                s.update_rect(l, t, r, b, dt, self.debris, rng, cfg.crumble / 100.0)
        for wid in [w for w in self.wsurf if w not in alive]:   # window vanished: its snow crumbles
            s = self.wsurf.pop(wid)
            s.shed(np.ones(len(s.h)), 0.0, 0.0, self.debris, rng)

        # A window top edge collects snow only where the bare desktop is visible right above it:
        # not hidden by a window in front of the edge, and (when snow is desktop-only) not lying
        # over any other window either — whatever the Z-order.
        segs = []
        hide = cfg.hide_behind_windows
        for i, (wid, l, t, r, b, zoomed) in enumerate(windows):
            s = self.wsurf.get(wid)
            if s is None:
                continue
            s.vis = []
            if not (env.oy + 4 < t < env.oy + env.H - 4):
                continue
            ints = [(l, r)]
            for j, (jid, jl, jt, jr, jb, jz) in enumerate(windows):
                if j == i:
                    continue
                if (j < i and jt <= t < jb) or (hide and jt <= t - 1 < jb):
                    ints = subtract(ints, jl, jr)
                    if not ints:
                        break
            s.vis = [(a, c) for a, c in ints if c - a >= 6]
            segs += [(a, c, t, s) for a, c in s.vis]
        for f in self.floors:
            segs.append((f.left, f.left + f.width, f.top, f))

        rough, melt = cfg.pile_rough / 100.0, cfg.melt / 100.0 * 0.035
        for s in list(self.wsurf.values()) + self.floors:
            if s.floor:
                s.cap = float(cfg.max_h) * 1.6 if cfg.floor_pile else 0.0
            else:
                s.cap = float(cfg.max_h)
            s.relax(rough, dt, melt)
            if cfg.mouse:
                s.sweep(env, self.debris, rng)

        self._plow_step(dt, windows)

        n = int(cfg.intensity / 100 * cfg.density * self.area_scale)
        self.flakes.set_count(n, env)
        self.flakes.step(dt, self.t, env, segs, cfg)
        self.debris.step(dt, env, segs, cfg)

    def shake(self):
        """Shake snow off windows (it crumbles down); the floor is cleared."""
        for s in self.wsurf.values():
            s.shed(np.ones(len(s.h)), 0.0, 0.0, self.debris, self.rng)
        for f in self.floors:
            f.h[:] = 0
            f.dirty = True

    def render(self):
        """Everything is drawn bottom → top of the Z-order and each window erases what lies below
        it, so snow is visible only on the bare desktop, while the pile on a window's top edge
        (drawn after that window) stays visible."""
        cfg, buf, e = self.cfg, self.buf, self.env
        key = (cfg.flake_style, cfg.tint)
        if key != self._tkey:
            self.table, self._tkey = ATLAS.table(cfg.flake_style, e.W, cfg.tint), key
        hide = cfg.hide_behind_windows
        buf.fill(0)
        self.flakes.draw(self)
        self.debris.draw(self, "old" if hide else "all")
        for f in self.floors:
            f.draw(buf, e.ox, e.oy, cfg.tint)
        for sf in self.wsurf.values():
            sf.draw(buf, e.ox, e.oy, cfg.tint)
        p = self.plow
        if p is not None and self.vehicle_renderer is not None:
            arr, fcol, grow = self.vehicle_renderer(p, cfg)
            blit_over(buf, arr, int(round(p.x)) - fcol - e.ox, int(round(p.y)) - grow - e.oy)
        if hide:
            done = []                                   # snow lives on the bare desktop only
            for wid, l, t, r, b, zoomed in self.occl:
                x0, x1 = max(0, l - e.ox), min(e.W, r - e.ox)
                y0, y1 = max(0, t - e.oy), min(e.H, b - e.oy)
                if x1 <= x0 or y1 <= y0:
                    continue
                if any(a <= x0 and c >= x1 and d <= y0 and f >= y1 for a, c, d, f in done):
                    continue                            # already erased by a bigger window
                buf[y0:y1, x0:x1] = 0
                done.append((x0, x1, y0, y1))
            self.debris.draw(self, "young")


# ───────────────────────────── Qt: overlay + tray ─────────────────────────────
def run_gui():
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "0")   # physical pixels, same as Win32
    from PySide6.QtCore import Qt, QTimer, QLockFile
    from PySide6.QtGui import QPainter, QImage, QAction, QIcon
    from PySide6.QtWidgets import QApplication, QWidget, QSystemTrayIcon, QMenu
    from vehicle import VehicleRenderer
    import ui

    class Overlay(QWidget):
        def __init__(self, cfg):
            super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool |
                             Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setAttribute(Qt.WA_ShowWithoutActivating)
            self.cfg, self.paused, self.idle = cfg, False, False
            self.renderer = VehicleRenderer()
            self.sim, self.order, self.last_enum, self.last_top = None, [], 0.0, 0.0
            self.hwnd = 0
            self.rebuild()
            self.show()
            self.hwnd = int(self.winId())
            self.last = time.perf_counter()
            self.timer = QTimer(self)
            self.timer.setTimerType(Qt.PreciseTimer)
            self.timer.timeout.connect(self.tick)
            self.timer.start(1000 // cfg.fps)
            app = QApplication.instance()
            app.screenAdded.connect(lambda *_: self.rebuild())
            app.screenRemoved.connect(lambda *_: self.rebuild())
            app.primaryScreenChanged.connect(lambda *_: self.rebuild())

        def frame_interval(self):
            return max(1, 1000 // self.cfg.fps)

        def apply_settings(self):
            if not self.idle and not self.paused:
                self.timer.setInterval(self.frame_interval())

        def rebuild(self):
            screens = QApplication.screens()
            u = screens[0].geometry()
            for s in screens[1:]:
                u = u.united(s.geometry())
            floors = []
            for s in screens:
                g, a = s.geometry(), s.availableGeometry()
                y = a.bottom() + 1 if a.bottom() < g.bottom() else g.bottom() + 1   # top of the taskbar
                floors.append((g.left(), g.right() + 1, y, g.top()))
            self.setGeometry(u.x(), u.y(), u.width(), u.height() - 1)
            self.sim = SnowSim(u.x(), u.y(), u.width(), u.height(), floors, self.cfg)
            self.sim.vehicle_renderer = self.renderer

        def tick(self):
            if self.paused or self.sim is None:
                return
            now = time.perf_counter()
            dt = min(0.05, now - self.last)
            self.last = now
            if now - self.last_enum > ENUM_INTERVAL:
                need = self.cfg.windows or self.cfg.hide_behind_windows
                self.order = enum_windows(self.hwnd) if need else []
                self.last_enum = now
            wins = []
            for hwnd, zoomed in self.order:
                r = get_rect(hwnd)
                if r:
                    wins.append((hwnd, r[0], r[1], r[2], r[3], zoomed))
            # nothing visible → switch the overlay off completely (the snowplow waits too)
            if self.cfg.pause_when_covered and self.sim.covered(wins):
                if not self.idle:
                    self.idle = True
                    self.hide()
                    self.timer.setInterval(250)
                return
            if dt < 0.0005:
                return
            if now - self.last_top > 1.0:
                keep_topmost(self.hwnd)
                self.last_top = now
            self.sim.step(dt, wins, cursor_pos())
            self.sim.render()
            if self.idle:
                self.idle = False
                self.timer.setInterval(self.frame_interval())
            if self.isHidden():
                self.show()
                keep_topmost(self.hwnd)
            self.update()

        def paintEvent(self, _):
            if self.sim is None:
                return
            e = self.sim.env
            img = QImage(self.sim.buf.data, e.W, e.H, e.W * 4, QImage.Format_ARGB32_Premultiplied)
            p = QPainter(self)
            p.setCompositionMode(QPainter.CompositionMode_Source)
            if self.cfg.opacity < 100:
                p.setOpacity(self.cfg.opacity / 100.0)
            p.drawImage(0, 0, img)
            p.end()

        def set_paused(self, paused):
            self.paused = paused
            if paused:
                self.timer.stop()
                self.hide()
            else:
                self.last = time.perf_counter()
                self.idle = False
                self.timer.start(self.frame_interval())
                self.show()

    lower_priority()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    lock = QLockFile(os.path.join(tempfile.gettempdir(), "winter_snow.lock"))
    if not lock.tryLock(100):
        return 0

    cfg = load_settings()
    i18n.set_language(cfg.language)
    overlay = Overlay(cfg)
    icon = QIcon(ui.logo_pixmap(64))
    tray = QSystemTrayIcon(icon, app)
    menu = QMenu()
    act_auto = QAction(menu, checkable=True)
    act_auto.setChecked(cfg.autostart)

    def apply_autostart(v):
        set_autostart(v)
        act_auto.blockSignals(True)
        act_auto.setChecked(v)
        act_auto.blockSignals(False)

    thumbs = {d: overlay.renderer.thumbnail(d, cfg, 132, 66) for d in vehicle.DESIGNS}
    settings_win = ui.SettingsWindow(
        cfg, Settings(), PAIRS, thumbs,
        lambda: {d: i18n.design_label(d, v['label']) for d, v in vehicle.DESIGNS.items()},
        on_change=lambda: (save_settings(cfg), overlay.apply_settings()),
        on_autostart=apply_autostart,
        get_wind=lambda: (overlay.sim.env.wind, overlay.sim.wind_ev.active),
        on_gust=lambda: overlay.sim.trigger_gust(),
        on_plow=lambda: overlay.sim.trigger_plow(),
        get_plow_status=lambda: overlay.sim.plow_status(),
        on_language=lambda: retranslate_tray())
    act_auto.toggled.connect(lambda v: settings_win.controls["autostart"].set_value(bool(v)))

    def show_settings():
        settings_win.show()
        settings_win.raise_()
        settings_win.activateWindow()

    act_settings = QAction(menu)
    act_settings.triggered.connect(show_settings)
    act_pause = QAction(menu, checkable=True)
    act_pause.toggled.connect(overlay.set_paused)
    act_plow = QAction(menu)
    act_plow.triggered.connect(lambda: overlay.sim.trigger_plow())
    act_gust = QAction(menu)
    act_gust.triggered.connect(lambda: overlay.sim.trigger_gust())
    act_shake = QAction(menu)
    act_shake.triggered.connect(lambda: overlay.sim.shake())
    act_quit = QAction(menu)
    act_quit.triggered.connect(app.quit)
    for a in (act_settings, act_pause, act_plow, act_gust, act_shake, act_auto):
        menu.addAction(a)
    menu.addSeparator()
    menu.addAction(act_quit)
    tray.setContextMenu(menu)

    def retranslate_tray():
        for act, text in ((act_settings, "Settings…"), (act_pause, "Pause"), (act_plow, "Send the snowplow"),
                          (act_gust, "Blow a gust of wind"), (act_shake, "Shake snow off"),
                          (act_auto, "Start with Windows"), (act_quit, "Quit")):
            act.setText(tr(text))
        tray.setToolTip(tr("Winter Snow"))

    retranslate_tray()
    tray.activated.connect(lambda r: show_settings() if r in (QSystemTrayIcon.Trigger,
                                                              QSystemTrayIcon.DoubleClick) else None)
    tray.show()
    app.aboutToQuit.connect(lambda: save_settings(cfg))
    return app.exec()


if __name__ == "__main__":
    sys.exit(run_gui())
