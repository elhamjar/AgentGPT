"""Sets (backgrounds) as 3D scenes. Each builder returns handles for the things that move."""
import math

import bpy

from kit import cut_mesh, displace, empty, hexc, light, mat, obj, rad, strand, tree


# ---------------------------------------------------------------- world + set
def night_sky(stars=0.03, strength=0.7):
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
    lt.inputs[1].default_value, gt.inputs[1].default_value = stars, 0.06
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
    bg.inputs["Strength"].default_value = strength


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


def day_sky():
    """Morning: blue zenith, warm peach horizon."""
    w = bpy.data.worlds.new("day")
    bpy.context.scene.world = w
    nt = tree(w)
    n, l = nt.nodes, nt.links
    tc, sep, sky = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    l.new(tc.outputs["Generated"], sep.inputs[0])
    e = sky.color_ramp.elements
    e[0].position, e[0].color = 0.0, hexc("#ffb48a")
    e[1].position, e[1].color = 0.45, hexc("#5f9fe0")
    e.new(0.12).color = hexc("#ffd9a0")
    l.new(sep.outputs["Z"], sky.inputs["Fac"])
    bg = n.get("Background")
    l.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0


def moonlight(strength=1.3):
    light("moonlight", "SUN", (0, 0, 0), strength, (0.55, 0.65, 1.0), rad(8), rot=(rad(55), 0, rad(200)))
    light("rim", "AREA", (0, 2.5, 2.5), 250, (0.55, 0.6, 1.0), 3, rot=(rad(-55), 0, 0))
    light("front_fill", "AREA", (0.5, -3, 2), 60, (0.7, 0.75, 1.0), 3, rot=(rad(50), 0, rad(10)))


def sea(y=46, z=-0.06, color="#22407a", size=(60, 40)):
    water = obj("plane", "sea", (0, y, z), (*size, 1), mat("sea_" + color, color, 0.2))
    driver = empty("wave_driver", (0, 0, 0))
    displace(water, 0.3, 0.5, coords_object=driver)
    return driver


def lighthouse(loc, s=1.0, lit=True, beam=True):
    """Striped lighthouse; returns the beam pivot (rotate it about Z) or None."""
    x, y, z = loc
    red, white = mat("lh_red", "#b8433a", 0.6), mat("lh_white", "#e9e2d0", 0.6)
    for i in range(5):
        obj("cylinder", f"lh{i}", (x, y, z + (1.6 + i * 1.1) * s), ((1.0 - i * 0.09) * s, (1.0 - i * 0.09) * s, 0.55 * s),
            red if i % 2 == 0 else white, vertices=32)
    lamp = mat("lamp", "#ffd27a", emit="#ffcc66", strength=25, brush=False) if lit else mat("lamp_off", "#7d8aa0", 0.1)
    obj("cylinder", "lh_room", (x, y, z + 7.4 * s), (0.65 * s, 0.65 * s, 0.5 * s), lamp, vertices=32)
    obj("cone", "lh_roof", (x, y, z + 8.3 * s), (0.9 * s, 0.9 * s, 0.5 * s), red, vertices=32)
    if not lit:
        return None
    light("lh_light", "POINT", (x, y - 1.2 * s, z + 7.4 * s), 4000 * s, (1.0, 0.75, 0.4), 0.5 * s)
    if not beam:
        return None
    pivot = empty("beam_pivot", (x, y, z + 7.4 * s))
    obj("cone", "beam", (11 * s, 0, 0), (1.8 * s, 1.8 * s, 11 * s), beam_material(), rot=(0, rad(-90), 0),
        parent=pivot, vertices=48)  # tip at the lamp, wide end far away
    return pivot


def rocks(spots, color="#4b4466"):
    rock = mat("rock_" + color, color, 0.85)
    for i, (x, y, s) in enumerate(spots):
        r = obj("ico_sphere", f"rock{i}", (x, y, s * 0.3), (s, s * 0.9, s * 0.7), rock, subdivisions=3)
        displace(r, 0.3, 0.45, levels=1)


