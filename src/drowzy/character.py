"""Modelo de Drowzy JG: cabeza, rostro, cabello, vestuario, cadena y gorra.

Coordenadas en metros. El personaje mira hacia -Y y mide unos 1,70 m.
"""
import math

import bpy
from mathutils import Vector

from . import util as U
from .materials import clay, palette
from .rig import FINGERS, blend_chain, bone_table, build_armature, rigid, side, skin

HC = Vector((0.0, 0.0, 1.462))  # centro de la cabeza
RX, RY, RZ = 0.137, 0.123, 0.147
MOUTH_Z = 1.386

# visema: (semiancho, apertura sup., apertura inf., proyección, comisuras)
VISEMES = {
    "A": (0.029, 0.007, 0.022, 0.002, 0.0),
    "E": (0.035, 0.005, 0.010, 0.000, 0.002),
    "I": (0.037, 0.003, 0.006, 0.000, 0.003),
    "O": (0.018, 0.010, 0.016, 0.008, 0.0),
    "U": (0.014, 0.005, 0.008, 0.011, 0.0),
    "MBP": (0.028, -0.001, -0.001, -0.002, 0.0),
    "FV": (0.029, 0.004, 0.001, 0.001, 0.0),
    "L": (0.028, 0.006, 0.012, 0.000, 0.0),
    "S": (0.035, 0.003, 0.004, 0.001, 0.001),
    "TD": (0.030, 0.004, 0.008, 0.000, 0.0),
    "OPEN": (0.027, 0.004, 0.010, 0.001, 0.0),
}
SMILE = (0.038, 0.000, 0.001, 0.0, 0.009)
NEUTRAL = (0.029, 0.0, 0.0, 0.0, -0.001)


def head_point(d):
    x, y, z = d
    t = max(0.0, -z)
    px = x * RX * (1 - 0.29 * t ** 1.8)
    py = y * RY * (1 - 0.12 * t * t)
    if y < 0:
        py = py * 0.93 - 0.012 * math.exp(-((z + 0.85) / 0.15) ** 2) * (-y)
    p = HC + Vector((px, py, z * RZ))
    if y < 0:  # cuencas de los ojos
        for s in (1, -1):
            r = math.hypot(p.x - 0.056 * s, p.z - 1.458)
            p.y += 0.011 * U.smooth(1 - r / 0.042)
    return p


def face_y(x, z):
    zn = (z - HC.z) / RZ
    t = max(0.0, -zn)
    xd = x / (RX * (1 - 0.29 * t ** 1.8))
    yd = -math.sqrt(max(0.05, 1 - xd * xd - zn * zn))
    return yd * RY * (1 - 0.12 * t * t) * 0.93 - 0.012 * math.exp(-((zn + 0.85) / 0.15) ** 2) * (-yd)


class Builder:
    def __init__(self, col, rig):
        self.col, self.rig, self.m = col, rig, palette()

    def part(self, name, verts, faces, mat, bone=None, weights=None, smooth_shade=True,
             rough=0.0, seed=1):
        if rough:
            verts = U.lumpy(verts, rough, 16.0, seed)
        ob = U.mesh(f"Drowzy_{name}", verts, faces, self.col, mat, smooth_shade)
        if bone:
            rigid(ob, self.rig, bone)
        else:
            skin(ob, self.rig, weights)
        return ob


