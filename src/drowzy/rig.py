"""Armadura de Drowzy: columna, extremidades IK/FK, dedos y controles faciales."""
import math

import bpy
from mathutils import Matrix, Vector

from .util import V

FINGERS = ("index", "middle", "ring", "pinky")


def side(s):
    return 1 if s == "L" else -1  # el personaje mira a -Y: su izquierda es +X


def bone_table():
    """nombre: (cabeza, cola, padre, deforma)"""
    B = {
        "root": ((0, 0, 0), (0, 0, 0.15), None, False),
        "pelvis": ((0, 0.01, 0.84), (0, 0.01, 0.94), "root", True),
        "spine1": ((0, 0.01, 0.94), (0, 0.01, 1.06), "pelvis", True),
        "spine2": ((0, 0.01, 1.06), (0, 0.01, 1.24), "spine1", True),
        "neck": ((0, 0.01, 1.24), (0, 0.005, 1.33), "spine2", True),
        "head": ((0, 0.005, 1.33), (0, 0.005, 1.58), "neck", True),
        "jaw": ((0, -0.02, 1.405), (0, -0.125, 1.355), "head", True),
    }
    for s in "LR":
        x = side(s)
        B.update({
            f"eye.{s}": ((0.056 * x, -0.094, 1.458), (0.056 * x, -0.15, 1.458), "head", True),
            f"lid.up.{s}": ((0.056 * x, -0.094, 1.458), (0.056 * x, -0.094, 1.50), "head", True),
            f"lid.lo.{s}": ((0.056 * x, -0.094, 1.458), (0.056 * x, -0.094, 1.42), "head", True),
            f"brow.{s}": ((0.058 * x, -0.14, 1.50), (0.058 * x, -0.14, 1.53), "head", True),
            f"clavicle.{s}": ((0.02 * x, 0.01, 1.215), (0.14 * x, 0.01, 1.215), "spine2", True),
            f"upper_arm.{s}": ((0.14 * x, 0.01, 1.215), (0.255 * x, 0.025, 1.005), "clavicle." + s, True),
            f"forearm.{s}": ((0.255 * x, 0.025, 1.005), (0.33 * x, -0.015, 0.80), "upper_arm." + s, True),
            f"hand.{s}": ((0.33 * x, -0.015, 0.80), (0.352 * x, -0.022, 0.735), "forearm." + s, True),
            f"thigh.{s}": ((0.085 * x, 0.01, 0.85), (0.10 * x, -0.005, 0.47), "pelvis", True),
            f"shin.{s}": ((0.10 * x, -0.005, 0.47), (0.11 * x, 0.015, 0.09), "thigh." + s, True),
            f"foot.{s}": ((0.11 * x, 0.015, 0.09), (0.115 * x, -0.12, 0.035), "shin." + s, True),
            f"ik_hand.{s}": ((0.33 * x, -0.015, 0.80), (0.33 * x, -0.015, 0.86), "root", False),
            f"pole_elbow.{s}": ((0.36 * x, 0.45, 1.0), (0.36 * x, 0.45, 1.06), "root", False),
            f"ik_foot.{s}": ((0.11 * x, 0.015, 0.09), (0.11 * x, 0.015, 0.15), "root", False),
            f"pole_knee.{s}": ((0.11 * x, -0.55, 0.47), (0.11 * x, -0.55, 0.53), "root", False),
        })
        hx = 0.350 * x
        for i, fn in enumerate(FINGERS):
            y = -0.052 + 0.0215 * i
            a = (hx, y, 0.742)
            b = (hx + 0.006 * x, y, 0.712)
            c = (hx + 0.008 * x, y, 0.686)
            B[f"{fn}.01.{s}"] = (a, b, "hand." + s, True)
            B[f"{fn}.02.{s}"] = (b, c, f"{fn}.01.{s}", True)
        a = (0.331 * x, -0.048, 0.778)
        b = (0.325 * x, -0.074, 0.752)
        c = (0.324 * x, -0.085, 0.727)
        B[f"thumb.01.{s}"] = (a, b, "hand." + s, True)
        B[f"thumb.02.{s}"] = (b, c, "thumb.01." + s, True)
    return B


