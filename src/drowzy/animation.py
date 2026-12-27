"""Actuación de Drowzy (cuerpo, manos, micrófono, rostro) y del público.

Las poses se calculan en el espacio del personaje (mira a -Y) y se escriben como
claves editables a doce poses por segundo. La boca solo existe si se activa
"boca" en config/project_config.json.
"""
import bisect
import math

import bpy
from mathutils import Matrix, Vector

from . import util as U
from .character import VISEMES
from .rig import FINGERS, axis_local, bone_table, rest_to_local, rot_to_local, side

V = Vector


class Context:
    """Tiempo de la canción, pulso, energía vocal y visemas."""

    def __init__(self, timing, fps=24, preroll=0.0):
        self.t, self.fps, self.preroll = timing, fps, preroll
        self.duration = timing["duration"]
        self.frames = int(math.ceil((self.duration + preroll) * fps - 1e-6))
        self.beats = timing["beats"]
        self.beat = 60.0 / timing["bpm"]
        self.vis = sorted(timing["visemes"])
        self.vstart = [v[0] for v in self.vis]

    def frame(self, song_t):
        return 1 + int(round((song_t + self.preroll) * self.fps))

    def song(self, frame):
        return (frame - 1) / self.fps - self.preroll

    def energy(self, t):
        e = self.t["vocal_energy"]
        i = int(t * self.t["fps"])
        return e[i] if 0 <= i < len(e) else 0.0

    def energy_window(self, a, b):
        return max((self.energy(a + i * 0.04) for i in range(int((b - a) / 0.04) + 1)), default=0.0)

    def pulse(self, t, sharp=3.0):
        """1 en cada pulso y decae entre pulsos."""
        i = bisect.bisect_right(self.beats, t) - 1
        if i < 0:
            return 0.0
        k = (t - self.beats[i]) / self.beat
        return max(0.0, math.cos(min(k, 1.0) * math.tau)) ** sharp

    def mouth(self, t):
        """Pesos de visema en el instante t."""
        w = {}
        if self.energy(t) < 0.035:
            return w
        i = bisect.bisect_right(self.vstart, t + 0.03)
        for s, e, v, level in self.vis[max(0, i - 8):i]:
            overlap = min(t + 0.03, e + 0.02) - max(t - 0.02, s - 0.01)
            if overlap > 0:
                w[v] = max(w.get(v, 0.0), level * min(1.0, overlap / 0.04))
        total = sum(w.values())
        if total > 1.0:
            w = {k: v / total for k, v in w.items()}
        return w


class Tracks:
    """Acumula valores por canal y escribe cada curva una sola vez."""

    def __init__(self):
        self.data = {}
        self.prev = {}

    def add(self, idblock, path, frame, value, interp="CONSTANT"):
        key = (idblock, path, interp)
        fr, vals = self.data.setdefault(key, ([], []))
        fr.append(frame)
        vals.append(tuple(value) if hasattr(value, "__len__") else (value,))

    def euler(self, idblock, path, frame, quat_or_matrix, tag):
        prev = self.prev.get(tag)
        e = quat_or_matrix.to_euler("XYZ", prev) if prev else quat_or_matrix.to_euler("XYZ")
        self.prev[tag] = e
        self.add(idblock, path, frame, e)

    def write(self):
        for (idblock, path, interp), (fr, vals) in self.data.items():
            if len(vals[0]) == 1 and not path.endswith(("location", "rotation_euler", "scale")):
                pairs, last = [], None
                for f, v in zip(fr, vals):
                    if last is None or abs(v[0] - last) > 1e-4:
                        pairs.append((f, v[0]))
                        last = v[0]
                U.keys(idblock, path, pairs, 0, interp)
            else:
                U.key_vec(idblock, path, fr, vals, interp)
        self.data = {}


# ------------------------------------------------------------------ gestos
def hand(p, d, o, curl, pole=(0.55, 0.35, 0.9)):
    return {"p": V(p), "d": V(d), "o": V(o), "c": curl, "pole": V(pole), "hold": 0.0, "point": 0.0}


GESTURES = {  # definidos para la mano izquierda
    "reposo": ((0.25, -0.04, 0.82), (0.05, -0.15, -1), (-1, 0, 0), 0.35),
    "palma": ((0.34, -0.25, 1.05), (0.3, -1, 0.1), (0, 0, 1), 0.08),
    "senala": ((0.22, -0.35, 1.17), (-0.15, -1, 0.2), (0, 0, -1), 0.85),
    "pecho": ((0.11, -0.19, 1.12), (-1, -0.1, 0.35), (0, 1, 0), 0.2),
    "arriba": ((0.37, -0.17, 1.35), (0.1, -0.35, 1), (-0.3, -1, 0), 0.12),
    "fluye": ((0.29, -0.27, 0.99), (0, -1, -0.1), (0, 0, -1), 0.25),
    "abre": ((0.46, -0.10, 1.09), (1, -0.5, 0.1), (0, 0, 1), 0.1),
}
ROUTINES = {1: ["reposo", "pecho", "fluye", "reposo", "palma", "fluye"],
            2: ["palma", "senala", "fluye", "pecho", "abre", "fluye", "arriba", "palma"],
            3: ["arriba", "palma", "senala", "abre", "pecho", "arriba"]}