def strand_nacht():
    night_sky()
    moonlight()
    sand = obj("plane", "sand", (0, -8, 0), (30, 15, 1), mat("sand", "#7a6c80", 0.95))
    displace(sand, 0.1, 1.2)
    waves = sea()
    obj("uv_sphere", "foam", (0, 7.1, 0.0), (16, 0.22, 0.04), mat("foam", "#e4ecff", 0.6, brush=False))
    rocks([(-1.9, 1.6, 0.8), (2.2, 2.6, 1.1), (-3.4, 5.5, 1.5), (1.25, -0.9, 0.3)])
    wood = mat("wood", "#8d6a4c", 0.9)
    obj("cylinder", "drift1", (-0.95, -0.5, 0.05), (0.05, 0.05, 0.55), wood, rot=(0, rad(90), 0.4))
    obj("cylinder", "drift2", (-0.6, -0.25, 0.04), (0.04, 0.04, 0.35), wood, rot=(0, rad(90), -0.9))
    obj("uv_sphere", "moon", (-9, 80, 27), (3.2, 3.2, 3.2), mat("moon", "#fff3d1", emit="#fff3d1", strength=5, brush=False))
    isl = obj("ico_sphere", "island", (7, 40, -0.6), (6, 4, 2.4), mat("island", "#2e2b4c", 0.9), subdivisions=3)
    displace(isl, 0.6, 0.8, levels=1)
    return {"waves": waves, "beam": lighthouse((7, 40, 0))}


def meer_nacht():
    """Open sea, everyone in a rowing boat (the boat is the stage and rocks)."""
    night_sky()
    moonlight(1.1)
    waves = sea(y=10, z=-0.2, color="#1d3a72", size=(80, 60))
    obj("uv_sphere", "moon", (-12, 70, 9), (3.5, 3.5, 3.5), mat("moon", "#fff3d1", emit="#fff3d1", strength=5, brush=False))
    obj("plane", "moon_path", (-6, 30, -0.1), (2.2, 30, 1), mat("glint", "#fff0c0", emit="#fff0c0", strength=0.6, brush=0.8),
        rot=(0, 0, rad(-11)))
    isl = obj("ico_sphere", "island", (14, 70, -0.8), (5, 3, 2), mat("island", "#2e2b4c", 0.9), subdivisions=3)
    displace(isl, 0.5, 0.8, levels=1)
    beam = lighthouse((14, 70, 0), s=0.6)
    stage = empty("boat", (0, 0.1, 0))
    wood, dark = mat("boat_wood", "#8a5a36", 0.8), mat("boat_dark", "#5c3a24", 0.8)
    hull = obj("uv_sphere", "hull", (0, 0, 0.12), (1.3, 0.55, 0.42), wood, parent=stage, segments=48, ring_count=24)
    cut_mesh(hull, lambda x, y, z: z <= 0.35)
    hull.modifiers.new("thick", "SOLIDIFY").thickness = 0.06
    obj("torus", "rim", (0, 0, 0.27), (1.26, 0.52, 0.6), dark, parent=stage, major_radius=0.98, minor_radius=0.035)
    obj("cube", "bench", (0, 0.15, 0.12), (0.12, 0.45, 0.025), dark, parent=stage, bevel=0.01)
    for sx in (-1, 1):
        oar = empty("oar", (sx * 0.45, -0.2, 0.3), parent=stage, rot=(rad(70), 0, rad(sx * 70)))
        obj("cylinder", "oar_shaft", (0, 0, 0.55), (0.018, 0.018, 0.55), dark, parent=oar)
        obj("cube", "oar_blade", (0, 0, 1.15), (0.06, 0.012, 0.15), wood, parent=oar, bevel=0.01)
    obj("plane", "boat_floor", (0, 0, 0.0), (1.1, 0.38, 1), dark, parent=stage)
    return {"waves": waves, "beam": beam, "stage": stage}


