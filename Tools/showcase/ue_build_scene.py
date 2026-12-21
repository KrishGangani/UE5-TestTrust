"""Build the Showcase map /Game/Showcase/Maps/Showcase: "The Test Shed", a timber-and-concrete workshop on an autumn morning.
Low sun comes in through the south windows, workbenches carry test gear, and on the painted test floor in the middle the
perf gate's own workload agents (ATTWorkloadAgent, spawned by ATTShowcaseDirector) walk their patrol circles dressed as
rubber ducks: every frame each one senses the camera, decides Patrol or Alert, and acts. Media only: the benchmark world
(the engine's Template_Default map plus the workload subsystem) is never opened or changed here.

Runs inside the editor (UE 5.8.4 Python) through the queue, after ue_import_assets.py:
    Tools/showcase/ue_python.bat Tools/showcase/ue_build_scene.py
The map and every material are rebuilt from scratch on each run, so the scene is reproducible from this file alone.
Copied from UE5-SpawnPacer's Showcase pipeline (materials, placement helpers) and adapted.

Units are centimetres. The hall's inside runs X -1400..1400 and Y -900..900, floor at Z 0, flat roof at Z 520. The sun
stands in the south-west (-Y), 23 degrees up (where the HDRI's own sun is); the big door is in the east wall (+X).
"""
import math
import random

import unreal

ART = "/Game/Showcase/Art"
MAT = "/Game/Showcase/Materials"
MAP = "/Game/Showcase/Maps/Showcase"
MEL = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(msg):
    unreal.log("SHOWCASE_SCENE " + msg)


def mesh(asset_id):
    return unreal.load_asset(f"{ART}/{asset_id}/{asset_id}_2k/StaticMeshes/{asset_id}_2k")


def tex(path):
    return unreal.load_asset(f"{ART}/{path}")


# --- Materials ------------------------------------------------------------------------------------------------------------------
def new_material(name):
    path = f"{MAT}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())


def expr(mat, cls, x, y, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def scalar(mat, name, value, x, y):
    return expr(mat, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=value)


def vector(mat, name, rgb, x, y):
    return expr(mat, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
                default_value=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))


def custom_input(name):
    """A Custom node input (the struct has no keyword constructor in Python, so its field is set by name)."""
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def link(a, b, b_input, a_output=""):
    if not MEL.connect_material_expressions(a, a_output, b, b_input):
        raise RuntimeError(f"connect failed: {a.get_name()}.{a_output} -> {b.get_name()}.{b_input}")


def to_prop(a, prop, a_output=""):
    if not MEL.connect_material_property(a, a_output, prop):
        raise RuntimeError(f"property connect failed: {a.get_name()} -> {prop}")


def world_uv(mat, plane, tile_cm, x, y):
    """World position projected on one plane ("xy", "xz" or "yz") / tile size: UVs that don't depend on a mesh's own UVs,
    so a stretched cube shows its texture at true scale (no stretching)."""
    wp = expr(mat, unreal.MaterialExpressionWorldPosition, x, y)
    mask = {"xy": dict(r=True, g=True, b=False), "xz": dict(r=True, g=False, b=True), "yz": dict(r=False, g=True, b=True)}[plane]
    m = expr(mat, unreal.MaterialExpressionComponentMask, x + 150, y, a=False, **mask)
    link(wp, m, "")
    div = expr(mat, unreal.MaterialExpressionDivide, x + 300, y, const_b=tile_cm)
    link(m, div, "A")
    return div


def texture_sample(mat, texture, uv, x, y, normal=False):
    t = expr(mat, unreal.MaterialExpressionTextureSample, x, y, texture=texture)
    if normal:
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    elif not texture.get_editor_property("srgb"):
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    link(uv, t, "UVs")
    return t


def finish(mat):
    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def texture_set(asset_id):
    """The colour, normal and roughness maps of a Poly Haven texture set (2k). Roughness comes from its own map, or from
    the green channel of the packed AO/roughness/metal map when only that one exists. Most sets call the colour map
    "diff", a few "col"."""
    base = f"{asset_id}/{asset_id}"

    def first(*suffixes):
        return next(tex(f"{base}_{s}_2k") for s in suffixes if assets.does_asset_exist(f"{ART}/{base}_{s}_2k"))

    rough = (first("rough"), "R") if assets.does_asset_exist(f"{ART}/{base}_rough_2k") else (first("arm"), "G")
    return first("diff", "col"), first("nor_gl"), rough


