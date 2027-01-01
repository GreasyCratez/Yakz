"""Yakz. Optional art bake: blender -b -P tools/render_pedal.py [-- --draft] [-- --desk] [-- --dry] (Blender 5.x), after
python tools/face_paint.py and python tools/desk_wood.py. The pedal plate is RGBA with its own shadow; --desk renders the
butcher-block desk alone under the same lights (desk.png, the page background); --dry only prints where the box lands.

The normal MPC build uses this script's checked-in results in tools/chassis/: pedal.png (the colour plate, 1280 x 628),
anchors.json (where every live control sits on the screen) and the toggle patches (tog_sweep_<0|1>.png: the SWEEP mini
toggle up and down). All geometry, materials and lighting are original. Positions are in inches (face_geom.py).
Same route as Junkz 0.2.0 (handbook references/pedal-3d-process.md).
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import face_geom as G  # noqa: E402

DRAFT = "--draft" in sys.argv
DESK = "--desk" in sys.argv          # the desk alone (desk.png)
DRY = "--dry" in sys.argv            # print the framing, render nothing
TILT_DEG = 15.0
SHIFT_Y = -0.02
OUT = TOOLS / "chassis"
OUT.mkdir(exist_ok=True)
SW, SH = 1280, 628
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24 if DRAFT else 220
scene.cycles.use_denoising = True
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(dev.type == backend for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == backend
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError):
        continue
scene.render.resolution_x, scene.render.resolution_y = SW, SH
scene.render.resolution_percentage = 100
scene.render.film_transparent = not DESK
scene.render.image_settings.color_mode = "RGB" if DESK else "RGBA"
scene.world = bpy.data.worlds.new("Dim studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.17, 0.17, 0.18, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.30
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"


def material(name, color, metal=0.0, rough=0.4, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.08
    return m


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


ALU = srgb((192, 194, 196))
chrome = material("Chrome", (0.86, 0.86, 0.86), 1.0, 0.08)
nickel = material("Satin nickel", (0.62, 0.62, 0.61), 1.0, 0.30)
black = material("Satin black knob", (0.012, 0.012, 0.013), 0.0, 0.32, 0.25)
screwm = material("Black oxide screw", (0.05, 0.05, 0.055), 0.8, 0.35)
rubber = material("Black plastic", (0.012, 0.012, 0.012), 0.0, 0.5)
led_red = material("LED lens", srgb((120, 8, 10)), 0.0, 0.10, 0.9)

# the top: black enamel with the colour print (face.png, alpha 0 on the bare die-cast rim), one clear coat over the
# print; the walls and the rim are plain cast aluminium.
alu = material("Die-cast aluminium", ALU, 1.0, 0.34)
nt = alu.node_tree
bsdf = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Location"].default_value = (0.5, 0.5, 0)
mp.inputs["Scale"].default_value = (1.0 / G.PED_W, 1.0 / G.PED_L, 1)
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(OUT / "face.png"))
tex.image.alpha_mode = "STRAIGHT"
tex.extension = "EXTEND"
tex.interpolation = "Cubic"
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
top = nt.nodes.new("ShaderNodeMapRange")
top.inputs["From Min"].default_value = 0.55
top.inputs["From Max"].default_value = 0.90
paint = nt.nodes.new("ShaderNodeMath")                # 1 on the print, 0 on the walls and the bare rim
paint.operation = "MULTIPLY"
mixc = nt.nodes.new("ShaderNodeMix")
mixc.data_type = "RGBA"
mixc.inputs["A"].default_value = (*ALU, 1)
metal = nt.nodes.new("ShaderNodeMath")
metal.operation = "SUBTRACT"
metal.inputs[0].default_value = 1.0
rough = nt.nodes.new("ShaderNodeMapRange")
rough.inputs["To Min"].default_value = 0.34
rough.inputs["To Max"].default_value = 0.30
coatw = nt.nodes.new("ShaderNodeMath")
coatw.operation = "MULTIPLY"
coatw.inputs[1].default_value = 0.85
nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
nt.links.new(sep.outputs["Z"], top.inputs["Value"])
nt.links.new(top.outputs["Result"], paint.inputs[0])
nt.links.new(tex.outputs["Alpha"], paint.inputs[1])
nt.links.new(paint.outputs["Value"], mixc.inputs["Factor"])
nt.links.new(tex.outputs["Color"], mixc.inputs["B"])
nt.links.new(mixc.outputs["Result"], bsdf.inputs["Base Color"])
nt.links.new(paint.outputs["Value"], metal.inputs[1])
nt.links.new(metal.outputs["Value"], bsdf.inputs["Metallic"])
nt.links.new(paint.outputs["Value"], rough.inputs["Value"])
nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
nt.links.new(paint.outputs["Value"], coatw.inputs[0])
nt.links.new(coatw.outputs["Value"], bsdf.inputs["Coat Weight"])
bsdf.inputs["Coat Roughness"].default_value = 0.08
bsdf.inputs["Anisotropic"].default_value = 0.35
# 0.3.0: orange-peel texture in the enamel and its clear coat, only where the print is
peel = nt.nodes.new("ShaderNodeTexNoise")
peel.inputs["Scale"].default_value = 46.0
peel.inputs["Detail"].default_value = 3.0
peel_amt = nt.nodes.new("ShaderNodeMath")
peel_amt.operation = "MULTIPLY"
peel_amt.inputs[1].default_value = 0.05
bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Distance"].default_value = 0.004
nt.links.new(tc.outputs["Object"], peel.inputs["Vector"])
nt.links.new(paint.outputs["Value"], peel_amt.inputs[0])
nt.links.new(peel_amt.outputs["Value"], bump.inputs["Strength"])
nt.links.new(peel.outputs["Fac"], bump.inputs["Height"])
nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
nt.links.new(bump.outputs["Normal"], bsdf.inputs["Coat Normal"])


def finish(obj, name, mat, bevel=0.0, segments=4):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Rolled edge", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        normal = obj.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return obj


def box(name, loc, dims, mat, bevel=0.035, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def cyl(name, loc, r, h, mat, rot=(0, 0, 0), bevel=0.012, n=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4
    return finish(o, name, mat, bevel)


def lathe(name, x, y, z0, profile, mat, knurl=0, depth=0.0, seg=240):
    """A turned part from (z, r, knurl weight) rings; knurl > 0 cuts that many fine ribs where the weight is 1."""
    bm = bmesh.new()
    loops = []
    for zf, rf, kw in profile:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            rib = 1.0 - depth * kw * (0.5 - 0.5 * math.cos(knurl * a)) if knurl else 1.0
            r = rf * rib
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    cap = bm.verts.new((0, 0, profile[-1][0]))
    for i in range(seg):
        bm.faces.new((loops[-1][i], loops[-1][(i + 1) % seg], cap))
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def knob_profile(R, h):
    """The pedal's knob: a knurled skirt, a short plain shoulder, a gently chamfered flat top."""
    return [(0.00, 0.97 * R, 1.0), (0.02 * h, R, 1.0), (0.72 * h, R, 1.0), (0.78 * h, 0.985 * R, 0.4), (0.90 * h, 0.95 * R, 0.0),
            (0.96 * h, 0.90 * R, 0.0), (0.99 * h, 0.84 * R, 0.0), (h, 0.78 * R, 0.0), (h, 0.0001, 0.0)]