def mirror(v, s):
    return V((v[0] * s, v[1], v[2]))


def gesture(name, s):
    p, d, o, c = GESTURES[name]
    h = hand(mirror(p, s), mirror(d, s), mirror(o, s), c, (0.55 * s, 0.35, 0.9))
    h["point"] = 1.0 if name == "senala" else 0.0
    return h


def blend(a, b, k):
    out = {}
    for key in a:
        out[key] = a[key].lerp(b[key], k) if isinstance(a[key], Vector) else U.lerp(a[key], b[key], k)
    return out


def mic_pose(state, s):
    """(centro de la cápsula, eje mango->cápsula, dirección de la mano, palma)."""
    if state == "boca":
        return (V((0.012 * s, -0.200, 1.305)), V((-0.22 * s, 0.36, 0.90)),
                V((-s, 0.15, 0.2)), V((0, 1, 0)))
    if state == "pecho":
        return (V((0.06 * s, -0.245, 1.175)), V((-0.18 * s, 0.25, 0.95)),
                V((-s, 0.1, 0.1)), V((0, 1, 0)))
    return (V((0.29 * s, -0.12, 0.755)), V((0.05 * s, -0.75, -0.66)),
            V((0, 0.66, -0.75)), V((-s, 0, 0)))


def grip_hand(capsule, axis, d, o, s):
    """Mano que sujeta un micrófono con esa posición."""
    a = axis.normalized()
    d = (d - a * d.dot(a)).normalized()
    o = o - a * o.dot(a)
    o = (o - d * o.dot(d)).normalized()
    origin = capsule - a * 0.075
    wrist = origin - a * 0.066 - d * 0.052 - o * 0.028
    h = hand(wrist, d, o, 1.0, (0.42 * s, -0.04, 0.50))
    h["hold"] = 1.0
    return h, (origin, a)