def make_surface(name, asset_id, plane, tile_cm, tint=(1.0, 1.0, 1.0), rough_range=(0.0, 1.0), paint=None):
    """A surface for stretched cubes: one texture set on world UVs of one plane. paint: draw the test floor's yellow
    border lines (world XY rectangle) into the colour and roughness."""
    m = new_material(name)
    diff, nor, (rough, rough_channel) = texture_set(asset_id)
    uv = world_uv(m, plane, tile_cm, -1600, 0)
    col = texture_sample(m, diff, uv, -1100, -300)
    nrm = texture_sample(m, nor, uv, -1100, 0, normal=True)
    rgh = texture_sample(m, rough, uv, -1100, 300)
    tint_v = vector(m, "Tint", tint, -1100, 550)
    if paint is None:
        mul = expr(m, unreal.MaterialExpressionMultiply, -600, -300)
        link(col, mul, "A", "RGB")
        link(tint_v, mul, "B")
        to_prop(mul, unreal.MaterialProperty.MP_BASE_COLOR)
        lerp = expr(m, unreal.MaterialExpressionLinearInterpolate, -600, 300, const_a=rough_range[0], const_b=rough_range[1])
        link(rgh, lerp, "Alpha", rough_channel)
        to_prop(lerp, unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        # Painted lines: the band between two rectangles (outer half-size, inner half-size) round the test area, and a
        # thin second line inside it. The paint is worn where the concrete is dark (its own colour map), so it looks old.
        wp = expr(m, unreal.MaterialExpressionWorldPosition, -1100, 800)
        (hx, hy), width, gap, thin, paint_col = paint
        shade = expr(m, unreal.MaterialExpressionCustom, -600, -300, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4,
                     code=("float2 d = abs(P.xy);\n"
                           f"float outer = max(d.x - {hx:.1f}, d.y - {hy:.1f});\n"
                           f"float band = step(-{width:.1f}, outer) * step(outer, 0.0);\n"
                           f"float line2 = step(-{width + gap + thin:.1f}, outer) * step(outer, -{width + gap:.1f});\n"
                           "float wear = saturate((dot(C, float3(0.3, 0.59, 0.11)) - 0.18) * 6.0);\n"
                           "float p = max(band, line2) * lerp(0.35, 1.0, wear);\n"
                           f"float3 col = lerp(C * T, float3({paint_col[0]}, {paint_col[1]}, {paint_col[2]}), p);\n"
                           f"float r = lerp(lerp({rough_range[0]}, {rough_range[1]}, R), 0.55, p);\n"
                           "return float4(col, r);"),
                     inputs=[custom_input("P"), custom_input("C"), custom_input("T"), custom_input("R")])
        link(wp, shade, "P")
        link(col, shade, "C", "RGB")
        link(tint_v, shade, "T")
        link(rgh, shade, "R", rough_channel)
        rgb = expr(m, unreal.MaterialExpressionComponentMask, -300, -300, r=True, g=True, b=True, a=False)
        link(shade, rgb, "")
        to_prop(rgb, unreal.MaterialProperty.MP_BASE_COLOR)
        alpha = expr(m, unreal.MaterialExpressionComponentMask, -300, 0, r=False, g=False, b=False, a=True)
        link(shade, alpha, "")
        to_prop(alpha, unreal.MaterialProperty.MP_ROUGHNESS)
    to_prop(nrm, unreal.MaterialProperty.MP_NORMAL, "RGB")
    return finish(m)


def make_plain(name, rgb, roughness, metallic=0.0):
    m = new_material(name)
    to_prop(vector(m, "Color", rgb, -500, -200), unreal.MaterialProperty.MP_BASE_COLOR)
    to_prop(scalar(m, "Roughness", roughness, -500, 0), unreal.MaterialProperty.MP_ROUGHNESS)
    to_prop(scalar(m, "Metallic", metallic, -500, 150), unreal.MaterialProperty.MP_METALLIC)
    return finish(m)


def make_glow(name, color, strength):
    """Opaque glowing surface (a lamp's tube or bulb): opaque, so it shows in reflections and Lumen's screen traces."""
    m = new_material(name)
    to_prop(vector(m, "Base", (0.9, 0.9, 0.9), -500, -200), unreal.MaterialProperty.MP_BASE_COLOR)
    glow = vector(m, "GlowColor", color, -700, 100)
    gain = scalar(m, "GlowStrength", strength, -700, 250)
    mul = expr(m, unreal.MaterialExpressionMultiply, -400, 150)
    link(glow, mul, "A")
    link(gain, mul, "B")
    to_prop(mul, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)


def make_sky():
    """Unlit sky dome: the HDRI cube map seen along the view direction, rotated by Yaw so its sun stands at SUN_AZIMUTH."""
    m = new_material("M_SC_Sky")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("is_sky", True)
    cam = expr(m, unreal.MaterialExpressionCameraVectorWS, -900, 0)
    yaw = scalar(m, "YawDegrees", SKY_YAW, -900, 150)
    rot = expr(m, unreal.MaterialExpressionCustom, -600, 0, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
               code="float s = sin(radians(Yaw)); float c = cos(radians(Yaw)); float3 d = -Dir;\n"
                    "return float3(c * d.x - s * d.y, s * d.x + c * d.y, d.z);",
               inputs=[custom_input("Dir"), custom_input("Yaw")])
    link(cam, rot, "Dir")
    link(yaw, rot, "Yaw")
    cube = expr(m, unreal.MaterialExpressionTextureSampleParameterCube, -300, 0, parameter_name="Sky", texture=tex(HDRI))
    link(rot, cube, "UVs")
    gain = scalar(m, "Intensity", SKY_INTENSITY, -300, 250)
    mul = expr(m, unreal.MaterialExpressionMultiply, 0, 0)
    link(cube, mul, "A", "RGB")
    link(gain, mul, "B")
    to_prop(mul, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)


# --- Actors -------------------------------------------------------------------------------------------------------------------
def spawn(cls, loc, rot=(0.0, 0.0, 0.0), label=None, folder=None):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
    if label:
        a.set_actor_label(label)
    if folder:
        a.set_folder_path(folder)
    return a


def place(static_mesh, loc, yaw=0.0, scale=1.0, label=None, folder="Dressing", materials=None, shadows=True, pitch=0.0, roll=0.0):
    a = spawn(unreal.StaticMeshActor, loc, (roll, pitch, yaw), label, folder)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.STATIC)
    c.set_static_mesh(static_mesh)
    c.set_world_scale3d(unreal.Vector(scale, scale, scale) if not isinstance(scale, tuple) else unreal.Vector(*scale))
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("cast_shadow", shadows)
    for i, mat in (materials or {}).items():
        c.set_material(i, mat)
    return a