def _pole_angle(base, ik, pole):
    normal = (ik.tail_local - base.head_local).cross(pole - base.head_local)
    proj = normal.cross(base.tail_local - base.head_local)
    x_axis = base.matrix_local.to_3x3().col[0]
    ang = x_axis.angle(proj)
    if x_axis.cross(proj).angle(base.tail_local - base.head_local) < 1:
        ang = -ang
    return ang


def build_armature(col, name="Drowzy_Rig"):
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    col.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    table = bone_table()
    for n, (h, t, parent, deform) in table.items():
        eb = arm.edit_bones.new(n)
        eb.head, eb.tail, eb.use_deform = h, t, deform
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    for s in "LR":
        for chain, target, pole in (("forearm", "ik_hand", "pole_elbow"),
                                    ("shin", "ik_foot", "pole_knee")):
            c = rig.pose.bones[f"{chain}.{s}"].constraints.new("IK")
            c.name = f"IK_{chain}"
            c.target, c.subtarget = rig, f"{target}.{s}"
            c.pole_target, c.pole_subtarget = rig, f"{pole}.{s}"
            c.chain_count = 2
            base = arm.bones[("upper_arm." if chain == "forearm" else "thigh.") + s]
            c.pole_angle = _pole_angle(base, arm.bones[f"{chain}.{s}"],
                                       arm.bones[f"{pole}.{s}"].head_local)
        # El pie conserva su orientación respecto a la raíz (IK) con ajuste FK.
        cr = rig.pose.bones[f"foot.{s}"].constraints.new("COPY_ROTATION")
        cr.target, cr.subtarget = rig, f"ik_foot.{s}"
        cr.mix_mode = "BEFORE"
        cr.target_space = cr.owner_space = "POSE"
        cr.influence = 0.0
    arm.display_type = "STICK"
    rig.show_in_front = True
    return rig


def skin(obj, rig, weights):
    """weights: lista (por vértice) de {hueso: peso}."""
    groups = {}
    for i, w in enumerate(weights):
        for bone, val in w.items():
            if val > 1e-3:
                groups.setdefault(bone, {}).setdefault(round(val, 3), []).append(i)
    for bone, by_w in groups.items():
        g = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
        for val, idx in by_w.items():
            g.add(idx, val, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    obj.parent = rig
    return obj


def rigid(obj, rig, bone):
    return skin(obj, rig, [{bone: 1.0}] * len(obj.data.vertices))


def blend_chain(t, bones, stops, soft=0.12):
    """Reparte el peso entre huesos consecutivos según un parámetro t."""
    w = {bones[0]: 1.0}
    for i, stop in enumerate(stops):
        k = max(0.0, min(1.0, (t - (stop - soft)) / (2 * soft)))
        if k <= 0:
            break
        prev = w.pop(bones[i], 0.0)
        if k < 1:
            w[bones[i]] = prev * (1 - k)
        w[bones[i + 1]] = prev * k
    return w


def rest_to_local(rig, bone, offset):
    """Desplazamiento en espacio armadura -> location local del hueso."""
    return rig.data.bones[bone].matrix_local.to_3x3().inverted() @ Vector(offset)


def rot_to_local(rig, bone, rx=0.0, ry=0.0, rz=0.0):
    """Giro expresado en ejes del personaje (radianes) -> Euler local del hueso."""
    R = rig.data.bones[bone].matrix_local.to_3x3()
    world = Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rx, 3, "X")
    return (R.inverted() @ world @ R).to_euler("XYZ")


def axis_local(rig, bone, axis, angle):
    R = rig.data.bones[bone].matrix_local.to_3x3()
    return Matrix.Rotation(angle, 3, (R.inverted() @ V(axis)).normalized()).to_euler("XYZ")
