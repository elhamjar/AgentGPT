"""Sets (backgrounds) as 3D scenes. Each builder returns handles for the things that move."""
import math

import bpy

from kit import displace, empty, hexc, light, mat, obj, tree


# ---------------------------------------------------------------- world + set
def night_sky():
    w = bpy.data.worlds.new("night")
    bpy.context.scene.world = w
    nt = tree(w)
    n, l = nt.nodes, nt.links
    tc, sep = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Generated"], sep.inputs[0])
    sky = n.new("ShaderNodeValToRGB")
    e = sky.color_ramp.elements
    e[0].position, e[0].color = 0.0, hexc("#6a4a86")
    e[1].position, e[1].color = 0.4, hexc("#0d1540")
    l.new(sep.outputs["Z"], sky.inputs["Fac"])
    # soft painted cloud bands
    mp, cloud, cramp = n.new("ShaderNodeMapping"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeValToRGB")
    mp.inputs["Scale"].default_value = (1.5, 1.5, 7)
    cloud.inputs["Scale"].default_value = 2.5
    cloud.inputs["Detail"].default_value = 4
    cramp.color_ramp.elements[0].position = 0.5
    cramp.color_ramp.elements[1].position = 0.75
    l.new(tc.outputs["Generated"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], cloud.inputs["Vector"])
    l.new(cloud.outputs["Fac"], cramp.inputs["Fac"])
    cmix = n.new("ShaderNodeMix")
    cmix.data_type = "RGBA"
    cmix.inputs[7].default_value = hexc("#7d63a8")
    l.new(cramp.outputs["Color"], cmix.inputs["Factor"])
    l.new(sky.outputs["Color"], cmix.inputs[6])
    # stars above the horizon
    vor, lt, gt, both = n.new("ShaderNodeTexVoronoi"), n.new("ShaderNodeMath"), n.new("ShaderNodeMath"), n.new("ShaderNodeMath")
    vor.inputs["Scale"].default_value = 220
    lt.operation, gt.operation, both.operation = "LESS_THAN", "GREATER_THAN", "MULTIPLY"
    lt.inputs[1].default_value, gt.inputs[1].default_value = 0.03, 0.06
    l.new(tc.outputs["Generated"], vor.inputs["Vector"])
    l.new(vor.outputs["Distance"], lt.inputs[0])
    l.new(sep.outputs["Z"], gt.inputs[0])
    l.new(lt.outputs[0], both.inputs[0])
    l.new(gt.outputs[0], both.inputs[1])
    smix = n.new("ShaderNodeMix")
    smix.data_type = "RGBA"
    smix.inputs[7].default_value = (5, 5, 4, 1)
    l.new(both.outputs[0], smix.inputs["Factor"])
    l.new(cmix.outputs[2], smix.inputs[6])
    bg = n.get("Background")
    l.new(smix.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.7


def beam_material():
    m = bpy.data.materials.new("beam")
    nt = tree(m)
    n, l = nt.nodes, nt.links
    n.remove(n.get("Principled BSDF"))
    tc, sep, lw = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeLayerWeight")
    inv, fac = n.new("ShaderNodeMath"), n.new("ShaderNodeMath")
    inv.operation, fac.operation = "SUBTRACT", "MULTIPLY"
    inv.inputs[0].default_value = 1.0
    lw.inputs["Blend"].default_value = 0.3
    l.new(tc.outputs["Generated"], sep.inputs[0])
    l.new(lw.outputs["Facing"], inv.inputs[1])               # soft edges
    zz, ee = n.new("ShaderNodeMath"), n.new("ShaderNodeMath")
    zz.operation = ee.operation = "POWER"
    zz.inputs[1].default_value, ee.inputs[1].default_value = 3, 2
    l.new(sep.outputs["Z"], zz.inputs[0])                     # bright at the lamp, fading out
    l.new(inv.outputs[0], ee.inputs[0])
    l.new(zz.outputs[0], fac.inputs[0])
    l.new(ee.outputs[0], fac.inputs[1])
    scale = n.new("ShaderNodeMath")
    scale.operation, scale.inputs[1].default_value = "MULTIPLY", 0.3
    l.new(fac.outputs[0], scale.inputs[0])
    em, tr, mx = n.new("ShaderNodeEmission"), n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeMixShader")
    em.inputs["Color"].default_value, em.inputs["Strength"].default_value = hexc("#ffe0a0"), 2.5
    l.new(scale.outputs[0], mx.inputs["Fac"])
    l.new(tr.outputs[0], mx.inputs[1])
    l.new(em.outputs[0], mx.inputs[2])
    l.new(mx.outputs[0], n.get("Material Output").inputs["Surface"])
    return m


def strand_nacht():
    sand = obj("plane", "sand", (0, -8, 0), (30, 15, 1), mat("sand", "#7a6c80", 0.95))
    displace(sand, 0.1, 1.2)
    sea = obj("plane", "sea", (0, 46, -0.06), (60, 40, 1), mat("sea", "#22407a", 0.2))
    driver = empty("wave_driver", (0, 0, 0))
    displace(sea, 0.3, 0.5, coords_object=driver)
    obj("uv_sphere", "foam", (0, 7.1, 0.0), (16, 0.22, 0.04), mat("foam", "#e4ecff", 0.6, brush=False))
    rock = mat("rock", "#4b4466", 0.85)
    for i, (x, y, s) in enumerate([(-1.9, 1.6, 0.8), (2.2, 2.6, 1.1), (-3.4, 5.5, 1.5), (1.25, -0.9, 0.3)]):
        r = obj("ico_sphere", f"rock{i}", (x, y, s * 0.3), (s, s * 0.9, s * 0.7), rock, subdivisions=3)
        displace(r, 0.3, 0.45, levels=1)
    wood = mat("wood", "#8d6a4c", 0.9)
    obj("cylinder", "drift1", (-0.95, -0.5, 0.05), (0.05, 0.05, 0.55), wood, rot=(0, math.radians(90), 0.4))
    obj("cylinder", "drift2", (-0.6, -0.25, 0.04), (0.04, 0.04, 0.35), wood, rot=(0, math.radians(90), -0.9))
    obj("uv_sphere", "moon", (-9, 80, 27), (3.2, 3.2, 3.2), mat("moon", "#fff3d1", emit="#fff3d1", strength=5, brush=False))
    isl = obj("ico_sphere", "island", (7, 40, -0.6), (6, 4, 2.4), mat("island", "#2e2b4c", 0.9), subdivisions=3)
    displace(isl, 0.6, 0.8, levels=1)
    red, white = mat("lh_red", "#b8433a", 0.6), mat("lh_white", "#e9e2d0", 0.6)
    for i in range(5):
        obj("cylinder", f"lh{i}", (7, 40, 1.6 + i * 1.1), (1.0 - i * 0.09, 1.0 - i * 0.09, 0.55),
            red if i % 2 == 0 else white, vertices=32)
    obj("cylinder", "lh_room", (7, 40, 7.4), (0.65, 0.65, 0.5),
        mat("lamp", "#ffd27a", emit="#ffcc66", strength=25, brush=False), vertices=32)
    obj("cone", "lh_roof", (7, 40, 8.3), (0.9, 0.9, 0.5), red, vertices=32)
    light("lh_light", "POINT", (7, 38.8, 7.4), 4000, (1.0, 0.75, 0.4), 0.5)
    pivot = empty("beam_pivot", (7, 40, 7.4))
    obj("cone", "beam", (11, 0, 0), (1.8, 1.8, 11), beam_material(), rot=(0, math.radians(-90), 0),
        parent=pivot, vertices=48)  # tip at the lamp, wide end far away
    return {"waves": driver, "beam": pivot}