def _head(b):
    verts, faces = U.ellipsoid((0, 0, 0), (1, 1, 1), 64, 48)
    pts = U.lumpy([head_point(v.normalized()) for v in verts], 0.0007, 30, 4)
    weights = []
    for p in pts:
        j = U.smooth((1.392 - p.z) / 0.045) * U.smooth((-p.y - 0.02) / 0.06)
        weights.append({"jaw": j, "head": 1 - j})
    b.part("Cabeza", pts, faces, b.m["skin"], weights=weights)

    v, f, t = U.tube([(0, 0.012, 1.23), (0, 0.012, 1.30), (0, 0.004, 1.38)], [0.052, 0.045, 0.05], 20)
    b.part("Cuello", v, f, b.m["skin"],
           weights=[blend_chain(k, ["spine2", "neck", "head"], [0.15, 0.85]) for k in t])

    # Nariz: puente, punta y aletas.
    y0 = face_y(0, 1.452)
    nose = [U.tube([(0, y0 + 0.004, 1.462), (0, face_y(0, 1.44) - 0.008, 1.44),
                    (0, face_y(0, 1.428) - 0.014, 1.428)], [0.006, 0.0095, 0.0125], 14)[:2],
            U.ellipsoid((0, face_y(0, 1.426) - 0.012, 1.426), (0.0145, 0.014, 0.012), 16, 10)]
    for s in (1, -1):
        nose.append(U.ellipsoid((0.0115 * s, face_y(0.012, 1.424) - 0.005, 1.423),
                                (0.0085, 0.009, 0.0078), 12, 8))
    b.part("Nariz", *U.merge(nose), b.m["skin"], bone="head")

    for s in (1, -1):
        ear = U.merge([U.ellipsoid((0.136 * s, 0.012, 1.448), (0.016, 0.026, 0.036), 20, 14),
                       U.torus((0.148 * s, 0.009, 1.45), 0.019, 0.006, (1, 0, 0), 20, 8, 1.35)])
        b.part(f"Oreja_{'L' if s > 0 else 'R'}", *ear, b.m["skin"], bone="head")


def _cap_shell(center, radii, lat0, lat1, lon0=-105, lon1=105, n=24, m=10):
    """Casquete frontal de elipsoide (párpado). lon 0 apunta a -Y."""
    rings = []
    for i in range(m + 1):
        la = math.radians(lat0 + (lat1 - lat0) * i / m)
        rings.append([Vector(center) + Vector((radii[0] * math.cos(la) * math.sin(math.radians(lon)),
                                               -radii[1] * math.cos(la) * math.cos(math.radians(lon)),
                                               radii[2] * math.sin(la)))
                      for lon in (lon0 + (lon1 - lon0) * k / (n - 1) for k in range(n))])
    return U.loft(rings, closed=False, cap=False)


def _eyes(b):
    for s in "LR":
        x = side(s) * 0.056
        c = Vector((x, -0.092, 1.458))
        b.part(f"Ojo_{s}", *U.ellipsoid(c, (0.031, 0.026, 0.0235), 28, 18), b.m["eyew"], bone="head")
        iris = U.ellipsoid(c + Vector((0, -0.0243, -0.001)), (0.0136, 0.0042, 0.0142), 20, 12)
        b.part(f"Iris_{s}", *iris, b.m["iris"], bone=f"eye.{s}")
        spark = U.ellipsoid(c + Vector((0.0045, -0.0281, 0.0012)), (0.0027, 0.0009, 0.0027), 8, 6)
        b.part(f"Brillo_{s}", *spark, b.m["white"], bone=f"eye.{s}")
        r = (0.0340, 0.0308, 0.0300)
        b.part(f"Parpado_sup_{s}", *_cap_shell(c, r, 8, 88), b.m["skin"], bone=f"lid.up.{s}")
        edge = [c + Vector((r[0] * math.cos(math.radians(8)) * math.sin(math.radians(a)),
                            -r[1] * math.cos(math.radians(8)) * math.cos(math.radians(a)),
                            r[2] * math.sin(math.radians(8)))) for a in range(-78, 79, 12)]
        v, f, _ = U.tube(edge, [0.0016] + [0.0028] * (len(edge) - 2) + [0.0016], 8)
        b.part(f"Linea_parpado_{s}", v, f, b.m["hair"], bone=f"lid.up.{s}")
        b.part(f"Parpado_inf_{s}", *_cap_shell(c, (0.0333, 0.0302, 0.0294), -88, -34),
               b.m["skin"], bone=f"lid.lo.{s}")
        # Cejas gruesas, algo caídas hacia el exterior.
        pts, radii = [], []
        for i in range(9):
            k = i / 8
            bx = side(s) * U.lerp(0.020, 0.096, k)
            bz = 1.4945 + 0.012 * math.sin(math.pi * k * 0.85) + 0.001 * k
            pts.append((bx, face_y(bx, bz) - 0.0075, bz))
            radii.append(0.0062 + 0.0032 * math.sin(math.pi * min(1, k * 1.2 + 0.1)) * (1 - 0.5 * k))
        v, f, _ = U.tube(pts, radii, 10)
        b.part(f"Ceja_{s}", v, f, b.m["hair"], bone=f"brow.{s}", rough=0.0008)