def _bricks(name, c1, c2, mortar, scale=3.0, size=(0.5, 0.25)):
    """Painterly brick / plank material (Cycles brick texture with stroke noise on top)."""
    m = mat(name, c1, 0.85)
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    br, tc = n.new("ShaderNodeTexBrick"), n.new("ShaderNodeTexCoord")
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value = hexc(c1), hexc(c2)
    br.inputs["Mortar"].default_value = hexc(mortar)
    br.inputs["Scale"].default_value = scale
    br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = size
    l.new(tc.outputs["Object"], br.inputs["Vector"])
    mix = n.new("ShaderNodeMix")
    mix.data_type, mix.inputs["Factor"].default_value = "RGBA", 0.35
    ramp = next(x for x in n if x.type == "VALTORGB")
    l.new(br.outputs["Color"], mix.inputs[6])
    l.new(ramp.outputs["Color"], mix.inputs[7])
    l.new(mix.outputs[2], n["Principled BSDF"].inputs["Base Color"])
    return m


def _room(radius, height, center, wall, floor):
    """Round room seen from inside: wall cylinder without caps plus floor disc."""
    w = obj("cylinder", "wall", (center[0], center[1], height / 2), (radius, radius, height / 2), wall, vertices=64,
            end_fill_type="NOTHING")
    w.modifiers.new("thick", "SOLIDIFY").thickness = 0.2 / radius  # modifier works in local (scaled) units
    obj("cylinder", "floor", (center[0], center[1], 0), (radius, radius, 0.02), floor, vertices=64)
    return w


def leuchtturm_innen():
    """Inside the lighthouse: stone wall, wooden floor, spiral stairs, round window, the frozen door."""
    night_sky(strength=0.2)
    _room(5.5, 6, (0, 0.5), _bricks("stone", "#7d6c78", "#6a5a68", "#3e3440", 2.0), _bricks("planks", "#8a5f3e", "#7a5234",
                                                                                                     "#4a3020", 1.2, (2.5, 0.2)))
    steps = mat("stairs", "#6b4a35", 0.8)
    for k in range(14):  # spiral stairs climbing the wall on the left
        a = rad(200 - k * 13)
        obj("cube", "step", (5.0 * math.cos(a), 0.5 + 5.0 * math.sin(a), 0.1 + k * 0.28), (0.45, 0.25, 0.05), steps,
            rot=(0, 0, a), bevel=0.02)
    win = empty("window", (0.6, 5.55, 2.4))
    obj("cylinder", "window_glass", (0, 0, 0), (0.9, 0.9, 0.05), mat("window", "#1a2a6a", emit="#24357a", strength=1.2, brush=0.6),
        rot=(rad(90), 0, 0), parent=win, vertices=48)
    obj("uv_sphere", "window_moon", (0.3, -0.06, 0.25), (0.22, 0.02, 0.22),
        mat("moon", "#fff3d1", emit="#fff3d1", strength=5, brush=False), parent=win)
    frame = mat("iron", "#2a2530", 0.5, metal=0.6, brush=False)
    obj("torus", "window_frame", (0, -0.05, 0), (0.92, 0.92, 0.92), frame, rot=(rad(90), 0, 0), parent=win,
        major_radius=1, minor_radius=0.06)
    for rot in (0, 90):
        obj("cube", "window_bar", (0, -0.06, 0), (0.9, 0.03, 0.03), frame, rot=(0, rad(rot), 0), parent=win)
    light("window_moon", "AREA", (0.6, 5.0, 2.4), 120, (0.55, 0.65, 1.0), 1.6, rot=(rad(-90), 0, 0))
    door = empty("door", (1.9, 4.75, 0), rot=(0, 0, rad(-20)))
    obj("cube", "door_wood", (0, 0, 1.1), (0.6, 0.06, 1.1), mat("door", "#6e4a30", 0.8), parent=door, bevel=0.03)
    ice = mat("ice", "#cdefff", 0.1, emit="#9fe6ff", strength=1.5, brush=0.5)
    for k in range(18):  # frost crystals growing over the door
        a = rad(k * 47)
        obj("cone", "ice", (0.45 * math.cos(a) * (k % 3 + 1) / 3, -0.08, 1.1 + 0.9 * math.sin(a * 1.3) * (k % 4 + 1) / 4),
            (0.04, 0.04, 0.16), ice, rot=(rad(90), a, 0), parent=door)
    light("door_glow", "POINT", (1.8, 4.1, 1.2), 25, (0.6, 0.9, 1.0), 0.4)
    table = empty("table", (-1.5, 1.2, 0))
    obj("cylinder", "tabletop", (0, 0, 0.7), (0.45, 0.45, 0.03), steps, parent=table)
    obj("cylinder", "tableleg", (0, 0, 0.35), (0.05, 0.05, 0.35), steps, parent=table)
    obj("cylinder", "candle", (0.1, 0, 0.8), (0.03, 0.03, 0.08), mat("candle", "#f3e6c8", 0.7, brush=False), parent=table)
    obj("uv_sphere", "flame", (0.1, 0, 0.92), (0.018, 0.018, 0.035), mat("flame", "#ffc04a", emit="#ff9a2a", strength=20,
                                                                          brush=False), parent=table)
    light("candle", "POINT", (-1.4, 1.1, 0.95), 60, (1.0, 0.6, 0.3), 0.1)
    light("fill", "AREA", (0, -2.5, 3), 80, (1.0, 0.8, 0.65), 3, rot=(rad(40), 0, 0))
    light("wall_wash", "AREA", (0, 1, 4.5), 250, (1.0, 0.75, 0.5), 5, rot=(0, 0, 0))
    return {}