def rotate(v, roll, pitch, yaw):
    """A vector turned by an Unreal rotator (degrees): the rows of FRotationMatrix (RotationTranslationMatrix.h:72-85), as a row vector."""
    sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    sy, cy = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
    rows = ((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
            (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))
    return tuple(v[0] * rows[0][i] + v[1] * rows[1][i] + v[2] * rows[2][i] for i in range(3))


def place_centred(asset_id, centre_xy, base_z, yaw=0.0, scale=1.0, folder="Dressing", pitch=0.0, roll=0.0):
    """Places a mesh by the centre of its turned bounds (XY) and their lowest point (Z), so a scan's arbitrary pivot and a
    prop laid on its side don't matter: the eight corners of the bounds are turned and scaled, then measured."""
    m = mesh(asset_id)
    b = m.get_bounding_box()
    corners = [rotate((x * scale, y * scale, z * scale), roll, pitch, yaw)
               for x in (b.min.x, b.max.x) for y in (b.min.y, b.max.y) for z in (b.min.z, b.max.z)]
    cx = 0.5 * (min(c[0] for c in corners) + max(c[0] for c in corners))
    cy = 0.5 * (min(c[1] for c in corners) + max(c[1] for c in corners))
    loc = (centre_xy[0] - cx, centre_xy[1] - cy, base_z - min(c[2] for c in corners))
    return place(m, loc, yaw, scale, folder=folder, pitch=pitch, roll=roll)


def top_of(asset_id, scale=1.0):
    return mesh(asset_id).get_bounding_box().max.z * scale - mesh(asset_id).get_bounding_box().min.z * scale


def box(centre, size, material, folder="Building", label=None, shadows=True):
    """An engine cube (100 cm) stretched to size (cm) around centre; its material uses world UVs, so nothing stretches."""
    return place(unreal.load_asset("/Engine/BasicShapes/Cube"), centre, 0.0, (size[0] / 100.0, size[1] / 100.0, size[2] / 100.0),
                 label=label, folder=folder, materials={0: material}, shadows=shadows)


def span_box(x0, x1, y0, y1, z0, z1, material, folder="Building"):
    return box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), material, folder)


# --- The building --------------------------------------------------------------------------------------------------------------
HX, HY, ROOF, WALL = 1400.0, 900.0, 520.0, 30.0          # inside half-sizes, roof underside, wall thickness
PLINTH = 110.0                                            # concrete up to the window sills
WIN_W, WIN_Z0, WIN_Z1 = 190.0, 110.0, 290.0               # window width and opening heights
WINDOWS_X = (-1000.0, -500.0, 0.0, 500.0, 1000.0)         # window centres along both long walls
DOOR_Y0, DOOR_Y1, DOOR_Z1 = -560.0, -140.0, 390.0         # the open roller door in the east wall
BAY = 280.0                                               # beam spacing along X
SKYLIGHT_BAYS = (3, 6)                                    # bays (0 = west end) with a skylight over the test floor
SKYLIGHT_Y = 260.0                                        # skylight half-width in Y