H = G.PED_H
# the desk: an oiled butcher-block top (tools/desk_wood.py, 192 px per inch). Under the pedal it is the shadow catcher, so
# the plate carries the pedal's real shadow; with --desk it is rendered by itself, as the page background.
TABLE_W, TABLE_H, TABLE_CX = 18.0, 10.0, 3.0
wood = bpy.data.materials.new("Butcher block")
wood.use_nodes = True
wn = wood.node_tree
wb = wn.nodes["Principled BSDF"]
wtc = wn.nodes.new("ShaderNodeTexCoord")
wmp = wn.nodes.new("ShaderNodeMapping")
wmp.inputs["Location"].default_value = (0.5 - TABLE_CX / TABLE_W, 0.5, 0)
wmp.inputs["Scale"].default_value = (1.0 / TABLE_W, 1.0 / TABLE_H, 1)
wn.links.new(wtc.outputs["Object"], wmp.inputs["Vector"])
imgs = []
for fn in ("desk_albedo.png", "desk_height.png"):
    t = wn.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(OUT / fn))
    t.interpolation = "Cubic"
    wn.links.new(wmp.outputs["Vector"], t.inputs["Vector"])
    imgs.append(t)
imgs[1].image.colorspace_settings.name = "Non-Color"
wbump = wn.nodes.new("ShaderNodeBump")
wbump.inputs["Strength"].default_value = 0.22
wbump.inputs["Distance"].default_value = 0.012
wrough = wn.nodes.new("ShaderNodeMapRange")       # pores and seams stay matt, the sanded wood takes the oil
wrough.inputs["To Min"].default_value = 0.68
wrough.inputs["To Max"].default_value = 0.50
wn.links.new(imgs[0].outputs["Color"], wb.inputs["Base Color"])
wn.links.new(imgs[1].outputs["Color"], wbump.inputs["Height"])
wn.links.new(wbump.outputs["Normal"], wb.inputs["Normal"])
wn.links.new(imgs[1].outputs["Color"], wrough.inputs["Value"])
wn.links.new(wrough.outputs["Result"], wb.inputs["Roughness"])
wb.inputs["Coat Weight"].default_value = 0.10
wb.inputs["Coat Roughness"].default_value = 0.34
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
desk_ob = bpy.context.object
desk_ob.name = "Desk"
desk_ob.data.materials.append(wood)
desk_ob.is_shadow_catcher = not DESK
box("Die-cast box", (0, 0, H / 2), (G.PED_W, G.PED_L, H), alu, 0.10, 12)
box("Base plate", (0, 0, 0.012), (G.PED_W - 0.03, G.PED_L - 0.03, 0.05), rubber, 0.01)