def turmspitze():
    """Lamp room at the top of the tower: iron frame, great glass lens, stars all around."""
    night_sky(stars=0.04)
    moonlight(0.9)
    iron = mat("iron", "#2a2530", 0.5, metal=0.6, brush=False)
    obj("cylinder", "floor", (0, 0.8, 0), (5.2, 5.2, 0.05), _bricks("iron_floor", "#4a4e60", "#41455a", "#2a2c38", 1.5, (1, 1)),
        vertices=48)
    for k in range(12):  # window mullions around the room
        a = rad(30 * k + 15)
        obj("cylinder", "mullion", (5 * math.cos(a), 0.8 + 5 * math.sin(a), 2.0), (0.05, 0.05, 2.0), iron)
    obj("torus", "rail", (0, 0.8, 0.9), (5, 5, 1), iron, major_radius=1, minor_radius=0.012)
    obj("torus", "top_ring", (0, 0.8, 4.0), (5, 5, 1), iron, major_radius=1, minor_radius=0.015)
    lens = empty("lens", (0.15, 2.4, 0))
    obj("cylinder", "pedestal", (0, 0, 0.45), (0.25, 0.25, 0.45), iron, parent=lens)
    glass = bpy.data.materials.new("lens_glass")
    p = glass.node_tree.nodes["Principled BSDF"]
    p.inputs["Transmission Weight"].default_value, p.inputs["Roughness"].default_value = 1.0, 0.02
    p.inputs["IOR"].default_value = 1.3
    obj("uv_sphere", "lens_glass", (0, 0, 1.45), (0.55, 0.55, 0.55), glass, parent=lens, segments=64, ring_count=32)
    light("lens_glow", "POINT", (0.15, 2.4, 1.45), 80, (1.0, 0.85, 0.5), 0.2)
    light("fill", "AREA", (0, -2.5, 2.5), 60, (0.9, 0.85, 1.0), 3, rot=(rad(40), 0, 0))
    return {"lens": lens}


