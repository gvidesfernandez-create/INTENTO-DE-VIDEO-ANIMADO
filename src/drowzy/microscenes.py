"""Metáforas de la letra como escenas 3D, cada una con objetos, luz y acción."""
import math

import bpy
from mathutils import Vector

from . import util as U
from .crowd import minifig
from .materials import clay, glow, palette
from .plan import MICRO_SETS
from .sets import Set

NAMES = MICRO_SETS


def anchor(name):
    return (30.0 + 16.0 * NAMES.index(name), 0.0, 0.0)


def light(s, kind, loc, energy, color, size=1.5, target=(0, 0, 0.8)):
    l = bpy.data.lights.new(f"{s.name}_luz", kind)
    l.energy, l.color = energy, color
    if kind == "AREA":
        l.size = size
    else:
        l.shadow_soft_size = size
    s.n += 1
    ob = U.add(f"{s.name}_luz_{s.n}", l, s.col, loc=loc, parent=s.root)
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def _stage(s, ground, sky, size=14.0):
    s.box("suelo", (size, size, 0.2), (0, 0, -0.1),
          clay("suelo_" + ground, ground, bump=0.7, variation=0.22, scale=5), 0.03, 0.012)
    s.box("cielo", (size, 0.2, 8.0), (0, size / 2 - 1, 3.6),
          clay("fondo_" + sky, sky, rough=0.95, bump=0.5, variation=0.2, scale=1.6), 0.02)
    light(s, "AREA", (-2.4, -2.6, 3.4), 110, (1.0, 0.9, 0.8), 2.0)
    light(s, "AREA", (2.8, -1.4, 1.8), 45, (0.55, 0.7, 1.0), 2.0)
    light(s, "AREA", (0.5, 2.6, 3.0), 90, (0.45, 0.65, 1.0), 1.2)


def steps(f0, f1, step=2):
    fr = list(range(f0, f1 + 1, step))
    ph = [(f - f0) / max(1, f1 - f0) for f in fr]
    return fr, ph


def anim(ob, path, f0, f1, fn, step=2):
    fr, ph = steps(f0, f1, step)
    U.key_vec(ob, path, fr, [tuple(fn(p, (f - f0) / 24.0)) for f, p in zip(fr, ph)])


# ------------------------------------------------------------------ escenas
def muro(s):
    _stage(s, "#3a3440", "#232a4a")
    bricks, R = [], U.rng(5)
    tones = ["#8d4636", "#9c5540", "#7c3c31", "#a86247"]
    for row in range(9):
        for i in range(10):
            x = -2.25 + 0.5 * i + (0.25 if row % 2 else 0)
            b = s.box("ladrillo", (0.47, 0.24, 0.2), (x, 0, 0.11 + 0.215 * row),
                      clay(f"ladrillo_{i % 4}", tones[R.randrange(4)], bump=0.8), 0.035, 0.012)
            bricks.append((b, row + 0.07 * i + R.random() * 0.3, Vector(b.location)))
    fig = minifig(s, "constructor", (-1.25, -0.95, 0), facing=2.4)

    def run(f0, f1):
        top = max(o for _, o, _ in bricks)
        for b, order, home in bricks:
            start = -0.35 + 1.15 * order / top  # las primeras hiladas ya están puestas

            def pos(p, t, start=start, home=home):
                k = U.smooth((p - start) / 0.08)
                return home + Vector((0, -0.25 * (1 - k), 1.6 * (1 - k)))
            anim(b, "location", f0, f1, pos)
            anim(b, "scale", f0, f1, lambda p, t, start=start: (1, 1, 1) if p > start else (0, 0, 0))
        for i, a in enumerate(fig["arms"]):
            anim(a, "rotation_euler", f0, f1,
                 lambda p, t, i=i: (-1.6 - 0.6 * math.sin(t * 6 + i * 2), 0, 0), 3)
    return run


