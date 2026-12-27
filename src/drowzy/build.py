"""Construye la escena maestra completa y guarda el .blend."""
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from . import animation as A
from . import microscenes
from . import util as U
from .character import build_drowzy
from .crowd import People, build_audience, build_dj
from .materials import clay, glow, lin, palette, reset
from .plan import load_config, resolve_shots
from .sets import ANCHORS, build_corridor, build_dressing_room, build_theatre

V = Vector
STAGE_POS = V((0, -0.28, 0))


def set_origin(name):
    return ANCHORS[name] if name in ANCHORS else microscenes.anchor(name)


# ------------------------------------------------------------------- luces
def area(col, name, loc, target, energy, color, size, parent=None):
    l = bpy.data.lights.new(name, "AREA")
    l.energy, l.color, l.size = energy, color, size
    ob = U.add(name, l, col, loc=loc, parent=parent)
    ob.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def point(col, name, loc, energy, color, radius=0.2, parent=None):
    l = bpy.data.lights.new(name, "POINT")
    l.energy, l.color, l.shadow_soft_size = energy, color, radius
    return U.add(name, l, col, loc=loc, parent=parent)


def spot(col, name, loc, target, energy, color, angle, parent=None):
    l = bpy.data.lights.new(name, "SPOT")
    l.energy, l.color, l.spot_size, l.spot_blend = energy, color, math.radians(angle), 0.7
    ob = U.add(name, l, col, loc=loc, parent=parent)
    ob.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def light_sets(dressing, corridor, theatre):
    r = dressing.root
    area(dressing.col, "cam_key", (-1.5, -1.7, 2.0), (0, 0.1, 1.0), 55, (1.0, 0.80, 0.58), 1.0, r)
    area(dressing.col, "cam_relleno", (1.3, -1.6, 1.0), (0, 0.1, 1.05), 22, (0.6, 0.7, 1.0), 1.5, r)
    area(dressing.col, "cam_espejo", (0, 1.15, 2.35), (0, 0.0, 0.9), 38, (1.0, 0.72, 0.42), 1.2, r)
    point(dressing.col, "cam_ambiente", (-1.6, 0.9, 2.3), 18, (1.0, 0.65, 0.4), 0.4, r)
    r = corridor.root
    for y in (-1.2, 1.3, 3.8):
        area(corridor.col, "pas_techo", (0, y, 2.68), (0, y, 0), 24, (1.0, 0.84, 0.62), 0.6, r)
    area(corridor.col, "pas_entrada", (0, 6.45, 1.6), (0, 0, 1.0), 90, (0.25, 0.48, 1.0), 1.0, r)
    area(corridor.col, "pas_frente", (0, -2.8, 2.0), (0, 0, 1.0), 12, (0.55, 0.65, 1.0), 1.0, r)

    col = theatre.col
    lights = {
        "key": area(col, "tea_key", (-2.2, -3.0, 3.3), (0, -0.3, 1.1), 90, (0.80, 0.87, 1.0), 1.4),
        "fill": area(col, "tea_relleno", (2.6, -2.4, 1.7), (0, -0.3, 1.1), 30, (0.35, 0.52, 1.0), 2.0),
        "rim": area(col, "tea_contra", (0.6, 2.2, 3.0), (0, -0.3, 1.1), 130, (0.40, 0.66, 1.0), 0.9),
        "tl": area(col, "tea_telon_izq", (-2.6, 1.7, 3.2), (-2.0, 3.0, 0.8), 55, (0.12, 0.28, 1.0), 0.8),
        "tr": area(col, "tea_telon_der", (2.6, 1.7, 3.2), (2.0, 3.0, 0.8), 55, (0.12, 0.28, 1.0), 0.8),
        "follow": spot(col, "tea_seguidor", (0.0, -1.9, 3.35), (0, -0.28, 0.9), 0, (0.55, 0.82, 1.0), 40),
        "aud": area(col, "tea_publico", (0, -4.6, 3.4), (0, -4.6, 0), 28, (0.20, 0.34, 0.9), 4.0),
        "house": area(col, "tea_sala", (0, -3.0, 4.6), (0, -3.0, 0), 0, (1.0, 0.86, 0.66), 5.0),
        "entry": area(col, "tea_entrada", (-3.75, 1.75, 1.9), (-2.8, 1.45, 1.0), 45, (0.25, 0.50, 1.0), 0.5),
        "dj": point(col, "tea_dj", (1.0, 1.2, 1.9), 14, (0.65, 0.55, 1.0), 0.25),
        "face": area(col, "tea_rostro", (-0.35, -2.0, 1.05), (0, -0.35, 1.35), 14, (0.86, 0.88, 1.0), 0.9),
        "front": area(col, "tea_cortina_frente", (0, -3.6, 3.3), (0, -1.3, 1.3), 0, (0.62, 0.74, 1.0), 2.0),
    }
    return lights