class Performer:
    def __init__(self, rig, mouth, mic, grips, hand_ctrls, ctx, marks):
        self.rig, self.mouth, self.mic, self.grips, self.ctrls = rig, mouth, mic, grips, hand_ctrls
        self.ctx, self.marks = ctx, marks
        self.table = bone_table()
        self.rest_hand = {}
        for s in "LR":
            x = side(s)
            d0 = (V(self.table[f"hand.{s}"][1]) - V(self.table[f"hand.{s}"][0])).normalized()
            o0 = V((-x, 0, 0))
            o0 = (o0 - d0 * o0.dot(d0)).normalized()
            self.rest_hand[s] = (d0, o0, self._basis(d0, o0))
        R = U.rng(99)
        t, self.blinks = 1.2, []
        while t < ctx.duration:
            self.blinks.append(t)
            t += R.uniform(2.4, 4.8)

    @staticmethod
    def _basis(d, o):
        d = d.normalized()
        o = (o - d * o.dot(d)).normalized()
        return Matrix((d, o, d.cross(o))).transposed()

    def hand_world_rot(self, s, h, heading):
        d0, o0, b0 = self.rest_hand[s]
        delta = self._basis(h["d"], h["o"]) @ b0.transposed()
        rest = self.rig.data.bones[f"hand.{s}"].matrix_local.to_3x3()
        return Matrix.Rotation(heading, 3, "Z") @ delta @ rest

    # -------------------------------------------------------------- poses
    def base(self, t, shot):
        x, y, deg = shot.get("at", [0, 0, 0])
        o = shot["origin"]
        breathe = math.sin(t * 1.9)
        return {
            "pos": V((o[0] + x, o[1] + y, o[2])), "heading": math.radians(deg),
            "pelvis": V((0, 0, -0.014 + 0.003 * breathe)), "pelvis_r": V((0, 0, 0)),
            "spine": V((0, 0, 0)), "chest": V((-0.014 * breathe, 0, 0)),
            "neck": V((0.02, 0, 0)), "head": V((0.03, 0, 0)),
            "foot.L": V((0.13, 0.0, 0.09)), "foot.R": V((-0.13, 0.035, 0.09)),
            "footr.L": 0.0, "footr.R": 0.0, "knee": V((0, -0.55, 0.47)),
            "hand.L": gesture("reposo", 1), "hand.R": gesture("reposo", -1),
            "mic": None, "lid": 0.02, "look": (0.0, 0.0), "brow": 0.0, "smile": 0.08,
            "cap": -math.pi if t >= self.marks["cap_turned"] else 0.0,
            "swing": V((0, 0, 0)), "talk": False,
        }

    def mic_at(self, state, s):
        """Sin boca, la cápsula sube y cubre la zona baja del rostro al interpretar."""
        cap, axis, d, o = mic_pose(state, s)
        if state == "boca" and self.mouth is None:
            cap = V((0.006 * s, -0.170, 1.368))
        return cap, axis, d, o

    def holder(self, t):
        return "L" if t < self.marks["switch"] else "R"

    def sit(self, P):
        P["pelvis"] = V((0, 0.06, -0.325))
        P["foot.L"], P["foot.R"] = V((0.15, -0.34, 0.09)), V((-0.15, -0.30, 0.09))
        P["knee"] = V((0, -0.75, 0.95))
        P["spine"], P["chest"] = V((0.04, 0, 0)), P["chest"] + V((0.03, 0, 0))
        P["head"], P["neck"] = V((-0.04, 0, 0)), V((0, 0, 0))
        P["hand.L"] = hand((0.13, -0.24, 0.62), (-0.2, -1, -0.15), (0, 0, -1), 0.3, (0.6, 0.2, 0.8))
        P["hand.R"] = hand((-0.13, -0.24, 0.62), (0.2, -1, -0.15), (0, 0, -1), 0.3, (-0.6, 0.2, 0.8))

    def nod(self, P, t, amp):
        p = self.ctx.pulse(t, 2.0)
        P["neck"] += V((amp * 0.45 * p, 0, 0))
        P["head"] += V((amp * p, 0, 0))
        P["pelvis"] += V((0, 0, -0.010 * p * (amp / 0.1)))

    def act_vacio(self, P, t, u):
        self.sit(P)
        P["hand.R"] = hand((-0.05, -0.17, 0.93), (0.35, 0.25, 0.9), (0, 1, 0), 0.8, (-0.45, -0.3, 0.45))
        P["head"] += V((0.05, 0.05, -0.08))
        P["lid"] = 0.22

    def act_escucha(self, P, t, u):
        self.sit(P)
        self.nod(P, t, 0.10)
        sigh = math.sin(math.pi * U.smooth((u - 0.45) / 0.5))
        P["chest"] += V((-0.10 * sigh, 0, 0))
        P["head"] += V((-0.07 * sigh, 0, 0.0))
        P["lid"] = 0.72 if u < 0.62 else 0.08

    def act_cadena(self, P, t, u):
        k = U.smooth(u / 0.3)
        move = U.smooth((u - 0.4) / 0.4)
        x = U.lerp(-0.028, 0.0, move)
        right = hand((x - 0.062, -0.185, 1.005), (0.65, 0.2, 0.72), (0, 1, 0), 0.7, (-0.45, -0.05, 0.55))
        left = hand((0.17, -0.15, 0.98), (-0.3, 0.15, 0.94), (-0.3, 1, 0), 0.65, (0.55, 0.0, 0.6))
        P["hand.R"] = blend(P["hand.R"], right, k)
        P["hand.L"] = blend(P["hand.L"], left, U.smooth((u - 0.25) / 0.35))
        P["head"] += V((0.30 * k, 0, 0))
        P["look"] = (0.0, 0.35)
        P["swing"] = V((0, 0.16 * math.sin(u * 17) * (1 - u), 0))

    def walk(self, P, t, speed):
        period = 2 * self.ctx.beat
        amp = speed * period * 0.3
        fwd = V((math.sin(P["heading"]), -math.cos(P["heading"]), 0))
        P["pos"] += fwd * speed * t
        phase = (t / period) % 1.0
        for s, off in (("L", 0.0), ("R", 0.5)):
            x = side(s)
            ph = (phase + off) % 1.0
            if ph < 0.6:
                y, z, pitch = -amp + 2 * amp * ph / 0.6, 0.09, 0.0
            else:
                k = (ph - 0.6) / 0.4
                y, z = amp - 2 * amp * U.smooth(k), 0.09 + 0.10 * math.sin(math.pi * k)
                pitch = 0.45 * math.sin(math.pi * k)
            P[f"foot.{s}"], P[f"footr.{s}"] = V((0.11 * x, y, z)), pitch
            swing = y * 0.55
            P[f"hand.{s}"] = hand((0.26 * x, -0.03 - swing * 0.8, 0.84 + abs(swing) * 0.15),
                                  (0.05 * x, -0.2 - swing, -1), (-x, 0, 0), 0.4, (0.5 * x, 0.45, 0.95))
        bob = math.cos(phase * 2 * math.tau)
        P["pelvis"] = V((0.012 * math.sin(phase * math.tau), 0, -0.055 + 0.018 * bob))
        P["chest"] += V((0.05, 0, 0.07 * math.sin(phase * math.tau)))
        P["swing"] = V((0.05 * bob, 0.12 * math.sin(phase * math.tau), 0))

    def act_camina(self, P, t, u):
        self.walk(P, u * (self.marks["shot_len"]), 0.72)

    def act_entra(self, P, t, u):
        self.walk(P, u * (self.marks["shot_len"]), 0.45)
        P["head"] += V((0.08, 0, 0))

    def act_reposo(self, P, t, u):
        self.nod(P, t, 0.05)

    def stance(self, P):
        P["foot.L"], P["foot.R"] = V((0.15, -0.035, 0.09)), V((-0.15, 0.06, 0.09))

    def act_toma_mic(self, P, t, u):
        self.stance(P)
        stand_cap, stand_axis = self.marks["stand_local"], V((0, 0.34, 0.94))
        grab, _ = grip_hand(stand_cap, stand_axis, V((-1, 0.1, 0.0)), V((0, 1, 0)), 1)
        reach = U.smooth(u / 0.45)
        if u < 0.5:
            h = blend(P["hand.L"], grab, reach)
            h["c"] = 0.1 if reach < 0.92 else 1.0
            h["hold"] = 1.0 if reach > 0.985 else 0.0
            P["hand.L"] = h
            P["mic"] = ("soporte", stand_cap, stand_axis)
        else:
            k = U.smooth((u - 0.5) / 0.42)
            cap, axis, d, o = self.mic_at("boca", 1)
            c = stand_cap.lerp(cap, k) + V((0, 0, 0.05 * math.sin(math.pi * k)))
            a = stand_axis.lerp(axis, k)
            h, _ = grip_hand(c, a, V((-1, 0.1, 0.0)).lerp(d, k), o, 1)
            P["hand.L"] = h
            P["mic"] = ("mano", c, a)
        P["head"] += V((0.12 * (1 - U.smooth((u - 0.6) / 0.4)), 0, 0))
        P["look"] = (0.0, 0.3 * (1 - u))

    def perform(self, P, t, chapter):
        """Interpretación: micrófono según la voz, gestos cada dos pulsos, peso y cabeza."""
        c = self.ctx
        s_hold = "L" if self.holder(t) == "L" else "R"
        x = side(s_hold)
        free = "R" if s_hold == "L" else "L"
        up = U.smooth((c.energy_window(t - 0.3, t + 0.35) - 0.03) / 0.09)
        low, high = self.mic_at("pecho", x), self.mic_at("boca", x)
        cap, axis, d, o = (a.lerp(b, up) for a, b in zip(low, high))
        nod_amp = {1: 0.07, 2: 0.10, 3: 0.125}[chapter]
        cap = cap + V((0, -0.004, -0.018 * c.pulse(t, 2.0) * nod_amp / 0.1))
        P["hand." + s_hold], _ = grip_hand(cap, axis, d, o, x)
        P["mic"] = ("mano", cap, axis)

        step = 2 * c.beat
        i = int(max(0.0, t - 9.5) / step)
        routine = ROUTINES[chapter]
        k = U.smooth((max(0.0, t - 9.5) - i * step) / 0.32)
        a = gesture(routine[(i - 1) % len(routine)], side(free))
        b = gesture(routine[i % len(routine)], side(free))
        g = blend(a, b, k)
        g["p"] = g["p"] + V((0, -0.025 * c.pulse(t), 0.02 * c.pulse(t)))
        P["hand." + free] = g

        self.stance(P)
        self.nod(P, t, nod_amp)
        sway = math.sin(math.tau * t / (4 * c.beat))
        P["pelvis"] += V((0.022 * sway * (1 + 0.3 * (chapter - 1)), 0, 0))
        P["spine"] += V((0, 0.025 * sway, 0.05 * math.sin(math.tau * t / (8 * c.beat))))
        P["chest"] += V((0.03, 0, 0.07 * math.sin(math.tau * t / (6 * c.beat) + 1)))
        P["head"] += V((0, 0.05 * math.sin(t * 0.83), 0.11 * math.sin(t * 0.57)))
        P["brow"] = 0.004 * max(0.0, c.pulse(t, 1.0) - 0.4) + (0.002 if chapter == 3 else 0.0)
        P["look"] = (0.14 * math.sin(t * 0.41), 0.04)
        P["swing"] = V((0.05 * c.pulse(t), 0.09 * sway, 0))
        P["talk"] = True

    def act_canta(self, P, t, u):
        self.perform(P, t, self.marks["chapter"])

    def act_determinado(self, P, t, u):
        self.perform(P, t, 3)
        P["lid"], P["brow"] = 0.12, -0.004
        P["head"] += V((0.05, 0, 0))

    def act_mirada(self, P, t, u):
        self.perform(P, t, 2)
        P["head"] = V((0.05, 0.0, 0.0))
        P["neck"] = V((0.02, 0, 0))
        P["spine"] = V((0, 0, 0))
        P["chest"] = V((0, 0, 0))
        P["pelvis"] = V((0, 0, -0.014))
        P["lid"] = U.lerp(0.8, 0.0, U.smooth((u - 0.06) / 0.14))
        P["look"] = (0.22 * (1 - U.smooth((u - 0.2) / 0.12)), 0.0)

    def act_gorra(self, P, t, u):
        self.stance(P)
        self.nod(P, t, 0.07)
        cap, axis, d, o = mic_pose("pecho", 1)
        P["hand.L"], _ = grip_hand(cap, axis, d, o, 1)
        P["mic"] = ("mano", cap, axis)
        turn = U.smooth((u - 0.20) / 0.38)
        theta = math.pi * turn
        center = V((0, 0.006, 1.52))
        brim = center + V((-0.205 * math.sin(theta), -0.205 * math.cos(theta), 0.0))
        direction = (brim - V((-0.34, -0.02, 1.36))).normalized()
        at_brim = hand(brim - direction * 0.062, direction, (0.2, 0.2, -1) if turn < 0.5 else (0.3, -0.3, 1),
                       0.7, (-0.7, -0.1, 1.15))
        reach = U.smooth(u / 0.19)
        h = blend(P["hand.R"], at_brim, reach)
        if u > 0.60:
            # La mano baja por fuera para no cruzar la cabeza ni voltear el codo.
            outside = hand((-0.37, -0.10, 1.27), (0.35, -0.2, 0.9), (0.3, 1, 0), 0.5, (-0.7, -0.05, 0.75))
            chest = hand((-0.062, -0.185, 1.005), (0.65, 0.2, 0.72), (0, 1, 0), 0.6, (-0.6, -0.05, 0.65))
            k = (u - 0.60) / 0.30
            h = (blend(at_brim, outside, U.smooth(k * 2)) if k < 0.5
                 else blend(outside, chest, U.smooth(k * 2 - 1)))
        P["hand.R"] = h
        P["cap"] = -theta
        P["head"] += V((0.06 * math.sin(math.pi * turn), -0.08 * math.sin(math.pi * turn), 0))
        P["swing"] = V((0, 0.12 * math.sin(max(0, u - 0.7) * 30), 0))

    def act_cambio(self, P, t, u):
        self.perform(P, t, 2)
        mid_cap, mid_axis = V((0.0, -0.245, 1.21)), V((0.0, 0.25, 0.97))
        left_mid, _ = grip_hand(mid_cap, mid_axis, V((-1, 0.1, 0.0)), V((0, 1, 0)), 1)
        right_mid, _ = grip_hand(mid_cap, mid_axis, V((1, 0.1, -0.35)), V((0, 1, 0)), -1)
        right_mid["p"] += V((0, 0, -0.055))
        cap_l, ax_l, dl, ol = self.mic_at("boca", 1)
        cap_r, ax_r, dr, orr = self.mic_at("boca", -1)
        if u < 0.36:
            k = U.smooth(u / 0.33)
            cap, axis = cap_l.lerp(mid_cap, k), ax_l.lerp(mid_axis, k)
            P["hand.L"], _ = grip_hand(cap, axis, dl.lerp(V((-1, 0.1, 0)), k), ol, 1)
            P["hand.R"] = blend(gesture("fluye", -1), right_mid, U.smooth((u - 0.1) / 0.25))
            P["mic"] = ("mano", cap, axis)
        elif u < 0.52:
            P["hand.L"], P["hand.R"] = left_mid, right_mid
            P["hand.R"]["hold"], P["hand.R"]["c"] = 1.0, 1.0
            P["mic"] = ("mano", mid_cap, mid_axis)
        else:
            k = U.smooth((u - 0.52) / 0.3)
            cap, axis = mid_cap.lerp(cap_r, k), mid_axis.lerp(ax_r, k)
            h, _ = grip_hand(cap, axis, V((1, 0.1, -0.1)).lerp(dr, k), orr, -1)
            h["p"] += V((0, 0, -0.055 * (1 - k)))
            P["hand.R"] = h
            P["hand.L"] = blend(left_mid, gesture("palma", 1), U.smooth((u - 0.55) / 0.3))
            P["mic"] = ("mano", cap, axis)

    def lower(self, P, k):
        cap_a = mic_pose("pecho", -1)
        cap_b = mic_pose("abajo", -1)
        cap, axis, d, o = (a.lerp(b, k) for a, b in zip(cap_a, cap_b))
        P["hand.R"], _ = grip_hand(cap, axis, d, o, -1)
        P["hand.R"]["pole"] = V((-0.62, -0.02, 0.72)).lerp(V((-0.55, 0.4, 0.95)), k)
        P["mic"] = ("mano", cap, axis)

    def act_baja(self, P, t, u):
        k = U.smooth((u - 0.12) / 0.45)
        self.stance(P)
        self.lower(P, k)
        P["chest"] += V((-0.05 * math.sin(math.pi * U.smooth((u - 0.3) / 0.6)), 0, 0))
        P["smile"] = 0.1 + 0.3 * U.smooth((u - 0.6) / 0.4)
        P["hand.L"] = blend(gesture("pecho", 1), gesture("reposo", 1), k)

    def act_reconoce(self, P, t, u):
        self.stance(P)
        self.lower(P, 1.0)
        bow = math.sin(math.pi * U.smooth((u - 0.2) / 0.55))
        P["spine"] += V((0.12 * bow, 0, 0))
        P["chest"] += V((0.14 * bow, 0, 0))
        P["head"] += V((0.16 * bow, 0, 0))
        P["hand.L"] = blend(gesture("reposo", 1), gesture("pecho", 1), U.smooth(u / 0.22))
        P["smile"], P["lid"] = 0.55, 0.05 + 0.6 * bow

    def act_quieto(self, P, t, u):
        self.stance(P)
        self.lower(P, 1.0)
        P["smile"] = 0.45
        self.nod(P, t, 0.04)

    # ------------------------------------------------------------ escritura
    def key(self, tr, frame, P):
        rig, pb = self.rig, self.rig.pose.bones
        heading = P["heading"]
        world = Matrix.Translation(P["pos"]) @ Matrix.Rotation(heading, 4, "Z")
        tr.add(rig, "location", frame, P["pos"])
        tr.add(rig, "rotation_euler", frame, (0, 0, heading))

        def bone_loc(name, pos):
            head = rig.data.bones[name].head_local
            tr.add(rig, f'pose.bones["{name}"].location', frame, rest_to_local(rig, name, pos - head))

        def bone_rot(name, r):
            tr.add(rig, f'pose.bones["{name}"].rotation_euler', frame, rot_to_local(rig, name, *r))

        bone_loc_offset = rest_to_local(rig, "pelvis", P["pelvis"])
        tr.add(rig, 'pose.bones["pelvis"].location', frame, bone_loc_offset)
        bone_rot("pelvis", P["pelvis_r"])
        bone_rot("spine1", P["spine"])
        bone_rot("spine2", P["chest"])
        bone_rot("neck", P["neck"])
        bone_rot("head", P["head"])
        bone_rot("cap", (0, 0, P["cap"]))
        bone_rot("pendant", P["swing"])
        for s in "LR":
            x = side(s)
            h = P["hand." + s]
            bone_loc("ik_hand." + s, h["p"])
            bone_loc("pole_elbow." + s, h["pole"])
            bone_loc("ik_foot." + s, P["foot." + s])
            bone_loc("pole_knee." + s, V((P["foot." + s].x, P["knee"].y, P["knee"].z)))
            bone_rot("ik_foot." + s, (P["footr." + s], 0, 0.14 * x))
            tr.add(rig, f'pose.bones["ik_hand.{s}"].constraints["agarre"].influence',
                   frame, h["hold"])
            tr.add(rig, f'pose.bones["hand.{s}"].constraints["agarre_giro"].influence', frame, h["hold"])
            rot = self.hand_world_rot(s, h, heading)
            tr.euler(self.ctrls[s], "rotation_euler", frame, rot, "mano" + s)
            d0, o0, _ = self.rest_hand[s]
            curl_axis = d0.cross(o0)
            for i, fn in enumerate(FINGERS):
                curl = h["c"] * (1 - h["point"] * 0.95) if fn == "index" else h["c"]
                for seg, ang in (("01", 1.15), ("02", 1.35)):
                    name = f"{fn}.{seg}.{s}"
                    tr.add(rig, f'pose.bones["{name}"].rotation_euler', frame,
                           axis_local(rig, name, curl_axis, ang * curl + 0.06 * i * (1 - curl) * 0.5))
            for seg, ang in (("01", 0.55), ("02", 0.75)):
                name = f"thumb.{seg}.{s}"
                tr.add(rig, f'pose.bones["{name}"].rotation_euler', frame,
                       axis_local(rig, name, curl_axis, ang * h["c"]))

        # Micrófono y agarres.
        state, cap, axis = P["mic"] if P["mic"] else (None, None, None)
        if state:
            a = axis.normalized()
            origin = cap - a * 0.075
            mic_local = Matrix.Translation(origin) @ a.to_track_quat("Z", "Y").to_matrix().to_4x4()
            mic_world = world @ mic_local
        else:
            mic_world = self.marks["stand_world"] if frame < self.marks["grab_frame"] else None
        if mic_world is not None:
            tr.add(self.mic, "location", frame, mic_world.translation)
            tr.euler(self.mic, "rotation_euler", frame, mic_world.to_3x3(), "mic")
            inv = mic_world.inverted()
            for s in "LR":
                h = P["hand." + s]
                target = (Matrix.Translation(world @ h["p"]) @
                          self.hand_world_rot(s, h, heading).to_4x4())
                local = inv @ target
                tr.add(self.grips[s], "location", frame, local.translation)
                tr.euler(self.grips[s], "rotation_euler", frame, local.to_3x3(), "agarre" + s)

        # Rostro.
        since = min((abs(self.ctx.song(frame) - b) for b in self.blinks), default=9)
        lid = max(P["lid"], 1.0 if since < 0.07 else (0.55 if since < 0.12 else 0.0))
        bone_rot("lid.up.L", (0.78 * lid, 0, 0))
        bone_rot("lid.up.R", (0.78 * lid, 0, 0))
        bone_rot("lid.lo.L", (-0.20 * lid - 0.17 * P["smile"], 0, 0))  # sonrisa con los ojos
        bone_rot("lid.lo.R", (-0.20 * lid - 0.17 * P["smile"], 0, 0))
        yaw, pitch = P["look"]
        for s in "LR":
            bone_rot("eye." + s, (pitch * 0.6, 0, yaw * 0.8))
            bone_loc("brow." + s, rig.data.bones["brow." + s].head_local
                     + V((0, 0, P["brow"] + 0.004 * P["smile"])))

    def key_mouth(self, tr, frame, weights, smile):
        keys = self.mouth.data.shape_keys
        for name in VISEMES:
            tr.add(keys, f'key_blocks["{name}"].value', frame, round(weights.get(name, 0.0), 2))
        tr.add(keys, 'key_blocks["Sonrisa"].value', frame,
               0.0 if weights else round(smile, 2))
        opening = sum(weights.get(k, 0) * a for k, a in
                      (("A", 1), ("O", .8), ("OPEN", .55), ("E", .45), ("L", .5), ("TD", .3)))
        tr.add(self.rig, 'pose.bones["jaw"].rotation_euler', frame,
               rot_to_local(self.rig, "jaw", 0.11 * opening, 0, 0))

    def run(self, shots, tr):
        c = self.ctx
        previous = {}
        for shot in shots:
            f0, f1 = shot["f0"], shot["f1"]
            if not shot.get("do"):
                continue
            self.marks["shot_len"] = (f1 - f0) / c.fps
            self.marks["chapter"] = shot["chapter"]
            action = getattr(self, "act_" + shot["do"])
            for f in range(f0, f1 + 1):
                t = c.song(f)
                u = (f - f0) / max(1, f1 - f0)
                if (f - f0) % 2 == 0:
                    P = self.base(t, shot)
                    action(P, t, u)
                    self.key(tr, f, P)
                    previous = P
                if self.mouth is not None:
                    self.key_mouth(tr, f, c.mouth(t) if previous.get("talk") else {},
                                   previous.get("smile", 0.1))