def corrientes(s):
    _stage(s, "#141a33", "#0f1430")
    cols = ["#2f62c9", "#3f8fd2", "#2a4694", "#58b4c9", "#6a58c4"]
    waves = []
    for k in range(9):
        ang = [0, 0.42, -0.35, math.pi, 2.75, 0.12, -2.9, 0.75, -0.7][k]
        z = 0.22 + 0.2 * k
        u = Vector((math.cos(ang), math.sin(ang) * 0.55, 0.0)).normalized()
        side = Vector((-u.y, u.x, 0))
        base = Vector((0, 0.28 * (k % 4) - 0.3, z))
        pts = [base + u * (-4.6 + 9.2 * i / 90) for i in range(91)]
        v, f, ts = U.tube(pts, [0.085 - 0.02 * (k % 3)] * 91, 10)
        ob = s.obj("corriente", v, f, clay(f"corriente_{k % 5}", cols[k % 5], rough=0.55, bump=0.5))
        ob.shape_key_add(name="Base", from_mix=False)
        for name, phase in (("Seno", 0.0), ("Coseno", math.pi / 2)):
            sk = ob.shape_key_add(name=name, from_mix=False)
            co = []
            for p, t in zip(v, ts):
                a = U.TAU * t * 4.2 + phase + k
                q = p + side * 0.2 * math.sin(a) + Vector((0, 0, 0.13 * math.sin(a * 0.7 + k)))
                co += list(q)
            sk.data.foreach_set("co", co)
            sk.slider_min = -1.0
            sk.value = 0.0
        waves.append((ob, 2.2 + 0.35 * (k % 4)))

    def run(f0, f1):
        fr, _ = steps(f0, f1)
        for ob, w in waves:
            sk = ob.data.shape_keys
            U.keys(sk, 'key_blocks["Seno"].value', [(f, math.cos((f - f0) / 24 * w)) for f in fr])
            U.keys(sk, 'key_blocks["Coseno"].value', [(f, -math.sin((f - f0) / 24 * w)) for f in fr])
    return run


def cielo(s):
    """Cielo nocturno; `run_storm` añade la tormenta que se disipa."""
    _stage(s, "#1a2038", "#0b1030")
    moon = s.ball("luna", (1.15, 2.2, 2.35), (0.52, 0.45, 0.52),
                  glow("luna", "#f2e6bd", 1.6), 40, amp=0.012)
    R = U.rng(9)
    for k in range(9):
        a = R.uniform(0, U.TAU)
        r = R.uniform(0.05, 0.36)
        s.ball("crater", (1.15 + r * math.cos(a), 1.77 + r * r * 0.5, 2.35 + r * math.sin(a)),
               (R.uniform(.04, .09), 0.025, R.uniform(.04, .09)), glow("crater", "#c9bd93", 1.0), 12)
    stars = []
    for k in range(70):
        st = s.ball("estrella", (R.uniform(-4.5, 4.5), 5.75, R.uniform(1.0, 5.4)),
                    (0.028,) * 3, glow("estrella", "#fff1c4", 5.0), 8)
        stars.append((st, R.uniform(0, U.TAU)))
    for k in range(4):
        hill = s.ball("colina", (-3.6 + 2.4 * k, 2.8, -0.25), (1.6, 0.8, 0.8 + 0.35 * (k % 2)),
                      clay("colina", "#16233f", bump=0.7), 28, amp=0.02)

    def cloud(name, pos, color, scale):
        parts = [U.ellipsoid((0.36 * i - 0.54, 0, 0.1 * math.sin(i * 2.3)),
                             (0.32, 0.22, 0.22 + 0.08 * (i % 2)), 18, 12) for i in range(4)]
        v, f = U.merge(parts)
        ob = s.obj(name, U.lumpy(v, 0.025, 7, len(pos)), f, clay(name, color, bump=0.7))
        ob.location, ob.scale = pos, (scale,) * 3
        return ob

    calm = [cloud("nube", p, "#54648f", sc) for p, sc in
            (((-1.6, 1.6, 2.2), 0.8), ((0.3, 2.6, 3.0), 0.65), ((2.3, 1.4, 1.5), 0.6))]
    dark = [cloud("nubarron", (R.uniform(-2.3, 2.3), R.uniform(0.4, 1.3), R.uniform(1.6, 2.9)),
                  "#20222f", R.uniform(0.8, 1.15)) for _ in range(9)]
    drops = [(s.rod("gota", [(0, 0, 0), (0.02, 0, -0.16)], 0.012,
                    clay("lluvia", "#7aa6e8", rough=0.25)), R.uniform(-2.6, 2.6),
              R.uniform(0.0, 1.0), R.random()) for _ in range(70)]
    for o in dark + [d[0] for d in drops]:
        o.location = (0, 0, -3)  # ocultas bajo el suelo fuera de la tormenta

    def run(f0, f1, storm=False):
        for st, ph in stars:
            anim(st, "scale", f0, f1,
                 lambda p, t, ph=ph: (0.75 + 0.45 * math.sin(t * 3 + ph),) * 3, 4)
        for i, c in enumerate(calm):
            x = c.location.x
            anim(c, "location", f0, f1,
                 lambda p, t, x=x, z=c.location.z, y=c.location.y, i=i: (x + 0.12 * t * (1 + i % 2), y, z))
        if not storm:
            for o in dark + [d[0] for d in drops]:
                U.key_vec(o, "location", [f0], [(0.0, 0.0, -3.0)])
            return
        for i, c in enumerate(dark):
            R2 = U.rng(i + 40)
            home = Vector((R2.uniform(-2.2, 2.2), R2.uniform(0.4, 1.3), R2.uniform(1.5, 2.9)))
            sc = c.scale.x

            def pos(p, t, home=home):
                k = U.smooth((p - 0.22) / 0.65)
                return home + Vector((math.copysign(5.0 * k, home.x or 1), 0, 0.5 * k))
            anim(c, "location", f0, f1, pos)
            anim(c, "scale", f0, f1,
                 lambda p, t, sc=sc: (sc * (1 - 0.55 * U.smooth((p - 0.35) / 0.55)),) * 3)
        for d, x, z0, y in drops:
            anim(d, "location", f0, f1,
                 lambda p, t, x=x, z0=z0, y=y: (x, -0.2 + 1.6 * y, 2.4 * ((z0 - t * 1.3) % 1.0)
                                                if y > p * 1.25 else -3))
    return run


def mundos(s):
    _stage(s, "#161426", "#0e0c22")
    worlds = []
    specs = [((-1.45, 0.2, 1.05), 0.5, "#c78a47", "desierto"),
             ((0.0, 0.0, 1.6), 0.66, "#3f7f66", "bosque"),
             ((1.5, 0.3, 0.98), 0.47, "#4a5f9f", "ciudad")]
    R = U.rng(21)
    for pos, r, color, kind in specs:
        e = s.empty("mundo", pos)
        ball = s.ball("planeta", (0, 0, 0), (r, r, r), clay(kind, color, bump=0.8), 36, amp=0.012)
        ball.parent = e
        for k in range(34):
            d = Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))).normalized()
            q = Vector((0, 0, 1)).rotation_difference(d)
            if kind == "desierto":
                o = s.ball("duna", d * r * 0.98, (0.12, 0.08, 0.04), clay("duna", "#dba865"), 10)
            elif kind == "bosque":
                o = s.obj("pino", *U.tube([(0, 0, 0), (0, 0, 0.09), (0, 0, 0.2)],
                                          [0.05, 0.035, 0.002], 8)[:2], clay("pino", "#1f5a38"))
                o.location = d * r * 0.98
            else:
                h = R.uniform(0.08, 0.22)
                o = s.box("edificio", (0.075, 0.075, h), d * (r + h * 0.4),
                          clay("edificio", "#aeb4d4"), 0.008)
            o.rotation_euler = q.to_euler()
            o.parent = e
        ring = s.donut("orbita", pos, r * 1.45, 0.012, glow("orbita", "#6fb8ff", 1.5),
                       (0.3, -0.25, 1), 64)
        worlds.append(e)
    fig = minifig(s, "viajero", (0, -0.1, 2.26), scale=0.55)

    def run(f0, f1):
        for i, e in enumerate(worlds):
            anim(e, "rotation_euler", f0, f1,
                 lambda p, t, i=i: (0.05 * t, 0, t * (0.35 + 0.12 * i) * (-1) ** i))
    return run