def long_wall(y_inner, sign, mats):
    """A long wall (along X) with WINDOWS_X openings: concrete plinth, planked piers and lintel, window frames."""
    y0, y1 = sorted((y_inner, y_inner + sign * WALL))
    outer_x = HX + WALL
    span_box(-outer_x, outer_x, y0, y1, 0.0, PLINTH, mats["concrete_xz"])
    span_box(-outer_x, outer_x, y0, y1, WIN_Z1, ROOF + 25.0, mats["planks_xz"])
    edges = [-outer_x] + [e for c in WINDOWS_X for e in (c - WIN_W / 2, c + WIN_W / 2)] + [outer_x]
    for i in range(0, len(edges), 2):
        span_box(edges[i], edges[i + 1], y0, y1, PLINTH, WIN_Z1, mats["planks_xz"])
    for c in WINDOWS_X:                                   # frame and a cross of glazing bars (no glass)
        yc = (y0 + y1) / 2
        for x0, x1, z0, z1 in ((c - WIN_W / 2, c + WIN_W / 2, WIN_Z0, WIN_Z0 + 8), (c - WIN_W / 2, c + WIN_W / 2, WIN_Z1 - 8, WIN_Z1),
                               (c - WIN_W / 2, c - WIN_W / 2 + 8, WIN_Z0, WIN_Z1), (c + WIN_W / 2 - 8, c + WIN_W / 2, WIN_Z0, WIN_Z1),
                               (c - 3, c + 3, WIN_Z0, WIN_Z1), (c - WIN_W / 2, c + WIN_W / 2, (WIN_Z0 + WIN_Z1) / 2 - 3, (WIN_Z0 + WIN_Z1) / 2 + 3)):
            span_box(x0, x1, yc - 5, yc + 5, z0, z1, mats["frame"], folder="Windows")
        span_box(c - WIN_W / 2 - 6, c + WIN_W / 2 + 6, y_inner - sign * 14, y_inner + sign * 4, WIN_Z0 - 4, WIN_Z0, mats["frame"], folder="Windows")


def end_walls(mats):
    outer_x = HX + WALL
    # West wall: solid; concrete plinth and planks above.
    span_box(-outer_x, -HX, -HY - WALL, HY + WALL, 0.0, PLINTH, mats["concrete_yz"])
    span_box(-outer_x, -HX, -HY - WALL, HY + WALL, PLINTH, ROOF + 25.0, mats["planks_yz"])
    # East wall with the door opening.
    for y0, y1 in ((-HY - WALL, DOOR_Y0), (DOOR_Y1, HY + WALL)):
        span_box(HX, outer_x, y0, y1, 0.0, PLINTH, mats["concrete_yz"])
        span_box(HX, outer_x, y0, y1, PLINTH, ROOF + 25.0, mats["planks_yz"])
    span_box(HX, outer_x, DOOR_Y0, DOOR_Y1, DOOR_Z1, ROOF + 25.0, mats["planks_yz"])
    # Steel door frame and the rolled-up shutter's drum above the opening.
    for y0, y1 in ((DOOR_Y0 - 12, DOOR_Y0), (DOOR_Y1, DOOR_Y1 + 12)):
        span_box(HX - 10, HX + 4, y0, y1, 0.0, DOOR_Z1, mats["steel"], folder="Door")
    span_box(HX - 10, HX + 4, DOOR_Y0 - 12, DOOR_Y1 + 12, DOOR_Z1, DOOR_Z1 + 12, mats["steel"], folder="Door")
    drum = place(unreal.load_asset("/Engine/BasicShapes/Cylinder"), (HX - 32, (DOOR_Y0 + DOOR_Y1) / 2, DOOR_Z1 + 40), 0.0,
                 (0.55, 0.55, (DOOR_Y1 - DOOR_Y0 + 30) / 100.0), folder="Door", materials={0: mats["shutter"]}, roll=90.0)
    drum.set_actor_label("ShutterDrum")


def roof(mats):
    outer_x, outer_y = HX + WALL, HY + WALL
    bays = int(round(2 * HX / BAY))
    for b in range(bays):
        x0, x1 = -HX + b * BAY, -HX + (b + 1) * BAY
        if b in SKYLIGHT_BAYS:
            span_box(x0, x1, -outer_y, -SKYLIGHT_Y, ROOF, ROOF + 25.0, mats["roof"])
            span_box(x0, x1, SKYLIGHT_Y, outer_y, ROOF, ROOF + 25.0, mats["roof"])
            for y0, y1 in ((-SKYLIGHT_Y - 10, -SKYLIGHT_Y), (SKYLIGHT_Y, SKYLIGHT_Y + 10)):  # curb round the opening
                span_box(x0, x1, y0, y1, ROOF - 18, ROOF + 25.0, mats["frame"], folder="Windows")
        else:
            span_box(x0 if b else -outer_x, x1 if b < bays - 1 else outer_x, -outer_y, outer_y, ROOF, ROOF + 25.0, mats["roof"])
    for b in range(1, bays):                              # glulam beams across the hall
        x = -HX + b * BAY
        span_box(x - 9, x + 9, -HY, HY, ROOF - 42, ROOF, mats["beam"], folder="Beams")
    for y in (-450.0, 450.0):                             # two purlins along the hall
        span_box(-HX, HX, y - 7, y + 7, ROOF - 18, ROOF, mats["beam"], folder="Beams")


# --- The agents' layout -------------------------------------------------------------------------------------------------------
PATROL_RADIUS = 300.0      # UTTWorkloadBrainComponent::PatrolRadius (cm); the director leaves it as the class sets it
MIN_GAP = 85.0             # closest two props may ever come (centre to centre), cm


