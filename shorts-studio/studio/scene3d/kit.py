"""Blender helpers shared by the 3D scenes. Runs inside Blender (bpy), not in the normal studio venv."""
import math

import bmesh
import bpy


def hexc(h, mul=(1, 1, 1), add=0.0):
    """'#rrggbb' (sRGB) -> linear RGBA, optionally tinted per channel."""
    h = h.lstrip("#")
    srgb = [min(1.0, int(h[i:i + 2], 16) / 255 * m + add) for i, m in zip((0, 2, 4), mul)]
    return (*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb], 1.0)


def tree(idblock):
    if idblock.node_tree is None:
        idblock.use_nodes = True
    return idblock.node_tree


_MATS = {}


def reset():
    """Forget cached materials (call after read_factory_settings wiped the scene)."""
    _MATS.clear()


def mat(name, color, rough=0.7, metal=0.0, emit=None, strength=0.0, brush=True, sss=0.0):
    """Principled material whose colour is broken into dabs (dark-cool / base / light-warm) like paint strokes.

    brush: True/1.0 = full stroke contrast, 0.3 = subtle (skin), False = flat colour.
    """
    key = (name, color, rough, metal, emit, strength, brush, sss)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(name)
    nt = tree(m)
    n, l = nt.nodes, nt.links
    p = n.get("Principled BSDF")
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Radius"].default_value = (0.02, 0.008, 0.005)
        p.inputs["Subsurface Scale"].default_value = 0.05
    if brush:
        tc, mp, noise, ramp = (n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping"),
                               n.new("ShaderNodeTexNoise"), n.new("ShaderNodeValToRGB"))
        mp.inputs["Scale"].default_value = (3, 3, 12)          # stretched noise = stroke direction
        mp.inputs["Rotation"].default_value = (0.4, 0.2, 0.7)
        noise.inputs["Scale"].default_value = 4
        noise.inputs["Detail"].default_value = 2
        noise.inputs["Distortion"].default_value = 0.8
        ramp.color_ramp.interpolation = "CONSTANT"
        e = ramp.color_ramp.elements
        k = float(brush)
        e[0].position, e[0].color = 0.0, hexc(color, (1 - 0.18 * k, 1 - 0.2 * k, 1 - 0.07 * k))
        e[1].position, e[1].color = 0.42, hexc(color)
        e.new(0.6).color = hexc(color, (1 + 0.1 * k, 1 + 0.06 * k, 1.0), 0.02 * k)
        l.new(tc.outputs["Object"], mp.inputs["Vector"])
        l.new(mp.outputs["Vector"], noise.inputs["Vector"])
        l.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        l.new(ramp.outputs["Color"], p.inputs["Base Color"])
    else:
        p.inputs["Base Color"].default_value = hexc(color)
    if emit:
        p.inputs["Emission Color"].default_value = hexc(emit)
        p.inputs["Emission Strength"].default_value = strength
    _MATS[key] = m
    return m


def link(o, parent=None):
    bpy.context.collection.objects.link(o)
    o.parent = parent
    return o


def obj(prim, name, loc, scale=(1, 1, 1), material=None, rot=(0, 0, 0), parent=None, bevel=0, smooth=True, **kw):
    """Primitive at `loc`, which is local to `parent` when one is given."""
    getattr(bpy.ops.mesh, f"primitive_{prim}_add")(location=(0, 0, 0), **kw)
    o = bpy.context.active_object
    o.name = name
    if smooth and prim != "plane":
        bpy.ops.object.shade_smooth()
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments = bevel, 4
    if material:
        o.data.materials.append(material)
    o.parent = parent
    o.location, o.rotation_euler, o.scale = loc, rot, scale
    return o


def empty(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    o = link(bpy.data.objects.new(name, None), parent)
    o.location, o.rotation_euler = loc, rot
    return o


def light(name, kind, loc, energy, color, size=0.2, rot=(0, 0, 0), parent=None):
    data = bpy.data.lights.new(name, kind)
    data.energy, data.color = energy, color
    if kind == "SUN":
        data.angle = size
    elif kind == "AREA":
        data.size = size
    else:
        data.shadow_soft_size = size
    o = link(bpy.data.objects.new(name, data), parent)
    o.location, o.rotation_euler = loc, rot
    return o


def displace(o, strength, scale, levels=5, coords_object=None):
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.subdivision_type, sub.levels, sub.render_levels = "SIMPLE", levels, levels
    tex = bpy.data.textures.new(o.name + "_tex", "CLOUDS")
    tex.noise_scale = scale
    d = o.modifiers.new("disp", "DISPLACE")
    d.texture, d.strength = tex, strength
    if coords_object:
        d.texture_coords, d.texture_coords_object = "OBJECT", coords_object
    return d


def shape_mesh(o, fn):
    """Move every vertex of a mesh object: fn(x, y, z) -> (x, y, z) in local space."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for v in bm.verts:
        v.co = fn(*v.co)
    bm.to_mesh(o.data)
    bm.free()


def cut_mesh(o, keep):
    """Delete the vertices of a mesh object for which keep(x, y, z) is False."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep(*v.co)], context="VERTS")
    bm.to_mesh(o.data)
    bm.free()


def strand(name, points, radius, material, parent=None, tip=0.0):
    """Tapered tube along points (local coords): one clump of stylised hair, a cable, a wisp of fog."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "3D", radius, 4, 10
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for i, (bp, p) in enumerate(zip(sp.bezier_points, points)):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        f = i / (len(points) - 1)
        bp.radius = (1 - f) + tip * f if f > 0 else 0.7   # round start, tapered end
    o = link(bpy.data.objects.new(name, cu), parent)
    o.data.materials.append(material)
    return o


def painterly(sc, res, samples=24, kuwahara=10, device="CPU"):
    """Cycles + AgX + glow + anisotropic Kuwahara: the 'painted' look of every frame."""
    sc.render.engine = "CYCLES"
    sc.cycles.device = device
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    ng = bpy.data.node_groups.new("painterly", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = ng
    sc.render.compositor_device = "CPU"
    n, l = ng.nodes, ng.links
    rl, glare, kuw, out = (n.new("CompositorNodeRLayers"), n.new("CompositorNodeGlare"),
                           n.new("CompositorNodeKuwahara"), n.new("NodeGroupOutput"))
    for sock, val in (("Type", "Fog Glow"), ("Threshold", 0.8), ("Strength", 0.6)):
        glare.inputs[sock].default_value = val
    kuw.inputs["Size"].default_value = kuwahara * res[0] / 1080
    l.new(rl.outputs["Image"], glare.inputs["Image"])
    l.new(glare.outputs["Image"], kuw.inputs["Image"])
    l.new(kuw.outputs["Image"], out.inputs[0])


def rad(deg):
    return math.radians(deg)