anchors = {"knobs": {}}
U = G.UNIT


def knob_anchor(name, x, y, z, r):
    anchors["knobs"][name] = dict(c=(x, y, z), ex=(x + r, y, z), ey=(x, y + r, z), ez=(x, y, z - r))


# the six knobs: black, knurled skirt, flat top, a nickel pot nut under each
R = G.KNOB_R * U
HK = 0.36
for name, (u, v) in G.KNOBS.items():
    x, y = G.model_xy(u, v)
    cyl("Pot nut", (x, y, H + 0.012), R * 0.70, 0.024, nickel, bevel=0.004, n=6)
    lathe(name + " knob", x, y, H + 0.03, knob_profile(R, HK), black, knurl=56, depth=0.035)
    lathe(name + " collar", x, y, H + 0.03 + 0.70 * HK, [(0, 1.004 * R, 0), (0.012, 1.012 * R, 0), (0.030, 1.012 * R, 0),
          (0.040, 0.996 * R, 0), (0.040, 0.95 * R, 0)], chrome, seg=160)
    knob_anchor(name, x, y, H + 0.03 + HK, R)

# footswitch: washer, hex nut, threaded bushing, the plunger
fx, fy = G.model_xy(*G.FS)
cyl("Switch washer", (fx, fy, H + 0.010), 0.38, 0.020, nickel, bevel=0.004)
o = cyl("Switch nut", (fx, fy, H + 0.062), 0.355, 0.084, chrome, bevel=0.015, n=6)
o.rotation_euler = (0, 0, math.radians(21))
lathe("Switch bushing", fx, fy, H + 0.09, [(0, 0.262, 1.0), (0.11, 0.265, 1.0), (0.12, 0.25, 0.0), (0.12, 0.0001, 0.0)],
      chrome, knurl=72, depth=0.03)
cyl("Switch plunger", (fx, fy, H + 0.29), 0.215, 0.22, chrome, bevel=0.044)