def _mouth_verts(p):
    w, ht, hb, pout, corner = p
    n = 17

    def curve(sign, h, push, dz=0.0):
        pts = []
        for i in range(n):
            u = -1 + 2 * i / (n - 1)
            x = u * w
            z = MOUTH_Z + corner * u * u + sign * h * max(0.0, 1 - u * u) ** 0.65 + dz
            pts.append(Vector((x, face_y(x, z) - push - pout * (1 - u * u), z)))
        return pts

    taper = [0.45 + 0.55 * math.sin(math.pi * (i + 0.6) / (n + 0.2)) for i in range(n)]
    up = curve(1, ht, 0.0026, 0.0016)
    lo = curve(-1, hb, 0.0026, -0.0022)
    vu, fu, _ = U.tube(up, [0.0042 * t for t in taper], 8)
    vl, fl, _ = U.tube(lo, [0.0052 * t for t in taper], 8)
    hole = U.loft([curve(1, ht, 0.0015), curve(1, (ht - hb) / 2, 0.0004), curve(-1, hb, 0.0015)],
                  closed=False, cap=False)
    th = max(0.0004, min(0.0062, (ht + hb) * 0.45))
    teeth = U.loft([[q + Vector((0, -0.0009, -0.0006)) for q in curve(1, ht, 0.0014)[3:-3]],
                    [q + Vector((0, -0.0009, -th)) for q in curve(1, ht, 0.0014)[3:-3]]],
                   closed=False, cap=False)
    groups = [(vu, fu, 0), (vl, fl, 0), (hole[0], hole[1], 1), (teeth[0], teeth[1], 2)]
    verts, faces, midx = [], [], []
    for v, f, mi in groups:
        base = len(verts)
        verts += v
        faces += [tuple(i + base for i in face) for face in f]
        midx += [mi] * len(f)
    return verts, faces, midx


def _mouth(b):
    verts, faces, midx = _mouth_verts(NEUTRAL)
    ob = U.mesh("Drowzy_Boca", verts, faces, b.col, None, True)
    for key in ("lip", "mouth", "teeth"):
        ob.data.materials.append(b.m[key])
    ob.data.polygons.foreach_set("material_index", midx)
    ob.shape_key_add(name="Neutro", from_mix=False)
    for name, params in list(VISEMES.items()) + [("Sonrisa", SMILE)]:
        sk = ob.shape_key_add(name=name, from_mix=False)
        flat = [c for v in _mouth_verts(params)[0] for c in v]
        sk.data.foreach_set("co", flat)
        sk.value = 0.0  # Blender 5 crea las claves con valor 1
    rigid(ob, b.rig, "head")
    return ob


def _curl(r, tube_r, turns, height, n=15, m=6):
    pts = [(r * math.cos(U.TAU * turns * i / (n - 1)), r * math.sin(U.TAU * turns * i / (n - 1)),
            height * i / (n - 1)) for i in range(n)]
    radii = [tube_r * (1 - 0.45 * (i / (n - 1)) ** 3) for i in range(n)]
    v, f, _ = U.tube(pts, radii, m)
    return v, f


