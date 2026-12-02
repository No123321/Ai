import math
import random

from PySide6.QtCore import Qt, QTimer, QPointF, QEvent
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QRadialGradient, QPainterPath
)
from PySide6.QtWidgets import QWidget


IDLE = "idle"
LISTENING = "listening"
THINKING = "thinking"
SPEAKING = "speaking"

# How the orb behaves in each state. The values blend smoothly between states.
STATE_PROFILES = {
    IDLE:      {"energy": 0.40, "spin": 1.0, "arcs": 1.5,  "core": 0.8},
    LISTENING: {"energy": 0.80, "spin": 1.7, "arcs": 6.0,  "core": 1.2},
    THINKING:  {"energy": 0.95, "spin": 3.2, "arcs": 12.0, "core": 1.5},
    SPEAKING:  {"energy": 0.85, "spin": 1.5, "arcs": 8.0,  "core": 1.3},
}


# ---------- math helpers ----------

def _rx(a):
    c, s = math.cos(a), math.sin(a)
    return (1, 0, 0,
            0, c, -s,
            0, s, c)


def _ry(a):
    c, s = math.cos(a), math.sin(a)
    return (c, 0, s,
            0, 1, 0,
            -s, 0, c)


def _rz(a):
    c, s = math.cos(a), math.sin(a)
    return (c, -s, 0,
            s, c, 0,
            0, 0, 1)


def _mul(A, B):
    """Multiply two 3x3 rotation matrices stored as flat tuples."""
    return tuple(
        sum(A[r * 3 + k] * B[k * 3 + c] for k in range(3))
        for r in range(3) for c in range(3)
    )


def _apply(M, x, y, z):
    return (M[0] * x + M[1] * y + M[2] * z,
            M[3] * x + M[4] * y + M[5] * z,
            M[6] * x + M[7] * y + M[8] * z)


def _a(value):
    """Clamp a value to a valid 0-255 alpha."""
    return max(0, min(255, int(value)))


def _fibonacci_sphere(n):
    """Spread n points evenly over the unit sphere."""
    points = []
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        y = 1 - (i / (n - 1)) * 2
        r = math.sqrt(1 - y * y)
        theta = golden * i
        points.append((math.cos(theta) * r, y, math.sin(theta) * r))
    return points


def _random_unit():
    x, y, z = random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1)
    length = math.sqrt(x * x + y * y + z * z) or 1.0
    return (x / length, y / length, z / length)