def animate_theatre_lights(lights, ctx, tr):
    T = lambda t, a, w: U.smooth((t - a) / w)
    for f in range(1, ctx.frames + 1, 3):
        t = ctx.song(f)
        stage = T(t, 8.2, 0.5)  # la luz sube antes de que tome el micrófono
        reveal = T(t, 14.4, 1.5)
        house = T(t, 154.7, 1.2) * (1 - 0.8 * T(t, 162.0, 3.0))
        curtain = T(t, 162.0, 2.0)
        beat = ctx.pulse(t, 2.0)
        values = {
            "key": 22 + 95 * stage + 20 * reveal,
            "fill": 10 + 30 * stage,
            "face": (6 + 12 * stage) * (1 - curtain),
            "rim": 60 + 70 * stage + 20 * beat * reveal,
            "tl": 15 + 40 * reveal + 25 * beat * T(t, 99, 8),
            "tr": 15 + 40 * reveal + 25 * beat * T(t, 99, 8),
            "follow": (90 * stage + 200 * reveal) * (1 - curtain),
            "aud": 10 + 12 * reveal + 18 * T(t, 99, 20),
            "house": 420 * house,
            "front": 110 * curtain,
        }
        for name, e in values.items():
            tr.add(lights[name].data, "energy", f, round(e, 1), "LINEAR")