def _hair(b):
    R = U.rng(1707)
    golden = math.pi * (3 - math.sqrt(5))
    low, top = [], []
    N = 900
    for i in range(N):
        z = 1 - 2 * (i + 0.5) / N
        rad = math.sqrt(1 - z * z)
        d = Vector((rad * math.cos(golden * i), rad * math.sin(golden * i), z))
        p = head_point(d)
        front, back = d.y < -0.45, d.y > 0.25
        limit = 1.545 if front else (1.368 if back else 1.492)
        if not front and not back:  # zona de la oreja
            limit = 1.487 if abs(d.y) < 0.3 else 1.45
        if p.z < limit + R.uniform(-0.008, 0.008):
            continue
        normal = (p - HC).normalized()
        lift = R.uniform(0.006, 0.026) + (0.012 if d.z > 0.5 else 0) + 0.012 * abs(d.x)
        rot = Vector((0, 0, 1)).rotation_difference(
            (normal + Vector((R.uniform(-.7, .7), R.uniform(-.7, .7), R.uniform(-.9, .3)))).normalized())
        cv, cf = _curl(R.uniform(0.0105, 0.0165), R.uniform(0.0074, 0.0096), R.uniform(1.2, 1.9),
                       R.uniform(0.016, 0.03))
        pos = p + normal * lift
        curl = ([rot @ v + pos for v in cv], cf)
        cap_line = 1.545 - 0.25 * max(0.0, d.y) * 0.12
        (top if p.z > cap_line else low).append(curl)
    # Parte posterior larga (mullet) y mechones laterales.
    for row, (z, spread, count, y) in enumerate([(1.385, 112, 17, 0.094), (1.352, 95, 14, 0.092),
                                                  (1.318, 78, 11, 0.085), (1.29, 55, 7, 0.08)]):
        for k in range(count):
            a = math.radians(-spread + 2 * spread * k / (count - 1))
            pos = Vector((0.128 * math.sin(a) * (1 - 0.07 * row), 0.012 + y * math.cos(a), z))
            rot = Vector((0, 0, 1)).rotation_difference(
                Vector((math.sin(a) * 0.55, math.cos(a) * 0.55 + R.uniform(-.2, .2), -1)).normalized())
            cv, cf = _curl(R.uniform(0.010, 0.0145), R.uniform(0.0068, 0.0085), R.uniform(1.3, 1.8),
                           R.uniform(0.026, 0.042))
            low.append(([rot @ v + pos + Vector((R.uniform(-.006, .006), 0, R.uniform(-.008, .008)))
                         for v in cv], cf))
    # Flequillo que asoma bajo la gorra.
    for k in range(11):
        x = -0.095 + 0.019 * k + R.uniform(-0.004, 0.004)
        z = 1.536 + R.uniform(-0.004, 0.006)
        pos = Vector((x, face_y(x, z) - 0.006, z))
        rot = Vector((0, 0, 1)).rotation_difference(
            Vector((x * 3 + R.uniform(-.5, .5), -0.35, -0.5)).normalized())
        cv, cf = _curl(0.0085, 0.0058, 1.4, 0.014)
        low.append(([rot @ v + pos for v in cv], cf))

    base_v, base_f = U.ellipsoid((0, 0, 0), (1, 1, 1), 40, 30)
    keep = {}
    for i, v in enumerate(base_v):
        d = v.normalized()
        p = head_point(d)
        lim = 1.555 if d.y < -0.45 else (1.38 if d.y > 0.25 else 1.50)
        keep[i] = HC + (p - HC) * (1.06 if p.z >= lim else 0.93)
    b.part("Cabello_base", [keep[i] for i in range(len(base_v))], base_f, b.m["hair"], bone="head")
    b.part("Cabello", *U.merge(low), b.m["hair"], bone="head")
    crown = b.part("Cabello_superior", *U.merge(top), b.m["hair"], bone="head")
    crown.hide_render = True
    crown.hide_viewport = True