def hoehle():
    """Sea cave full of glowing message bottles."""
    night_sky(stars=0.0, strength=0.1)
    cave = obj("uv_sphere", "cave", (0, 1.0, 1.0), (7, 7.5, 4.5), mat("cave_rock", "#2f4a55", 0.9), segments=64, ring_count=32)
    displace(cave, 0.7, 0.6, levels=2)
    floor = obj("plane", "cave_floor", (0, 0, 0), (8, 8, 1), mat("cave_floor", "#3c5560", 0.9))
    displace(floor, 0.12, 0.8)
    obj("plane", "pool", (0, -1.8, 0.03), (3, 0.9, 1), mat("pool", "#1f8aa0", 0.05, emit="#1aa6c0", strength=0.25, brush=0.7))
    drip = mat("stalactite", "#36525c", 0.85)
    for k in range(16):
        x, y = -3.5 + (k * 1.37) % 7, 0.5 + (k * 2.3) % 5
        obj("cone", "stalactite", (x, y, 3.6), (0.12 + 0.05 * (k % 3), 0.12, 0.5 + 0.25 * (k % 4)), drip, rot=(rad(180), 0, 0))
    colors = ["#5ad1a0", "#7aa8ea", "#c8e68c", "#a07ae0", "#f0b45a"]
    for k in range(6):  # rock ledges along the back wall
        obj("cube", "ledge", (-3 + k * 1.2, 4.6 - (k % 2) * 0.5, 0.5 + 0.35 * (k % 3)), (0.6, 0.35, 0.08), drip, bevel=0.06)
    for k in range(60):  # bottles on ledges and floor, each with a faint glow (messages inside)
        on_ledge = k % 3 == 0
        x = -3.2 + (k * 0.731) % 6.4
        y = 4.6 - (round((x + 3) / 1.2) % 2) * 0.5 if on_ledge else 0.6 + (k * 1.173) % 4.0
        z = 0.58 + 0.35 * (round((x + 3) / 1.2) % 3) if on_ledge else 0.0
        c = colors[k % len(colors)]
        b = empty("bottle", (x, y, z), rot=(rad(8 * (k % 5 - 2)), 0, rad(k * 37)))
        g = mat("bottle_" + c, c, 0.1, emit=c, strength=0.6, brush=0.4)
        obj("cylinder", "bottle_body", (0, 0, 0.1), (0.05, 0.05, 0.1), g, parent=b)
        obj("cylinder", "bottle_neck", (0, 0, 0.24), (0.018, 0.018, 0.05), g, parent=b)
        obj("cylinder", "cork", (0, 0, 0.3), (0.02, 0.02, 0.015), mat("cork", "#a67c52", 0.9, brush=False), parent=b)
    light("pool_glow", "AREA", (0, -1.8, 0.3), 60, (0.3, 0.85, 1.0), 3, rot=(0, 0, 0))
    light("bottles", "POINT", (0, 3, 1.5), 150, (0.5, 0.9, 0.8), 1.5)
    light("fill", "AREA", (0, -2.5, 2.5), 50, (0.7, 0.85, 1.0), 3, rot=(rad(40), 0, 0))
    return {}


def tunnel():
    """Secret tunnel with wooden arches, warm light at the far end."""
    night_sky(stars=0.0, strength=0.05)
    rock = mat("tunnel_rock", "#5a4438", 0.9)
    tube = obj("cylinder", "tube", (0, 10, 1.2), (1.9, 1.9, 15), rock, rot=(rad(90), 0, 0), vertices=48, end_fill_type="NOTHING")
    displace(tube, 0.25, 0.5, levels=3)
    floor = obj("plane", "tunnel_floor", (0, 10, 0), (2.2, 15, 1), mat("tunnel_floor", "#6e5444", 0.9))
    displace(floor, 0.05, 0.4)
    beam = mat("beam_wood", "#7a5232", 0.8)
    for k in range(8):
        y = 1.0 + k * 2.6
        for sx in (-1, 1):
            obj("cube", "post", (sx * 1.35, y, 1.0), (0.07, 0.07, 1.0), beam, bevel=0.01)
        obj("cube", "lintel", (0, y, 2.0), (1.45, 0.08, 0.07), beam, bevel=0.01)
    obj("cylinder", "exit", (0, 24.5, 1.2), (1.6, 1.6, 0.05), mat("exit", "#ffd28a", emit="#ffcf7a", strength=12, brush=False),
        rot=(rad(90), 0, 0))
    light("exit_light", "AREA", (0, 23, 1.3), 600, (1.0, 0.75, 0.45), 2.5, rot=(rad(90), 0, 0))
    for k, y in enumerate((2.3, 7.5, 12.7)):  # torches
        sx = -1 if k % 2 else 1
        obj("uv_sphere", "torch_flame", (sx * 1.3, y, 1.5), (0.05, 0.05, 0.09),
            mat("flame", "#ffc04a", emit="#ff9a2a", strength=20, brush=False))
        light("torch", "POINT", (sx * 1.15, y, 1.5), 40, (1.0, 0.6, 0.3), 0.15)
    for k in range(10):  # hanging roots
        strand("root", [(-1 + k * 0.23, 3 + k * 1.7, 2.05), (-0.95 + k * 0.23, 3.05 + k * 1.7, 1.8),
                        (-1.0 + k * 0.23, 3.1 + k * 1.7, 1.55)], 0.015, beam)
    light("fill", "AREA", (0, -2.5, 2.2), 40, (1.0, 0.8, 0.6), 2, rot=(rad(40), 0, 0))
    return {}