def agent_layout():
    """Patrol centres on a jittered grid and a start angle for each. All agents turn at the same angular speed on circles
    of the same radius, so two of them keep a fixed phase difference d: the vector between them is the centres' offset D
    plus a vector of fixed length L = 2 R sin(d / 2) that turns round. Their distance therefore never drops below
    | |D| - L |. A start angle is accepted only if that bound is at least MIN_GAP against every agent placed so far."""
    rnd = random.Random(LAYOUT_SEED)
    cells = [(ix, iy) for iy in range(GRID[1]) for ix in range(GRID[0])]
    centres, phases = [], []
    for ix, iy in cells:
        cx = -AREA[0] + ix * (2 * AREA[0] / (GRID[0] - 1)) + rnd.uniform(-JITTER, JITTER)
        cy = -AREA[1] + iy * (2 * AREA[1] / (GRID[1] - 1)) + rnd.uniform(-JITTER, JITTER)
        for _ in range(4000):
            ph = rnd.uniform(0.0, 2 * math.pi)
            ok = True
            for (ox, oy), op in zip(centres, phases):
                dist = math.hypot(cx - ox, cy - oy)
                l = 2 * PATROL_RADIUS * abs(math.sin((ph - op) / 2))
                if abs(dist - l) < MIN_GAP:
                    ok = False
                    break
            if ok:
                centres.append((cx, cy))
                phases.append(ph)
                break
    return centres, phases


def duck_transform():
    """The prop's transform under the agent's root: the duck's bounds centre over the root (XY), its lowest point on the
    floor, scaled, and turned so its beak points along the walking direction (+X of the agent)."""
    box_ = mesh("rubber_duck_toy").get_bounding_box()
    s = DUCK_SCALE
    cx, cy = 0.5 * (box_.min.x + box_.max.x) * s, 0.5 * (box_.min.y + box_.max.y) * s
    r = math.radians(DUCK_YAW)
    loc = unreal.Vector(-(cx * math.cos(r) - cy * math.sin(r)), -(cx * math.sin(r) + cy * math.cos(r)), -box_.min.z * s)
    return unreal.Transform(location=loc, rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=DUCK_YAW), scale=unreal.Vector(s, s, s))


# --- The dressing -------------------------------------------------------------------------------------------------------------
def dress(mats):
    for folder, items in PROPS.items():
        for item in items:
            asset_id, centre, base, yaw = item[:4]
            scale = item[4] if len(item) > 4 else 1.0
            pitch = item[5] if len(item) > 5 else 0.0
            roll = item[6] if len(item) > 6 else 0.0
            place_centred(asset_id, centre, base, yaw, scale, folder=folder, pitch=pitch, roll=roll)