# ---------------------------------------------------------------- objetos
def build_microphone(col, mats):
    """Micrófono dinámico de mano con cápsula redonda."""
    parts_h = U.tube([(0, 0, -0.130), (0, 0, -0.095), (0, 0, 0.02), (0, 0, 0.048)],
                     [0.0165, 0.018, 0.0235, 0.027], 20)[:2]
    mic = U.mesh("Drowzy_Microfono", *parts_h, col, mats["black"])
    grille = U.ellipsoid((0, 0, 0.076), (0.034, 0.034, 0.034), 24, 18)
    wires = [U.torus((0, 0, 0.076), 0.0345, 0.0009, (math.cos(a), math.sin(a), 0), 32, 5)
             for a in [math.pi * i / 6 for i in range(6)]]
    wires += [U.torus((0, 0, 0.076 + h), math.sqrt(0.0345 ** 2 - h * h), 0.0009, (0, 0, 1), 32, 5)
              for h in (-0.021, -0.007, 0.007, 0.021)]
    for name, (v, f), mat in (("rejilla", grille, mats["metal"]),
                              ("alambres", U.merge(wires), mats["black"]),
                              ("anillo", U.torus((0, 0, 0.047), 0.028, 0.005, (0, 0, 1), 28, 8),
                               mats["metal"])):
        U.mesh(f"Drowzy_Microfono_{name}", v, f, col, mat, parent=mic)
    return mic