def sternenhimmel():
    """Hilltop under a sky full of stars: Lumi's family glitters above."""
    night_sky(stars=0.06, strength=0.9)
    moonlight(0.8)
    hill = obj("uv_sphere", "hill", (0, 4, -9.6), (16, 14, 10), mat("hill", "#2a3a5c", 0.95), segments=64, ring_count=32)
    displace(hill, 0.2, 1.0, levels=1)
    beam = lighthouse((3.2, 12, 0.2), s=0.75)
    star = mat("sky_star", "#ffe27a", emit="#ffd84a", strength=15, brush=False)
    family = empty("star_family", (0, 0, 0))
    for k in range(40):
        a, r = rad(k * 137.5), 4 + (k % 7) * 1.4
        obj("ico_sphere", "family_star", (r * math.cos(a) * 1.6, 25 + r * math.sin(a), 6 + (k * 2.7) % 12),
            (0.08 + 0.04 * (k % 3),) * 3, star, parent=family, subdivisions=1)
    grass = mat("grass_night", "#33507a", 0.9)
    for k in range(40):
        x, y = -2.5 + (k * 0.613) % 5, -1.5 + (k * 1.31) % 3
        strand("grass", [(x, y, 0.0), (x + 0.02, y, 0.12), (x + 0.06, y, 0.22)], 0.012, grass, tip=0.0)
    return {"beam": beam, "family": family}


def morgen():
    """Morning: sun over the sea, gulls, green grass, the lighthouse at rest."""
    day_sky()
    light("sun", "SUN", (0, 0, 0), 3.5, (1.0, 0.86, 0.68), rad(3), rot=(rad(70), 0, rad(160)))
    light("sky_fill", "AREA", (0, -3, 3), 150, (0.6, 0.75, 1.0), 4, rot=(rad(40), 0, 0))
    waves = sea(color="#3f86c8")
    obj("uv_sphere", "sun_disc", (-6, 90, 9), (5, 5, 5), mat("sun_disc", "#fff0b0", emit="#ffe9a0", strength=6, brush=False))
    ground = obj("plane", "meadow", (0, -8, 0), (30, 15, 1), mat("meadow", "#6fa65a", 0.9))
    displace(ground, 0.1, 1.2)
    obj("uv_sphere", "beach", (0, 7.0, 0.0), (16, 0.6, 0.05), mat("beach", "#e3cfa0", 0.9))
    lighthouse((4.5, 16, 0), s=0.9, lit=False)
    rocks([(-2.6, 2.2, 0.8), (2.4, 3.2, 0.7)], "#8c8578")
    gulls = empty("gulls", (0, 0, 0))
    ink = mat("gull", "#2a2a33", 0.6, brush=False)
    for k in range(5):
        g = empty("gull", (-4 + k * 2.1, 20 + k * 3, 5 + (k % 3)), parent=gulls)
        for sx in (-1, 1):
            strand("wing", [(0, 0, 0), (sx * 0.25, 0, 0.12), (sx * 0.5, 0, 0.05)], 0.03, ink, parent=g)
    grass = mat("grass", "#4f8a44", 0.9)
    for k in range(50):
        x, y = -2.5 + (k * 0.613) % 5, -1.5 + (k * 1.31) % 3
        strand("grass", [(x, y, 0.0), (x + 0.02, y, 0.12), (x + 0.06, y, 0.22)], 0.012, grass, tip=0.0)
    return {"waves": waves, "gulls": gulls}


SETS = {"strand_nacht": strand_nacht, "meer_nacht": meer_nacht, "leuchtturm_innen": leuchtturm_innen, "turmspitze": turmspitze,
        "hoehle": hoehle, "tunnel": tunnel, "sternenhimmel": sternenhimmel, "morgen": morgen}