# the SWEEP mini toggle's nut and bushing (its bat is rendered per position below)
TOG = {}
for name, (u, v) in (("Sweep", G.TOGGLE),):
    tx, ty = G.model_xy(u, v)
    TOG[name] = (tx, ty)
    cyl("Toggle washer", (tx, ty, H + 0.006), 0.135, 0.012, nickel, bevel=0.003)
    cyl("Toggle nut", (tx, ty, H + 0.030), 0.118, 0.040, chrome, bevel=0.008, n=6)
    cyl("Toggle bushing", (tx, ty, H + 0.078), 0.074, 0.060, chrome, bevel=0.010)
    cyl("Toggle well", (tx, ty, H + 0.109), 0.046, 0.006, rubber, bevel=0)

# the two red lenses (the bypass lamp is drawn lit on top by the skin; OVERLOAD stays dark): small domes in a chrome bezel
lamps = {}
for name, (u, v) in (("led", G.LED), ("overload", G.OVERLOAD)):
    lx, ly = G.model_xy(u, v)
    lamps[name] = (lx, ly)
    cyl("Lamp bezel", (lx, ly, H + 0.016), G.LED_R * U * 1.35, 0.030, chrome, bevel=0.010, n=48)
    cyl("Lamp lens", (lx, ly, H + 0.036), G.LED_R * U * 1.0, 0.030, led_red, bevel=0.012, n=48)

# 0.3.0: four Phillips pan-head screws in the corners of the top
slot = material("Screw slot", (0.02, 0.02, 0.022), 0.6, 0.45)
for (u, v) in G.SCREWS:
    sx, sy = G.model_xy(u, v)
    rs = G.SCREW_R * U
    cyl("Screw seat", (sx, sy, H + 0.003), rs * 1.18, 0.006, nickel, bevel=0.002, n=48)
    lathe("Screw head", sx, sy, H + 0.004, [(0, rs, 0), (0.018, rs, 0), (0.032, 0.92 * rs, 0), (0.042, 0.72 * rs, 0),
          (0.047, 0.40 * rs, 0), (0.048, 0.0001, 0)], chrome, seg=96)
    for ang in (45, 135):
        b = box("Phillips slot", (sx, sy, H + 0.046), (rs * 1.15, rs * 0.20, 0.03), slot, 0.0)
        b.rotation_euler = (0, 0, math.radians(ang))

# jacks on both sides: two a side
for side, vs in ((-1, G.JACKS_L), (1, G.JACKS_R)):
    for v in vs:
        jy = G.model_xy(0, v)[1]
        px = side * G.PED_W / 2
        rot = (0, math.pi / 2, 0)
        cyl("Jack washer", (px + side * 0.008, jy, 0.74), 0.255, 0.016, rubber, rot, bevel=0.004)
        cyl("Jack nut", (px + side * 0.045, jy, 0.74), 0.225, 0.055, nickel, rot, bevel=0.012, n=6)
        cyl("Jack sleeve", (px + side * 0.105, jy, 0.74), 0.160, 0.075, nickel, rot, bevel=0.012)
        cyl("Jack bore", (px + side * 0.144, jy, 0.74), 0.105, 0.004, rubber, rot, bevel=0)