def _cap(b):
    c = Vector((0, 0.006, 1.538))
    rad = (0.150, 0.152, 0.112)
    rings = []
    for i in range(13):
        la = math.radians(-4 + 93 * i / 12)
        rings.append(U.ring(c + Vector((0, 0, rad[2] * math.sin(la))),
                            rad[0] * max(0.02, math.cos(la)), rad[1] * max(0.02, math.cos(la)), 48))
    b.part("Gorra_copa", *U.loft(rings, cap=False), b.m["cap"], bone="cap", rough=0.0012)
    parts = [U.torus((c.x, c.y, c.z - 0.006), 0.1495, 0.0052, (0, 0, 1), 56, 8, 0.99),
             U.ellipsoid((0, c.y, c.z + rad[2] + 0.002), (0.014, 0.014, 0.008), 14, 8)]
    for a in range(6):  # costuras
        ang = U.TAU * a / 6 + math.pi / 6
        path = [c + Vector((rad[0] * 1.004 * math.cos(math.radians(l)) * math.cos(ang),
                            rad[1] * 1.004 * math.cos(math.radians(l)) * math.sin(ang),
                            rad[2] * 1.004 * math.sin(math.radians(l)))) for l in range(0, 91, 10)]
        parts.append(U.tube(path, 0.0022, 6)[:2])
    b.part("Gorra_costuras", *U.merge(parts), b.m["cap"], bone="cap")

    def brim(dz):
        rows = []
        for j in range(8):
            k = j / 7
            row = []
            for i in range(29):
                a = math.radians(-62 + 124 * i / 28)
                ext = k * 0.070 * max(0.0, math.cos(a * 1.35)) ** 0.45
                r = 0.147 + ext
                row.append(Vector((r * math.sin(a), c.y - r * math.cos(a),
                                   c.z - 0.004 - 0.020 * (math.sin(a) ** 2) - 0.006 * k + dz)))
            rows.append(row)
        return rows

    top, bot = brim(0.006), brim(-0.005)
    edge = U.tube([r for r in top[-1]], 0.0062, 8)[:2]
    b.part("Gorra_visera", *U.merge([U.loft(top, False, False), U.loft(bot, False, False), edge]),
           b.m["cap"], bone="cap")
    b.part("Gorra_cierre", *U.box((0.075, 0.012, 0.014), (0, c.y + 0.151, 1.543), 0.004),
           b.m["white"], bone="cap")

    txt = U.text("zzz_tmp", "zZZ", b.col, b.m["white"], size=0.062, extrude=0.002, bevel=0.0012,
                 offset=0.0009)
    deps = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(txt.evaluated_get(deps))
    bpy.data.objects.remove(txt)
    verts, faces = [], [tuple(p.vertices) for p in me.polygons]
    for v in me.vertices:
        x, h, depth = v.co.x, v.co.y, v.co.z
        z = 1.588 + h
        la = math.asin(min(1.0, (z - c.z) / rad[2]))
        cl = math.cos(la)
        y = c.y - rad[1] * cl * math.sqrt(max(0.05, 1 - (x / (rad[0] * cl)) ** 2))
        verts.append(Vector((x, y - 0.0035 - depth, z)))
    bpy.data.meshes.remove(me)
    b.part("Gorra_logo_zZZ", verts, faces, b.m["white"], bone="cap", smooth_shade=False)


def _torso_weights(verts):
    return [blend_chain(v.z, ["pelvis", "spine1", "spine2"], [0.96, 1.08], 0.05) for v in verts]


PROFILE = [(0.855, 0.134, 0.096), (0.885, 0.134, 0.097), (0.93, 0.124, 0.090), (1.00, 0.122, 0.088),
           (1.08, 0.132, 0.094), (1.16, 0.150, 0.099), (1.205, 0.160, 0.094), (1.235, 0.145, 0.084),
           (1.262, 0.085, 0.070), (1.278, 0.052, 0.052)]


def _profile(z):
    for (z0, x0, y0), (z1, x1, y1) in zip(PROFILE, PROFILE[1:]):
        if z <= z1:
            k = max(0.0, (z - z0) / (z1 - z0))
            return U.lerp(x0, x1, k), U.lerp(y0, y1, k)
    return PROFILE[-1][1:]


