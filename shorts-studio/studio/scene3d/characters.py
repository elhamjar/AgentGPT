"""Rigged, stylised characters (Blender). Every character returns a dict of handles that animation poses."""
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


# ---------------------------------------------------------------- June
def june(loc, parent=None):
    skin = mat("june_skin", "#f3c08c", 0.55, brush=0.3, sss=0.25)
    jacket = mat("june_jacket", "#f2862a", 0.6)
    pants, boots = mat("june_pants", "#3d4666", 0.85), mat("june_boots", "#5a3d2b", 0.6)
    hair = mat("june_hair", "#5b3a29", 0.55)
    root = empty("june", loc, parent)
    j = mirror({
        "hem": ((0, 0, 0.4), 0.13), "pelvis": ((0, 0, 0.5), 0.12), "spine": ((0, 0.005, 0.62), 0.13), "chest": ((0, 0, 0.74), 0.14),
        "neck": ((0, 0, 0.83), 0.045), "head": ((0, 0, 0.9), 0.045),
        "shoulder.L": ((0.15, 0, 0.79), 0.06), "elbow.L": ((0.19, 0.01, 0.62), 0.048), "wrist.L": ((0.21, 0, 0.47), 0.04),
        "palm.L": ((0.215, -0.005, 0.42), 0.036), "tips.L": ((0.215, -0.01, 0.36), 0.022), "thumb.L": ((0.205, -0.04, 0.42), 0.016),
        "hip.L": ((0.08, 0, 0.41), 0.075), "knee.L": ((0.08, 0, 0.27), 0.06), "ankle.L": ((0.08, 0, 0.08), 0.05),
        "toe.L": ((0.08, -0.11, 0.035), 0.05),
    })
    arm, own = humanoid("june_rig", root, j)
    own["hem"] = "hips"
    skin_piece("june_jacket", arm, j, [("hem", "pelvis"), ("pelvis", "spine"), ("spine", "chest")]
               + limbs([("chest", "shoulder.{s}"), ("shoulder.{s}", "elbow.{s}"), ("elbow.{s}", "wrist.{s}")]),
               own, jacket, radius_scale=1.12, radii={"pelvis": 0.15, "wrist.L": 0.05, "wrist.R": 0.05, "chest": 0.15})
    skin_piece("june_pants", arm, j, limbs([("pelvis", "hip.{s}"), ("hip.{s}", "knee.{s}"), ("knee.{s}", "ankle.{s}")]),
               own, pants, radii={"pelvis": 0.1})
    skin_piece("june_boots", arm, j, limbs([("ankle.{s}", "toe.{s}")]), own, boots, radius_scale=1.15)
    # hands start inside the sleeve (elbow), so the Skin modifier's rounded caps never leave a gap at the cuff
    skin_piece("june_hands", arm, j, limbs([("elbow.{s}", "wrist.{s}"), ("wrist.{s}", "palm.{s}"), ("palm.{s}", "tips.{s}"),
                                             ("palm.{s}", "thumb.{s}")]),
               own, skin, radii={"wrist.L": 0.03, "wrist.R": 0.03, "elbow.L": 0.03, "elbow.R": 0.03})
    skin_piece("june_neck", arm, j, [("neck", "head")], own, skin)
    # jacket details on the chest bone: collar, zip, hood
    chest = bone_empty("june_chest", arm, "chest", (0, 0, 0.74))
    obj("torus", "collar", (0, 0, 0.08), (0.085, 0.08, 0.11), jacket, parent=chest, major_radius=1, minor_radius=0.35)
    obj("cylinder", "zip", (0, -0.165, -0.12), (0.006, 0.006, 0.16), mat("zip", "#3a2a22", 0.4, brush=False), parent=chest)
    # head
    hd = bone_empty("june_head", arm, "head", (0, 0, 1.08))
    skull = obj("uv_sphere", "skull", (0, 0, 0), (1, 1, 1), skin, parent=hd, segments=48, ring_count=32)
    # child head: round cranium, soft cheeks, small chin
    shape_mesh(skull, lambda x, y, z: (x * 0.2 * (1 - 0.16 * max(0, -z) ** 1.5), y * 0.19 - 0.02 * max(0, -z) * (y < 0),
                                       z * 0.21))
    obj("uv_sphere", "ear", (0.195, 0.0, -0.01), (0.025, 0.02, 0.04), skin, parent=hd)
    obj("uv_sphere", "ear", (-0.195, 0.0, -0.01), (0.025, 0.02, 0.04), skin, parent=hd)
    obj("uv_sphere", "nose", (0, -0.2, -0.035), (0.022, 0.02, 0.018), skin, parent=hd)
    for sx in (-1, 1):
        obj("uv_sphere", "cheek", (sx * 0.11, -0.16, -0.065), (0.035, 0.012, 0.022),
            mat("blush", "#f2917f", 0.6, brush=False), parent=hd)
    mouth = obj("uv_sphere", "mouth", (0, -0.178, -0.1), (0.038, 0.012, 0.006), mat("mouth", "#6e1f2b", 0.5, brush=False),
                parent=hd)
    obj("uv_sphere", "teeth", (0, -0.15, 0.55), (0.75, 0.5, 0.35), mat("teeth", "#f6f1e7", 0.4, brush=False), parent=mouth)
    gaze, lids = eyes(hd, skin, 0.07, -0.142, 0.0, 0.05, "#5e8f4c")
    brows = []
    for sx in (-1, 1):
        b = empty("brow", (sx * 0.072, -0.168, 0.085), parent=hd)
        strand("brow", [(-0.035, 0, -0.004 * sx), (0, -0.004, 0.006), (0.035, 0, -0.002 * sx)], 0.009, hair, parent=b, tip=0.4)
        brows.append(b)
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
    pony = empty("ponytail", (0, 0.2, 0.1), parent=hd)
    for dx, dz, r in [(0, 0, 0.05), (0.03, -0.02, 0.04), (-0.03, -0.01, 0.04), (0.0, 0.02, 0.035)]:
        strand("pony", [(0, 0, 0), (dx * 0.5, 0.08, dz + 0.02), (dx, 0.13, dz - 0.1), (dx * 1.5, 0.12, dz - 0.25)], r, hair,
               parent=pony)
    lantern = None
    h = {"root": root, "rig": arm, "head": hd, "mouth": mouth, "gaze": gaze, "lids": lids, "brows": brows,
         "pony": pony, "lantern": lantern}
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
    h["mouth"].scale = (0.038 - 0.008 * amount, 0.012, 0.006 + 0.03 * amount)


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