def area(name, loc, power, color, size, height, aim=(0, 0, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = "RECTANGLE"
    ob.data.size = size
    ob.data.size_y = height


area("Key softbox", (-7.5, 2.5, 10), 1500, (1.0, 0.97, 0.93), 8, 5)
area("Front fill", (1.5, -9, 6), 440, (1.0, 0.98, 0.96), 9, 3)
area("Right edge", (9, 1, 5), 520, (0.82, 0.90, 1.0), 4, 6)
area("Back strip", (0, 9, 6), 420, (1.0, 0.92, 0.82), 11, 1.2)
area("Overhead reflector", (0, 7.0, 19.0), 800, (1.0, 1.0, 1.0), 18, 12, aim=(0, 0, 0))

TILT = math.radians(TILT_DEG)
DIST = 24.2                         # 95 % of the 0.3.0 size: wood shows all round
target = Vector((0, SHIFT_Y, H * 0.60))
bpy.ops.object.camera_add(location=target + Vector((0, -math.sin(TILT) * DIST, math.cos(TILT) * DIST)))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = 70
cam.data.shift_x = 0.2412
cam.data.shift_y = 0.0
scene.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(scene, cam, Vector(pos))
    return [round(SW * v.x, 2), round(SH * (1 - v.y), 2)]


layout = {"knobs": {k: {n: pixel(p) for n, p in d.items()} for k, d in anchors["knobs"].items()}}
lx, ly = lamps["led"]
layout["led"] = dict(c=pixel((lx, ly, H + 0.07)), r=round(pixel((lx + G.LED_R * U, ly, H + 0.05))[0] - pixel((lx, ly, H + 0.05))[0], 2))
ox_, oy_ = lamps["overload"]
layout["overload"] = dict(c=pixel((ox_, oy_, H + 0.07)))
layout["footswitch"] = dict(c=pixel((fx, fy, H + 0.25)), top=pixel((fx, fy + 0.38, H + 0.40)), bottom=pixel((fx, fy - 0.39, H)),
                            left=pixel((fx - 0.42, fy, H + 0.1)), right=pixel((fx + 0.42, fy, H + 0.1)))
corners = [pixel((sx * G.PED_W / 2, sy * G.PED_L / 2, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0, H)]
layout["box"] = [min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners)]
if DRY:
    print("BOX", layout["box"])
    sys.exit(0)
if DESK:
    for o in scene.objects:
        if o.type == "MESH" and o is not desk_ob:
            o.hide_render = True
    scene.render.filepath = str(OUT / "desk.png")
    bpy.ops.render.render(write_still=True)
    sys.exit(0)
PATCH = (58, 76)
layout["toggles"] = {}
for name, (tx, ty) in TOG.items():
    c = pixel((tx, ty, H + 0.16))
    gx, gy = round(c[0]), round(c[1])
    layout["toggles"][name] = dict(c=c, patch=[gx - PATCH[0] // 2, gy - PATCH[1] // 2, PATCH[0], PATCH[1]])
(OUT / "anchors.json").write_text(json.dumps(layout, indent=1) + "\n")
scene.render.filepath = str(OUT / ("pedal_draft.png" if DRAFT else "pedal.png"))
bpy.ops.render.render(write_still=True)


def bat(tx, ty, ang):
    """The toggle's bat, leaning toward the top of the pedal (ang > 0) or toward the player (ang < 0)."""
    pivot = Vector((tx, ty, H + 0.090))
    d = Vector((0, math.sin(ang), math.cos(ang)))
    rot = (-ang, 0, 0)
    a = cyl("Toggle bat", pivot + 0.14 * d, 0.032, 0.28, chrome, rot, 0.028, 48)
    b = cyl("Toggle bat root", pivot + 0.01 * d, 0.046, 0.05, chrome, rot, 0.018, 48)
    return a, b


SWEEP_ANG = (0.42, -0.42)          # value 0 = Up (toward the top of the pedal), 1 = Down (toward the player)
if DRAFT:
    objs = [o for name, (tx, ty) in TOG.items() for o in bat(tx, ty, SWEEP_ANG[0])]
    scene.render.filepath = str(OUT / "pedal_draft_bats.png")
    bpy.ops.render.render(write_still=True)
else:
    scene.render.use_border = True
    scene.render.use_crop_to_border = True
    for name, (tx, ty) in TOG.items():
        x0, y0, pw, ph = layout["toggles"][name]["patch"]
        scene.render.border_min_x = (x0 + 0.01) / SW
        scene.render.border_max_x = (x0 + pw + 0.01) / SW
        scene.render.border_min_y = (SH - y0 - ph + 0.01) / SH
        scene.render.border_max_y = (SH - y0 + 0.01) / SH
        for pos, ang in enumerate(SWEEP_ANG):
            objs = bat(tx, ty, ang)
            scene.render.filepath = str(OUT / ("tog_%s_%d.png" % (name.lower(), pos)))
            bpy.ops.render.render(write_still=True)
            for o in objs:
                bpy.data.objects.remove(o, do_unlink=True)