def pagina(s):
    _stage(s, "#4a2f22", "#1d1a30")
    cover = clay("tapa", "#24479c", bump=0.6)
    paper = clay("papel", "#e4dac3", rough=0.95, bump=0.25, variation=0.06)
    ink = clay("tinta", "#3a3550")
    s.box("tapa", (2.55, 1.7, 0.09), (0, 0, 0.3), cover, 0.03, 0.004)
    for sx in (-1, 1):
        s.box("bloque", (1.17, 1.58, 0.15), (sx * 0.6, 0, 0.42), paper, 0.04, 0.004)
        for k in range(9):
            s.box("renglon", (0.8 - 0.09 * (k % 3), 0.025, 0.006),
                  (sx * 0.62, 0.55 - 0.135 * k, 0.5), ink, 0.002)
    nx, ny = 24, 4
    rows = [[Vector((1.16 * i / (nx - 1), -0.79 + 1.58 * j / (ny - 1), 0)) for i in range(nx)]
            for j in range(ny)]
    v, f = U.loft(rows, closed=False, cap=False)
    page = s.obj("hoja", v, f, paper)
    page.location = (0, 0, 0.515)
    mod = page.modifiers.new("grosor", "SOLIDIFY")
    mod.thickness = 0.008
    fig = minifig(s, "lector", (-1.75, -0.2, 0), facing=0.9, scale=0.95)

    def bend(p):
        k = U.smooth((p - 0.18) / 0.62)
        out = []
        for co in v:
            u = co.x / 1.16
            ang = math.pi * k - 0.9 * math.sin(math.pi * k) * (u - 0.35)
            out.append((co.x * math.cos(ang), co.y, co.x * math.sin(ang)))
        return out

    page.shape_key_add(name="Base", from_mix=False)
    keys = []
    for i in range(10):
        sk = page.shape_key_add(name=f"Paso{i}", from_mix=False)
        sk.data.foreach_set("co", [c for q in bend(0.18 + 0.62 * i / 9) for c in q])
        sk.value = 0.0
        keys.append(sk.name)

    def run(f0, f1):
        fr, ph = steps(f0, f1)
        sk = page.data.shape_keys
        for i, name in enumerate(keys):
            pairs = []
            for f, p in zip(fr, ph):
                pos = max(0.0, min(9.0, (p - 0.18) / 0.62 * 9))
                pairs.append((f, max(0.0, 1 - abs(pos - i))))
            U.keys(sk, f'key_blocks["{name}"].value', pairs)
        anim(fig["arms"][0], "rotation_euler", f0, f1,
             lambda p, t: (-1.9 + 0.3 * p, -0.15 - 0.8 * U.smooth((p - 0.2) / 0.6), 0))
    return run


def introspeccion(s):
    _stage(s, "#181430", "#0c0a1e")
    arches = []
    for k in range(9):
        col = ["#4a3a78", "#38467f", "#2d5b85"][k % 3]
        pts = [(math.cos(a) * (1.75 - 0.12 * k), 0.34 * k, 0.15 + math.sin(a) * (2.15 - 0.17 * k))
               for a in [math.pi * i / 28 for i in range(29)]]
        arches.append(s.rod("arco", pts, 0.085, clay(f"arco_{k % 3}", col, bump=0.8)))
    core = s.ball("centro", (0, 3.25, 0.65), (0.45, 0.3, 0.45), glow("centro", "#ffd693", 3.5), 24)
    fig = minifig(s, "pensador", (0, 0.9, 0.02), scale=0.9)
    fig["root"].rotation_euler = (0, 0, 0)
    light(s, "POINT", (0, 2.6, 0.8), 70, (1.0, 0.75, 0.45), 0.3)
    bits = [s.ball("idea", (0, 0, 0), (0.035,) * 3, glow("idea", "#9fd4ff", 5.0), 8) for _ in range(16)]

    def run(f0, f1):
        for i, b in enumerate(bits):
            anim(b, "location", f0, f1,
                 lambda p, t, i=i: (math.cos(t * 0.9 + i * 0.8) * (0.45 + 0.05 * i),
                                    0.5 + 0.13 * i + 0.1 * math.sin(t + i),
                                    0.95 + 0.55 * math.sin(t * 0.7 + i * 1.7)))
        anim(core, "scale", f0, f1, lambda p, t: (1 + 0.12 * math.sin(t * 2.4),) * 3)
    return run


def perspectiva(s):
    """Bloques dispersos en profundidad que de frente forman un aro completo."""
    _stage(s, "#2a2638", "#141a38")
    cam_y, cz = -5.0, 1.5
    R = U.rng(33)
    blocks = []
    for k in range(18):
        a = U.TAU * k / 18
        d = R.uniform(-1.6, 2.4)
        scale = (d - cam_y) / (0 - cam_y)
        x, z = 0.95 * math.cos(a) * scale, cz + 0.95 * math.sin(a) * scale
        b = s.box("bloque", (0.33 * scale,) * 3, (x, d, z),
                  clay(f"bloque_{k % 3}", ["#d9a63c", "#c96a45", "#5c87c9"][k % 3], bump=0.7),
                  0.05 * scale, 0.008, rot=(0, -a, 0))
        s.rod("varilla", [(x, d, 0), (x, d, max(0.02, z - 0.16 * scale))], 0.012,
              clay("varilla", "#3b364c"))
        blocks.append(b)
    fig = minifig(s, "observador", (-1.55, -1.2, 0), facing=2.5, scale=0.9)
    sun = light(s, "AREA", (0, -1.0, 3.6), 10, (1.0, 0.82, 0.45), 3.0)

    def run(f0, f1):
        fr, ph = steps(f0, f1, 4)
        U.keys(sun.data, "energy", [(f, 10 + 190 * U.smooth((p - 0.45) / 0.45))
                                    for f, p in zip(fr, ph)], interp="LINEAR")
    return run


