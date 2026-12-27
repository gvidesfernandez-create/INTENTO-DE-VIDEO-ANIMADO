"""Público variado, DJ y figuras pequeñas con un rig simple por jerarquía."""
import math

import bpy
from mathutils import Vector

from . import util as U
from .materials import clay, glow, palette
from .sets import SEAT_ROWS, seat_floor, seat_x

SKINS = ["#a8703f", "#8a5530", "#c58e62", "#6b3f26", "#d8a67e"]
SHIRTS = ["#2c3f6b", "#6a2f3b", "#2f5a4e", "#4a4652", "#8a6a2c", "#3b2f5c", "#1f2129", "#7d7f88"]
HAIRS = ["#140f0f", "#3a2417", "#6e4a24", "#0d0d12"]


def _shared(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(None)
    return me


class People:
    def __init__(self):
        self.mesh = {}
        m = palette()
        self.mats = {"skin": [clay(f"piel_p{i}", c, bump=0.2) for i, c in enumerate(SKINS)],
                     "shirt": [clay(f"ropa_p{i}", c, rough=0.9, bump=0.5) for i, c in enumerate(SHIRTS)],
                     "hair": [clay(f"pelo_p{i}", c, bump=0.5, variation=0.3) for i, c in enumerate(HAIRS)],
                     "dark": [m["jeans"], m["black"]]}
        self._meshes()

    def _meshes(self):
        rings = [U.ring((0, 0, z), rx, ry, 16) for z, rx, ry in
                 [(0.78, .15, .10), (0.95, .14, .095), (1.15, .19, .11), (1.25, .17, .10), (1.29, .06, .06)]]
        self.mesh["torso"] = _shared("p_torso", *U.loft(rings))
        legs = U.merge([U.tube([(s * 0.08, 0, 0.82), (s * 0.095, 0, 0.42), (s * 0.10, 0, 0.04)],
                               [0.082, 0.07, 0.065], 10)[:2] for s in (1, -1)] +
                       [U.box((0.11, 0.2, 0.08), (s * 0.10, 0.04, 0.04), 0.03, 2) for s in (1, -1)])
        self.mesh["legs"] = _shared("p_legs", *legs)
        head = U.merge([U.ellipsoid((0, 0, 1.44), (0.115, 0.11, 0.13), 20, 14),
                        U.ellipsoid((0, 0.105, 1.425), (0.018, 0.024, 0.018), 8, 6),
                        U.tube([(0, 0, 1.25), (0, 0, 1.35)], 0.043, 10)[:2]])
        self.mesh["head"] = _shared("p_head", *head)
        eyes = U.merge([U.ellipsoid((s * 0.04, 0.110, 1.457), (0.014, 0.008, 0.01), 8, 6) for s in (1, -1)])
        self.mesh["eyes"] = _shared("p_eyes", *eyes)
        R = U.rng(11)
        styles = {"corto": [((0, -0.012, 1.49), (0.125, 0.12, 0.105))],
                  "afro": [((0, -0.025, 1.52), (0.165, 0.15, 0.14))],
                  "mono": [((0, -0.012, 1.49), (0.124, 0.12, 0.10)), ((0, -0.04, 1.61), (0.07,) * 3)],
                  "largo": [((0, -0.04, 1.46), (0.14, 0.11, 0.16)), ((0, -0.01, 1.53), (0.12, 0.12, 0.07))],
                  "gorro": [((0, -0.005, 1.515), (0.128, 0.125, 0.085)), ((0, 0.11, 1.51), (0.07, 0.06, 0.013))]}
        for name, blobs in styles.items():
            parts = [U.ellipsoid(c, r, 18, 12) for c, r in blobs]
            if name == "afro":
                for _ in range(60):
                    d = Vector((R.uniform(-1, 1), R.uniform(-1, .4), R.uniform(-.2, 1))).normalized()
                    parts.append(U.ellipsoid(Vector((0, -0.025, 1.52)) + d * 0.145, (0.033,) * 3, 8, 6))
            v, f = U.merge(parts)
            self.mesh["pelo_" + name] = _shared("p_" + name, U.lumpy(v, 0.006, 30, 3), f)
        upper = U.tube([(0, 0, 0), (0.01, 0, -0.27), (0.0, 0.03, -0.50)], [0.056, 0.045, 0.036], 10)[:2]
        self.mesh["manga"] = _shared("p_manga", *upper)
        self.mesh["mano"] = _shared("p_mano", *U.merge([
            U.ellipsoid((0, 0.035, -0.55), (0.032, 0.028, 0.055), 10, 8),
            U.ellipsoid((0.025, 0.045, -0.53), (0.012, 0.012, 0.03), 8, 6)]))
        self.mesh["tel"] = _shared("p_tel", *U.box((0.085, 0.014, 0.15), (0, 0.075, -0.60), 0.012, 2))
        self.mesh["pantalla"] = _shared("p_pant", *U.box((0.068, 0.004, 0.128), (0, 0.065, -0.60), 0.002, 1))

    def part(self, col, name, mesh, mat, parent, loc=(0, 0, 0)):
        ob = U.add(name, self.mesh[mesh], col, loc=loc, parent=parent)
        ob.material_slots[0].link = "OBJECT"
        ob.material_slots[0].material = mat
        return ob

    def person(self, col, name, seed, parent, loc, facing=0.0, scale=None, phone=False,
               outline=False):
        R = U.rng(seed)
        root = U.add(name, None, col, loc=loc, rot=(0, 0, facing), parent=parent)
        s = scale or R.uniform(0.88, 1.07)
        root.scale = (s * R.uniform(0.92, 1.1), s, s)
        skin = R.choice(self.mats["skin"])
        shirt = R.choice(self.mats["shirt"])
        self.part(col, name + "_torso", "torso", shirt, root)
        self.part(col, name + "_piernas", "legs", R.choice(self.mats["dark"]), root)
        head = self.part(col, name + "_cabeza", "head", skin, root)
        self.part(col, name + "_ojos", "eyes", self.mats["dark"][1], root)
        style = R.choice(["corto", "afro", "mono", "largo", "gorro"])
        self.part(col, name + "_pelo", "pelo_" + style, R.choice(self.mats["hair"]), root)
        arms = []
        for side in (1, -1):
            pivot = U.add(f"{name}_brazo{side}", None, col, loc=(side * 0.20, 0, 1.21), parent=root)
            pivot.rotation_euler = (0.1, -side * 0.12, 0)
            self.part(col, f"{name}_manga{side}", "manga", shirt, pivot)
            self.part(col, f"{name}_mano{side}", "mano", skin, pivot)
            arms.append(pivot)
        if phone:
            self.part(col, name + "_tel", "tel", self.mats["dark"][1], arms[0])
            self.part(col, name + "_pantalla", "pantalla", glow("pantalla", "#8fc7ff", 2.2), arms[0])
        return {"root": root, "arms": arms, "head": head, "seed": seed, "z": loc[2],
                "phone": phone, "s": s}


def build_audience(set_, people):
    crowd, seed = [], 100
    for row, (y, n) in enumerate(SEAT_ROWS):
        for i, x in enumerate(seat_x(n)):
            seed += 1
            R = U.rng(seed * 7)
            if R.random() < 0.06:
                continue
            yy = y - 0.035 * x * x + R.uniform(-0.04, 0.04)
            p = people.person(set_.col, f"publico_{row}_{i:02d}", seed, set_.root,
                              (x + R.uniform(-0.05, 0.05), yy, seat_floor(row) - 0.36),
                              R.uniform(-0.15, 0.15) + x * 0.04, phone=R.random() < 0.22)
            p["row"] = row
            crowd.append(p)
    return crowd


def build_dj(set_, people):
    dj = people.person(set_.col, "DJ", 4242, set_.root, (1.36, 2.17, 0.0), math.pi, 0.98)
    m = palette()
    band = U.torus((0, 0, 1.47), 0.133, 0.012, (0, 1, 0), 28, 8)
    cups = [U.ellipsoid((s * 0.125, 0, 1.445), (0.028, 0.05, 0.055), 12, 10) for s in (1, -1)]
    v, f = U.merge([band] + cups)
    U.mesh("DJ_audifonos", v, f, set_.col, m["cap"], parent=dj["root"])
    return dj


def minifig(set_, name, loc, shirt="#a7a6ab", facing=0.0, scale=1.0, cap="#24479c"):
    """Figura pequeña para las metáforas (mira hacia -Y)."""
    m = palette()
    root = set_.empty(name, loc)
    root.rotation_euler, root.scale = (0, 0, facing), (scale,) * 3

    def put(v, f, mat, at=root):
        set_.n += 1
        return U.mesh(f"{name}_{set_.n:03d}", v, f, set_.col, mat, parent=at)

    for s in (1, -1):
        put(*U.tube([(s * .06, 0, .36), (s * .075, 0, .04)], [.052, .062], 10)[:2], m["jeans"])
        put(*U.box((.09, .15, .06), (s * .078, -.025, .03), .025), m["shoew"])
    body = [U.ring((0, 0, z), rx, ry, 16) for z, rx, ry in
            [(.34, .12, .085), (.48, .115, .08), (.63, .135, .085), (.69, .07, .06)]]
    put(*U.loft(body), clay("mini_" + shirt, shirt, bump=0.5))
    put(*U.merge([U.box((.055, .19, .27), (s * .105, 0, .50), .025) for s in (1, -1)]), m["vest"])
    put(*U.ellipsoid((0, 0, .835), (.125, .115, .14), 20, 14), m["skin"])
    R = U.rng(sum(map(ord, name)))
    curls = [U.ellipsoid((0.12 * math.sin(a), 0.085 * math.cos(a) + 0.02, .82 + R.uniform(-.05, .06)),
                         (.036,) * 3, 8, 6) for a in [R.uniform(-1.9, 1.9) for _ in range(22)]]
    put(*U.merge(curls), m["hair"])
    capm = clay("mini_gorra_" + cap, cap)
    put(*U.merge([U.ellipsoid((0, 0, .93), (.13, .128, .075), 20, 12),
                  U.box((.14, .10, .016), (0, -.145, .915), .007)]), capm)
    put(*U.merge([U.ellipsoid((s * .044, -.108, .845), (.02, .012, .012), 10, 8) for s in (1, -1)]),
        m["eyew"])
    put(*U.merge([U.ellipsoid((s * .044, -.12, .843), (.008, .004, .008), 8, 6) for s in (1, -1)]),
        m["iris"])
    put(*U.torus((0, -.084, .63), .045, .006, (0, 1, 0), 20, 6, 0.8), m["gold"])
    arms = []
    for s in (1, -1):
        pivot = set_.empty(name + "_hombro", (s * .15, 0, .62), root)
        pivot.rotation_euler = (0, -s * 0.15, 0)
        put(*U.tube([(0, 0, 0), (s * .015, 0, -.24)], [.043, .03], 10)[:2],
            clay("mini_" + shirt, shirt), pivot)
        put(*U.ellipsoid((s * .016, 0, -.27), (.028, .028, .038), 10, 8), m["skin"], pivot)
        arms.append(pivot)
    return {"root": root, "arms": arms}