class JarvisOrb(QWidget):
    """JARVIS-style golden orb: wireframe rings, surface nodes, electric arcs,
    sparks and a glowing core. It reacts to the assistant's state:
    idle, listening, thinking, and speaking. It ignores mouse input."""

    GOLD = (255, 186, 56)
    AMBER = (255, 120, 24)
    HOT = (255, 240, 200)
    WHITE = (255, 250, 235)

    RING_COUNT = 10
    LINE_SEGMENTS = 96
    NODE_COUNT = 260
    MOTE_COUNT = 90

    def __init__(self, parent=None, fps=60):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        # Follow the parent's size so the orb always fills it
        self._host = parent
        if parent is not None:
            parent.installEventFilter(self)
            self.setGeometry(parent.rect())

        self._fps = fps
        self._t = 0.0
        self._state = IDLE
        self._speak_token = 0
        self._level = 0.0                       # real mic/voice level, 0..1
        self._current = dict(STATE_PROFILES[IDLE])

        self._arcs = []
        self._sparks = []

        rng = random.Random(7)

        # Unit circle used as the base shape of every ring
        self._circle = [
            (math.cos(2 * math.pi * k / self.LINE_SEGMENTS),
             math.sin(2 * math.pi * k / self.LINE_SEGMENTS),
             0.0)
            for k in range(self.LINE_SEGMENTS + 1)
        ]

        # Rings: outer shell rings and smaller inner swirl rings
        self._rings = []
        for i in range(self.RING_COUNT):
            inner = i >= self.RING_COUNT - 4
            radius = rng.uniform(0.50, 0.78) if inner else rng.uniform(0.94, 1.00)
            base = tuple(rng.uniform(0, math.pi) for _ in range(3))
            spin = tuple(rng.uniform(-0.7, 0.7) for _ in range(3))
            phase = rng.uniform(0, 2 * math.pi)
            self._rings.append((radius, base, spin, phase, inner))

        # Glowing nodes on the sphere surface
        self._nodes = [
            (vec, rng.uniform(0, 2 * math.pi), rng.uniform(0.9, 2.0))
            for vec in _fibonacci_sphere(self.NODE_COUNT)
        ]

        # Floating motes orbiting outside the sphere
        self._motes = [
            (rng.uniform(0, 2 * math.pi),
             rng.uniform(0.3, math.pi - 0.3),
             rng.uniform(1.15, 1.60),
             rng.uniform(-0.25, 0.25),
             rng.uniform(0.8, 1.8))
            for _ in range(self.MOTE_COUNT)
        ]

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(int(1000 / fps))

    # ---------- public API ----------

    def set_state(self, state):
        """state: 'idle', 'listening', 'thinking' or 'speaking'."""
        if state in STATE_PROFILES:
            self._state = state

    def speak_for(self, milliseconds):
        """Show the speaking animation for a set time, then return to idle."""
        self._state = SPEAKING
        self._speak_token += 1
        token = self._speak_token
        QTimer.singleShot(int(milliseconds), lambda: self._finish_speaking(token))

    def set_level(self, value):
        """Feed a real audio level (0..1) to make the orb react to your voice."""
        self._level = max(0.0, min(1.0, float(value)))

    def _finish_speaking(self, token):
        if token == self._speak_token and self._state == SPEAKING:
            self._state = IDLE

    # ---------- internals ----------

    def eventFilter(self, obj, event):
        if obj is self._host and event.type() == QEvent.Type.Resize:
            self.setGeometry(obj.rect())
        return super().eventFilter(obj, event)

    def _amplitude(self):
        """How strongly the orb should pulse right now."""
        if self._state == SPEAKING:
            t = self._t
            syllables = 0.5 + 0.25 * math.sin(t * 9.1) + 0.25 * math.sin(t * 15.7 + 1.2)
            syllables *= 0.5 + 0.5 * math.sin(t * 2.3)
            return max(self._level, syllables * 0.8)
        if self._state in (LISTENING, THINKING):
            breathe = 0.15 + 0.10 * math.sin(self._t * 3.0)
            return max(self._level, breathe)
        return self._level

    def _spawn_arc(self):
        a_vec = self._nodes[random.randrange(len(self._nodes))][0]

        # Pick a nearby node so the arc looks like it jumps across the surface
        candidates = []
        for _ in range(40):
            b_vec = self._nodes[random.randrange(len(self._nodes))][0]
            d = a_vec[0] * b_vec[0] + a_vec[1] * b_vec[1] + a_vec[2] * b_vec[2]
            if 0.72 < d < 0.97:
                candidates.append(b_vec)
        if not candidates:
            return

        b_vec = random.choice(candidates)
        born = self._t
        self._arcs.append({
            "a": a_vec,
            "b": b_vec,
            "born": born,
            "life": random.uniform(0.12, 0.35),
        })

        for _ in range(random.randint(3, 6)):
            self._sparks.append({
                "origin": a_vec,
                "dir": _random_unit(),
                "born": born,
                "life": random.uniform(0.3, 0.8),
                "speed": random.uniform(0.3, 0.9),
            })

    def _tick(self):
        self._t += 1.0 / self._fps
        t = self._t

        # Blend current values toward the target state
        target = STATE_PROFILES[self._state]
        for key, value in target.items():
            self._current[key] += (value - self._current[key]) * 0.05

        self._level *= 0.9

        # Spawn electric arcs at a rate set by the state
        amp = self._amplitude()
        rate = self._current["arcs"] + 12.0 * amp
        if len(self._arcs) < 40 and random.random() < rate / self._fps:
            self._spawn_arc()

        # Remove finished arcs and sparks
        self._arcs = [a for a in self._arcs if t - a["born"] < a["life"]]
        self._sparks = [s for s in self._sparks if t - s["born"] < s["life"]]

        self.update()

    def paintEvent(self, event):
        t = self._t
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        R = min(w, h) * 0.34

        amp = self._amplitude()
        energy = min(1.4, self._current["energy"] + 0.4 * amp)
        spin = self._current["spin"]

        # Global orientation: slow yaw, gentle tilt and wobble
        G = _mul(_ry(t * 0.25 * spin), _rx(0.45 + 0.15 * math.sin(t * 0.31)))
        G = _mul(G, _rz(0.10 * math.sin(t * 0.17)))

        def project(x, y, z):
            X, Y, Z = _apply(G, x, y, z)
            return cx + X * R, cy - Y * R, Z

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        # Additive blending makes overlapping lines glow like light
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)

        # 1. Outer halo
        halo_r = R * (1.9 + 0.08 * math.sin(t * 1.3) + 0.15 * amp)
        halo = QRadialGradient(QPointF(cx, cy), halo_r)
        halo.setColorAt(0.0, QColor(*self.GOLD, _a(60 + 60 * energy)))
        halo.setColorAt(0.45, QColor(*self.AMBER, _a(22 + 22 * energy)))
        halo.setColorAt(1.0, QColor(*self.AMBER, 0))
        p.setBrush(QBrush(halo))
        p.drawEllipse(QPointF(cx, cy), halo_r, halo_r)

        # 2. Faint sphere body for volume
        body = QRadialGradient(QPointF(cx, cy), R)
        body.setColorAt(0.0, QColor(*self.AMBER, _a(10)))
        body.setColorAt(0.8, QColor(*self.GOLD, _a(18 + 10 * energy)))
        body.setColorAt(1.0, QColor(*self.GOLD, 0))
        p.setBrush(QBrush(body))
        p.drawEllipse(QPointF(cx, cy), R, R)

        # 3. Pulsing core
        core_r = R * (0.36 + 0.05 * self._current["core"] * math.sin(t * 2.6) + 0.12 * amp)
        core = QRadialGradient(QPointF(cx, cy), core_r)
        core.setColorAt(0.0, QColor(*self.WHITE, 255))
        core.setColorAt(0.3, QColor(*self.HOT, _a(230)))
        core.setColorAt(0.65, QColor(*self.GOLD, _a(90 * energy)))
        core.setColorAt(1.0, QColor(*self.AMBER, 0))
        p.setBrush(QBrush(core))
        p.drawEllipse(QPointF(cx, cy), core_r, core_r)
        p.setBrush(Qt.BrushStyle.NoBrush)

        # 4. Swirling rings
        for i, (radius, base, spin_v, phase, inner) in enumerate(self._rings):
            ax = base[0] + spin_v[0] * t * spin
            ay = base[1] + spin_v[1] * t * spin
            az = base[2] + spin_v[2] * t * spin
            ring_rot = _mul(_rz(az), _mul(_ry(ay), _rx(ax)))
            M = _mul(G, ring_rot)

            pts = []
            for ux, uy, uz in self._circle:
                X, Y, Z = _apply(M, ux * radius, uy * radius, uz * radius)
                pts.append((cx + X * R, cy - Y * R, Z))

            width_base = 1.1 if inner else 1.6

            for k in range(self.LINE_SEGMENTS):
                x1, y1, z1 = pts[k]
                x2, y2, z2 = pts[k + 1]

                depth = (z1 + z2) * 0.5
                front = depth * 0.5 + 0.5           # 0 = back, 1 = front
                # A bright pulse travels around each ring
                pulse = 0.5 + 0.5 * math.sin(k * 0.19 - t * (4 + 2 * energy) + phase)
                a = (0.12 + 0.88 * front) * (0.3 + 0.7 * pulse) * min(1.0, 0.45 + 0.55 * energy)

                if front > 0.85 and pulse > 0.8:
                    color = self.HOT
                elif front > 0.5:
                    color = self.GOLD
                else:
                    color = self.AMBER

                # Soft glow underneath
                glow = QPen(QColor(*self.AMBER, _a(70 * a)))
                glow.setWidthF(width_base * 4.0)
                p.setPen(glow)
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

                # Bright thin line on top
                line = QPen(QColor(*color, _a(255 * a)))
                line.setWidthF(width_base * (0.5 + 0.7 * front))
                p.setPen(line)
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # 5. Surface nodes that twinkle
        p.setPen(Qt.PenStyle.NoPen)
        for vec, phase, size in self._nodes:
            sx, sy, sz = project(*vec)
            front = sz * 0.5 + 0.5
            twinkle = 0.5 + 0.5 * math.sin(t * 2.0 + phase)
            a = (0.1 + 0.9 * front) * (0.3 + 0.7 * twinkle) * min(1.0, 0.5 + 0.5 * energy)
            r = size * (0.6 + 0.9 * front) * (1 + 0.4 * amp * twinkle)
            color = self.HOT if front > 0.9 else self.GOLD
            p.setBrush(QBrush(QColor(*color, _a(255 * a))))
            p.drawEllipse(QPointF(sx, sy), r, r)

        # 6. Motes floating around the sphere
        for theta, phi, rad, speed, size in self._motes:
            ang = theta + t * speed
            x = rad * math.cos(ang) * math.sin(phi)
            y = rad * math.cos(phi)
            z = rad * math.sin(ang) * math.sin(phi)
            sx, sy, sz = project(x, y, z)
            front = sz * 0.5 + 0.5
            p.setBrush(QBrush(QColor(*self.GOLD, _a(40 + 120 * front))))
            p.drawEllipse(QPointF(sx, sy), size, size)

        # 7. Electric arcs jumping across the surface
        p.setBrush(Qt.BrushStyle.NoBrush)
        for arc in self._arcs:
            age = (t - arc["born"]) / arc["life"]
            if age >= 1:
                continue
            fade = 1 - age

            ax_, ay_, az_ = project(*arc["a"])
            bx_, by_, bz_ = project(*arc["b"])
            front = ((az_ + bz_) * 0.5) * 0.5 + 0.5
            fade *= 0.35 + 0.65 * front

            path = QPainterPath()
            path.moveTo(ax_, ay_)
            steps = 9
            for k in range(1, steps):
                f = k / steps
                jx = random.uniform(-1, 1) * R * 0.035 * (0.5 + energy)
                jy = random.uniform(-1, 1) * R * 0.035 * (0.5 + energy)
                path.lineTo(ax_ + (bx_ - ax_) * f + jx, ay_ + (by_ - ay_) * f + jy)
            path.lineTo(bx_, by_)

            glow_pen = QPen(QColor(*self.AMBER, _a(110 * fade)))
            glow_pen.setWidthF(6.0)
            core_pen = QPen(QColor(*self.WHITE, _a(255 * fade)))
            core_pen.setWidthF(1.5)

            p.setPen(glow_pen)
            p.drawPath(path)
            p.setPen(core_pen)
            p.drawPath(path)

        # 8. Sparks flying outward from arc points
        p.setPen(Qt.PenStyle.NoPen)
        for sp in self._sparks:
            age = t - sp["born"]
            f = age / sp["life"]
            if f >= 1:
                continue
            ox, oy, oz = sp["origin"]
            dx, dy, dz = sp["dir"]
            k = age * sp["speed"]
            sx, sy, _ = project(
                ox * (1 + k) + dx * age * 0.3,
                oy * (1 + k) + dy * age * 0.3,
                oz * (1 + k) + dz * age * 0.3,
            )
            r = 1.8 * (1 - f) + 0.4
            p.setBrush(QBrush(QColor(*self.HOT, _a(255 * (1 - f)))))
            p.drawEllipse(QPointF(sx, sy), r, r)

        p.end()