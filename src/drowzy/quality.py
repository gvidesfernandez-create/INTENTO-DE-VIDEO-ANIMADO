"""Control de calidad del .blend abierto: estructura, rig y movimiento medido."""
import bpy
from mathutils import Vector

HEAD = Vector((0.0, 0.005, 1.462))


def check_structure(expect_shots, mouth):
    errors = []
    scene = bpy.context.scene
    rig = bpy.data.objects.get("Drowzy_Rig")
    if not rig or rig.type != "ARMATURE":
        return ["No existe la armadura Drowzy_Rig"]
    need = ["root", "pelvis", "spine1", "spine2", "neck", "head", "jaw", "cap", "pendant"]
    need += [f"{n}.{s}" for s in "LR" for n in (
        "clavicle", "upper_arm", "forearm", "hand", "thigh", "shin", "foot", "ik_hand", "ik_foot",
        "pole_elbow", "pole_knee", "eye", "lid.up", "lid.lo", "brow", "thumb.01", "index.01",
        "middle.01", "ring.01", "pinky.01")]
    errors += [f"Falta el hueso {b}" for b in need if b not in rig.data.bones]
    for name in ("forearm.L", "forearm.R", "shin.L", "shin.R"):
        if not any(c.type == "IK" for c in rig.pose.bones[name].constraints):
            errors.append(f"{name} sin IK")
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Drowzy_")]
    if len(meshes) < 60 or sum(len(o.data.vertices) for o in meshes) < 40000:
        errors.append("El personaje tiene menos geometría de la esperada")
    has_mouth = "Drowzy_Boca" in bpy.data.objects
    if has_mouth != mouth:
        errors.append("La boca no coincide con la opción \"boca\" de la configuración")
    cams = [o for o in bpy.data.objects if o.type == "CAMERA"]
    markers = [m for m in scene.timeline_markers if m.camera]
    if len(cams) != expect_shots or len(markers) != expect_shots:
        errors.append(f"Cámaras/marcadores: {len(cams)}/{len(markers)}, planos: {expect_shots}")
    strips = [s for s in scene.sequence_editor.strips_all if s.type == "SOUND"] \
        if scene.sequence_editor else []
    if not strips or not strips[0].sound.packed_file:
        errors.append("El audio no está empaquetado en el timeline")
    for img in bpy.data.images:
        if img.source == "FILE" and not img.packed_file:
            errors.append(f"Imagen sin empaquetar: {img.name}")
    refs = bpy.data.collections.get("00_Referencias")
    if not refs or not refs.hide_render:
        errors.append("Las referencias deben estar excluidas del render")
    for o in bpy.data.objects:
        if o.type == "EMPTY" and o.empty_display_type == "IMAGE" and not o.hide_render:
            errors.append(f"Referencia visible en render: {o.name}")
    return errors


def check_rig_deforms():
    """Mueve un brazo y la cadera y comprueba que la malla responde."""
    errors = []
    scene = bpy.context.scene
    scene.frame_set(scene.frame_start)
    rig = bpy.data.objects["Drowzy_Rig"]

    def sample(name):
        dg = bpy.context.evaluated_depsgraph_get()
        ev = bpy.data.objects[name].evaluated_get(dg)
        me = ev.to_mesh()
        pts = [v.co.copy() for v in me.vertices]
        ev.to_mesh_clear()
        return pts

    for obj, bone, delta in (("Drowzy_Manga_L", "ik_hand.L", (0.0, -0.12, 0.18)),
                             ("Drowzy_Cabeza", "head", None)):
        ob = bpy.data.objects[obj]
        hidden = ob.hide_viewport
        saved = rig.animation_data.action
        slot = rig.animation_data.action_slot
        before_frame = scene.frame_current
        ob.animation_data_clear() if False else None
        ob.hide_viewport = False
        a = sample(obj)
        rig.animation_data.action = None
        pb = rig.pose.bones[bone]
        if delta:
            pb.location = pb.location + Vector(delta)
        else:
            pb.rotation_euler.x += 0.4
        b = sample(obj)
        rig.animation_data.action = saved
        rig.animation_data.action_slot = slot
        ob.hide_viewport = hidden
        scene.frame_set(before_frame)
        if max((p - q).length for p, q in zip(a, b)) < 0.01:
            errors.append(f"{obj} no se deforma al mover {bone}")
    return errors


def check_motion(shots, step=2):
    """Recorre el timeline y mide alcance del IK, saltos de codo, contacto y penetraciones."""
    scene = bpy.context.scene
    rig = bpy.data.objects["Drowzy_Rig"]
    mic = bpy.data.objects["Drowzy_Microfono"]
    issues = []
    for shot in shots:
        last = {}
        for f in range(shot["f0"], shot["f1"] + 1, step):
            scene.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            r = rig.evaluated_get(dg)
            if rig.hide_render:
                break
            bones = r.pose.bones
            head_m = bones["head"].matrix @ rig.data.bones["head"].matrix_local.inverted()
            head = head_m @ HEAD
            for s in "LR":
                wrist = bones[f"forearm.{s}"].tail
                target = bones[f"ik_hand.{s}"].head
                elbow = bones[f"forearm.{s}"].head.copy()
                miss = (wrist - target).length
                if miss > 0.035:
                    issues.append((shot["id"], f, f"mano {s} fuera de alcance", miss))
                if s in last and (elbow - last[s]).length > 0.16:
                    issues.append((shot["id"], f, f"salto de codo {s}", (elbow - last[s]).length))
                last[s] = elbow
                if (bones[f"hand.{s}"].tail - head).length < 0.115:
                    issues.append((shot["id"], f, f"mano {s} dentro de la cabeza",
                                   (bones[f"hand.{s}"].tail - head).length))
            if not mic.hide_render:
                cap = r.matrix_world.inverted() @ (mic.evaluated_get(dg).matrix_world
                                                   @ Vector((0, 0, 0.076)))
                if (cap - head).length < 0.145:
                    issues.append((shot["id"], f, "micrófono dentro de la cabeza", (cap - head).length))
    return issues