def build_aura(col, rig):
    """Aura celeste: cascarones que solo brillan en el borde y llamas onduladas."""
    mat = bpy.data.materials.new("aura_celeste")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    N, L = nt.nodes.new, nt.links.new
    facing = N("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.5
    power = N("ShaderNodeMath")
    power.operation, power.inputs[1].default_value = "POWER", 3.2
    L(facing.outputs["Facing"], power.inputs[0])
    noise = N("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.0
    geo = N("ShaderNodeNewGeometry")
    L(geo.outputs["Position"], noise.inputs["Vector"])
    fac = N("ShaderNodeMath")
    fac.operation = "MULTIPLY"
    L(power.outputs[0], fac.inputs[0])
    L(noise.outputs["Fac"], fac.inputs[1])
    clear = N("ShaderNodeBsdfTransparent")
    emit = N("ShaderNodeEmission")
    emit.inputs["Color"].default_value = lin("#7fd8ff")
    emit.inputs["Strength"].default_value = 0.8
    mix = N("ShaderNodeMixShader")
    L(fac.outputs[0], mix.inputs[0])
    L(clear.outputs[0], mix.inputs[1])
    L(emit.outputs[0], mix.inputs[2])
    L(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    mat.surface_render_method = "DITHERED"  # BLENDED rompe la profundidad de campo en EEVEE

    node = U.add("Aura", None, col, parent=rig)
    objs = []
    for i, (center, radii) in enumerate((((0, 0.05, 0.94), (0.46, 0.37, 1.03)),)):
        v, f = U.ellipsoid(center, radii, 48, 40)
        v = U.lumpy(v, 0.055 + 0.02 * i, 5.0, i)
        objs.append(U.mesh(f"Aura_cascaron_{i}", v, f, col, mat, parent=node))
    for k in range(12):
        a = math.pi * (k + 0.5) / 12  # solo detrás, sin tapar la cara
        path = [V((0.36 * math.cos(a) * (1 - 0.35 * u) + 0.05 * math.sin(u * 9 + k),
                   0.12 + 0.26 * math.sin(a) * (1 - 0.35 * u), 0.15 + u * (1.55 + 0.12 * (k % 3))))
                for u in [i / 16 for i in range(17)]]
        v, f, _ = U.tube(path, [0.0008 + 0.006 * math.sin(math.pi * i / 16) for i in range(17)], 8)
        objs.append(U.mesh(f"Aura_llama_{k}", v, f, col, mat, parent=node))
    for ob in objs:
        ob.visible_shadow = False
    lamps = [point(col, "Aura_luz_atras", (0, 0.45, 1.25), 22, (0.35, 0.80, 1.0), 0.3, rig),
             point(col, "Aura_luz_suelo", (0.25, -0.25, 0.15), 7, (0.35, 0.80, 1.0), 0.3, rig)]
    return node, objs + lamps


def build_title(theatre):
    """Rótulo final en letras infladas de plastilina, letra por letra."""
    lines = [("LIBRETO ABSTRACTO", 0.37, 2.42, ["#f2c14e", "#f59a4a"]),
             ("1. INTROSPECTIVO", 0.27, 1.95, ["#8fd3ff", "#d8efff"]),
             ("Drowzy JG", 0.38, 1.48, ["#f4efe4", "#f2c14e"])]
    outline = clay("titulo_borde", "#101a46", bump=0.4)
    letters = []
    R = U.rng(31)
    for body, size, z, colors in lines:
        chars = []
        for i, ch in enumerate(body):
            if ch == " ":
                chars.append((None, size * 0.34))
                continue
            ob = theatre.label("letra", ch, (0, -1.55, z),
                               clay("titulo_" + colors[i % 2], colors[i % 2], rough=0.55, bump=0.3),
                               size, extrude=0.022, bevel=0.013, offset=0.008)
            bpy.context.view_layer.update()
            chars.append((ob, ob.dimensions.x + size * 0.075))
        x = -sum(w for _, w in chars) / 2
        for ob, w in chars:
            if ob:
                loc = V((x + w / 2, -1.55 + R.uniform(-0.01, 0.01), z + R.uniform(-0.02, 0.02)))
                tilt = R.uniform(-0.11, 0.11)
                ob.location, ob.rotation_euler = loc, (math.pi / 2, tilt, 0)
                back = theatre.label("letra_borde", ob.data.body, loc + V((0, 0.035, 0)), outline,
                                     size, extrude=0.012, bevel=0.012, offset=0.026)
                back.rotation_euler = ob.rotation_euler
                letters.append((ob, back))
            x += w
    return letters


def animate_outro(theatre, letters, ctx, shot, tr):
    close_start = ctx.song(shot["f0"]) + 0.6
    for f in range(shot["f0"], shot["f1"] + 1, 2):
        t = ctx.song(f)
        k = U.smooth((t - close_start) / 2.6)
        for node, sx in theatre.anim["cortinas"]:
            tr.add(node, "location", f, (sx * U.lerp(5.9, 1.88, k), -1.25 - (0.025 if sx > 0 else 0), 0))
        for i, pair in enumerate(letters):
            a = (t - (close_start + 2.6) - i * 0.055) / 0.28
            pop = 0.0 if a <= 0 else (1.0 if a >= 1 else 1 + 2.7 * (a - 1) ** 3 + 1.7 * (a - 1) ** 2)
            for ob in pair:
                tr.add(ob, "scale", f, (pop, pop, pop))


# ----------------------------------------------------------------- cámaras
def build_cameras(shots, ctx, col, scene, tr):
    for shot in shots:
        cam = bpy.data.cameras.new(f"CAM_{shot['id']}")
        cam.sensor_width = 36.0
        cam.dof.use_dof = True
        cam.dof.aperture_fstop = shot["f"]
        cam.clip_end = 200
        ob = U.add(f"CAM_{shot['id']}", cam, col)
        origin = V(set_origin(shot["set"]))
        a, b = shot["camara"]
        prev = None
        hold = shot.get("espera", 0.0)
        for f in range(shot["f0"], shot["f1"] + 1):
            u = (f - shot["f0"]) / max(1, shot["f1"] - shot["f0"])
            v = max(0.0, (u - hold) / (1 - hold)) if hold < 1 else 0
            e = 0.45 * v + 0.55 * U.smooth(v)
            t = ctx.song(f)
            pos = origin + V(a[:3]).lerp(V(b[:3]), e)
            target = origin + V(a[3:6]).lerp(V(b[3:6]), e)
            dist = (target - pos).length
            amp = 0.0022 * min(dist, 4.0)
            pos += V((math.sin(t * 1.7) * amp, 0, math.sin(t * 1.15 + 1.3) * amp))
            quat = (target - pos).to_track_quat("-Z", "Y")
            prev = quat.to_euler("XYZ", prev) if prev else quat.to_euler("XYZ")
            tr.add(ob, "location", f, pos, "LINEAR")
            tr.add(ob, "rotation_euler", f, prev, "LINEAR")
            tr.add(cam, "lens", f, round(U.lerp(a[6], b[6], e), 3), "LINEAR")
            tr.add(cam, "dof.focus_distance", f, round((target - pos).length, 3), "LINEAR")
        marker = scene.timeline_markers.new(f"{shot['id']} {shot['titulo']}", frame=shot["f0"])
        marker.camera = ob
        shot["cam_obj"] = ob
    scene.camera = shots[0]["cam_obj"]


def transitions(shots, ctx, scene):
    keys = {1: 0.0}

    def ramp(f0, f1, v0, v1):
        for f in range(max(1, f0), min(ctx.frames, f1) + 1):
            keys[f] = U.lerp(v0, v1, (f - f0) / max(1, f1 - f0))

    for i, s in enumerate(shots):
        if s.get("fundido_entrada"):
            ramp(s["f0"], s["f0"] + int(s["fundido_entrada"] * ctx.fps), -9.0, 0.0)
        if s.get("transicion") and i:
            ramp(s["f0"] - 4, s["f0"] - 1, 0.0, -3.5)
            ramp(s["f0"], s["f0"] + 4, -3.5, 0.0)
        if s.get("fundido_salida"):
            n = int(s["fundido_salida"] * ctx.fps)
            ramp(s["f1"] - n, s["f1"] - 2, 0.0, -14.0)
            ramp(s["f1"] - 1, s["f1"], -14.0, -14.0)
    frames = sorted(keys)
    U.keys(scene, "view_settings.exposure", [(f, keys[f]) for f in frames], interp="LINEAR")


def visibility(shots, groups, tr):
    """groups: {nombre: (objetos, predicado(plano))}. Claves solo cuando cambia."""
    for _, (objs, visible) in groups.items():
        state = [(s["f0"], 0.0 if visible(s) else 1.0) for s in shots]
        changes, last = [], None
        for f, v in state:
            if v != last:
                changes.append((f, v))
                last = v
        for ob in objs:
            U.keys(ob, "hide_render", changes)
            U.keys(ob, "hide_viewport", changes)


def add_references(root, cfg, col):
    for key, x in (("storyboard_referencia", -6), ("personaje_referencia", 6)):
        path = root / cfg[key]
        img = bpy.data.images.load(str(path))
        img.pack()
        ob = U.add(f"REF_{path.stem}", None, col, loc=(x, 12, 3), rot=(math.pi / 2, 0, 0))
        ob.empty_display_type, ob.data, ob.empty_display_size = "IMAGE", img, 5
        ob.hide_render = True
    col.hide_render = True
    col.hide_viewport = True


def add_audio(root, cfg, ctx, scene):
    se = scene.sequence_editor_create()
    path = str(root / cfg["audio"])
    strip = se.strips.new_sound(name="INTROSPECTIVO", filepath=path, channel=1,
                                frame_start=ctx.frame(0.0))
    strip.sound.pack()
    scene.sync_mode = "AUDIO_SYNC"


def apply_quality(scene, rc, name=None):
    """Aplica uno de los perfiles de config/render_config.json."""
    q = rc["calidades"][name or rc["calidad"]]
    scene.render.engine = q["motor"]
    if q["motor"] == "CYCLES":
        if "cycles" not in bpy.context.preferences.addons:
            bpy.ops.preferences.addon_enable(module="cycles")
        c = scene.cycles
        c.device = "CPU"
        c.samples = q["muestras"]
        c.use_adaptive_sampling = True
        c.adaptive_threshold = 0.02
        c.max_bounces = 4
        c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 2, 3, 2
        c.transparent_max_bounces = 12
        c.caustics_reflective = c.caustics_refractive = False
        c.use_denoising = True
        c.sample_clamp_indirect = 4.0
        scene.render.use_persistent_data = True
    else:
        scene.eevee.taa_render_samples = q["muestras"]
    return q


def render_settings(scene, rc):
    apply_quality(scene, rc)
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = rc["ancho"], rc["alto"], 100
    r.fps, r.fps_base = 24, 1.0
    r.image_settings.file_format = "PNG"
    r.image_settings.compression = 40
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = rc["vista"]


def build(root, save=True, library=True):
    root = Path(root).resolve()
    cfg = load_config(root)
    timing = json.loads((root / cfg["mapa_tiempos"]).read_text(encoding="utf-8"))
    ctx = A.Context(timing, cfg["fps"], cfg["preroll_segundos"])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    reset()
    scene = bpy.context.scene
    scene.name = "MASTER_Introspectivo"
    scene.frame_start, scene.frame_end = 1, ctx.frames
    render_settings(scene, cfg["render"])
    world = bpy.data.worlds.new("noche")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = lin("#10142a")
    bg.inputs["Strength"].default_value = 0.6

    C = {n: U.collection(n) for n in (
        "00_Referencias", "01_Personaje", "02_Rig", "03_Escenarios", "04_Objetos", "05_Publico",
        "06_DJ", "07_Camaras", "08_Iluminacion", "09_Microescenas")}
    add_references(root, cfg, C["00_Referencias"])
    rig, mouth = build_drowzy(C["01_Personaje"], C["02_Rig"], cfg.get("boca", False))
    mats = palette()
    mic = A.build_microphone(C["04_Objetos"], mats)

    dressing = build_dressing_room(C["03_Escenarios"])
    corridor = build_corridor(C["03_Escenarios"])
    theatre = build_theatre(C["03_Escenarios"])
    people = People()
    before = set(theatre.col.objects)
    crowd = build_audience(theatre, people)
    public_objs = set(theatre.col.objects) - before
    dj = build_dj(theatre, people)
    dj_objs = set(theatre.col.objects) - before - public_objs
    for ob in public_objs:
        theatre.col.objects.unlink(ob)
        C["05_Publico"].objects.link(ob)
    for ob in dj_objs:
        theatre.col.objects.unlink(ob)
        C["06_DJ"].objects.link(ob)
    micro = microscenes.build_all(C["09_Microescenas"])
    lights = light_sets(dressing, corridor, theatre)
    aura_node, aura_objs = build_aura(C["08_Iluminacion"], rig)
    letters = build_title(theatre)

    shots = resolve_shots(cfg["planos"], timing, cfg["fps"], cfg["preroll_segundos"])
    by_id = {s["id"]: s for s in shots}
    for s in shots:
        s["origin"] = set_origin(s["set"])

    _, grips, ctrls = A.setup_controls(rig, C["02_Rig"])
    stand_axis = V((0, 0.34, 0.94)).normalized()
    stand_local = V((0.0, -0.289, 1.231))
    stand_world = (Matrix.Translation(STAGE_POS) @ Matrix.Translation(stand_local - stand_axis * 0.075)
                   @ stand_axis.to_track_quat("Z", "Y").to_matrix().to_4x4())
    gorra, cambio = by_id["13"], by_id["14"]
    marks = {
        "cap_turned": ctx.song(gorra["f0"]) + 0.6 * (gorra["f1"] - gorra["f0"]) / ctx.fps,
        "switch": ctx.song(cambio["f0"]) + 0.45 * (cambio["f1"] - cambio["f0"]) / ctx.fps,
        "stand_local": stand_local, "stand_world": stand_world, "grab_frame": by_id["07"]["f0"],
    }
    performer = A.Performer(rig, mouth, mic, grips, ctrls, ctx, marks)
    if library:
        A.bake_library(performer, rig)
    tr = A.Tracks()
    performer.run(shots, tr)

    stand = theatre.anim["soporte"]
    tr.add(stand, "location", 1, (0, 0, 0))
    tr.add(stand, "location", by_id["09"]["f0"], (1.05, 0.12, 0))
    spans = [(s["f0"], s["f1"]) for s in shots if s["set"] == "teatro"]
    A.animate_crowd(crowd, dj, theatre, ctx, spans, tr, ctx.song(by_id["05"]["f0"]) + 0.6)
    animate_theatre_lights(lights, ctx, tr)
    animate_outro(theatre, letters, ctx, by_id["31"], tr)
    for f in range(1, ctx.frames + 1, 3):
        t = ctx.song(f)
        grow = U.smooth((t - marks["cap_turned"] + 0.3) / 0.8)
        tr.add(aura_node, "scale", f, [grow * (1 + 0.04 * ctx.pulse(t, 1.0))] * 2
               + [grow * (1 + 0.025 * math.sin(t * 7))])
        tr.add(aura_node, "rotation_euler", f, (0, 0, 0.12 * math.sin(t * 2.1)))
    for name, (mset, run) in micro.items():
        for s in shots:
            if s["set"] == name:
                if name == "cielo":
                    run(s["f0"], s["f1"], s.get("tormenta", False))
                else:
                    run(s["f0"], s["f1"])
    tr.write()

    build_cameras(shots, ctx, C["07_Camaras"], scene, tr)
    tr.write()
    transitions(shots, ctx, scene)

    char_objs = [o for o in C["01_Personaje"].all_objects] + [rig]
    mic_objs = [mic] + list(c for c in mic.children if c.type == "MESH")
    theatre_objs = set(theatre.col.objects) | public_objs | dj_objs
    closing = {node for node, _ in theatre.anim["cortinas"]}
    closing |= {c for node in closing for c in node.children}
    title = {o for pair in letters for o in pair}
    in_set = lambda name: (lambda s: s["set"] == name)
    on_stage = lambda s: s["set"] == "teatro" and s["id"] != "05"
    groups = {
        "drowzy": (char_objs, lambda s: bool(s["do"]) and s["set"] in ANCHORS and s["id"] not in ("05", "28b_")),
        "mic": (mic_objs, on_stage),
        "aura": (aura_objs, lambda s: on_stage(s) and s["start"] >= marks["cap_turned"] - 2.5
                 and s["id"] != "31"),
        "teatro": (list(theatre_objs - closing - title), in_set("teatro")),
        "outro": (list(closing | title), lambda s: s["id"] == "31"),
        "camerino": (list(dressing.col.objects), in_set("camerino")),
        "pasillo": (list(corridor.col.objects), in_set("pasillo")),
    }
    for name, (mset, _) in micro.items():
        groups[name] = (list(mset.col.objects), in_set(name))
    visibility(shots, groups, tr)
    add_audio(root, cfg, ctx, scene)
    scene.frame_set(1)

    summary = {"fotogramas": ctx.frames, "duracion_audio": ctx.duration,
               "planos": [{k: s[k] for k in ("id", "titulo", "set", "f0", "f1")} for s in shots],
               "objetos": len(bpy.data.objects), "mallas": len(bpy.data.meshes),
               "materiales": len(bpy.data.materials), "acciones": len(bpy.data.actions),
               "boca": mouth is not None}
    if save:
        out = root / cfg["salida_blend"]
        out.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.make_paths_relative() if bpy.data.filepath else None
        bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=True)
        (out.parent / "resumen_construccion.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary
