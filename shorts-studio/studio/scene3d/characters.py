"""Rigged, stylised characters (Blender). Every character returns a dict of handles that animation poses."""
import math

import bpy
from mathutils import Matrix

from kit import cut_mesh, empty, light, link, mat, obj, rad, shape_mesh, strand


# ---------------------------------------------------------------- rig building
def armature(name, bones, parent):
    """bones: [(name, head, tail, parent_name)] in character space -> armature object."""
    data = bpy.data.armatures.new(name)
    arm = link(bpy.data.objects.new(name, data), parent)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for bname, head, tail, par in bones:
        eb = data.edit_bones.new(bname)
        eb.head, eb.tail = head, tail
        if par:
            eb.parent = data.edit_bones[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    arm.hide_render = True
    return arm


def skin_piece(name, arm, joints, edges, owner, material, radius_scale=1.0, radii=None, levels=2):
    """Organic tube mesh (Skin modifier) through joints; every joint follows the bone that owns it."""
    names = sorted({j for e in edges for j in e}, key=list(joints).index)
    me = bpy.data.meshes.new(name)
    me.from_pydata([joints[j][0] for j in names], [(names.index(a), names.index(b)) for a, b in edges], [])
    o = link(bpy.data.objects.new(name, me), arm)
    o.data.materials.append(material)
    for i, j in enumerate(names):
        vg = o.vertex_groups.get(owner[j]) or o.vertex_groups.new(name=owner[j])
        vg.add([i], 1.0, "REPLACE")
    o.modifiers.new("rig", "ARMATURE").object = arm
    sk = o.modifiers.new("skin", "SKIN")
    sk.use_smooth_shade = True
    sk.branch_smoothing = 0.6
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = levels
    for i, j in enumerate(names):
        r = (radii or {}).get(j, joints[j][1]) * radius_scale
        o.data.skin_vertices[0].data[i].radius = (r, r)
    seen = set()
    for i, jn in enumerate(names):  # one root per connected island (e.g. left and right hand)
        if jn in seen:
            continue
        o.data.skin_vertices[0].data[i].use_root = True
        todo = [jn]
        while todo:
            cur = todo.pop()
            if cur not in seen:
                seen.add(cur)
                todo += [b if a == cur else a for a, b in edges if cur in (a, b)]
    return o


def bone_empty(name, arm, bone, loc):
    """Empty that follows `bone`, placed at `loc` (character space) with world-aligned axes."""
    e = empty(name)
    e.parent, e.parent_type, e.parent_bone = arm, "BONE", bone
    bpy.context.view_layer.update()
    e.matrix_world = arm.matrix_world @ Matrix.Translation(loc)
    return e


def owners(bones, root_joint):
    own = {tail_j: b for b, _, _, _, tail_j in bones}
    own[root_joint] = bones[0][0]
    return own


def humanoid(name, parent, j, root_joint="pelvis"):
    """Bones for a biped from a joint table j[name] = ((x, y, z), radius). Mirrored names use .L/.R."""
    spec = [("hips", "pelvis", "spine", None), ("chest", "spine", "chest", "hips"), ("neck", "chest", "neck", "chest"),
            ("head", "neck", "head", "neck")]
    for s in ("L", "R"):
        spec += [(f"clav.{s}", "chest", f"shoulder.{s}", "chest"), (f"upper_arm.{s}", f"shoulder.{s}", f"elbow.{s}", f"clav.{s}"),
                 (f"forearm.{s}", f"elbow.{s}", f"wrist.{s}", f"upper_arm.{s}"),
                 (f"hand.{s}", f"wrist.{s}", f"palm.{s}", f"forearm.{s}"),
                 (f"fingers.{s}", f"palm.{s}", f"tips.{s}", f"hand.{s}"), (f"thumb.{s}", f"palm.{s}", f"thumb.{s}", f"hand.{s}"),
                 (f"hip.{s}", "pelvis", f"hip.{s}", "hips"), (f"thigh.{s}", f"hip.{s}", f"knee.{s}", f"hip.{s}"),
                 (f"shin.{s}", f"knee.{s}", f"ankle.{s}", f"thigh.{s}"), (f"foot.{s}", f"ankle.{s}", f"toe.{s}", f"shin.{s}")]
    bones = [(b, j[h][0], j[t][0], p, t) for b, h, t, p in spec]
    arm = armature(name, [b[:4] for b in bones], parent)
    return arm, owners(bones, root_joint)


def mirror(table):
    """Add .R joints mirrored from .L joints."""
    for k, ((x, y, z), r) in list(table.items()):
        if k.endswith(".L"):
            table[k[:-2] + ".R"] = ((-x, y, z), r)
    return table


def limbs(side_edges):
    return [(a.format(s=s), b.format(s=s)) for s in ("L", "R") for a, b in side_edges]


# ---------------------------------------------------------------- shared face parts
def eyes(head, skin, x, y, z, r, iris_color, lid_color=None):
    """Big cartoon eyes with irises, highlights, gaze empties and rotating eyelids."""
    white = mat("eye_white", "#fbfaf6", 0.25, brush=False)
    iris, pupil = mat("iris_" + iris_color, iris_color, 0.3, brush=False), mat("pupil", "#100c14", 0.2, brush=False)
    shine = mat("shine", "#ffffff", emit="#ffffff", strength=4, brush=False)
    gaze, lids = [], []
    for sx in (-1, 1):
        c = empty("eye", (sx * x, y, z), parent=head)
        obj("uv_sphere", "eye_white", (0, 0, 0), (r, r * 0.8, r * 1.1), white, parent=c, segments=32, ring_count=16)
        g = empty("gaze", (0, 0, 0), parent=c)
        obj("uv_sphere", "iris", (0, -r * 0.72, 0), (r * 0.6, r * 0.18, r * 0.68), iris, parent=g, segments=32, ring_count=16)
        obj("uv_sphere", "pupil", (0, -r * 0.86, 0), (r * 0.3, r * 0.08, r * 0.36), pupil, parent=g, segments=24, ring_count=12)
        obj("uv_sphere", "shine", (sx * -r * 0.15 + r * 0.2, -r * 0.93, r * 0.28), (r * 0.13, r * 0.04, r * 0.13), shine,
            parent=c, segments=12, ring_count=8)
        lid = obj("uv_sphere", "lid", (0, 0, 0), (r * 1.1, r * 1.0, r * 1.2), lid_color or skin, parent=c,
                  segments=32, ring_count=16)
        cut_mesh(lid, lambda vx, vy, vz: vy >= -0.02)        # back half shell; rotating it about X closes the eye
        lid.data.update()
        gaze.append(g)
        lids.append(lid)
    return gaze, lids


def set_eyes(h, open_=1.0, look=(0.0, 0.0)):
    """open_ 1 = open, 0 = closed; look = (left/right, up/down) in radians."""
    for lid in h["lids"]:
        lid.rotation_euler.x = rad(180 - 135 * open_)
    for g in h["gaze"]:
        g.rotation_euler = (-look[1], 0, look[0])


# ---------------------------------------------------------------- people (June, Casimir)
BODY = {  # June's proportions; adults scale it
    "hem": ((0, 0, 0.4), 0.13), "pelvis": ((0, 0, 0.5), 0.12), "spine": ((0, 0.005, 0.62), 0.13), "chest": ((0, 0, 0.74), 0.14),
    "neck": ((0, 0, 0.83), 0.045), "head": ((0, 0, 0.9), 0.045),
    "shoulder.L": ((0.15, 0, 0.79), 0.06), "elbow.L": ((0.19, 0.01, 0.62), 0.048), "wrist.L": ((0.21, 0, 0.47), 0.04),
    "palm.L": ((0.215, -0.005, 0.42), 0.036), "tips.L": ((0.215, -0.01, 0.36), 0.022), "thumb.L": ((0.205, -0.04, 0.42), 0.016),
    "hip.L": ((0.08, 0, 0.41), 0.075), "knee.L": ((0.08, 0, 0.27), 0.06), "ankle.L": ((0.08, 0, 0.08), 0.05),
    "toe.L": ((0.08, -0.11, 0.035), 0.05),
}
TORSO = {"hem", "pelvis", "spine", "chest"}


def person(name, loc, parent, skin_hex, top_hex, pants_hex, boots_hex, iris, brow_hex, s=1.0, girth=1.0, hem=None, nose=1.0):
    """Rigged body + face. s scales height, girth widens the torso, hem lowers the jacket/coat."""
    skin = mat(name + "_skin", skin_hex, 0.55, brush=0.3, sss=0.25)
    top, pants, boots = mat(name + "_top", top_hex, 0.6), mat(name + "_pants", pants_hex, 0.85), mat(name + "_boots", boots_hex, 0.6)
    root = empty(name, loc, parent)
    j = mirror({k: (tuple(c * s for c in p), r * s * (girth if k in TORSO else 1.0)) for k, (p, r) in BODY.items()})
    if hem is not None:
        j["hem"] = ((0, 0, hem), j["hem"][1])
    arm, own = humanoid(name + "_rig", root, j)
    own["hem"] = "hips"
    skin_piece(name + "_top", arm, j, [("hem", "pelvis"), ("pelvis", "spine"), ("spine", "chest")]
               + limbs([("chest", "shoulder.{s}"), ("shoulder.{s}", "elbow.{s}"), ("elbow.{s}", "wrist.{s}")]),
               own, top, radius_scale=1.12,
               radii={"pelvis": 0.15 * s * girth, "wrist.L": 0.05 * s, "wrist.R": 0.05 * s, "chest": 0.15 * s * girth})
    skin_piece(name + "_pants", arm, j, limbs([("pelvis", "hip.{s}"), ("hip.{s}", "knee.{s}"), ("knee.{s}", "ankle.{s}")]),
               own, pants, radii={"pelvis": 0.1 * s})
    skin_piece(name + "_boots", arm, j, limbs([("ankle.{s}", "toe.{s}")]), own, boots, radius_scale=1.15)
    # hands start inside the sleeve (elbow), so the Skin modifier's rounded caps never leave a gap at the cuff
    skin_piece(name + "_hands", arm, j, limbs([("elbow.{s}", "wrist.{s}"), ("wrist.{s}", "palm.{s}"), ("palm.{s}", "tips.{s}"),
                                                ("palm.{s}", "thumb.{s}")]),
               own, skin, radii={k: 0.03 * s for k in ("wrist.L", "wrist.R", "elbow.L", "elbow.R")})
    skin_piece(name + "_neck", arm, j, [("neck", "head")], own, skin)
    chest = bone_empty(name + "_chest", arm, "chest", j["chest"][0])
    obj("torus", "collar", (0, 0, 0.08 * s), (0.085 * s * girth, 0.08 * s * girth, 0.11 * s), top, parent=chest,
        major_radius=1, minor_radius=0.35)
    hd = bone_empty(name + "_head", arm, "head", (0, 0, 0.9 * s + 0.18))
    skull = obj("uv_sphere", "skull", (0, 0, 0), (1, 1, 1), skin, parent=hd, segments=48, ring_count=32)
    # round cranium, soft cheeks, small chin
    shape_mesh(skull, lambda x, y, z: (x * 0.2 * (1 - 0.16 * max(0, -z) ** 1.5), y * 0.19 - 0.02 * max(0, -z) * (y < 0),
                                       z * 0.21))
    for sx in (-1, 1):
        obj("uv_sphere", "ear", (sx * 0.195, 0.0, -0.01), (0.025, 0.02, 0.04), skin, parent=hd)
        obj("uv_sphere", "cheek", (sx * 0.11, -0.16, -0.065), (0.035, 0.012, 0.022),
            mat("blush", "#f2917f", 0.6, brush=False), parent=hd)
    obj("uv_sphere", "nose", (0, -0.2, -0.035), (0.022 * nose, 0.02 * nose, 0.018 * nose), skin, parent=hd)
    mouth = obj("uv_sphere", "mouth", (0, -0.178, -0.1), (0.038, 0.012, 0.006), mat("mouth", "#6e1f2b", 0.5, brush=False),
                parent=hd)
    obj("uv_sphere", "teeth", (0, -0.15, 0.55), (0.75, 0.5, 0.35), mat("teeth", "#f6f1e7", 0.4, brush=False), parent=mouth)
    gaze, lids = eyes(hd, skin, 0.07, -0.142, 0.0, 0.05, iris)
    brow_m, brows = mat(name + "_brow", brow_hex, 0.6), []
    for sx in (-1, 1):
        b = empty("brow", (sx * 0.072, -0.168, 0.085), parent=hd)
        strand("brow", [(-0.035, 0, -0.004 * sx), (0, -0.004, 0.006), (0.035, 0, -0.002 * sx)], 0.009 * (1 + (girth - 1) * 3),
               brow_m, parent=b, tip=0.4)
        brows.append(b)
    return {"root": root, "rig": arm, "head": hd, "chest": chest, "mouth": mouth, "gaze": gaze, "lids": lids, "brows": brows,
            "lantern": None}


def june(loc, parent=None, spec=None):
    spec = spec or {}
    hair_hex = spec.get("hair", "#5b3a29")
    h = person("june", loc, parent, spec.get("skin", "#f3c08c"), spec.get("color", "#f2862a"), "#3d4666", "#5a3d2b", "#5e8f4c",
               hair_hex)
    hd, hair = h["head"], mat("june_hair", hair_hex, 0.55)
    obj("cylinder", "zip", (0, -0.165, -0.12), (0.006, 0.006, 0.16), mat("zip", "#3a2a22", 0.4, brush=False), parent=h["chest"])
    # hair: a cap that leaves the face free, then clumps for fringe, side locks and ponytail
    cap = obj("uv_sphere", "hair_cap", (0, 0.012, 0.015), (0.215, 0.205, 0.225), hair, parent=hd, segments=48, ring_count=32)
    cut_mesh(cap, lambda x, y, z: not (y < -0.25 and z < 0.55 - 0.3 * abs(x)))
    cap.data.update()
    for pts, r in [
        ([(0.02, -0.08, 0.2), (-0.05, -0.17, 0.15), (-0.11, -0.19, 0.07)], 0.035),
        ([(0.03, -0.1, 0.2), (0.06, -0.18, 0.14), (0.1, -0.19, 0.075)], 0.033),
        ([(-0.02, -0.11, 0.2), (-0.01, -0.19, 0.14), (-0.02, -0.2, 0.09)], 0.03),
        ([(-0.14, -0.08, 0.14), (-0.18, -0.1, 0.03), (-0.17, -0.11, -0.09)], 0.03),
        ([(0.14, -0.08, 0.14), (0.18, -0.1, 0.03), (0.17, -0.11, -0.09)], 0.03),
    ]:
        strand("fringe", pts, r, hair, parent=hd)
    obj("torus", "hair_tie", (0, 0.19, 0.1), (0.035, 0.035, 0.035), mat("tie", "#d64545", 0.5, brush=False),
        rot=(rad(80), 0, 0), parent=hd, major_radius=1, minor_radius=0.4)
    h["pony"] = empty("ponytail", (0, 0.2, 0.1), parent=hd)
    for dx, dz, r in [(0, 0, 0.05), (0.03, -0.02, 0.04), (-0.03, -0.01, 0.04), (0.0, 0.02, 0.035)]:
        strand("pony", [(0, 0, 0), (dx * 0.5, 0.08, dz + 0.02), (dx, 0.13, dz - 0.1), (dx * 1.5, 0.12, dz - 0.25)], r, hair,
               parent=h["pony"])
    return h


def casimir(loc, parent=None, spec=None):
    """The old lighthouse keeper: tall, round, white beard, navy coat and captain's cap."""
    spec = spec or {}
    hair_hex = spec.get("hair", "#e8e8e8")
    h = person("casimir", loc, parent, spec.get("skin", "#eab894"), spec.get("color", "#2f4b7c"), "#3a3a44", "#2b211c", "#5a7fa8",
               hair_hex, s=1.3, girth=1.3, hem=0.32, nose=1.6)
    hd, white = h["head"], mat("casimir_hair", hair_hex, 0.7)
    gold, navy = mat("gold", "#d9a93b", 0.3, metal=0.8, brush=0.4), mat("cap_navy", "#22324f", 0.6)
    for k in range(3):  # brass buttons
        obj("uv_sphere", "button", (0, -0.21, -0.02 - k * 0.12), (0.018, 0.01, 0.018), gold, parent=h["chest"])
    obj("uv_sphere", "beard", (0, -0.1, -0.16), (0.18, 0.13, 0.17), white, parent=hd)
    for sx in (-1, 0, 1):
        strand("beard_tuft", [(sx * 0.08, -0.15, -0.2), (sx * 0.09, -0.16, -0.3), (sx * 0.05, -0.12, -0.38)], 0.05, white, parent=hd)
    for sx in (-1, 1):
        strand("moustache", [(0, -0.2, -0.07), (sx * 0.06, -0.2, -0.075), (sx * 0.11, -0.17, -0.11)], 0.022, white, parent=hd,
               tip=0.2)
        strand("side_hair", [(sx * 0.19, 0.02, 0.06), (sx * 0.21, 0.0, -0.02), (sx * 0.18, -0.04, -0.1)], 0.04, white, parent=hd)
    obj("cylinder", "cap", (0, 0.01, 0.17), (0.205, 0.205, 0.06), navy, parent=hd, vertices=48)
    obj("cylinder", "cap_top", (0, 0.02, 0.24), (0.23, 0.22, 0.03), navy, rot=(rad(-6), 0, 0), parent=hd, vertices=48, bevel=0.02)
    brim = obj("cylinder", "brim", (0, -0.15, 0.125), (0.16, 0.12, 0.01), mat("brim", "#14141a", 0.3, brush=False),
               rot=(rad(12), 0, 0), parent=hd, vertices=48)
    cut_mesh(brim, lambda x, y, z: y <= 0.1)
    obj("uv_sphere", "badge", (0, -0.2, 0.19), (0.03, 0.01, 0.022), gold, parent=hd)
    h["mouth"].location.z = -0.115  # sits between moustache and beard
    return h


def add_lantern(h, side="R"):
    """Warm lantern in June's hand (key light of the night scenes)."""
    hand = bone_empty("lantern_hand", h["rig"], f"fingers.{side}", (0.215 * (1 if side == "L" else -1), -0.02, 0.34))
    metal = mat("lantern_metal", "#3b2f2a", 0.4, brush=False)
    obj("torus", "lantern_handle", (0, 0, -0.01), (0.03, 0.03, 0.03), metal, rot=(rad(90), 0, rad(90)), parent=hand,
        major_radius=1, minor_radius=0.15)
    obj("cone", "lantern_top", (0, 0, -0.045), (0.055, 0.055, 0.02), metal, parent=hand)
    obj("cylinder", "lantern", (0, 0, -0.11), (0.045, 0.045, 0.065),
        mat("lantern", "#ffb347", emit="#ff9a3c", strength=6, brush=False), parent=hand)
    obj("cylinder", "lantern_base", (0, 0, -0.18), (0.05, 0.05, 0.01), metal, parent=hand)
    light("lantern_light", "POINT", (0, -0.06, -0.11), 45, (1.0, 0.62, 0.3), 0.12, parent=hand)
    h["lantern"] = hand


def pose(h, bones):
    """bones: {bone_name: (rx, ry, rz) in degrees}, other bones keep their pose."""
    for name, r in bones.items():
        h["rig"].pose.bones[name].rotation_euler = [rad(a) for a in r]


def talk(h, amount):
    """amount 0..1 from the voice envelope."""
    x, y, z = h.get("mouth_scale", (0.038, 0.012, 0.006))
    h["mouth"].scale = (x * (1 - 0.2 * amount), y, z * (1 + 5 * amount))


# ---------------------------------------------------------------- Bolt (a toaster with legs)
def bolt(loc, parent=None):
    shell = mat("bolt_shell", "#8fd3cb", 0.3, metal=0.35, brush=0.6)
    chrome, dark = mat("bolt_chrome", "#c9ced6", 0.2, metal=0.9, brush=0.3), mat("bolt_dark", "#1d2430", 0.4, brush=False)
    glass, glow = mat("bolt_glass", "#0f1a22", 0.08, brush=False), mat("bolt_led", "#8ff7ff", emit="#8ff7ff", strength=10, brush=False)
    root = empty("bolt", loc, parent)
    j = mirror({
        "base": ((0, 0, 0.34), 0.03), "top": ((0, 0, 0.62), 0.03),
        "hip.L": ((0.13, 0, 0.36), 0.03), "knee.L": ((0.145, -0.03, 0.2), 0.032), "ankle.L": ((0.14, 0, 0.06), 0.024),
        "toe.L": ((0.14, -0.08, 0.035), 0.04),
        "shoulder.L": ((0.33, 0, 0.58), 0.032), "elbow.L": ((0.42, 0.0, 0.46), 0.028), "wrist.L": ((0.45, -0.02, 0.36), 0.022),
        "palm.L": ((0.455, -0.025, 0.33), 0.03), "tips.L": ((0.46, -0.04, 0.28), 0.014), "thumb.L": ((0.43, -0.06, 0.32), 0.012),
    })
    bones = [("body", "base", "top", None)]
    for s in ("L", "R"):
        bones += [(f"hip.{s}", "base", f"hip.{s}", "body"), (f"thigh.{s}", f"hip.{s}", f"knee.{s}", f"hip.{s}"),
                  (f"shin.{s}", f"knee.{s}", f"ankle.{s}", f"thigh.{s}"), (f"foot.{s}", f"ankle.{s}", f"toe.{s}", f"shin.{s}"),
                  (f"clav.{s}", "top", f"shoulder.{s}", "body"), (f"upper_arm.{s}", f"shoulder.{s}", f"elbow.{s}", f"clav.{s}"),
                  (f"forearm.{s}", f"elbow.{s}", f"wrist.{s}", f"upper_arm.{s}"), (f"hand.{s}", f"wrist.{s}", f"palm.{s}", f"forearm.{s}"),
                  (f"fingers.{s}", f"palm.{s}", f"tips.{s}", f"hand.{s}"), (f"thumb.{s}", f"palm.{s}", f"thumb.{s}", f"hand.{s}")]
    full = [(b, j[h][0], j[t][0], p, t) for b, h, t, p in bones]
    arm = armature("bolt_rig", [b[:4] for b in full], root)
    own = owners(full, "base")
    skin_piece("bolt_legs", arm, j, limbs([("hip.{s}", "knee.{s}"), ("knee.{s}", "ankle.{s}")]), own, dark)
    skin_piece("bolt_feet", arm, j, limbs([("ankle.{s}", "toe.{s}")]), own, shell, radius_scale=1.3)
    skin_piece("bolt_arms", arm, j, limbs([("shoulder.{s}", "elbow.{s}"), ("elbow.{s}", "wrist.{s}")]), own, dark)
    skin_piece("bolt_hands", arm, j, limbs([("wrist.{s}", "palm.{s}"), ("palm.{s}", "tips.{s}"), ("palm.{s}", "thumb.{s}")]),
               own, shell)
    for s, sx in (("L", 1), ("R", -1)):  # chrome ball joints
        for jn in ("knee", "elbow", "shoulder"):
            obj("uv_sphere", "joint", (0, 0, 0), (0.035, 0.035, 0.035), chrome,
                parent=bone_empty(f"bolt_{jn}", arm, {"knee": f"thigh.{s}", "elbow": f"upper_arm.{s}", "shoulder": f"clav.{s}"}[jn],
                                  j[f"{jn}.{s}"][0]))
    body = bone_empty("bolt_body", arm, "body", (0, 0, 0.5))
    obj("cube", "shell", (0, 0, 0.06), (0.32, 0.22, 0.24), shell, parent=body, bevel=0.09)
    obj("cube", "trim", (0, 0, -0.15), (0.325, 0.225, 0.035), chrome, parent=body, bevel=0.03)
    for sx in (-1, 1):
        obj("cube", "slot", (sx * 0.095, 0, 0.3), (0.055, 0.16, 0.012), dark, parent=body, bevel=0.01)
    toast = obj("cube", "toast", (0.095, 0, 0.36), (0.04, 0.13, 0.08), mat("toast", "#d39a56", 0.9), parent=body, bevel=0.035)
    obj("cube", "crust", (0, 0, 0.9), (1.05, 1.04, 0.12), mat("crust", "#8c5a2b", 0.9), parent=toast, bevel=0.02)
    obj("cube", "screen_frame", (0, -0.215, 0.07), (0.24, 0.02, 0.15), dark, parent=body, bevel=0.05)
    obj("cube", "screen", (0, -0.232, 0.07), (0.215, 0.01, 0.13), glass, parent=body, bevel=0.04)
    face = empty("face", (0, -0.245, 0.07), parent=body)
    leds = [obj("uv_sphere", "led_eye", (sx * 0.085, 0, 0.035), (0.04, 0.008, 0.055), glow, parent=face) for sx in (-1, 1)]
    mouth = obj("uv_sphere", "led_mouth", (0, 0, -0.07), (0.06, 0.008, 0.012), glow, parent=face)
    lever = obj("cube", "lever", (0.335, 0, 0.12), (0.03, 0.05, 0.018), chrome, parent=body, bevel=0.012)
    obj("cylinder", "dial", (-0.33, -0.05, 0.0), (0.045, 0.045, 0.02), chrome, rot=(0, rad(90), 0), parent=body)
    strand("cable", [(0, 0.22, -0.1), (0.05, 0.34, -0.25), (0.2, 0.4, -0.45), (0.33, 0.3, -0.48)], 0.012, dark, parent=body)
    obj("cube", "plug", (0.36, 0.29, -0.48), (0.03, 0.02, 0.02), chrome, parent=body, bevel=0.008)
    return {"root": root, "rig": arm, "body": body, "leds": leds, "mouth": mouth, "toast": toast, "lever": lever}


def bolt_face(h, open_=1.0, mood="neutral", amount=0.0):
    """LED face: eyes squash to blink, 'happy' curves them, mouth opens with the voice."""
    for e in h["leds"]:
        e.scale = (0.04, 0.008, 0.055 * max(0.08, open_) * (0.6 if mood == "happy" else 1.0))
    h["mouth"].scale = (0.06 - 0.015 * amount, 0.008, 0.012 + 0.035 * amount)


# ---------------------------------------------------------------- Lumi (a fallen star)
def lumi(loc, parent=None):
    glow = mat("lumi_glow", "#ffd93b", 0.4, emit="#ffcf33", strength=1.2, brush=0.4)
    root = empty("lumi", loc, parent)
    body = empty("lumi_body", (0, 0, 0), root)
    cu = bpy.data.curves.new("lumi_star", "CURVE")
    cu.dimensions, cu.fill_mode, cu.extrude, cu.bevel_depth, cu.bevel_resolution = "2D", "BOTH", 0.035, 0.04, 6
    sp = cu.splines.new("POLY")
    sp.points.add(9)
    for i, pt in enumerate(sp.points):
        r = 0.2 if i % 2 == 0 else 0.1
        a = rad(90 + 36 * i)
        pt.co = (r * math.cos(a), r * math.sin(a), 0, 1)
    sp.use_cyclic_u = True
    star = link(bpy.data.objects.new("lumi_star", cu), body)
    star.rotation_euler.x = rad(90)            # front face looks at -Y like everybody else
    star.data.materials.append(glow)
    face = empty("lumi_face", (0, 0, 0), body)
    gaze, lids = eyes(face, glow, 0.05, -0.088, 0.015, 0.034, "#3b2410", lid_color=glow)
    mouth = obj("uv_sphere", "mouth", (0, -0.084, -0.045), (0.022, 0.008, 0.005), mat("mouth", "#6e1f2b", 0.5, brush=False),
                parent=face)
    for sx in (-1, 1):
        obj("uv_sphere", "blush", (sx * 0.085, -0.08, -0.03), (0.018, 0.005, 0.01), mat("lumi_blush", "#ff8a3c", 0.6, brush=False),
            parent=face)
    sparkles = empty("sparkles", (0, 0, 0), root)
    spark = mat("sparkle", "#fff6c4", emit="#fff6c4", strength=8, brush=False)
    for k in range(6):
        a = rad(60 * k)
        obj("ico_sphere", "sparkle", (0.3 * math.cos(a), 0.12 * math.sin(a), 0.3 * math.sin(a)), (0.012, 0.012, 0.012), spark,
            parent=sparkles, subdivisions=1)
    light("lumi_light", "POINT", (0, -0.15, 0), 25, (1.0, 0.85, 0.4), 0.15, parent=root)
    return {"root": root, "body": body, "mouth": mouth, "gaze": gaze, "lids": lids, "sparkles": sparkles,
            "mouth_scale": (0.022, 0.008, 0.005)}


# ---------------------------------------------------------------- The Fog Man
def ghost_mat():
    """Real volumetric fog (no surface): soft, see-through, catches the light."""
    m = bpy.data.materials.new("fog")
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    n.remove(n.get("Principled BSDF"))
    vol, noise, ramp = n.new("ShaderNodeVolumePrincipled"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value = 6
    noise.inputs["Detail"].default_value = 4
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.65
    vol.inputs["Color"].default_value = (0.62, 0.7, 0.86, 1)
    vol.inputs["Emission Color"].default_value = (0.45, 0.55, 0.8, 1)
    vol.inputs["Emission Strength"].default_value = 0.6
    mul = n.new("ShaderNodeMath")
    mul.operation, mul.inputs[1].default_value = "MULTIPLY", 9.0
    l.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], mul.inputs[0])
    l.new(mul.outputs[0], vol.inputs["Density"])
    l.new(vol.outputs[0], n.get("Material Output").inputs["Volume"])
    return m


def fogman(loc, parent=None):
    """A drifting column of fog puffs with a cloudy head, a dark face and two glowing eyes."""
    fog, void = ghost_mat(), mat("fog_void", "#10142a", 0.9, brush=False)
    eye = mat("fog_eye", "#bff4ff", emit="#bff4ff", strength=12, brush=False)
    root = empty("fogman", loc, parent)
    body = empty("fog_body", (0, 0, 0), root)
    for k, (dx, dy, z, r) in enumerate([(0.0, 0.05, 0.25, 0.16), (0.06, 0.0, 0.45, 0.22), (-0.05, 0.03, 0.66, 0.27),
                                        (0.03, 0.0, 0.9, 0.3), (-0.02, 0.02, 1.12, 0.27), (0.12, 0.05, 1.0, 0.2),
                                        (-0.14, 0.04, 0.8, 0.2), (0.0, 0.04, 1.42, 0.24), (0.13, 0.06, 1.5, 0.16),
                                        (-0.13, 0.06, 1.52, 0.15), (0.0, 0.08, 1.62, 0.15)]):
        obj("uv_sphere", "puff", (dx, dy, z), (r * 1.15, r, r), fog, parent=body, segments=24, ring_count=12)
    obj("uv_sphere", "face_void", (0, -0.17, 1.43), (0.15, 0.06, 0.15), void, parent=body)
    eyes_ = [obj("uv_sphere", "fog_eye", (sx * 0.06, -0.225, 1.46), (0.028, 0.01, 0.018), eye, parent=body) for sx in (-1, 1)]
    arms = []
    for sx in (-1, 1):
        a = empty("fog_arm", (sx * 0.26, 0, 1.15), parent=body)
        strand("arm", [(0, 0, 0), (sx * 0.12, -0.05, -0.12), (sx * 0.18, -0.1, -0.32), (sx * 0.2, -0.12, -0.48)], 0.08, fog,
               parent=a, tip=0.15)
        arms.append(a)
    wisps = empty("wisps", (0, 0, 0.2), parent=root)
    for k in range(5):  # trailing fog drifting backwards
        a = rad(360 / 5 * k)
        x, z = 0.15 * math.cos(a), 0.3 + 0.25 * k
        strand("wisp", [(x, 0.15, z), (x * 1.5, 0.45, z + 0.05), (x * 2.0, 0.8, z + 0.12)], 0.08, fog, parent=wisps, tip=0.3)
    light("fog_light", "POINT", (0, -0.6, 1.2), 12, (0.65, 0.8, 1.0), 0.3, parent=root)
    return {"root": root, "body": body, "eyes": eyes_, "arms": arms, "wisps": wisps}