def lights(mats):
    for i, (x, y, z, lumens, kelvin, radius) in enumerate(LAMPS):
        l = spawn(unreal.PointLight, (x, y, z), label=f"Lamp_{i}", folder="Lighting")
        c = l.light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        c.set_editor_property("intensity", lumens)
        c.set_editor_property("use_temperature", True)
        c.set_editor_property("temperature", kelvin)
        c.set_editor_property("attenuation_radius", radius)
        c.set_editor_property("source_radius", 4.0)
        c.set_editor_property("volumetric_scattering_intensity", 0.3)
    for i, (x, y) in enumerate(PANELS):                   # fluorescent panels under the roof, between the beams
        place_centred("mounted_fluorescent_lights", (x, y), ROOF - 4.0 - top_of("mounted_fluorescent_lights"), 0.0, folder="Lighting")
        r = spawn(unreal.RectLight, (x, y, ROOF - 10.0), (0.0, -90.0, 0.0), label=f"Panel_{i}", folder="Lighting")
        c = r.light_component
        c.set_mobility(unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        c.set_editor_property("intensity", PANEL_LUMENS)
        c.set_editor_property("use_temperature", True)
        c.set_editor_property("temperature", 4600.0)
        c.set_editor_property("source_width", 85.0)
        c.set_editor_property("source_height", 55.0)
        c.set_editor_property("attenuation_radius", 1400.0)
        c.set_editor_property("volumetric_scattering_intensity", 0.2)


def build_map(mats):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if assets.does_asset_exist(MAP):
        assets.delete_asset(MAP)
    if not les.new_level(MAP):
        raise RuntimeError("new_level failed")

    # Sky, sun and atmosphere ---------------------------------------------------------------------------------------------
    sky = place(unreal.load_asset("/Engine/BasicShapes/Sphere"), (0, 0, 0), scale=200000.0, label="SkyDome", folder="Lighting",
                materials={0: mats["sky"]}, shadows=False)
    sky.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    skylight = spawn(unreal.SkyLight, (0, 0, 2000), label="SkyLight", folder="Lighting")
    slc = skylight.light_component
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    # Real-time capture of the sky dome only (an is_sky material): ambient light from exactly the sky the windows show.
    slc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
    slc.set_editor_property("real_time_capture", True)
    slc.set_editor_property("intensity", SKYLIGHT_INTENSITY)
    # The sun: the light travels from SUN_AZIMUTH (where the HDRI's sun is after SKY_YAW) into the hall, downwards.
    sun = spawn(unreal.DirectionalLight, (0, 0, 3000), (0.0, -SUN_ELEVATION, SUN_AZIMUTH + 180.0), label="SunLight", folder="Lighting")
    sc = sun.light_component
    sc.set_mobility(unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", SUN_LUX)
    sc.set_editor_property("light_color", unreal.Color(r=SUN_COLOR[0], g=SUN_COLOR[1], b=SUN_COLOR[2], a=255))
    sc.set_editor_property("light_source_angle", 0.6)
    sc.set_editor_property("volumetric_scattering_intensity", SUN_SCATTER)
    fog = spawn(unreal.ExponentialHeightFog, (0, 0, 0), label="HeightFog", folder="Lighting")
    fc = fog.component
    fc.set_editor_property("fog_density", FOG_DENSITY)
    fc.set_editor_property("fog_height_falloff", 0.2)
    fc.set_editor_property("fog_cutoff_distance", 3000000.0)
    fc.set_editor_property("inscattering_color_cubemap", tex(HDRI))
    fc.set_editor_property("inscattering_color_cubemap_angle", SKY_YAW)
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.75)   # forward scattering: bright shafts towards the sun
    fc.set_editor_property("volumetric_fog_extinction_scale", VOL_EXTINCTION)
    ppv = spawn(unreal.PostProcessVolume, (0, 0, 0), label="PostProcess", folder="Lighting")
    ppv.set_editor_property("unbound", True)
    s = ppv.settings
    for prop, value in POST.items():
        s.set_editor_property("override_" + prop, True)
        s.set_editor_property(prop, value)
    ppv.set_editor_property("settings", s)

    # Ground, floor and building -------------------------------------------------------------------------------------------
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    place(plane, (0, 0, -3.0), scale=(60.0, 60.0, 1.0), label="Yard", folder="Terrain", materials={0: mats["yard"]}, shadows=False)
    span_box(-HX - WALL, HX + WALL + 300.0, -HY - WALL, HY + WALL, -20.0, 0.0, mats["floor"], folder="Terrain")
    long_wall(-HY, -1.0, mats)
    long_wall(HY, 1.0, mats)
    end_walls(mats)
    roof(mats)
    dress(mats)
    lights(mats)

    # The workload agents ---------------------------------------------------------------------------------------------------
    centres, phases = agent_layout()
    d = spawn(unreal.TTShowcaseDirector, (0, 0, 0), label="WorkloadDirector", folder="Workload")
    d.set_editor_property("agent_mesh", mesh("rubber_duck_toy"))
    d.set_editor_property("agent_mesh_transform", duck_transform())
    d.set_editor_property("centers", [unreal.Vector(x, y, 0.0) for x, y in centres])
    d.set_editor_property("phases", phases)
    log(f"{len(centres)} agents on a {GRID[0]} x {GRID[1]} grid (min gap {MIN_GAP} cm)")

    # The default pawn spawns at the PlayerStart; keep it far below the yard, out of every shot.
    spawn(unreal.PlayerStart, (0, 0, -20000), label="PlayerStart_OutOfView", folder="Gameplay")
    if not les.save_current_level():
        raise RuntimeError("save_current_level failed")
    log(f"map saved: {MAP}")


# --- Scene data (tuned by looking at preview renders) -----------------------------------------------------------------------
HDRI = "autumn_meadow/autumn_meadow_4k"
# The HDRI's sun is at u = 0.5997 of the image, 23.1 degrees up (its brightest pixel). The sky material shows image column u
# at world azimuth 360 u + 90 - YawDegrees (UE's long-lat unwrap, TextureCompressorModule.cpp:2182-2187, with the cube
# face mapping at :2194-2213; checked against UE5-SpawnPacer's sky, whose sun this formula puts within 2 degrees of where
# its renders show it). SKY_YAW puts the sun at SUN_AZIMUTH.
SUN_AZIMUTH = -118.0
SUN_ELEVATION = 23.1
SKY_YAW = (360.0 * 0.5997 + 90.0) - SUN_AZIMUTH - 360.0
SKY_INTENSITY = 1.0
SKYLIGHT_INTENSITY = 1.0
SUN_LUX = 10.0
SUN_COLOR = (255, 232, 205)
SUN_SCATTER = 4.0
FOG_DENSITY = 0.02
VOL_EXTINCTION = 2.0
POST = {
    "dynamic_global_illumination_method": unreal.DynamicGlobalIlluminationMethod.LUMEN,
    "reflection_method": unreal.ReflectionMethod.LUMEN,
    "auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": 1.0,
    "bloom_intensity": 0.6,
    "bloom_threshold": -1.0,
    "vignette_intensity": 0.35,
    "film_grain_intensity": 0.06,
    "scene_fringe_intensity": 0.15,
    "lumen_final_gather_quality": 2.0,
    "lumen_reflection_quality": 2.0,
    "lumen_scene_lighting_quality": 2.0,
}
DUCK_SCALE = 1.6
DUCK_YAW = -90.0          # the scan's beak points along its +Y; -90 turns it to +X
LAYOUT_SEED = 7
GRID = (9, 4)
AREA = (760.0, 330.0)       # half-size of the rectangle of patrol centres
JITTER = 35.0
TEST_RECT = (1100.0, 680.0)  # half-size of the painted test-floor border (outer edge): circle radius 300 + area + margin
PANEL_LUMENS = 300.0
PANELS = [(-HX + (b + 0.5) * BAY, y) for b in (1, 4, 5, 8) for y in (-160.0, 160.0)]
LAMPS = [  # x, y, z, lumens, kelvin, attenuation radius: warm lamps over the benches (each gets a hanging shade)
    (-800.0, 760.0, 388.0, 400.0, 2900.0, 900.0),
    (-300.0, 760.0, 388.0, 400.0, 2900.0, 900.0),
    (200.0, 760.0, 388.0, 400.0, 2900.0, 900.0),
    (-345.0, 838.0, 142.0, 40.0, 3200.0, 300.0),     # the desk lamp on the test bench (no shade: the lamp is a prop)
]
BENCH_Y = HY - 34.0
PROPS = {}


def set_props():
    """Everything placed by hand: (asset id, bounds centre (x, y), lowest point z, yaw[, scale, pitch, roll]).
    The three benches stand against the north wall; table A holds wood tools, B the test gear, C the drill press."""
    t = top_of("WoodenTable_03")
    y = BENCH_Y
    PROPS.update({
        "Benches": [
            ("WoodenTable_03", (-800, y), 0, 0.0), ("WoodenTable_03", (-300, y), 0, 0.0), ("WoodenTable_03", (200, y), 0, 0.0),
            ("wooden_stool_01", (-560, y - 110), 0, 20.0), ("plastic_monobloc_chair_01", (-40, y - 115), 0, 200.0),
        ],
        "BenchA": [
            ("bench_vice_01", (-845, y - 14), t, 90.0), ("handsaw_wood", (-785, y + 16), t, 90.0, 1.0, 90.0, 0.0),
            ("hand_plane_no4", (-795, y - 13), t, 8.0), ("wooden_hammer_01", (-750, y - 8), t, 60.0, 1.0, 0.0, 90.0),
            ("measuring_tape_01", (-752, y + 14), t, 70.0),
        ],
        "BenchB": [
            ("desk_lamp_arm_01", (-350, y + 16), t, 230.0), ("retro_multimeter", (-342, y - 14), t, 200.0),
            ("circuit_board", (-284, y + 4), t, 10.0), ("vintage_microscope", (-246, y - 12), t, 215.0),
        ],
        "BenchC": [
            ("drill_press_01", (170, y + 6), t, 270.0), ("Drill_01", (232, y - 14), t, 120.0),
            ("ratchet_wrench", (245, y + 14), t, 40.0, 1.0, 0.0, 90.0), ("small_oil_can_01", (152, y - 18), t, 120.0),
            ("lubricant_spray", (255, y + 2), t, 0.0),
        ],
        "Floor": [
            ("tool_cart", (980, HY - 60), 0, 180.0), ("Television_01", (990, HY - 55), top_of("tool_cart"), 200.0),
            ("metal_tool_chest", (1290, HY - 40), 0, 180.0),
            ("steel_frame_shelves_01", (-HX + 28, -430), 0, 90.0, 0.1), ("steel_frame_shelves_02", (-HX + 28, -760), 0, 90.0),
            ("wooden_bookshelf_worn", (-HX + 32, 430), 0, 90.0),
            ("Barrel_02", (-1290, -830), 0, 30.0), ("compost_bags", (1180, -810), 0, 5.0),
            ("cardboard_box_01", (-1180, -845), 0, 12.0), ("CheeseBox_01", (-1100, -860), 0, 70.0),
            ("ladder_sectioned_01", (1360, 520), 0, 90.0), ("power_box_01", (1300, -720), 0, 270.0),
            ("garden_gnome", (1240, 660), 0, 215.0), ("watering_can_metal_01", (1500, -650), -3, 30.0),
            ("tire_pump", (1330, 300), 0, 250.0), ("rusted_spade_01", (-1100, -720), 0, 80.0, 1.0, 90.0, 0.0),
            ("wicker_basket_01", (-1290, 120), 0, 10.0), ("planter_pot_clay", (1530, -80), -3, 0.0),
            ("planter_box_01", (1560, -760), -3, 90.0), ("garden_gloves_01", (-1270, 160), 12, 40.0),
        ],
        # Board heights read off a preview render of the empty shelves (steel: 13/63/114/165 cm, bookshelf: 36/64/93/125/165).
        "Shelves": [
            ("cardboard_box_01", (-1372, -450), 14, 0.0), ("plastic_bottle_gallon", (-1372, -395), 14, 20.0),
            ("can_rusted", (-1372, -470), 64, 0.0), ("can_rusted", (-1364, -452), 64, 40.0),
            ("cleaner_tin_01", (-1375, -430), 64, 0.0), ("spray_paint_bottles", (-1370, -400), 64, 90.0),
            ("multi_cleaner_5_litre", (-1372, -460), 115, 90.0), ("all_purpose_cleaner", (-1372, -420), 115, 80.0),
            ("lubricant_spray", (-1372, -392), 115, 0.0),
            ("CheeseBox_01", (-1372, -455), 166, 90.0), ("CheeseBox_01", (-1372, -455), 172.6, 84.0),
            ("wicker_basket_01", (-1372, -405), 166, 90.0),
            ("plastic_bottle_gallon", (-1372, -775), 14, 0.0), ("multi_cleaner_5_litre", (-1372, -745), 14, 90.0),
            ("can_rusted", (-1372, -775), 64, 0.0), ("cleaner_tin_01", (-1372, -748), 64, 0.0),
            ("spray_paint_bottles", (-1372, -760), 115, 90.0), ("CheeseBox_01", (-1372, -760), 166, 90.0),
            ("wicker_basket_01", (-1365, 400), 166, 90.0), ("can_rusted", (-1365, 470), 166, 0.0),
            ("all_purpose_cleaner", (-1365, 390), 126, 90.0), ("multi_cleaner_5_litre", (-1365, 422), 126, 90.0),
            ("plastic_bottle_gallon", (-1365, 465), 126, 0.0),
            ("cleaner_tin_01", (-1365, 385), 94, 0.0), ("cleaner_tin_01", (-1365, 402), 94, 30.0),
            ("spray_paint_bottles", (-1365, 450), 94, 90.0),
            ("CheeseBox_01", (-1365, 400), 65, 90.0), ("can_rusted", (-1365, 470), 65, 0.0),
            ("can_rusted", (-1365, 380), 37, 0.0), ("lubricant_spray", (-1365, 480), 37, 0.0),
        ],
        "Walls": [
            ("dartboard", (-HX + 3, -20), 150, 270.0), ("wall_clock", (-50, HY - 3), 330, 180.0),
            ("garden_hose_wall_mounted_01", (HX - 14, 240), 80, 270.0),
        ],
        "Lamps": [("hanging_industrial_lamp", (x, yy), ROOF - top_of("hanging_industrial_lamp"), 0.0)
                  for x, yy, z, lumens, *_ in LAMPS if z > 300.0],
    })


def enable_nanite_on_imported_materials():
    """Interchange's glTF material instances don't carry the Nanite usage flag; without it a cooked or -game run draws the
    default material on every Nanite mesh ("missing usage flag Nanite"). An instance-level usage override fixes that."""
    for path in assets.list_assets(ART, recursive=True, include_folder=False):
        mi = unreal.load_asset(path)
        if isinstance(mi, unreal.MaterialInstanceConstant) and not MEL.has_material_usage(mi, unreal.MaterialUsage.MATUSAGE_NANITE):
            MEL.set_material_usage_override(mi, unreal.MaterialUsage.MATUSAGE_NANITE, True, True)
            assets.save_loaded_asset(mi)


def main():
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
    enable_nanite_on_imported_materials()
    set_props()
    paint = ((TEST_RECT[0], TEST_RECT[1]), 12.0, 10.0, 4.0, (0.78, 0.55, 0.04))
    mats = {
        "sky": make_sky(),
        "floor": make_surface("M_SC_Floor", "concrete_floor_worn_001", "xy", 300.0, (0.7, 0.68, 0.64), (0.45, 0.95), paint=paint),
        "yard": make_surface("M_SC_Yard", "brown_mud_dry", "xy", 260.0, (1.0, 1.0, 1.0), (0.7, 1.0)),
        "concrete_xz": make_surface("M_SC_Concrete_XZ", "concrete_wall_004", "xz", 250.0, (0.95, 0.95, 0.95), (0.6, 1.0)),
        "concrete_yz": make_surface("M_SC_Concrete_YZ", "concrete_wall_004", "yz", 250.0, (0.95, 0.95, 0.95), (0.6, 1.0)),
        "planks_xz": make_surface("M_SC_Planks_XZ", "brown_planks_05", "xz", 200.0, (0.9, 0.88, 0.85), (0.55, 0.95)),
        "planks_yz": make_surface("M_SC_Planks_YZ", "brown_planks_05", "yz", 200.0, (0.9, 0.88, 0.85), (0.55, 0.95)),
        "roof": make_surface("M_SC_Roof", "corrugated_iron_02", "xy", 270.0, (0.75, 0.75, 0.75), (0.35, 0.8)),
        "beam": make_surface("M_SC_Beam", "fine_grained_wood", "yz", 120.0, (0.85, 0.75, 0.62), (0.5, 0.85)),
        "frame": make_plain("M_SC_Frame", (0.05, 0.05, 0.045), 0.6),
        "steel": make_plain("M_SC_Steel", (0.18, 0.18, 0.18), 0.45, 1.0),
        "shutter": make_plain("M_SC_Shutter", (0.32, 0.34, 0.33), 0.5, 1.0),
    }
    build_map(mats)


main()