def grupo(s):
    _stage(s, "#3c2a22", "#201a30")
    s.ball("alfombra", (0, 0, 0.01), (1.55, 1.55, 0.02), clay("alfombra", "#6a3346", bump=0.9), 48)
    s.rod("mesa", [(0, 0, 0), (0, 0, 0.27), (0, 0, 0.31)], [0.12, 0.34, 0.32],
          clay("mesa", "#5a3421", bump=0.6), 28)
    s.ball("farol", (0, 0, 0.44), (0.085, 0.085, 0.12), glow("farol", "#ffc471", 6.0), 16)
    light(s, "POINT", (0, 0, 0.75), 55, (1.0, 0.68, 0.35), 0.2)
    shirts = ["#a7a6ab", "#7a3d4a", "#2f6a58", "#c2933f", "#4a5a94", "#8a5b9a"]
    caps = ["#24479c", "#222222", "#8a2f2f", "#2f4a2f", "#555566", "#c2933f"]
    figs = []
    for k in range(6):
        a = U.TAU * k / 6 + math.pi / 2 + 0.0
        sc = 0.78 if k == 4 else (1.12 if k in (1, 5) else 1.0)
        fig = minifig(s, f"familia_{k}", (1.0 * math.cos(a), 1.0 * math.sin(a), 0), shirts[k],
                      a - math.pi / 2, sc, caps[k])
        figs.append(fig)

    def run(f0, f1):
        for k, fig in enumerate(figs):
            anim(fig["root"], "rotation_euler", f0, f1,
                 lambda p, t, k=k: (0.07 * math.sin(t * 9.93 + k * 1.3) * (k % 2 * 0.5 + 0.5), 0,
                                    U.TAU * k / 6 + 0.06 * math.sin(t * 1.3 + k)), 3)
            anim(fig["arms"][k % 2], "rotation_euler", f0, f1,
                 lambda p, t, k=k: (-0.7 - 0.55 * max(0, math.sin(t * 2.2 + k * 2.1)), 0, 0), 3)
    return run


def decisiones(s):
    _stage(s, "#2f4434", "#131a2c", 18)
    road = clay("camino", "#c3a878", bump=0.9, variation=0.2)

    def path(pts):
        out = []
        for a, b in zip(pts, pts[1:]):
            for i in range(8):
                out.append(Vector(a).lerp(Vector(b), i / 8))
        out.append(Vector(pts[-1]))
        v, f, _ = U.tube(out, 0.26, 10)
        v = [Vector((p.x, p.y, 0.012 + p.z * 0.07)) for p in v]
        s.obj("camino", v, f, road, amp=0.008)

    path([(0, -4, 0), (0, -0.6, 0)])
    ends = [[(0, -0.6, 0), (-1.1, 0.5, 0), (-2.6, 1.0, 0), (-3.4, 2.8, 0)],
            [(0, -0.6, 0), (0.25, 0.9, 0), (-0.2, 2.2, 0), (0.1, 4.0, 0)],
            [(0, -0.6, 0), (1.2, 0.35, 0), (2.7, 0.7, 0), (3.6, 2.6, 0)]]
    for e in ends:
        path(e)
    R = U.rng(8)
    for k in range(60):
        x, y = R.uniform(-4.5, 4.5), R.uniform(-3.0, 4.2)
        if abs(x) < 0.6 or min(math.hypot(x - p[0], y - p[1]) for e in ends for p in e) < 0.75:
            continue
        s.rod("tronco", [(x, y, 0), (x, y, 0.22)], 0.04, clay("tronco", "#4a2f1f"), 8)
        s.ball("copa", (x, y, 0.42), (0.23, 0.23, 0.28), clay("copa", "#2e6b45", bump=0.8), 14, amp=0.03)
    for i, (x, y) in enumerate(((-0.95, 0.15), (0.55, 0.55), (1.0, -0.05))):
        s.rod("poste", [(x, y, 0), (x, y, 0.45)], 0.025, clay("poste", "#4a2f1f"), 8)
        s.box("senal", (0.4, 0.05, 0.14), (x, y, 0.45), road, 0.015, rot=(0, 0, (0.6, 0.0, -0.6)[i]))
    me = minifig(s, "decide", (0, -1.0, 0), facing=math.pi, scale=0.85)
    others = [minifig(s, "otro_a", (-1.6, 0.72, 0), "#7a3d4a", -2.0, 0.7, "#222222"),
              minifig(s, "otro_b", (1.7, 0.5, 0), "#2f6a58", 2.0, 0.7, "#8a2f2f")]

    def run(f0, f1):
        anim(me["root"], "rotation_euler", f0, f1,
             lambda p, t: (0, 0, math.pi + 0.75 * math.sin(min(p, 0.6) / 0.6 * U.TAU)))
        anim(me["root"], "location", f0, f1,
             lambda p, t: (0.12 * U.smooth((p - 0.65) / 0.35), -1.0 + 0.8 * U.smooth((p - 0.62) / 0.38),
                           0.03 * abs(math.sin(t * 8)) * (p > 0.62)))
        for i, o in enumerate(others):
            x, y, z = o["root"].location
            anim(o["root"], "location", f0, f1,
                 lambda p, t, x=x, y=y, i=i: (x + (-1) ** (i + 1) * 0.45 * p, y + 0.35 * p,
                                             0.025 * abs(math.sin(t * 7 + i))))
    return run