def setup_controls(rig, col):
    """Controles de orientación de mano, agarres y restricciones animables."""
    mic_grips, ctrls = {}, {}
    mic = bpy.data.objects["Drowzy_Microfono"]
    for s in "LR":
        ctrl = U.add(f"CTRL_mano_{s}", None, col)
        ctrl.empty_display_size = 0.05
        grip = U.add(f"CTRL_agarre_{s}", None, col, parent=mic)
        grip.empty_display_size = 0.05
        loc = rig.pose.bones[f"ik_hand.{s}"].constraints.new("COPY_LOCATION")
        loc.name, loc.target, loc.influence = "agarre", grip, 0.0
        base = rig.pose.bones[f"hand.{s}"].constraints.new("COPY_ROTATION")
        base.name, base.target = "orientacion", ctrl
        held = rig.pose.bones[f"hand.{s}"].constraints.new("COPY_ROTATION")
        held.name, held.target, held.influence = "agarre_giro", grip, 0.0
        mic_grips[s], ctrls[s] = grip, ctrl
    return mic, mic_grips, ctrls


def bake_library(performer, rig):
    """Acciones reutilizables, guardadas aparte para editar o combinar."""
    ad = rig.animation_data_create()
    main = ad.action
    shot = {"origin": (0, 0, 0), "at": [0, 0, 0], "chapter": 2}
    marks = performer.marks
    library = [("Respiracion", "reposo", 9.5, 48), ("HeadNod", "escucha", 5.0, 48),
               ("Caminata", "camina", 5.0, 32), ("Toma_Microfono", "toma_mic", 8.6, 48),
               ("Interpretacion_Gestos_MC", "canta", 60.0, 192), ("Ajuste_Gorra", "gorra", 26.0, 56),
               ("Cambio_Microfono", "cambio", 44.0, 64), ("Ajuste_Cadena", "cadena", 4.0, 40),
               ("Mirada", "mirada", 36.0, 72), ("Bajar_Microfono", "baja", 150.0, 72),
               ("Reconocimiento", "reconoce", 156.0, 72), ("Sentado", "vacio", 1.0, 24)]
    for name, act, t0, length in library:
        action = bpy.data.actions.new(f"Drowzy_{name}")
        action.use_fake_user = True
        ad.action = action
        tr = Tracks()
        marks["shot_len"], marks["chapter"] = length / 24, 2
        for f in range(1, length + 1, 2):
            t = t0 + (f - 1) / 24
            P = performer.base(t, shot)
            getattr(performer, "act_" + act)(P, t, (f - 1) / max(1, length - 1))
            performer.key(tr, f, P)
        # Solo los canales de la armadura pertenecen a la biblioteca.
        tr.data = {k: v for k, v in tr.data.items() if k[0] == rig and k[1].startswith("pose.")}
        tr.write()
    ad.action = main


