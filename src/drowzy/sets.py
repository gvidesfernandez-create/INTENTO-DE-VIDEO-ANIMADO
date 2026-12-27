"""Camerino, pasillo y teatro construidos con geometría real."""
import math

from mathutils import Vector

from . import util as U
from .materials import clay, glow, mirror, palette

# Anclas en el mundo de cada espacio.
ANCHORS = {"teatro": (0, 0, 0), "camerino": (-30, 0, 0), "pasillo": (-20, 0, 0)}


class Set:
    """Colección con un origen propio; la visibilidad se anima por plano."""

    def __init__(self, name, parent_col, origin):
        self.name = name
        self.col = U.collection(f"Set_{name}", parent_col)
        self.origin = Vector(origin)
        self.root = U.add(f"ancla_{name}", None, self.col, loc=origin)
        self.n = 0
        self.anim = {}

    def obj(self, name, verts, faces, mat, smooth=True, amp=0.0, **kw):
        self.n += 1
        if amp:
            verts = U.lumpy(verts, amp, 5.0, self.n)
        return U.mesh(f"{self.name}_{name}_{self.n:03d}", verts, faces, self.col, mat, smooth,
                      parent=self.root, **kw)

    def box(self, name, size, center, mat, bevel=0.02, amp=0.0, **kw):
        v, f = U.box(size, (0, 0, 0), bevel, 2)
        return self.obj(name, v, f, mat, amp=amp, loc=center, **kw)

    def ball(self, name, center, radii, mat, seg=20, amp=0.0, **kw):
        v, f = U.ellipsoid((0, 0, 0), radii, seg, max(8, seg * 2 // 3))
        return self.obj(name, v, f, mat, amp=amp, loc=center, **kw)

    def rod(self, name, path, radius, mat, n=10):
        v, f, _ = U.tube(path, radius, n)
        return self.obj(name, v, f, mat)

    def donut(self, name, center, R, r, mat, axis=(0, 0, 1), n=32, **kw):
        v, f = U.torus((0, 0, 0), R, r, axis, n, 8)
        return self.obj(name, v, f, mat, loc=center, **kw)

    def empty(self, name, loc=(0, 0, 0), parent=None):
        self.n += 1
        return U.add(f"{self.name}_{name}_{self.n:03d}", None, self.col, loc=loc,
                     parent=parent or self.root)

    def label(self, name, body, loc, mat, size, rot=(math.pi / 2, 0, 0), extrude=0.01,
              bevel=0.004, offset=0.0):
        self.n += 1
        return U.text(f"{self.name}_{name}_{self.n:03d}", body, self.col, mat, size, extrude,
                      bevel, offset, loc=loc, rot=rot, parent=self.root)

    def curtain(self, name, x0, x1, y, z0, z1, mat, pleat=0.11, period=0.34, seed=0):
        nx, nz = int(abs(x1 - x0) / period * 8) + 2, 14
        rows = []
        for j in range(nz):
            z = U.lerp(z0, z1, j / (nz - 1))
            row = []
            for i in range(nx):
                x = U.lerp(x0, x1, i / (nx - 1))
                k = 1.0 - 0.35 * (j / (nz - 1))
                wave = math.sin(U.TAU * x / period + 0.7 * math.sin(x * 2.1 + seed))
                row.append(Vector((x, y + pleat * k * wave + 0.02 * math.sin(z * 4 + x * 7), z)))
            rows.append(row)
        v, f = U.loft(rows, closed=False, cap=False)
        ob = self.obj(name, v, f, mat)
        mod = ob.modifiers.new("grosor", "SOLIDIFY")
        mod.thickness = 0.02
        return ob


def poster(s, center, w, h, colors, words, axis="y"):
    """Cartel moldeado: marco, fondo, formas y rótulo."""
    cx, cy, cz = center
    rz = 0 if axis == "y" else (math.pi / 2 if axis == "+x" else -math.pi / 2)
    node = s.empty("cartel", center)
    node.rotation_euler = (0, 0, rz)
    R = U.rng(int(abs(cx * 91 + cy * 37 + cz * 13)) + 5)

    def part(ob):
        ob.parent = node
        return ob

    part(s.box("marco", (w + 0.06, 0.03, h + 0.06), (0, 0.01, 0), clay("marco", "#1c1616"), 0.01))
    part(s.box("fondo", (w, 0.025, h), (0, -0.005, 0), clay("cartel_" + colors[0], colors[0]), 0.006))
    for k in range(5):
        part(s.ball("forma", (R.uniform(-w * .33, w * .33), -0.02, R.uniform(-h * .3, h * .15)),
                    (R.uniform(.03, .11), 0.012, R.uniform(.03, .11)),
                    clay("cartel_" + colors[1 + k % 2], colors[1 + k % 2]), 12, amp=0.006))
    part(s.label("rotulo", words, (0, -0.035, h * 0.3), clay("rotulo", "#efe9da"),
                 min(w / max(3, len(words)) * 1.45, 0.17), extrude=0.006, bevel=0.004))


def build_dressing_room(parent_col):
    s = Set("camerino", parent_col, ANCHORS["camerino"])
    m = palette()
    wall = clay("pared_camerino", "#6b4638", bump=0.7, variation=0.16, scale=5)
    wood = clay("madera_camerino", "#5a3421", bump=0.5, variation=0.3, scale=9)
    for i in range(16):
        s.box("tabla", (0.29, 4.0, 0.06), (-2.25 + 0.3 * i, -0.4, -0.03),
              clay(f"tabla_{i % 3}", ["#5a3724", "#66402a", "#4f2f1f"][i % 3], bump=0.5), 0.012, 0.004)
    s.box("pared_fondo", (4.8, 0.12, 3.2), (0, 1.55, 1.6), wall, 0.03, 0.012)
    for x in (-2.35, 2.35):
        s.box("pared_lado", (0.12, 4.0, 3.2), (x, -0.4, 1.6), wall, 0.03, 0.012)
    # Espejo con bombillas.
    s.box("espejo_marco", (1.64, 0.07, 1.20), (0, 1.47, 1.53), wood, 0.03, 0.004)
    s.box("espejo", (1.42, 0.03, 0.98), (0, 1.43, 1.53), mirror(), 0.01)
    bulb = glow("bombilla", "#ffcf8a", 7.0)
    spots = [(-0.77 + 0.22 * i, 2.075) for i in range(8)]
    spots += [(x, 1.09 + 0.22 * j) for x in (-0.77, 0.77) for j in range(5)]
    for x, z in spots:
        s.donut("casquillo", (x, 1.42, z), 0.036, 0.014, m["metal"], (0, 1, 0), 16)
        s.ball("bombilla", (x, 1.39, z), (0.036, 0.036, 0.036), bulb, 12)
    # Tocador, silla y detalles.
    s.box("tocador", (1.9, 0.52, 0.07), (0, 1.22, 0.76), wood, 0.02, 0.004)
    for x in (-0.88, 0.88):
        s.box("pata", (0.08, 0.45, 0.74), (x, 1.22, 0.37), wood, 0.015)
    chair = clay("silla", "#2b2622", bump=0.4)
    s.box("asiento", (0.46, 0.42, 0.07), (0, 0.19, 0.455), chair, 0.03, 0.004)
    s.box("respaldo", (0.46, 0.07, 0.50), (0, 0.42, 0.82), chair, 0.035, 0.004)
    for x in (-0.19, 0.19):
        for y in (0.02, 0.36):
            s.rod("pata_silla", [(x, y, 0.43), (x * 1.15, y * 1.08, 0.02)], 0.024, m["metal"])
        s.rod("barra", [(x, 0.39, 0.45), (x, 0.43, 0.62)], 0.022, m["metal"])
    s.box("radio", (0.46, 0.17, 0.23), (-0.55, 1.22, 0.915), m["black"], 0.04, 0.003)
    for x in (-0.68, -0.42):
        s.donut("bocina_radio", (x, 1.125, 0.915), 0.06, 0.017, m["metal"], (0, 1, 0), 24)
        s.ball("cono", (x, 1.133, 0.915), (0.045, 0.015, 0.045), m["vest"])
    s.rod("asa", [(-0.72, 1.22, 1.02), (-0.68, 1.22, 1.09), (-0.42, 1.22, 1.09),
                  (-0.38, 1.22, 1.02)], 0.014, m["metal"])
    s.donut("audifonos", (0.50, 1.15, 0.815), 0.11, 0.022, m["cap"])
    for x in (0.39, 0.61):
        s.ball("audifono", (x, 1.15, 0.825), (0.045, 0.06, 0.035), m["black"])
    for k in range(3):
        s.box("casete", (0.11, 0.07, 0.02), (0.75 + 0.02 * k, 1.12, 0.805 + 0.021 * k),
              clay(f"casete{k}", ["#c9a23f", "#486a9a", "#b9523f"][k]), 0.004)
    s.rod("botella", [(0.28, 1.28, 0.80), (0.28, 1.28, 0.98), (0.28, 1.28, 1.02)],
          [0.038, 0.035, 0.015], clay("agua", "#6e9dbb", rough=0.25))
    poster(s, (-1.55, 1.46, 1.75), 0.66, 0.86, ["#21314f", "#c65a3a", "#d9a63c"], "BOOM BAP")
    poster(s, (1.55, 1.46, 1.70), 0.66, 0.86, ["#4a2440", "#3f7b7a", "#d9a63c"], "HIP HOP")
    poster(s, (-2.27, 0.3, 1.55), 0.8, 0.6, ["#283a2f", "#d07b3b", "#8aa4c8"], "FLOW", "+x")
    s.box("repisa", (0.1, 0.9, 0.04), (2.26, 0.2, 1.35), wood, 0.008)
    for k in range(7):
        s.donut("vinilo_repisa", (2.24, -0.12 + 0.1 * k, 1.53), 0.11, 0.05, m["black"],
                (0.15, 1, 0), 24)
    return s


def build_corridor(parent_col):
    s = Set("pasillo", parent_col, ANCHORS["pasillo"])
    m = palette()
    wall = clay("pared_pasillo", "#3b4258", bump=0.7, variation=0.18, scale=5)
    floor = clay("suelo_pasillo", "#2c2b33", bump=0.5, variation=0.25, scale=7)
    s.box("suelo", (2.3, 10.0, 0.1), (0, 2.0, -0.05), floor, 0.02, 0.006)
    s.box("techo", (2.3, 10.0, 0.1), (0, 2.0, 2.85), wall, 0.02)
    for x in (-1.18, 1.18):
        s.box("muro", (0.12, 10.0, 2.9), (x, 2.0, 1.42), wall, 0.02, 0.014)
        s.box("zocalo", (0.05, 10.0, 0.18), (x * 0.94, 2.0, 0.09), clay("zocalo", "#1b1d28"), 0.012)
    door = clay("puerta", "#4a3347", bump=0.4)
    for i, y in enumerate((-0.4, 1.9, 4.2)):
        x = -1.10 if i % 2 == 0 else 1.10
        s.box("puerta", (0.06, 0.92, 2.05), (x, y, 1.02), door, 0.015, 0.003)
        s.ball("pomo", (x * 0.95, y + 0.32, 1.0), (0.035, 0.035, 0.035), m["gold"], 10)
        poster(s, (-x * 1.01, y + 0.4, 1.55), 0.55, 0.75,
               [["#203255", "#4b2946", "#27443a"][i], "#c65a3a", "#d9a63c"],
               ["EN VIVO", "CIPHER", "RIMA"][i], "-x" if x < 0 else "+x")
    lamp = glow("lampara_pasillo", "#ffe1b0", 4.5)
    for y in (-1.2, 1.3, 3.8):
        s.box("lampara", (0.6, 0.18, 0.05), (0, y, 2.78), lamp, 0.02)
    # Entrada lateral al teatro, con luz azul al fondo.
    s.box("dintel", (2.3, 0.14, 0.55), (0, 6.6, 2.55), wall, 0.02, 0.01)
    for x in (-0.86, 0.86):
        s.box("jamba", (0.55, 0.14, 2.3), (x, 6.6, 1.15), wall, 0.02, 0.01)
    s.box("resplandor", (1.3, 0.04, 2.3), (0, 7.0, 1.15), glow("entrada_azul", "#3b7dff", 3.2), 0.01)
    blue = clay("cortina", "#1b3274", rough=0.85, bump=0.45, variation=0.2)
    s.curtain("cortina_entrada", -0.62, -0.24, 6.68, 0.02, 2.3, blue, 0.05, 0.16)
    s.curtain("cortina_entrada", 0.24, 0.62, 6.68, 0.02, 2.3, blue, 0.05, 0.16, 2)
    return s


def speaker(s, x, y, facing=0.0):
    m = palette()
    node = s.empty("altavoz", (x, y, 0))
    node.rotation_euler = (0, 0, facing)
    parts = [s.box("caja", (0.74, 0.56, 1.34), (0, 0, 0.67), m["black"], 0.07, 0.006)]
    for z, R in ((0.48, 0.235), (1.02, 0.125)):
        parts.append(s.donut("aro", (0, -0.285, z), R, 0.026, m["metal"], (0, 1, 0)))
        cone = s.ball("cono", (0, -0.27, z), (R * 0.95, 0.035, R * 0.95), m["vest"])
        dome = s.ball("domo", (0, -0.30, z), (R * 0.38, 0.045, R * 0.38), clay("domo", "#34333d"))
        parts += [cone, dome]
        s.anim.setdefault("conos", []).append(dome)
    for p in parts:
        p.parent = node


def build_theatre(parent_col):
    s = Set("teatro", parent_col, ANCHORS["teatro"])
    m = palette()
    woods = [clay(f"escenario_{i}", c, rough=0.62, bump=0.55, variation=0.28, scale=8)
             for i, c in enumerate(["#5c3a26", "#694430", "#513220"])]

    def front(x):
        return -1.9 * math.sqrt(max(0.0, 1 - (x / 3.9) ** 2)) - 0.05

    x = -3.75
    R = U.rng(3)
    while x < 3.75:
        y0 = front(x + 0.12)
        cut = R.uniform(0.2, 1.8)
        for a, b in ((y0, cut), (cut + 0.015, 2.9)):
            s.box("tabla", (0.232, b - a, 0.08), (x + 0.12, (a + b) / 2, -0.04),
                  woods[R.randrange(3)], 0.012, 0.0025)
        x += 0.247
    edge = [(3.86 * math.cos(math.radians(a)), 1.92 * math.sin(math.radians(a)) - 0.05, -0.05)
            for a in range(180, 361, 6)]
    s.rod("borde", edge, 0.05, clay("borde_escenario", "#2b1a12"))
    for k, a in enumerate(range(188, 355, 12)):
        px, py = 3.9 * math.cos(math.radians(a)), 1.95 * math.sin(math.radians(a)) - 0.06
        s.ball("candileja", (px, py, -0.2), (0.05, 0.05, 0.035), glow("candileja", "#4aa8ff", 3.0), 10)
        nx, ny = 3.82 * math.cos(math.radians(a)), 1.88 * math.sin(math.radians(a)) - 0.05
        s.box("faldon", (0.5, 0.1, 0.66), (nx, ny, -0.42), clay("faldon", "#14182e", bump=0.6),
              0.03, 0.008, rot=(0, 0, math.atan2(nx / 3.82 ** 2, -(ny + 0.05) / 1.88 ** 2)))
    s.box("platea", (16, 14, 0.1), (0, -5.0, -0.80), clay("platea", "#100f18", bump=0.6, scale=4),
          0.02)
    blue = clay("cortina", "#1b3274", rough=0.85, bump=0.45, variation=0.2)
    dark = clay("cortina_oscura", "#121f4a", rough=0.9, bump=0.45, variation=0.2)
    s.curtain("telon_fondo", -5.0, 5.0, 3.05, -0.02, 4.3, blue, 0.13, 0.42)
    for sx in (-1, 1):
        s.curtain("pata", sx * 3.65, sx * 5.4, 1.6, -0.02, 4.3, dark, 0.12, 0.36, sx)
        s.curtain("pata_frente", sx * 3.95, sx * 6.4, -0.7, -0.75, 4.3, dark, 0.12, 0.36, sx + 3)
    s.curtain("bambalina", -5.2, 5.2, 0.5, 3.45, 4.4, dark, 0.11, 0.34, 9)
    speaker(s, -2.55, 0.55, 0.18)
    speaker(s, 2.75, 0.55, -0.18)

    # Puesto del DJ y tornamesa.
    dx, dy = 1.55, 1.75
    s.box("mesa_dj", (1.30, 0.55, 0.82), (dx, dy, 0.41), m["black"], 0.05, 0.005)
    s.box("frente_dj", (1.2, 0.03, 0.12), (dx, dy - 0.285, 0.62), m["cap"], 0.01)
    s.label("dj_rotulo", "JG", (dx, dy - 0.31, 0.37), m["gold"], 0.26, bevel=0.008, offset=0.004)
    tx, ty, tz = dx - 0.27, dy - 0.02, 0.86
    s.box("tornamesa", (0.56, 0.46, 0.08), (tx, ty, tz), m["metal"], 0.025, 0.002)
    platter = s.empty("plato", (tx - 0.04, ty, tz + 0.05))
    for ob in [s.ball("disco", (0, 0, 0), (0.185, 0.185, 0.008), m["black"], 40),
               s.ball("etiqueta", (0, 0, 0.007), (0.062, 0.062, 0.005), m["cap"], 24),
               s.ball("centro", (0, 0, 0.016), (0.008, 0.008, 0.012), m["white"], 8),
               s.ball("marca", (0.036, 0, 0.012), (0.012, 0.007, 0.002), m["white"], 8)] + [
               s.donut("surco", (0, 0, 0.0065), r, 0.0016, clay("surco", "#2a2930"), n=48)
               for r in (0.085, 0.108, 0.13, 0.152, 0.173)]:
        ob.parent = platter
    s.anim["plato"] = platter
    arm = s.empty("brazo", (tx + 0.21, ty + 0.15, tz + 0.09))
    for ob in [s.rod("tubo", [(0, 0, 0), (-0.02, -0.09, 0.012), (-0.085, -0.215, -0.012)], 0.0075,
                     m["white"]),
               s.box("capsula", (0.03, 0.05, 0.02), (-0.09, -0.225, -0.018), m["gold"], 0.005),
               s.rod("aguja", [(-0.092, -0.232, -0.026), (-0.094, -0.236, -0.041)], [0.004, 0.0008],
                     m["metal"]),
               s.ball("pivote", (0, 0, -0.015), (0.03, 0.03, 0.028), m["metal"], 12)]:
        ob.parent = arm
    s.anim["brazo"] = arm
    s.box("mezcladora", (0.38, 0.40, 0.09), (dx + 0.34, ty, tz), m["black"], 0.02)
    for i in range(3):
        for j in range(3):
            s.ball("perilla", (dx + 0.23 + 0.11 * i, ty - 0.11 + 0.11 * j, tz + 0.055),
                   (0.025, 0.025, 0.022), [m["gold"], m["white"], m["cap"]][(i + j) % 3], 10)
    for a, b in (((dx + 0.5, dy + 0.2, 0.8), (2.75, 0.85, 0.02)),
                 ((dx - 0.5, dy + 0.2, 0.8), (-2.5, 0.85, 0.02))):
        mid = ((a[0] + b[0]) / 2, max(a[1], b[1]) + 0.35, 0.02)
        s.rod("cable", [a, (a[0], a[1] + 0.12, 0.05), mid, b], 0.012, m["black"], 8)

    # Soporte del micrófono (se aparta después de tomar el micrófono).
    stand = s.empty("soporte", (0, 0, 0))
    for ob in (s.ball("base_soporte", (0, -0.62, 0.015), (0.19, 0.19, 0.026), m["black"], 32),
               s.rod("poste", [(0, -0.62, 0.02), (0, -0.62, 1.08)], 0.016, m["metal"]),
               s.donut("tuerca", (0, -0.62, 0.62), 0.022, 0.012, m["black"]),
               s.rod("pinza", [(0, -0.62, 1.07), (0, -0.615, 1.115)], [0.021, 0.027], m["black"])):
        ob.parent = stand
    s.anim["soporte"] = stand

    # Focos y puente de luces.
    s.rod("puente", [(-3.4, 1.2, 3.42), (3.4, 1.2, 3.42)], 0.05, m["metal"])
    for i, px in enumerate((-2.6, -1.3, 0.0, 1.3, 2.6)):
        s.rod("foco", [(px, 1.2, 3.38), (px, 1.08, 3.16)], [0.075, 0.12], m["black"], 16)
        s.ball("lente", (px, 1.075, 3.15), (0.085, 0.06, 0.04), glow("lente_azul", "#9fd4ff", 9.0), 14)

    # Butacas.
    seat = clay("butaca", "#271a33", bump=0.5, variation=0.2)
    for row, (y, n) in enumerate(SEAT_ROWS):
        z = seat_floor(row)
        for x in seat_x(n):
            yy = y - 0.035 * x * x
            s.box("asiento", (0.5, 0.42, 0.1), (x, yy, z + 0.36), seat, 0.04, 0.004)
            s.box("respaldo", (0.52, 0.11, 0.52), (x, yy - 0.24, z + 0.62), seat, 0.05, 0.004)
        if row:
            s.box("grada", (9.6, 0.8, 0.22 + 0.13 * row), (0, y - 0.25, -0.75 + 0.11 + 0.065 * row),
                  clay("grada", "#14111d", bump=0.5), 0.02)

    # Cortinas de cierre (animadas en el último plano).
    front_blue = clay("cortina_cierre", "#1d3a86", rough=0.85, bump=0.45, variation=0.22)
    for sx in (-1, 1):
        node = s.empty("cierre", (sx * 4.4, -1.25, 0))
        c = s.curtain("cortina_cierre", -1.95, 1.95, 0, -0.02, 3.7, front_blue, 0.10, 0.36, sx)
        c.parent = node
        s.anim.setdefault("cortinas", []).append((node, sx))
    return s


SEAT_ROWS = [(-3.05, 10), (-3.9, 11), (-4.75, 12), (-5.6, 13), (-6.45, 12)]


def seat_x(n):
    return [-(n - 1) * 0.34 + 0.68 * i for i in range(n)]


def seat_floor(row):
    return -0.55 + 0.13 * row
