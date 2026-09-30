"""
Procedurally build the 7 glowing sound-toy objects and export them as
Draco-compressed .glb files into public/models/.

Usage (from the repo root):

    pip install bpy          # Blender as a Python module
    python blender/build_assets.py

or, with a full Blender install:

    blender --background --python blender/build_assets.py

Every run wipes the scene and regenerates all assets, so tweak the OBJECTS
table below (colors, shapes, detail levels) and rerun.  A manifest.json is
written next to the models so the web app picks up names and colors.
"""

import json
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "public", "models")
SIZE_BUDGET = 3 * 1024 * 1024  # bytes, for all .glb files together


# ---------------------------------------------------------------------------
# Scene helpers
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, color, strength):
    """Soft glowing material: tinted base color + emission of the same hue."""
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:  # older Blender versions need nodes enabled
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    rgba = (*color, 1.0)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Emission Color"].default_value = rgba
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def finish(obj, mat, bevel=0.0, subdiv=0, smooth=True):
    """Apply soft-edge modifiers, shading and material, then bake to mesh."""
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        mod.limit_method = "ANGLE"
    if subdiv > 0:
        mod = obj.modifiers.new("Subdiv", "SUBSURF")
        mod.levels = subdiv
        mod.render_levels = subdiv
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if smooth:
        bpy.ops.object.shade_smooth()
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    obj.select_set(False)
    return obj


def normalize_size(obj, target=1.0):
    """Scale so the largest dimension equals `target`, centered on origin."""
    bpy.context.view_layer.update()
    dims = obj.dimensions
    s = target / max(dims.x, dims.y, dims.z)
    obj.scale = (s, s, s)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    obj.location = (0, 0, 0)
    obj.select_set(False)


def displace(obj, amount, scale, seed):
    """Organic wobble using Blender's noise, for blob-like shapes."""
    offset = Vector((seed * 1.7, seed * 3.1, seed * 5.3))
    for v in obj.data.vertices:
        n = noise.noise(v.co * scale + offset)
        v.co += v.normal * n * amount


# ---------------------------------------------------------------------------
# Shape builders — each returns an object sized ~1 unit
# ---------------------------------------------------------------------------

def build_crystal(mat):
    # Elongated hexagonal bipyramid with softly bevelled edges.
    bm = bmesh.new()
    ring = [bm.verts.new((math.cos(i * math.pi / 3) * 0.5,
                          math.sin(i * math.pi / 3) * 0.5, 0.0)) for i in range(6)]
    top = bm.verts.new((0, 0, 0.9))
    bottom = bm.verts.new((0, 0, -0.6))
    for i in range(6):
        a, b = ring[i], ring[(i + 1) % 6]
        bm.faces.new((a, b, top))
        bm.faces.new((b, a, bottom))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("crystal")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("crystal", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    finish(obj, mat, bevel=0.04, smooth=False)
    # Crisp facets, but let the bevels shade smoothly.
    obj.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    obj.select_set(False)
    return obj


def build_orb(mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.5)
    return finish(bpy.context.active_object, mat)


def build_torus(mat):
    bpy.ops.mesh.primitive_torus_add(major_segments=40, minor_segments=14,
                                     major_radius=0.36, minor_radius=0.15,
                                     rotation=(math.radians(80), 0, 0))  # face the camera
    return finish(bpy.context.active_object, mat)


def build_jelly(mat):
    # Squashed, wobbly icosphere — a jelly blob.
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.5)
    obj = bpy.context.active_object
    obj.scale = (1.0, 1.0, 0.78)
    bpy.ops.object.transform_apply(scale=True)
    displace(obj, amount=0.11, scale=2.2, seed=3)
    return finish(obj, mat, subdiv=1)


def build_pebble(mat):
    # Rounded cube: a soft, pillowy pebble.
    bpy.ops.mesh.primitive_cube_add(size=0.8)
    obj = bpy.context.active_object
    obj.scale = (1.0, 0.8, 0.65)
    bpy.ops.object.transform_apply(scale=True)
    return finish(obj, mat, bevel=0.18, subdiv=1)


def build_capsule(mat):
    # Pill: cylinder with hemispherical caps via a stretched UV sphere.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=0.25)
    obj = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for v in bm.verts:
        v.co.z += 0.25 if v.co.z > 0.001 else (-0.25 if v.co.z < -0.001 else 0)
    bm.to_mesh(obj.data)
    bm.free()
    obj.rotation_euler = (0, math.radians(90), 0)
    return finish(obj, mat)


def build_star(mat):
    # Chubby five-point star, extruded and rounded — soft, not spiky.
    points, r_out, r_in = 5, 0.5, 0.26
    bm = bmesh.new()
    ring = []
    for i in range(points * 2):
        a = math.pi / 2 + i * math.pi / points
        r = r_out if i % 2 == 0 else r_in
        ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, 0)))
    face = bm.faces.new(ring)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    top_verts = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top_verts, vec=(0, 0, 0.22))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("star")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("star", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.rotation_euler = (math.radians(90), 0, 0)  # stand it up, facing the camera
    return finish(obj, mat, bevel=0.07, subdiv=1)


# name, builder, color (linear RGB), emission strength
OBJECTS = [
    ("crystal", build_crystal, (0.35, 0.85, 1.00), 2.0),
    ("orb",     build_orb,     (1.00, 0.45, 0.75), 1.8),
    ("torus",   build_torus,   (1.00, 0.72, 0.20), 1.8),
    ("jelly",   build_jelly,   (0.45, 1.00, 0.55), 1.8),
    ("pebble",  build_pebble,  (0.62, 0.45, 1.00), 1.8),
    ("capsule", build_capsule, (1.00, 0.40, 0.30), 1.8),
    ("star",    build_star,    (1.00, 0.95, 0.45), 2.0),
]


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_glb(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_normals=True,
        export_materials="EXPORT",
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=7,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
    )


def triangle_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def to_srgb_hex(rgb):
    def c(x):
        x = max(0.0, min(1.0, x))
        s = 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
        return round(s * 255)
    return "#{:02x}{:02x}{:02x}".format(*(c(x) for x in rgb))


def main():
    random.seed(7)
    os.makedirs(OUT_DIR, exist_ok=True)
    for f in os.listdir(OUT_DIR):
        if f.endswith(".glb"):
            os.remove(os.path.join(OUT_DIR, f))

    manifest = []
    total = 0
    for name, builder, color, strength in OBJECTS:
        reset_scene()
        mat = make_material(f"{name}_glow", color, strength)
        obj = builder(mat)
        obj.name = name
        obj.data.name = name
        normalize_size(obj, 1.0)
        tris = triangle_count(obj)
        path = os.path.join(OUT_DIR, f"{name}.glb")
        export_glb(obj, path)
        size = os.path.getsize(path)
        total += size
        manifest.append({"name": name, "file": f"models/{name}.glb",
                         "color": to_srgb_hex(color), "triangles": tris})
        print(f"[assets] {name:8s} {tris:5d} tris  {size / 1024:7.1f} KB")

    with open(os.path.join(OUT_DIR, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=2)

    print(f"[assets] total {total / 1024:.1f} KB for {len(manifest)} models -> {OUT_DIR}")
    if total > SIZE_BUDGET:
        print(f"[assets] ERROR: over the {SIZE_BUDGET // 1024} KB budget", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