# ---------------------------------------------------------------- público
def animate_crowd(crowd, dj, theatre, ctx, spans, tr, drop_t):
    frames = [f for a, b in spans for f in range(a, b + 1, 3)]
    for p in crowd:
        R = U.rng(p["seed"] * 13)
        phase, lag, fan = R.uniform(0, 1), R.uniform(0, 4.5), R.random()
        wave = R.uniform(0, math.tau)
        root, arms = p["root"], p["arms"]
        x, y, z = root.location
        rz = root.rotation_euler.z
        for f in frames:
            t = ctx.song(f)
            stand = U.smooth((t - 131.3 - lag - p["row"] * 0.25) / 1.1)
            applause = U.smooth((t - 154.8 - phase) / 0.6)
            heat = 0.15 if t < 9.5 else (0.45 if t < 27 else (0.65 if t < 99 else 0.9))
            nod = ctx.pulse(t - phase * 0.09, 2.0)
            tr.add(root, "location", f, (x + 0.02 * heat * math.sin(t * 2 + wave), y,
                                         z + 0.36 * stand - 0.018 * heat * nod))
            tr.add(root, "rotation_euler", f, (-0.05 * heat * nod, 0.04 * heat * math.sin(t * 3 + wave), rz))
            tr.add(p["head"], "rotation_euler", f, (-0.04 * nod * heat, 0, 0))
            for i, arm in enumerate(arms):
                s = 1 if i == 0 else -1
                rx, ry, az = 0.25, -s * 0.12, 0.0
                cycle = math.sin(t * 0.33 + wave * 3 + fan * 9)
                if p["phone"] and i == 0 and t > 14 + lag * 6:
                    rx = 2.15 + 0.06 * math.sin(t * 1.7 + wave)
                elif (heat > 0.5 and fan > 0.62 and cycle > 0.45 and i == p["seed"] % 2) or \
                        (stand > 0.5 and fan > 0.3):
                    rx = 2.75 + 0.3 * ctx.pulse(t - phase * 0.1, 1.0)
                    ry = -s * (0.2 + 0.18 * math.sin(t * 4.97 + wave))
                if applause > 0:
                    clap = 0.5 + 0.5 * math.sin((t * (2.6 + phase) + wave) * math.tau)
                    rx = U.lerp(rx, 1.45, applause)
                    ry = U.lerp(ry, 0.0, applause)
                    az = s * applause * (0.62 - 0.40 * clap)
                tr.add(arm, "rotation_euler", f, (rx, ry, az))
    # DJ: coloca la aguja y marca el pulso.
    root, arms = dj["root"], dj["arms"]
    brazo, plato = theatre.anim["brazo"], theatre.anim["plato"]
    for f in range(1, ctx.frames + 1, 2):
        t = ctx.song(f)
        k = U.smooth((t - (drop_t - 0.75)) / 0.6)
        back = U.smooth((t - (drop_t + 0.15)) / 0.4)
        reach = U.smooth((t - (drop_t - 1.1)) / 0.35) * (1 - back)
        tr.add(brazo, "rotation_euler", f, (0.11 * math.sin(math.pi * k), 0, 0.35 * (1 - k)))
        spin = max(0.0, t - drop_t + 1.6) * 3.49
        tr.add(plato, "rotation_euler", f, (0, 0, -spin))
        nod = ctx.pulse(t, 2.0)
        tr.add(dj["head"], "rotation_euler", f, (-0.05 * nod, 0, 0))
        tr.add(arms[1], "rotation_euler", f, (U.lerp(0.55, 1.02, reach), 0.04,
                                              U.lerp(0.0, 0.06, reach) + 0.14 * k * reach))
        tr.add(arms[0], "rotation_euler", f, (0.62 + 0.08 * nod, -0.1, 0.15 * math.sin(t * 2.3)))
