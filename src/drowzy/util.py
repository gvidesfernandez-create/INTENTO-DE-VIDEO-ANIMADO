"""Utilidades de geometría, colecciones y keyframes para bpy."""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

TAU = math.tau


def V(*a):
    return Vector(a[0] if len(a) == 1 else a)


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def window(t, a, b, ease=0.25):
    """1 dentro de [a, b] con rampas suaves; 0 fuera."""
    return smooth((t - a) / ease) * smooth((b - t) / ease)


def collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def add(name, data, col, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
    ob = bpy.data.objects.new(name, data)
    col.objects.link(ob)
    ob.location, ob.rotation_euler, ob.scale = loc, rot, scale
    if parent:
        ob.parent = parent
    return ob


def mesh(name, verts, faces, col, mat=None, smooth_shade=True, **kw):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if smooth_shade and len(me.polygons):
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat:
        me.materials.append(mat)
    return add(name, me, col, **kw)


def lumpy(verts, amp, scale=14.0, seed=0.0):
    """Irregularidad controlada de modelado a mano."""
    off = Vector((seed * 3.1, seed * 1.7, seed * 2.3))
    return [Vector(v) + noise.noise_vector(Vector(v) * scale + off) * amp for v in verts]


def ellipsoid(center, radii, seg=24, rings=16):
    cx, cy, cz = center
    rx, ry, rz = radii
    verts = [(cx, cy, cz - rz)]
    for r in range(1, rings):
        a = math.pi * r / rings
        for s in range(seg):
            b = TAU * s / seg
            verts.append((cx + rx * math.sin(a) * math.cos(b),
                          cy + ry * math.sin(a) * math.sin(b),
                          cz - rz * math.cos(a)))
    verts.append((cx, cy, cz + rz))
    top = len(verts) - 1
    faces = [(0, 1 + (s + 1) % seg, 1 + s) for s in range(seg)]
    for r in range(rings - 2):
        a, b = 1 + r * seg, 1 + (r + 1) * seg
        faces += [(a + s, a + (s + 1) % seg, b + (s + 1) % seg, b + s) for s in range(seg)]
    last = 1 + (rings - 2) * seg
    faces += [(last + s, last + (s + 1) % seg, top) for s in range(seg)]
    return [Vector(v) for v in verts], faces


def loft(rings, closed=True, cap=True):
    """Une anillos de puntos con el mismo número de vértices."""
    n = len(rings[0])
    verts = [Vector(p) for ring in rings for p in ring]
    faces = []
    for r in range(len(rings) - 1):
        a, b = r * n, (r + 1) * n
        for s in range(n if closed else n - 1):
            t = (s + 1) % n
            faces.append((a + s, a + t, b + t, b + s))
    if cap and closed:
        faces.append(tuple(reversed(range(n))))
        faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return verts, faces


def ring(center, rx, ry, n=24, axis=Vector((0, 0, 1)), a0=0.0, a1=TAU):
    axis = Vector(axis).normalized()
    ref = Vector((1, 0, 0)) if abs(axis.x) < 0.9 else Vector((0, 1, 0))
    u = (ref - axis * ref.dot(axis)).normalized()
    w = axis.cross(u)
    full = abs(a1 - a0 - TAU) < 1e-6
    den = n if full else n - 1
    c = Vector(center)
    return [c + u * (rx * math.cos(a0 + (a1 - a0) * i / den))
            + w * (ry * math.sin(a0 + (a1 - a0) * i / den)) for i in range(n)]


def tube(path, radii, n=12, cap=True):
    """Tubo a lo largo de una trayectoria; devuelve (verts, faces, t_por_vértice)."""
    path = [Vector(p) for p in path]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(path)
    rings, ts = [], []
    prev_u = None
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if prev_u is None:
            ref = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))
            u = (ref - d * ref.dot(d)).normalized()
        else:
            u = (prev_u - d * prev_u.dot(d)).normalized()
        prev_u = u
        w = d.cross(u)
        rings.append([p + (u * math.cos(TAU * s / n) + w * math.sin(TAU * s / n)) * radii[i]
                      for s in range(n)])
        ts += [i / (len(path) - 1)] * n
    verts, faces = loft(rings, cap=cap)
    return verts, faces, ts


def merge(parts):
    """Combina varias (verts, faces) en una sola malla."""
    verts, faces = [], []
    for v, f in parts:
        base = len(verts)
        verts += list(v)
        faces += [tuple(i + base for i in face) for face in f]
    return verts, faces


def box(size, center=(0, 0, 0), bevel=0.0, seg=3, amp=0.0, seed=0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * 0.45),
                        segments=seg, profile=0.5, affect="EDGES")
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    verts = [v.co + Vector(center) for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    if amp:
        verts = lumpy(verts, amp, 9.0, seed)
    return verts, faces


def torus(center, R, r, axis=(0, 0, 1), n=24, m=8, stretch=1.0):
    axis = Vector(axis).normalized()
    ref = Vector((1, 0, 0)) if abs(axis.x) < 0.9 else Vector((0, 1, 0))
    u = (ref - axis * ref.dot(axis)).normalized()
    w = axis.cross(u)
    c = Vector(center)
    verts = []
    for i in range(n):
        a = TAU * i / n
        rad = u * math.cos(a) * stretch + w * math.sin(a)
        rn = (u * math.cos(a) + w * math.sin(a)).normalized()
        for j in range(m):
            b = TAU * j / m
            verts.append(c + rad * R + rn * (r * math.cos(b)) + axis * (r * math.sin(b)))
    faces = [(i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m)
             for i in range(n) for j in range(m)]
    return verts, faces


def text(name, body, col, mat, size=0.1, extrude=0.01, bevel=0.003, offset=0.0, **kw):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.extrude = body, size, extrude
    cu.bevel_depth, cu.bevel_resolution, cu.offset = bevel, 3, offset
    cu.align_x = cu.align_y = "CENTER"
    cu.materials.append(mat)
    return add(name, cu, col, **kw)


# ---------------------------------------------------------------- keyframes
def keys(idblock, path, pairs, index=0, interp="CONSTANT"):
    """Escribe una curva de animación completa de una sola vez."""
    if not pairs:
        return
    ad = idblock.animation_data or idblock.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(f"{idblock.name}_accion")
    fc = ad.action.fcurve_ensure_for_datablock(idblock, path, index=index)
    kp = fc.keyframe_points
    start = len(kp)
    kp.add(len(pairs))
    for i, (f, v) in enumerate(pairs):
        k = kp[start + i]
        k.co = (f, v)
        k.interpolation = interp
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.update()


def key_vec(idblock, path, frames, values, interp="CONSTANT", tol=1e-5):
    """Claves vectoriales; omite las que repiten el valor anterior."""
    if not values:
        return
    for i in range(len(values[0])):
        pairs, last = [], None
        for k, (f, v) in enumerate(zip(frames, values)):
            changed = last is None or abs(v[i] - last) > tol
            nxt = k + 1 < len(values) and abs(values[k + 1][i] - v[i]) > tol
            if changed or (interp != "CONSTANT" and nxt):
                pairs.append((f, v[i]))
                last = v[i]
        keys(idblock, path, pairs, i, interp)


def rng(seed):
    return random.Random(seed)


def look_matrix(fwd, up=(0, 0, 1)):
    """Matriz cuyo eje Y apunta a `fwd` y cuyo Z se acerca a `up`."""
    y = Vector(fwd).normalized()
    z = Vector(up)
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed()