def equilibrio(s):
    _stage(s, "#34303f", "#1a2448")
    s.rod("apoyo", [(0, 0, 0), (0, 0, 0.55)], [0.42, 0.03], clay("apoyo", "#8b7a9b", bump=0.8), 20)
    beam = s.empty("viga", (0, 0, 0.6))
    plank = s.box("tabla", (3.0, 0.42, 0.11), (0, 0, 0), clay("tabla_eq", "#8a5a37", bump=0.7), 0.03, 0.006)
    plank.parent = beam
    for side, items in ((-1, [("#c96a45", 0.3), ("#d9a63c", 0.22), ("#b5524a", 0.16)]),
                        (1, [("#5c87c9", 0.34), ("#4a9a86", 0.24), ("#7a6ac0", 0.12)])):
        z = 0.055
        for color, r in items:
            o = s.ball("piedra", (side * 1.18, 0, z + r * 0.62), (r, r * 0.85, r * 0.62),
                       clay("piedra_" + color, color, bump=0.8), 22, amp=0.012)
            o.parent = beam
            z += r * 1.18
    fig = minifig(s, "equilibrista", (0, 0, 0.055), scale=0.8)
    fig["root"].parent = beam

    def run(f0, f1):
        tilt = lambda p, t: 0.19 * math.cos(t * 3.1) * (1 - U.smooth(p / 0.85)) ** 1.4
        anim(beam, "rotation_euler", f0, f1, lambda p, t: (0, tilt(p, t), 0))
        for i, a in enumerate(fig["arms"]):
            side = 1 if i == 0 else -1
            anim(a, "rotation_euler", f0, f1,
                 lambda p, t, side=side: (0, -side * (1.45 - 0.7 * U.smooth((p - 0.6) / 0.4))
                                          + tilt(p, t) * 1.6, 0))
    return run


def prioridades(s):
    """Bocina que retumba y ondas de plastilina; uno mismo, en el primer escalón."""
    _stage(s, "#241d33", "#10122a")
    m = palette()
    s.box("caja", (1.5, 0.8, 1.9), (-1.0, 0.8, 0.95), m["black"], 0.12, 0.008)
    s.donut("aro", (-1.0, 0.37, 1.02), 0.54, 0.075, m["metal"], (0, 1, 0), 48)
    cone = s.ball("cono", (-1.0, 0.40, 1.02), (0.48, 0.09, 0.48), m["vest"], 32)
    dome = s.ball("domo", (-1.0, 0.32, 1.02), (0.2, 0.12, 0.2), clay("domo", "#34333d"), 24)
    waves = [s.donut("onda", (-1.0, 0.25, 1.02), 0.3, 0.022, glow("onda", "#57b7ff", 0.6),
                     (0, 1, 0), 48) for _ in range(4)]
    for i, (h, x) in enumerate(((0.55, 1.35), (0.34, 0.8), (0.22, 1.9))):
        s.box("podio", (0.54, 0.54, h), (x, -0.1, h / 2), clay("podio", "#c2933f", bump=0.7), 0.05, 0.006)
        s.label("num", str(i + 1), (x, -0.39, h / 2), m["white"], min(0.3, h * 0.8), extrude=0.02)
    fig = minifig(s, "yo", (1.35, -0.1, 0.55), scale=0.9)
    others = [minifig(s, "ser_querido_a", (0.8, -0.1, 0.34), "#7a3d4a", 0, 0.65, "#222222"),
              minifig(s, "ser_querido_b", (1.9, -0.1, 0.22), "#2f6a58", 0, 0.6, "#8a2f2f")]

    def run(f0, f1):
        beat = 60 / 94.85
        hit = lambda t: math.exp(-((t % beat) / beat) * 6)
        for o, base in ((cone, (1, 1, 1)), (dome, (1, 1, 1))):
            anim(o, "scale", f0, f1, lambda p, t: (1 + 0.09 * hit(t), 1 + 0.9 * hit(t), 1 + 0.09 * hit(t)))
        for i, w in enumerate(waves):
            phase = lambda t, i=i: ((t / (beat * 4)) + i / 4) % 1.0
            anim(w, "scale", f0, f1, lambda p, t, ph=phase: (1 + 1.3 * ph(t), max(0.05, 1 - ph(t)) * 0.6,
                                                             1 + 1.3 * ph(t)))
            anim(w, "location", f0, f1, lambda p, t, ph=phase: (-1.0, 0.25 - 1.1 * ph(t), 1.02))
        anim(fig["root"], "location", f0, f1,
             lambda p, t: (1.35, -0.1, 0.55 + 0.05 * hit(t)))
    return run


def futuro(s):
    _stage(s, "#283046", "#141a3a", 18)
    road = clay("ruta", "#8c8598", bump=0.9)
    for i in range(16):
        s.box("losa", (0.85, 0.42, 0.04), (0.16 * math.sin(i * 0.8), -2.0 + 0.5 * i, 0.02), road,
              0.015, 0.008)
    portal = s.donut("portal", (0, 5.4, 1.35), 1.0, 0.12, glow("portal", "#8fd0ff", 2.5), (0, 1, 0), 48)
    s.ball("horizonte", (0, 5.55, 1.35), (0.92, 0.05, 0.92), glow("horizonte", "#cfeaff", 0.8), 32)
    face = clay("esfera", "#e7ddc6", bump=0.3)
    s.donut("reloj_aro", (-1.0, -0.4, 1.0), 0.48, 0.07, palette()["gold"], (0, 1, 0), 48)
    s.ball("reloj", (-1.0, -0.36, 1.0), (0.46, 0.05, 0.46), face, 40)
    s.rod("reloj_pie", [(-1.0, -0.35, 0.0), (-1.0, -0.35, 0.5)], 0.05, palette()["gold"])
    for k in range(12):
        a = U.TAU * k / 12
        s.ball("hora", (-1.0 + 0.37 * math.sin(a), -0.415, 1.0 + 0.37 * math.cos(a)),
               (0.022, 0.012, 0.022), palette()["black"], 8)
    hands = []
    for length, r in ((0.32, 0.016), (0.22, 0.024)):
        e = s.empty("eje", (-1.0, -0.43, 1.0))
        h = s.rod("aguja", [(0, 0, 0), (0, 0, length)], r, palette()["black"])
        h.parent = e
        hands.append(e)
    fig = minifig(s, "presente", (0.35, -0.9, 0), facing=math.pi, scale=1.0)

    def run(f0, f1):
        anim(hands[0], "rotation_euler", f0, f1, lambda p, t: (0, math.floor(t * 2) * U.TAU / 30, 0))
        anim(hands[1], "rotation_euler", f0, f1, lambda p, t: (0, 2.2 + t * 0.03, 0), 6)
        anim(fig["root"], "rotation_euler", f0, f1,
             lambda p, t: (0, 0, math.pi * (1 - U.smooth((p - 0.45) / 0.3))))
    return run


def interior(s):
    _stage(s, "#0b0a18", "#07060f", 24)
    rings = []
    for k in range(16):
        col = ["#342a62", "#27447a", "#1f5f7c", "#4a2f68"][k % 4]
        o = s.donut("anillo", (0, -1.6 + 0.62 * k, 1.5), 1.45 - 0.035 * k, 0.17,
                    clay(f"anillo_{k % 4}", col, bump=0.9), (0, 1, 0), 40)
        o.data.vertices.foreach_set("co", [c for v in U.lumpy([x.co for x in o.data.vertices], 0.05, 3.0, k)
                                           for c in v])
        rings.append(o)
        if k % 2:
            light(s, "POINT", (0.7 * math.cos(k), -1.3 + 0.62 * k, 1.5 + 0.7 * math.sin(k)), 8,
                  (0.45, 0.65, 1.0), 0.15, (0, -1.3 + 0.62 * k, 1.5))
    core = s.ball("nucleo", (0, 8.6, 1.5), (0.45,) * 3, glow("nucleo", "#ffdda3", 7.0), 24)
    fig = minifig(s, "buzo", (0, 1.2, 1.1), scale=0.65)

    def run(f0, f1):
        for i, r in enumerate(rings):
            anim(r, "rotation_euler", f0, f1, lambda p, t, i=i: (0, t * 0.22 * (-1) ** i, 0))
        anim(fig["root"], "location", f0, f1,
             lambda p, t: (0.12 * math.sin(t * 1.4), 1.0 + 1.6 * p, 1.1 + 0.1 * math.sin(t * 2)))
        anim(fig["root"], "rotation_euler", f0, f1,
             lambda p, t: (0.25 * math.sin(t), 0.2 * math.sin(t * 0.8), math.pi))
    return run


def alas(s):
    _stage(s, "#27324f", "#17224a")
    fig = minifig(s, "brote", (0, 0, 0.45), scale=1.05)
    s.ball("pedestal", (0, 0, 0.2), (0.6, 0.5, 0.26), clay("roca", "#4c4a66", bump=0.9), 28, amp=0.02)
    wings = []
    for side in (1, -1):
        e = s.empty("ala", (side * 0.14, 0.16, 1.05))
        for k in range(11):
            a = math.radians(62 - 10.5 * k)
            length = 1.25 - 0.072 * k
            pts = [(side * length * u * math.cos(a), 0.012 * k,
                    length * u * math.sin(a) + 0.12 * math.sin(math.pi * u)) for u in
                   [i / 12 for i in range(13)]]
            radii = [0.03 + 0.07 * math.sin(math.pi * min(1, i / 12 * 0.93 + 0.04)) for i in range(13)]
            feather = s.obj("pluma", *U.tube(pts, radii, 12)[:2],
                            clay(f"pluma_{k % 2}", ["#e6e2da", "#9fc7ee"][k % 2], bump=0.6))
            feather.parent = e
        wings.append((e, side))
    tool = s.empty("tijeras", (1.9, -0.25, 1.9))
    metal = palette()["metal"]
    blades = []
    for side in (1, -1):
        piv = s.empty("hoja_tijera", (0, 0, 0))
        piv.parent = tool
        for o in (s.rod("filo", [(0, 0, 0), (-0.45, 0, 0)], [0.035, 0.004], metal),
                  s.donut("ojo_tijera", (0.2, 0, side * 0.09), 0.09, 0.025,
                          clay("mango", "#8a2f2f"), (0, 1, 0), 20),
                  s.rod("cuello", [(0, 0, 0), (0.14, 0, side * 0.06)], 0.028, metal)):
            o.parent = piv
        blades.append((piv, side))
    light(s, "POINT", (0, 0.7, 1.5), 45, (0.6, 0.82, 1.0), 0.4)

    def run(f0, f1):
        for e, side in wings:
            anim(e, "rotation_euler", f0, f1,
                 lambda p, t, side=side: (0, side * (0.85 * (1 - U.smooth(p / 0.6))
                                                     - 0.1 * math.sin(t * 3.4)), 0))
            anim(e, "scale", f0, f1, lambda p, t: (0.4 + 0.6 * U.smooth(p / 0.55),) * 3)
        anim(tool, "location", f0, f1,
             lambda p, t: (1.9 - 0.75 * math.sin(math.pi * min(1, p * 1.25)) + 2.5 * U.smooth((p - 0.72) / .28),
                           -0.25, 1.9 + 1.2 * U.smooth((p - 0.72) / .28)))
        for piv, side in blades:
            anim(piv, "rotation_euler", f0, f1,
                 lambda p, t, side=side: (0, side * (0.1 + 0.28 * abs(math.sin(t * 5))), 0))
        anim(fig["root"], "location", f0, f1,
             lambda p, t: (0, 0, 0.45 + 0.28 * U.smooth((p - 0.5) / 0.5)))
    return run


def build_all(parent_col):
    out = {}
    for name in NAMES:
        s = Set(name, parent_col, anchor(name))
        out[name] = (s, globals()[name](s))
    return out
