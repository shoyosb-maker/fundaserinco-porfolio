"""Render isométrico de la sede integral para la página del modelo HMI.

Uso:
    blender -b -P tools/blender/build_hmi_campus.py -- --render

Produce, con el mismo lenguaje visual del tablero CCTV de Altipal Girardota
(caras oscuras, aristas emisivas y bloom):
    tools/blender/out/campus-iso.png       vista general de la sede
    tools/blender/out/campus-detalle.png   acercamiento a la bodega y el módulo técnico

Los PNG se publican comprimidos a WebP/JPG en assets/hmi/.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "--render" in ARGS

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "tools", "blender", "out")

CYAN = (0.133, 0.902, 1.0, 1.0)
CYAN_SOFT = (0.62, 0.97, 1.0, 1.0)
GREEN = (0.341, 0.949, 0.757, 1.0)
YELLOW = (1.0, 0.788, 0.235, 1.0)
MAGENTA = (1.0, 0.239, 0.604, 1.0)

MAT_BODY = None
MAT_BODY_LIGHT = None
MAT_GROUND = None


# ------------------------------------------------------------------ materiales
def emission(name, color, strength=2.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    try:
        mat.blend_method = "BLEND"
    except Exception:
        pass
    return mat


def surface(name, color, rough=0.4, metal=0.25):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def link(obj):
    bpy.context.collection.objects.link(obj)
    return obj


# ------------------------------------------------------------------ geometría
def box(name, center, size, mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (size[0], size[1], size[2])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj


def cylinder(name, center, radius, depth, mat=None, verts=48):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=center, vertices=verts)
    obj = bpy.context.object
    obj.name = name
    if mat:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return obj


def plane(name, center, size, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (size[0], size[1], 1.0)
    obj.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def wire(obj, thickness, mat):
    """Copia en alambre emisivo: dibuja las aristas del volumen."""
    dup = obj.copy()
    dup.data = obj.data.copy()
    dup.name = obj.name + "_wire"
    link(dup)
    dup.data.materials.clear()
    dup.data.materials.append(mat)
    mod = dup.modifiers.new("Wire", "WIREFRAME")
    mod.thickness = thickness
    mod.use_replace = True
    mod.use_even_offset = False
    mod.use_relative_offset = False
    mod.use_boundary = True
    return dup


def edge_loop(name, points, bevel, mat, closed=True):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = bevel
    curve.bevel_resolution = 2
    spline = curve.splines.new("POLY")
    pts = list(points) + ([points[0]] if closed else [])
    spline.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        spline.points[i].co = (p[0], p[1], p[2], 1.0)
    obj = link(bpy.data.objects.new(name, curve))
    curve.materials.append(mat)
    return obj


def strip(name, x0, x1, y0, y1, z, mat):
    return plane(name, ((x0 + x1) / 2, (y0 + y1) / 2, z), (abs(x1 - x0), abs(y1 - y0)), mat)


def face_x(name, y, x0, x1, z0, z1, mat):
    """Panel vertical sobre un plano Y constante (mira hacia -Y)."""
    return plane(name, ((x0 + x1) / 2, y, (z0 + z1) / 2), (abs(x1 - x0), abs(z1 - z0)), mat,
                 rot=(math.radians(90), 0, 0))


def face_y(name, x, y0, y1, z0, z1, mat):
    """Panel vertical sobre un plano X constante (mira hacia +X)."""
    return plane(name, (x, (y0 + y1) / 2, (z0 + z1) / 2), (abs(y1 - y0), abs(z1 - z0)), mat,
                 rot=(math.radians(90), 0, math.radians(90)))


def glass_emission(name, color, strength=1.0, alpha=0.18):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = strength
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        if hasattr(mat, attr):
            try:
                setattr(mat, attr, val)
            except Exception:
                pass
    return mat



def grid(name, half, step, z, mat):
    verts, edges = [], []
    nx = int(half[0] / step)
    ny = int(half[1] / step)
    for i in range(nx + 1):
        x = -half[0] + i * (2 * half[0] / nx)
        base = len(verts)
        verts.extend([(x, -half[1], 0), (x, half[1], 0)])
        edges.append((base, base + 1))
    for j in range(ny + 1):
        y = -half[1] + j * (2 * half[1] / ny)
        base = len(verts)
        verts.extend([(-half[0], y, 0), (half[0], y, 0)])
        edges.append((base, base + 1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, edges, [])
    mesh.update()
    obj = link(bpy.data.objects.new(name, mesh))
    obj.location = (0, 0, z)
    mesh.materials.append(mat)
    return obj


# ------------------------------------------------------------------ piezas
def building(name, x, y, w, d, h, wire_mat, roof_strips=4, glass_side="x"):
    body = box(name, (x, y, h / 2), (w, d, h), MAT_BODY)
    wire(body, 0.075, wire_mat)
    edge_loop(name + "_cornisa",
              [(x - w / 2, y - d / 2, h), (x + w / 2, y - d / 2, h),
               (x + w / 2, y + d / 2, h), (x - w / 2, y + d / 2, h)],
              0.06, wire_mat)
    if roof_strips:
        span = w * 0.72
        for i in range(roof_strips):
            cx = x - span / 2 + span * (i + 0.5) / roof_strips
            strip(name + "_luc%02d" % i, cx - 0.22, cx + 0.22, y - d * 0.34, y + d * 0.34, h + 0.03, wire_mat)
    if glass_side == "x":
        strip(name + "_vent", x - w * 0.42, x + w * 0.42, y - d / 2 - 0.03, y - d / 2 - 0.01, h * 0.62, wire_mat)
    else:
        strip(name + "_vent", x + w / 2 + 0.01, x + w / 2 + 0.03, y - d * 0.42, y + d * 0.42, h * 0.62, wire_mat)
    return body


def tank(name, x, y, r, h, wire_mat):
    body = cylinder(name, (x, y, h / 2 + 1.1), r, h, MAT_BODY_LIGHT)
    wire(body, 0.06, wire_mat)
    for dx, dy in ((-r * 0.7, -r * 0.7), (r * 0.7, -r * 0.7), (-r * 0.7, r * 0.7), (r * 0.7, r * 0.7)):
        leg = cylinder(name + "_pata", (x + dx, y + dy, 0.55), 0.12, 1.1, MAT_BODY_LIGHT, 12)
        wire(leg, 0.02, wire_mat)
    edge_loop(name + "_aro",
              [(x + r * math.cos(a), y + r * math.sin(a), h + 1.1)
               for a in [i * math.pi / 16 for i in range(32)]],
              0.05, wire_mat)
    return body


def solar_array(name, x, y, cols, rows, wire_mat):
    for i in range(cols):
        for j in range(rows):
            px = x + i * 2.6
            py = y + j * 2.0
            panel = plane(name + "_p", (px, py, 1.55), (2.2, 1.4), MAT_BODY_LIGHT,
                          rot=(0, math.radians(-18), 0))
            wire(panel, 0.02, wire_mat)
            cylinder(name + "_poste", (px, py, 0.75), 0.06, 1.5, MAT_BODY_LIGHT, 8)


def pylon(name, x, y, wire_mat):
    body = box(name, (x, y, 1.6), (1.1, 1.1, 3.2), MAT_BODY_LIGHT)
    wire(body, 0.03, wire_mat)
    for k, z in enumerate((1.0, 1.6, 2.2)):
        strip(name + "_aleta%d" % k, x - 0.75, x + 0.75, y - 0.06, y + 0.06, z, wire_mat)


def clock_post(name, x, y, wire_mat, mat_marker):
    cylinder(name + "_poste", (x, y, 1.4), 0.08, 2.8, MAT_BODY_LIGHT, 12)
    cam = cylinder(name + "_cam", (x, y + 0.22, 2.9), 0.16, 0.42, MAT_BODY_LIGHT, 16)
    cam.rotation_euler = (math.radians(70), 0, 0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.13, location=(x, y, 3.15), segments=16, ring_count=8)
    dot = bpy.context.object
    dot.name = name + "_led"
    dot.data.materials.append(mat_marker)


def car(name, x, y, wire_mat):
    body = box(name, (x, y, 0.42), (1.9, 0.95, 0.62), MAT_BODY_LIGHT)
    wire(body, 0.03, wire_mat)
    cab = box(name + "_cab", (x, y - 0.02, 0.86), (1.0, 0.86, 0.34), MAT_BODY_LIGHT)
    wire(cab, 0.03, wire_mat)


def marker(name, x, y, z, color, radius=0.34, height=5.2):
    mat = emission(name + "_mat", color, 9.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=(x, y, z), segments=32, ring_count=16)
    dot = bpy.context.object
    dot.name = name
    dot.data.materials.append(mat)

    for scale, tube in ((2.6, 0.10), (4.4, 0.05)):
        bpy.ops.mesh.primitive_torus_add(location=(x, y, z - radius * 0.4),
                                         major_radius=radius * scale, minor_radius=radius * tube,
                                         major_segments=64, minor_segments=8)
        ring = bpy.context.object
        ring.name = name + "_aro"
        ring.data.materials.append(mat)

    cylinder(name + "_haz", (x, y, z + height / 2), radius * 0.06, height, mat, 8)

    bpy.ops.object.light_add(type="POINT", location=(x, y, z + 0.6))
    lamp = bpy.context.object
    lamp.data.energy = 120
    lamp.data.color = color[:3]
    lamp.data.shadow_soft_size = 1.4
    return dot


def cone_down(name, x, y, z, radius, depth, mat):
    bpy.ops.mesh.primitive_cone_add(radius1=radius, radius2=radius * 0.12, depth=depth,
                                    location=(x, y, z), vertices=32)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


# ------------------------------------------------------------------ render
def glow_nodes():
    scene = bpy.context.scene
    if hasattr(scene, "use_nodes"):
        try:
            scene.use_nodes = True
        except Exception:
            pass
    nt = bpy.data.node_groups.new("Compositing_HMI", "CompositorNodeTree")
    if hasattr(scene, "compositing_node_group"):
        scene.compositing_node_group = nt
    nt.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    out = nt.nodes.new("NodeGroupOutput")

    if "Type" in glare.inputs:
        glare.inputs["Type"].default_value = "Bloom"
    for sock, val in (("Quality", "High"), ("Threshold", 0.85),
                      ("Strength", 0.9), ("Size", 0.6), ("Smoothness", 0.25)):
        if sock in glare.inputs:
            try:
                glare.inputs[sock].default_value = val
            except Exception:
                pass

    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], out.inputs[0])


def setup_render():
    scene = bpy.context.scene
    engines = {e.identifier for e in
               bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    for cand in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        if cand in engines:
            scene.render.engine = cand
            break
    scene.render.resolution_x = 2400
    scene.render.resolution_y = 1500
    scene.render.film_transparent = False
    if hasattr(scene, "eevee"):
        for attr, val in (("taa_render_samples", 64),):
            if hasattr(scene.eevee, attr):
                try:
                    setattr(scene.eevee, attr, val)
                except Exception:
                    pass
    vs = scene.view_settings
    for vt in ("Standard", "Filmic"):
        try:
            vs.view_transform = vt
            break
        except Exception:
            pass

    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.004, 0.012, 0.028, 1)
        bg.inputs["Strength"].default_value = 1.0


def ortho_camera(name, target, ortho, phi, theta):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = ortho
    data.clip_start = 1.0
    data.clip_end = 4000
    cam = link(bpy.data.objects.new(name, data))
    dist = 200.0
    cam.location = (
        target[0] + dist * math.sin(phi) * math.sin(theta),
        target[1] - dist * math.cos(phi),
        target[2] + dist * math.sin(phi) * math.cos(theta),
    )
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def main():
    global MAT_BODY, MAT_BODY_LIGHT, MAT_GROUND

    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_render()
    glow_nodes()

    MAT_BODY = surface("HMI_Body", (0.045, 0.075, 0.115, 1), rough=0.42, metal=0.35)
    MAT_BODY_LIGHT = surface("HMI_BodyLight", (0.10, 0.16, 0.24, 1), rough=0.35, metal=0.45)
    MAT_GROUND = surface("HMI_Ground", (0.012, 0.028, 0.052, 1), rough=0.6, metal=0.1)

    wire_main = emission("HMI_Wire", CYAN, 2.4)
    wire_soft = emission("HMI_WireSoft", CYAN_SOFT, 1.7)
    wire_grid = emission("HMI_Grid", (0.05, 0.28, 0.38, 1), 0.9)
    wire_road = emission("HMI_Road", (0.10, 0.30, 0.40, 1), 1.2)
    win_mat = emission("HMI_Win", (0.55, 0.90, 1.0, 1), 0.75)

    # ---------------- terreno
    pad = box("Terreno", (0, 0, -0.35), (74, 50, 0.7), MAT_GROUND)
    wire(pad, 0.05, emission("HMI_WirePad", (0.06, 0.30, 0.40, 1), 1.4))
    grid("Rejilla", (34, 23), 2.0, 0.06, emission("HMI_Grid", (0.06, 0.30, 0.40, 1), 1.5))
    grid("Rejilla10", (34, 23), 10.0, 0.07, emission("HMI_Grid10", (0.12, 0.50, 0.62, 1), 2.2))

    # ---------------- vías
    asphalt = surface("HMI_Asphalt", (0.025, 0.05, 0.08, 1), 0.65, 0.1)
    strip("Via_A", -33, 33, -11.2, -6.4, 0.09, asphalt)
    strip("Via_B", 12.4, 17.2, -20, 22, 0.09, asphalt.copy() if False else asphalt)
    line = emission("HMI_RoadLine", (0.07, 0.24, 0.32, 1), 0.7)
    strip("Borde_A1", -33, 33, -11.2, -11.0, 0.11, line)
    strip("Borde_A2", -33, 33, -6.6, -6.4, 0.11, line)
    strip("Borde_B1", 12.4, 12.6, -20, 22, 0.11, line)
    strip("Borde_B2", 17.0, 17.2, -20, 22, 0.11, line)
    dash = emission("HMI_Dash", (0.28, 0.62, 0.72, 1), 1.1)
    for i in range(-11, 11):
        strip("Linea_A%02d" % (i + 11), i * 3, i * 3 + 1.6, -8.88, -8.72, 0.11, dash)
    for j in range(-6, 7):
        strip("Linea_B%02d" % (j + 6), 14.72, 14.88, j * 3, j * 3 + 1.6, 0.11, dash)

    # ---------------- bodega principal
    building("Bodega", -13.5, 8.5, 26, 14, 7.2, wire_soft, roof_strips=6)
    for i, cx in enumerate((-23.0, -13.5, -4.0)):
        face_x("Porton%d" % i, 1.48, cx - 2.4, cx + 2.4, 0.06, 3.2, win_mat)
        edge_loop("Porton_marco%d" % i,
                  [(cx - 2.5, 1.46, 0.06), (cx + 2.5, 1.46, 0.06),
                   (cx + 2.5, 1.46, 3.3), (cx - 2.5, 1.46, 3.3)], 0.045, wire_main)
    for i, (hx, hy) in enumerate(((-22.0, 11.0), (-14.0, 12.5), (-5.0, 11.5))):
        hv = box("HVAC%d" % i, (hx, hy, 7.9), (3.2, 2.4, 1.4), MAT_BODY_LIGHT)
        wire(hv, 0.03, wire_soft)
        fan = cylinder("Fan%d" % i, (hx, hy, 8.65), 0.85, 0.12, MAT_BODY_LIGHT, 24)
        wire(fan, 0.02, wire_main)
    for i, cy in enumerate((-4.0, -7.6)):
        cont = box("Contenedor%d" % i, (24.6, cy, 1.35), (6.0, 2.6, 2.7), MAT_BODY_LIGHT)
        wire(cont, 0.04, wire_soft)

    # ---------------- edificio administrativo
    building("Admin", 24.5, 10.5, 12, 10, 9.4, wire_main, roof_strips=3, glass_side="y")
    for k in range(1, 4):
        edge_loop("Admin_nivel%d" % k,
                  [(18.5, 5.5, k * 2.35), (30.5, 5.5, k * 2.35),
                   (30.5, 15.5, k * 2.35), (18.5, 15.5, k * 2.35)], 0.04, wire_soft)
    for k in range(4):
        z0 = 1.1 + k * 2.1
        face_x("Admin_vent%d" % k, 5.48, 19.4, 29.6, z0, z0 + 1.1, win_mat)
        face_y("Admin_vent_lat%d" % k, 30.52, 6.4, 14.6, z0, z0 + 1.1, win_mat)
    mast = cylinder("Admin_mastil", (24.5, 10.5, 12.4), 0.10, 6.0, MAT_BODY_LIGHT, 10)
    wire(mast, 0.02, wire_main)
    cone_down("Admin_antena", 24.5, 10.5, 15.6, 0.55, 1.6, wire_main)

    # ---------------- módulo técnico (data room)
    building("DataModule", 6.5, 3.5, 7, 6, 4.4, wire_main, roof_strips=2)
    for i in range(3):
        face_x("Rack%d" % i, 0.46, 4.1 + i * 2.0, 5.3 + i * 2.0, 0.1, 2.6, win_mat)
    for i in range(2):
        hv = box("HVAC_data%d" % i, (5.0 + i * 2.6, 4.6, 4.9), (1.6, 1.6, 1.0), MAT_BODY_LIGHT)
        wire(hv, 0.02, wire_soft)

    # ---------------- energía
    pylon("Subestacion", -28.5, -16.5, wire_main)
    for i, y in enumerate((-20.2, -16.5, -12.8)):
        tr = box("Transformador%d" % i, (-24.2, y, 1.0), (2.6, 1.9, 2.0), MAT_BODY_LIGHT)
        wire(tr, 0.04, wire_soft)
    for i, y in enumerate((-20.2, -16.5, -12.8)):
        edge_loop("Cable%d" % i, [(-28.5, -16.5, 3.2), (-24.2, y, 2.2)], 0.035, wire_main, closed=False)
    solar_array("Solar", -8.5, -19.5, 5, 2, wire_soft)

    # ---------------- agua y patio
    tank("Tanque", 2.0, 14.5, 2.6, 4.2, wire_main)
    pipe = cylinder("Tuberia", (-5.8, 14.5, 1.4), 0.16, 15.6, MAT_BODY_LIGHT, 12)
    pipe.rotation_euler = (0, math.radians(90), 0)
    wire(pipe, 0.02, wire_main)
    for i in range(3):
        sop = box("Soporte%d" % i, (-11.0 + i * 5.0, 14.5, 0.7), (0.22, 0.22, 1.4), MAT_BODY_LIGHT)
        wire(sop, 0.015, wire_soft)
    for i in range(4):
        strip("Patio%d" % i, -26 + i * 13, -22 + i * 13, -3.4, -2.0, 0.06, wire_grid)

    # ---------------- acceso vehicular
    garage = box("Caseta", (-20.0, -8.9, 1.3), (2.2, 3.4, 2.6), MAT_BODY_LIGHT)
    wire(garage, 0.04, wire_main)
    for k, (bx, by) in enumerate(((-17.6, -7.6), (-17.6, -10.1))):
        bar = box("Barrera%d" % k, (bx, by, 1.1), (2.4, 0.14, 0.14), MAT_BODY_LIGHT)
        bar.rotation_euler = (0, 0, math.radians(28 if k else 152))
        wire(bar, 0.02, wire_main)

    # ---------------- parqueadero
    for i in range(5):
        car("Carro%d" % i, 20.5 + (i % 2) * 2.6, -19.5 + (i // 2) * 3.2, wire_soft)

    # ---------------- cerramiento perimetral
    fence = emission("HMI_Fence", (0.07, 0.26, 0.34, 1), 1.0)
    for i in range(0, 68, 2):
        x = -33.5 + i
        for y in (-23.4, 23.4):
            cylinder("Poste%d_%d" % (i, int(y)), (x, y, 0.65), 0.05, 1.3, MAT_BODY_LIGHT, 6)
    edge_loop("Cerco_top", [(-33.5, -23.4, 1.3), (33.5, -23.4, 1.3)], 0.02, fence, closed=False)
    edge_loop("Cerco_bot", [(-33.5, 23.4, 1.3), (33.5, 23.4, 1.3)], 0.02, fence, closed=False)

    # ---------------- cámaras
    for i, (x, y) in enumerate(((-27.5, 1.0), (0.0, 1.0), (18.0, 4.5), (30.5, -0.5), (14.8, -19.0))):
        clock_post("Cam%d" % i, x, y, wire_main, emission("CamLed%d" % i, CYAN_SOFT, 6.0))

    # ---------------- marcadores de sistema
    marker("Mk_Energia", -24.2, -16.5, 4.4, YELLOW, 0.32, 4.6)
    marker("Mk_Acceso", -18.6, -8.9, 4.2, GREEN, 0.30, 4.4)
    marker("Mk_CCTV", 18.4, 3.0, 6.6, CYAN, 0.34, 4.4)
    marker("Mk_Data", 6.5, 3.5, 7.4, CYAN_SOFT, 0.30, 4.2)
    marker("Mk_Alerta", -6.0, 6.4, 9.0, MAGENTA, 0.40, 6.4)
    beam = cylinder("Alerta_haz", (-6.0, 6.4, 11.8), 2.2, 12.0,
                    glass_emission("HMI_AlertBeam", MAGENTA, 0.8, 0.07), 40)
    wire(beam, 0.01, emission("HMI_AlertBeamEdge", MAGENTA, 0.8))


    # ---------------- luces
    bpy.ops.object.light_add(type="AREA", location=(-38, -46, 58))
    key = bpy.context.object
    key.data.energy = 78000
    key.data.size = 60
    key.data.color = (0.88, 0.94, 1.0)

    bpy.ops.object.light_add(type="AREA", location=(46, 30, 40))
    fill = bpy.context.object
    fill.data.energy = 22000
    fill.data.size = 70
    fill.data.color = (0.40, 0.68, 1.0)

    bpy.ops.object.light_add(type="AREA", location=(0, 40, 12))
    rim = bpy.context.object
    rim.data.energy = 9000
    rim.data.size = 80
    rim.data.color = (0.30, 0.85, 1.0)

    bpy.ops.object.light_add(type="POINT", location=(-14.0, -2.0, 4.0))
    warm = bpy.context.object
    warm.data.energy = 2600
    warm.data.color = (1.0, 0.72, 0.42)
    warm.data.shadow_soft_size = 3.0

    cams = {
        "iso": ortho_camera("Cam_Iso", (0.0, -1.0, 3.0), 82.0, math.radians(56), math.radians(40)),
        "detalle": ortho_camera("Cam_Detalle", (4.0, 6.0, 3.0), 52.0, math.radians(62), math.radians(28)),
    }
    bpy.context.scene.camera = cams["iso"]

    os.makedirs(OUT, exist_ok=True)
    blend = os.path.join(OUT, "campus_iso.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    print("[ok]", blend)

    if DO_RENDER:
        for key_name, fname in (("iso", "campus-iso.png"), ("detalle", "campus-detalle.png")):
            bpy.context.scene.camera = cams[key_name]
            bpy.context.scene.render.filepath = os.path.join(OUT, fname)
            bpy.ops.render.render(write_still=True)
            print("[ok]", bpy.context.scene.render.filepath)


main()