def _clothes(b):
    rings = [U.ring((0, 0.01, z), rx, ry, 40) for z, rx, ry in PROFILE]
    v, f = U.loft(rings, cap=False)
    v = U.lumpy(v, 0.0028, 22, 2)
    b.part("Sudadera", v, f, b.m["hoodie"], weights=_torso_weights(v))

    # Capucha: rollo alrededor del cuello y bolsa en la espalda.
    half = [(0.030, -0.078, 1.212), (0.078, -0.052, 1.250), (0.098, 0.012, 1.270),
            (0.072, 0.082, 1.268), (0.0, 0.104, 1.264)]
    path = half + [(-x, y, z) for x, y, z in reversed(half[:-1])]
    hv, hf, _ = U.tube(path, [0.017, 0.028, 0.036, 0.044, 0.05, 0.044, 0.036, 0.028, 0.017], 16)
    sack = U.ellipsoid((0, 0.104, 1.185), (0.094, 0.046, 0.090), 24, 16)
    hood_v, hood_f = U.merge([(hv, hf), sack])
    b.part("Capucha", U.lumpy(hood_v, 0.004, 18, 5), hood_f, b.m["hoodie"], bone="spine2")
    cords = []
    for s in (1, -1):
        cords.append(U.tube([(0.028 * s, -0.082, 1.215), (0.047 * s, -0.098, 1.15),
                             (0.052 * s, -0.097, 1.07)], 0.0042, 8)[:2])
        cords.append(U.ellipsoid((0.052 * s, -0.097, 1.062), (0.007, 0.007, 0.012), 8, 6))
    b.part("Cordones", *U.merge(cords), b.m["hoodie"], bone="spine2")

    # Chaleco acolchado, abierto por delante.
    gap = 27
    a0, a1 = math.radians(270 + gap), math.radians(270 - gap + 360)

    def vest_ring(z, extra):
        rx, ry = _profile(z)
        return U.ring((0, 0.012, z), rx + extra, ry + extra, 44, a0=a0, a1=a1)

    zs = [0.905 + (1.232 - 0.905) * i / 40 for i in range(41)]
    vest = [vest_ring(z, 0.016 + 0.022 * abs(math.sin(math.pi * (z - 0.905) / 0.0654)) ** 0.45)
            for z in zs]
    vv, vf = U.loft(vest, closed=False, cap=False)
    vv = U.lumpy(vv, 0.0016, 30, 3)
    b.part("Chaleco", vv, vf, b.m["vest"], weights=_torso_weights(vv))
    trims = []
    for idx in (0, -1):
        trims.append(U.tube([r[idx] for r in vest], 0.011, 10)[:2])
    trims.append(U.tube(vest[0], 0.012, 10)[:2])
    trims.append(U.tube(vest_ring(1.234, 0.017), 0.017, 10)[:2])
    tv, tf = U.merge(trims)
    b.part("Chaleco_bordes", tv, tf, b.m["vest"], weights=_torso_weights(tv))

    for s in "LR":
        x = side(s)
        keyp = [(0.128, 0.012, 1.212), (0.170, 0.014, 1.165), (0.215, 0.020, 1.085),
                (0.255, 0.027, 1.005), (0.281, 0.014, 0.945), (0.308, -0.002, 0.875),
                (0.326, -0.012, 0.822)]
        radii = [0.051, 0.053, 0.048, 0.044, 0.045, 0.040, 0.033]
        path, rr = [], []
        for i in range(len(keyp) - 1):
            for k in range(6):
                t = k / 6
                path.append(Vector(keyp[i]).lerp(Vector(keyp[i + 1]), t))
                rr.append(U.lerp(radii[i], radii[i + 1], t))
        path.append(Vector(keyp[-1]))
        rr.append(radii[-1])
        rr = [r + 0.0045 * math.sin(i * 1.75) * U.smooth((i - 14) / 8) for i, r in enumerate(rr)]
        path = [Vector((p.x * x, p.y, p.z)) for p in path]
        av, af, t = U.tube(path, rr, 20)
        av = U.lumpy(av, 0.0022, 25, 6)
        b.part(f"Manga_{s}", av, af, b.m["hoodie"],
               weights=[blend_chain(k, [f"upper_arm.{s}", f"forearm.{s}"], [0.5], 0.09) for k in t])
        cuff = U.tube([(0.323 * x, -0.011, 0.832), (0.3315 * x, -0.016, 0.797)], [0.030, 0.027], 20)
        b.part(f"Puno_{s}", cuff[0], cuff[1], b.m["hoodie"], bone=f"forearm.{s}")

    # Pantalón ancho.
    hips = [U.ring((0, 0.01, z), rx, ry, 32) for z, rx, ry in
            [(0.905, 0.118, 0.085), (0.86, 0.134, 0.096), (0.79, 0.146, 0.092), (0.745, 0.11, 0.07)]]
    hv, hf = U.loft(hips)
    b.part("Pantalon_cadera", U.lumpy(hv, 0.0025, 22, 8), hf, b.m["jeans"], bone="pelvis")
    for s in "LR":
        x = side(s)
        keyp = [(0.064, 0.01, 0.86), (0.084, 0.006, 0.70), (0.106, -0.004, 0.47),
                (0.118, 0.004, 0.27), (0.124, 0.006, 0.13), (0.126, -0.002, 0.088)]
        radii = [0.082, 0.090, 0.086, 0.096, 0.106, 0.098]
        path, rr = [], []
        for i in range(len(keyp) - 1):
            for k in range(8):
                t = k / 8
                p = Vector(keyp[i]).lerp(Vector(keyp[i + 1]), t)
                path.append(p)
                rr.append(U.lerp(radii[i], radii[i + 1], t))
        path.append(Vector(keyp[-1]))
        rr.append(radii[-1])
        rr = [r + (0.006 * math.sin(p.z * 120) if p.z < 0.27 else 0.0025 * math.sin(p.z * 60))
              for r, p in zip(rr, path)]
        path = [Vector((p.x * x, p.y, p.z)) for p in path]
        lv, lf, t = U.tube(path, rr, 24)
        lv = U.lumpy(lv, 0.004, 17, 9)
        ws = []
        for v in lv:
            if v.z > 0.66:
                k = U.smooth((0.86 - v.z) / 0.14)
                ws.append({"pelvis": 1 - k, f"thigh.{s}": k})
            else:
                k = U.smooth((0.53 - v.z) / 0.12)
                ws.append({f"thigh.{s}": 1 - k, f"shin.{s}": k})
        b.part(f"Pantalon_pierna_{s}", lv, lf, b.m["jeans"], weights=ws)
        pocket = U.box((0.012, 0.085, 0.095), (0.180 * x, 0.004, 0.60), 0.005)
        b.part(f"Bolsillo_{s}", *pocket, b.m["jeans"], bone=f"thigh.{s}")

        # Zapatillas.
        cx = 0.122 * x
        sole = U.box((0.128, 0.245, 0.040), (cx, -0.052, 0.022), 0.018, 4)
        upper = U.box((0.116, 0.195, 0.068), (cx, -0.035, 0.069), 0.032, 4)
        collar = U.torus((cx, 0.017, 0.092), 0.037, 0.014, (0, 0, 1), 24, 8)
        b.part(f"Suela_{s}", *sole, b.m["shoew"], bone=f"foot.{s}")
        b.part(f"Zapatilla_{s}", *U.merge([upper, collar]), b.m["shoeb"], bone=f"foot.{s}")
        white = [U.ellipsoid((cx, -0.128, 0.052), (0.060, 0.048, 0.031), 20, 12),
                 U.box((0.006, 0.09, 0.022), (cx + 0.058 * x, -0.03, 0.064), 0.002)]
        for k in range(3):
            yy = -0.084 + 0.026 * k
            white.append(U.tube([(cx - 0.027, yy, 0.104), (cx + 0.027, yy - 0.006, 0.104)],
                                0.0042, 8)[:2])
        b.part(f"Puntera_{s}", *U.merge(white), b.m["shoew"], bone=f"foot.{s}")


