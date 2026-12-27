"""Plastilina procedural: variación de color, huellas y microrrelieve."""
import bpy

_cache = {}


def lin(hexa):
    def f(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hexa.lstrip("#")
    return (f(int(h[0:2], 16)), f(int(h[2:4], 16)), f(int(h[4:6], 16)), 1.0)


def reset():
    _cache.clear()


def _bsdf(mat):
    return mat.node_tree.nodes["Principled BSDF"]


def clay(name, hexa, rough=0.78, bump=0.35, variation=0.14, scale=18.0,
         metallic=0.0, prints=True, spec=0.3):
    if name in _cache:
        return _cache[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = _bsdf(mat)
    base = lin(hexa)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Specular IOR Level"].default_value = spec
    mat.diffuse_color = base
    co = N("ShaderNodeTexCoord")

    tone = N("ShaderNodeTexNoise")
    tone.inputs["Scale"].default_value = scale * 0.35
    tone.inputs["Detail"].default_value = 3
    L(co.outputs["Object"], tone.inputs["Vector"])
    ramp = N("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[0].color = tuple(c * (1 - variation) for c in base[:3]) + (1,)
    ramp.color_ramp.elements[1].color = tuple(min(1, c * (1 + variation)) for c in base[:3]) + (1,)
    L(tone.outputs["Fac"], ramp.inputs["Fac"])
    L(ramp.outputs["Color"], b.inputs["Base Color"])

    if bump:
        grain = N("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value = scale * 5
        grain.inputs["Detail"].default_value = 2
        L(co.outputs["Object"], grain.inputs["Vector"])
        height = grain.outputs["Fac"]
        if prints:
            # Huellas de dedos: hoyuelos suaves e irregulares sobre el grano.
            dents = N("ShaderNodeTexVoronoi")
            dents.feature = "SMOOTH_F1"
            dents.inputs["Scale"].default_value = scale * 1.6
            L(co.outputs["Object"], dents.inputs["Vector"])
            mix = N("ShaderNodeMath")
            mix.operation = "MULTIPLY_ADD"
            mix.inputs[1].default_value = 0.9
            L(dents.outputs["Distance"], mix.inputs[0])
            L(height, mix.inputs[2])
            height = mix.outputs["Value"]
        bn = N("ShaderNodeBump")
        bn.inputs["Strength"].default_value = bump
        bn.inputs["Distance"].default_value = 0.008
        L(height, bn.inputs["Height"])
        L(bn.outputs["Normal"], b.inputs["Normal"])
    _cache[name] = mat
    return mat


def glow(name, hexa, strength=4.0, alpha=1.0):
    if name in _cache:
        return _cache[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = _bsdf(mat)
    b.inputs["Base Color"].default_value = lin(hexa)
    b.inputs["Emission Color"].default_value = lin(hexa)
    b.inputs["Emission Strength"].default_value = strength
    b.inputs["Alpha"].default_value = alpha
    mat.diffuse_color = lin(hexa)
    _cache[name] = mat
    return mat


def mirror(name="espejo"):
    if name not in _cache:
        mat = clay(name, "#66708a", rough=0.08, bump=0, variation=0.02, metallic=1.0)
        _cache[name] = mat
    return _cache[name]


def palette():
    return {
        "skin": clay("piel", "#a87042", bump=0.13, variation=0.06, scale=14),
        "lip": clay("labios", "#8a4a35", bump=0.2, variation=0.05),
        "mouth": clay("boca_interior", "#2a0f0c", bump=0, prints=False),
        "teeth": clay("dientes", "#d9d0bd", bump=0.05, variation=0.02),
        "eyew": clay("ojo_blanco", "#ddd8cf", rough=0.45, bump=0.05, variation=0.02),
        "iris": clay("iris", "#1d110b", rough=0.3, bump=0, variation=0.02, spec=0.6),
        "hair": clay("cabello", "#171214", rough=0.7, bump=0.45, variation=0.3, scale=30),
        "hoodie": clay("sudadera", "#a7a6ab", rough=0.95, bump=0.55, variation=0.1, scale=34,
                       prints=False),
        "vest": clay("chaleco", "#17151a", rough=0.8, bump=0.4, variation=0.2, scale=30),
        "jeans": clay("pantalon", "#20283f", rough=0.92, bump=0.6, variation=0.28, scale=26),
        "shoeb": clay("zapato_negro", "#141316", rough=0.6, bump=0.25),
        "shoew": clay("zapato_blanco", "#d6d1c7", rough=0.7, bump=0.25, variation=0.06),
        "gold": clay("oro", "#d9a63c", rough=0.32, bump=0.12, variation=0.08, metallic=0.95),
        "cap": clay("gorra_azul", "#24479c", rough=0.75, bump=0.4, variation=0.14),
        "white": clay("blanco", "#e6e2da", bump=0.15, variation=0.04),
        "metal": clay("metal", "#777b86", rough=0.35, bump=0.1, metallic=0.9, prints=False),
        "black": clay("negro", "#0f0e12", rough=0.65, bump=0.25),
    }