def _hands(b):
    table = bone_table()
    for s in "LR":
        x = side(s)
        palm_v, palm_f = U.box((0.027, 0.086, 0.074), (0.341 * x, -0.020, 0.772), 0.013, 4)
        wrist = U.tube([(0.328 * x, -0.014, 0.815), (0.338 * x, -0.018, 0.785)], [0.025, 0.027], 14)
        b.part(f"Palma_{s}", *U.merge([(palm_v, palm_f), wrist[:2]]), b.m["skin"],
               bone=f"hand.{s}", rough=0.0007)
        for fn in FINGERS + ("thumb",):
            rad = 0.0122 if fn == "thumb" else (0.0098 if fn == "pinky" else 0.0108)
            for seg in ("01", "02"):
                head, tail = Vector(table[f"{fn}.{seg}.{s}"][0]), Vector(table[f"{fn}.{seg}.{s}"][1])
                r1 = rad * (1.05 if seg == "01" else 0.96)
                v, f, _ = U.tube([head, head.lerp(tail, 0.5), tail], [r1, r1 * 0.94, r1 * 0.92], 12)
                joint = U.ellipsoid(head, (r1, r1, r1), 10, 8)
                tip = U.ellipsoid(tail, (r1 * 0.92,) * 3, 10, 8)
                b.part(f"Dedo_{fn}_{seg}_{s}", *U.merge([(v, f), joint, tip]), b.m["skin"],
                       bone=f"{fn}.{seg}.{s}")


def _chain(b):
    half = [(0.0, 0.066, 1.292), (0.046, 0.044, 1.292), (0.062, -0.012, 1.285),
            (0.056, -0.072, 1.248), (0.042, -0.100, 1.200), (0.022, -0.110, 1.150),
            (0.004, -0.113, 1.118)]
    for s in (1, -1):
        pts = [Vector((x * s, y, z)) for x, y, z in half]
        links, ws = [], []
        dist, k = 0.0, 0
        for a, c in zip(pts, pts[1:]):
            seg = c - a
            while dist < seg.length:
                p = a + seg * (dist / seg.length)
                d = seg.normalized()
                out = Vector((p.x, p.y - 0.01, 0)).normalized()
                normal = d.cross(out).normalized() if k % 2 else (out - d * out.dot(d)).normalized()
                v, f = _link(p, d, normal)
                w = U.smooth((1.21 - p.z) / 0.09)
                links.append((v, f))
                ws += [{"spine2": 1 - w, "pendant": w}] * len(v)
                dist += 0.0125
                k += 1
            dist -= seg.length
        v, f = U.merge(links)
        b.part(f"Cadena_{'L' if s > 0 else 'R'}", v, f, b.m["gold"], weights=ws)
    y, z = -0.116, 1.082
    plate = U.box((0.068, 0.012, 0.050), (0, y, z), 0.005)
    frame = [U.tube([(px, y - 0.007, pz), (qx, y - 0.007, qz)], 0.0035, 8)[:2]
             for (px, pz), (qx, qz) in [((-0.031, z - 0.022), (0.031, z - 0.022)),
                                        ((0.031, z - 0.022), (0.031, z + 0.022)),
                                        ((0.031, z + 0.022), (-0.031, z + 0.022)),
                                        ((-0.031, z + 0.022), (-0.031, z - 0.022))]]
    bail = U.torus((0, y, z + 0.032), 0.008, 0.0032, (1, 0, 0), 14, 8)
    b.part("Dije_placa", *U.merge([plate]), clay("oro_fondo", "#6e4a14", rough=0.45, metallic=0.9),
           bone="pendant")
    b.part("Dije_marco", *U.merge([bail] + frame), b.m["gold"], bone="pendant")
    t = U.text("Drowzy_Dije_JG", "JG", b.col, clay("oro_claro", "#ffd877", rough=0.3, metallic=0.8), size=0.040, extrude=0.0035,
               bevel=0.001, offset=0.0009)
    t.location, t.rotation_euler = (0, y - 0.0085, z), (math.pi / 2, 0, 0)
    _attach(t, b.rig, "pendant")


def _link(p, direction, normal):
    """Eslabón ovalado alargado en la dirección de la cadena."""
    u = direction.normalized()
    w = normal.cross(u).normalized()
    R, r, n, m = 0.0078, 0.0026, 12, 6
    verts = []
    for i in range(n):
        a = U.TAU * i / n
        rad = u * math.cos(a) * 1.35 + w * math.sin(a) * 0.85
        rn = (u * math.cos(a) + w * math.sin(a)).normalized()
        for j in range(m):
            q = U.TAU * j / m
            verts.append(p + rad * R + rn * r * math.cos(q) + normal * r * math.sin(q))
    faces = [(i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m)
             for i in range(n) for j in range(m)]
    return verts, faces


def _attach(ob, rig, bone):
    """Emparenta un objeto sin vértices (texto) a un hueso, sin moverlo."""
    bpy.context.view_layer.update()
    world = ob.matrix_basis.copy()
    ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", bone
    pb = rig.data.bones[bone]
    from mathutils import Matrix
    parent = rig.matrix_world @ pb.matrix_local @ Matrix.Translation((0, pb.length, 0))
    ob.matrix_parent_inverse = parent.inverted()
    ob.matrix_basis = world


def build_drowzy(col_mesh, col_rig, with_mouth=False):
    rig = build_armature(col_rig)
    _extra_bones(rig)
    b = Builder(col_mesh, rig)
    _head(b)
    _eyes(b)
    mouth = _mouth(b) if with_mouth else None
    _hair(b)
    _cap(b)
    _clothes(b)
    _hands(b)
    _chain(b)
    return rig, mouth


def _extra_bones(rig):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for name, head, tail, parent in (("cap", (0, 0.006, 1.528), (0, 0.006, 1.66), "head"),
                                     ("pendant", (0, -0.10, 1.18), (0, -0.115, 1.085), "spine2")):
        b = eb.new(name)
        b.head, b.tail, b.parent = head, tail, eb[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for name in ("cap", "pendant"):
        rig.pose.bones[name].rotation_mode = "XYZ"
