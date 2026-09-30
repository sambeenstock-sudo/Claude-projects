"""
Procedurally builds the cozy "hidden objects" room, bakes its lighting and
exports it for the web game.

Run with the pip `bpy` module (or inside Blender):

    python3 blender/build_room.py                 # build + bake + export + preview
    python3 blender/build_room.py --preview-only  # build + preview render only
    python3 blender/build_room.py --samples 16    # faster, noisier bake

    blender -b -P blender/build_room.py -- --preview-only

Everything is regenerated from scratch on every run.

Coordinates (Blender, Z up): the room interior spans X [-2, 2] (4 m wide),
Y [-2.5, 2.5] (5 m long), Z [0, 2.6]. The window is on the north (+Y) wall.
"""

import argparse
import json
import math
import os
import random
import sys
import time

import bpy  # must come first: the pip bpy module provides bmesh/mathutils
import bmesh
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "public")
PREVIEW_DIR = os.path.join(ROOT, "blender", "previews")
WORK_DIR = os.path.join(ROOT, "blender", ".work")

ROOM_X = 2.0   # half width
ROOM_Y = 2.5   # half length
ROOM_H = 2.6
EYE_H = 1.6

# Window hole in the north wall
WIN_X0, WIN_X1 = -0.3, 1.1
WIN_Z0, WIN_Z1 = 0.9, 2.1

SPAWN = (0.7, -1.9)          # Blender XY
SPAWN_YAW_DEG = 20           # degrees left of "north" (+Y)

HIDDEN_LABELS = {
    "hidden_key": ("Key", "🔑"),
    "hidden_coin": ("Coin", "🪙"),
    "hidden_duck": ("Rubber duck", "🦆"),
    "hidden_watch": ("Pocket watch", "⏱️"),
    "hidden_car": ("Toy car", "🚗"),
    "hidden_gem": ("Gem", "💎"),
    "hidden_cat": ("Cat figurine", "🐈"),
    "hidden_crane": ("Paper crane", "🕊️"),
}


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--preview-only", action="store_true",
                   help="build the scene and render preview PNGs, skip bake/export")
    p.add_argument("--no-preview", action="store_true", help="skip preview renders")
    p.add_argument("--samples", type=int, default=64, help="bake samples")
    p.add_argument("--size", type=int, default=2048, help="room atlas size")
    p.add_argument("--hidden-size", type=int, default=512, help="hidden objects atlas size")
    return p.parse_args(argv)


# ---------------------------------------------------------------------------
# Scene / helpers
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        import addon_utils
        addon_utils.enable("cycles", default_set=True)
    except Exception:
        pass
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    return scene


def srgb(hexstr):
    """'#rrggbb' -> linear RGBA tuple."""
    hexstr = hexstr.lstrip("#")
    c = [int(hexstr[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (lin[0], lin[1], lin[2], 1.0)


class Mats:
    """Material factory. All materials are non-metallic because only the
    diffuse part of the lighting is baked."""

    def __init__(self):
        self.cache = {}

    def _new(self, name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Metallic"].default_value = 0.0
        return m, nt, bsdf

    def get(self, name, builder=None, **kw):
        if name in self.cache:
            return self.cache[name]
        m, nt, bsdf = self._new(name)
        rough = kw.get("rough", 0.7)
        bsdf.inputs["Roughness"].default_value = rough
        if builder:
            builder(nt, bsdf)
        elif "color" in kw:
            bsdf.inputs["Base Color"].default_value = srgb(kw["color"])
        if "emit" in kw:
            bsdf.inputs["Emission Color"].default_value = srgb(kw["emit"])
            bsdf.inputs["Emission Strength"].default_value = kw.get("emit_strength", 1.0)
        self.cache[name] = m
        return m


def node(nt, kind, **props):
    n = nt.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def link(nt, a, b):
    nt.links.new(a, b)


def position(nt):
    return node(nt, "ShaderNodeNewGeometry").outputs["Position"]


def ramp(nt, fac, stops, interp="LINEAR"):
    r = node(nt, "ShaderNodeValToRGB")
    cr = r.color_ramp
    cr.interpolation = interp
    # a new ramp has two elements; set them then add more
    for i, (pos, col) in enumerate(stops):
        if i < 2:
            el = cr.elements[i]
            el.position = pos
        else:
            el = cr.elements.new(pos)
        el.color = srgb(col) if isinstance(col, str) else col
    link(nt, fac, r.inputs["Fac"])
    return r.outputs["Color"]


def noise(nt, vec, scale, detail=3.0, rough=0.5, distortion=0.0):
    n = node(nt, "ShaderNodeTexNoise")
    link(nt, vec, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"]


def mapping(nt, vec, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0)):
    m = node(nt, "ShaderNodeMapping")
    link(nt, vec, m.inputs["Vector"])
    m.inputs["Scale"].default_value = scale
    m.inputs["Location"].default_value = loc
    m.inputs["Rotation"].default_value = rot
    return m.outputs["Vector"]


def math_op(nt, op, a, b=None):
    m = node(nt, "ShaderNodeMath", operation=op)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            link(nt, v, m.inputs[i])
    return m.outputs[0]


def mix_color(nt, fac, a, b, blend="MIX"):
    m = node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    ins = {s.identifier: s for s in m.inputs}
    if isinstance(fac, (int, float)):
        ins["Factor_Float"].default_value = fac
    else:
        link(nt, fac, ins["Factor_Float"])
    for key, v in (("A_Color", a), ("B_Color", b)):
        if isinstance(v, str):
            ins[key].default_value = srgb(v)
        elif isinstance(v, tuple):
            ins[key].default_value = v
        else:
            link(nt, v, ins[key])
    outs = {s.identifier: s for s in m.outputs}
    return outs["Result_Color"]


def xyz(nt, vec):
    s = node(nt, "ShaderNodeSeparateXYZ")
    link(nt, vec, s.inputs[0])
    return s.outputs["X"], s.outputs["Y"], s.outputs["Z"]


# --------------------------- procedural materials --------------------------

def build_materials():
    M = Mats()

    def floor_wood(nt, bsdf):
        p = position(nt)
        x, y, z = xyz(nt, p)
        comb = node(nt, "ShaderNodeCombineXYZ")
        link(nt, y, comb.inputs[0])       # planks run along Y
        link(nt, x, comb.inputs[1])
        brick = node(nt, "ShaderNodeTexBrick", offset=0.37, offset_frequency=1)
        link(nt, comb.outputs[0], brick.inputs["Vector"])
        brick.inputs["Scale"].default_value = 1.0
        brick.inputs["Brick Width"].default_value = 1.35
        brick.inputs["Row Height"].default_value = 0.16
        brick.inputs["Mortar Size"].default_value = 0.0025
        brick.inputs["Mortar Smooth"].default_value = 0.2
        brick.inputs["Bias"].default_value = 0.0
        brick.inputs["Color1"].default_value = srgb("#8a5a36")
        brick.inputs["Color2"].default_value = srgb("#6e4526")
        brick.inputs["Mortar"].default_value = srgb("#2a190e")
        grain = noise(nt, mapping(nt, comb.outputs[0], scale=(2.0, 45.0, 2.0)), 3.0, 6, 0.6, 1.5)
        g = ramp(nt, grain, [(0.3, "#b0b0b0"), (0.7, "#ffffff")])
        link(nt, mix_color(nt, 1.0, brick.outputs["Color"], g, "MULTIPLY"), bsdf.inputs["Base Color"])

    def plaster(nt, bsdf):
        n = noise(nt, position(nt), 6.0, 8, 0.6)
        link(nt, ramp(nt, n, [(0.35, "#d6c6ae"), (0.65, "#e2d4be")]), bsdf.inputs["Base Color"])

    def ceiling(nt, bsdf):
        n = noise(nt, position(nt), 5.0, 6, 0.5)
        link(nt, ramp(nt, n, [(0.3, "#e3ddd2"), (0.7, "#ebe6dc")]), bsdf.inputs["Base Color"])

    def rug(nt, bsdf):
        # rug spans X [-1.5, 0.3], Y [-1.3, 1.3]
        cx, cy, hx, hy = -0.6, 0.0, 0.9, 1.3
        x, y, _ = xyz(nt, position(nt))
        dx = math_op(nt, "SUBTRACT", hx, math_op(nt, "ABSOLUTE", math_op(nt, "SUBTRACT", x, cx)))
        dy = math_op(nt, "SUBTRACT", hy, math_op(nt, "ABSOLUTE", math_op(nt, "SUBTRACT", y, cy)))
        d = math_op(nt, "MINIMUM", dx, dy)
        border = ramp(nt, d, [
            (0.0, "#2c2a3e"), (0.05, "#d9c49a"), (0.07, "#8e2f1f"),
            (0.17, "#d9c49a"), (0.19, "#2c2a3e"), (0.22, "#a33b24"),
        ], "CONSTANT")
        # centre medallion pattern: diamond rings
        adx = math_op(nt, "ABSOLUTE", math_op(nt, "SUBTRACT", x, cx))
        ady = math_op(nt, "ABSOLUTE", math_op(nt, "SUBTRACT", y, cy))
        diamond = math_op(nt, "ADD", math_op(nt, "MULTIPLY", adx, 1.3), ady)
        rings = ramp(nt, math_op(nt, "FRACT", math_op(nt, "MULTIPLY", diamond, 2.2)),
                     [(0.0, "#a33b24"), (0.72, "#b8752e"), (0.8, "#2c2a3e"), (0.86, "#a33b24")], "CONSTANT")
        in_center = math_op(nt, "GREATER_THAN", d, 0.22)
        col = mix_color(nt, in_center, border, rings)
        fuzz = ramp(nt, noise(nt, position(nt), 60.0, 2, 0.5), [(0.3, "#bdbdbd"), (0.7, "#ffffff")])
        link(nt, mix_color(nt, 1.0, col, fuzz, "MULTIPLY"), bsdf.inputs["Base Color"])

    def fabric(color_a, color_b, scale=40.0):
        def f(nt, bsdf):
            n = noise(nt, position(nt), scale, 4, 0.7)
            link(nt, ramp(nt, n, [(0.35, color_a), (0.65, color_b)]), bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 1.0
        return f

    def striped(color_a, color_b, scale=18.0):
        def f(nt, bsdf):
            w = node(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
            link(nt, position(nt), w.inputs["Vector"])
            w.inputs["Scale"].default_value = scale
            w.inputs["Distortion"].default_value = 0.0
            link(nt, ramp(nt, w.outputs["Fac"], [(0.0, color_a), (0.5, color_b)], "CONSTANT"),
                 bsdf.inputs["Base Color"])
        return f

    def wood(color_a, color_b, stretch=(1, 1, 30)):
        def f(nt, bsdf):
            n = noise(nt, mapping(nt, position(nt), scale=stretch), 4.0, 6, 0.6, 2.0)
            link(nt, ramp(nt, n, [(0.3, color_a), (0.7, color_b)]), bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.5
        return f

    def attr_color(nt, bsdf):
        a = node(nt, "ShaderNodeAttribute", attribute_name="Col", attribute_type="GEOMETRY")
        n = noise(nt, position(nt), 80.0, 2, 0.5)
        g = ramp(nt, n, [(0.3, "#d0d0d0"), (0.7, "#ffffff")])
        link(nt, mix_color(nt, 1.0, a.outputs["Color"], g, "MULTIPLY"), bsdf.inputs["Base Color"])

    def plant(nt, bsdf):
        # snake-plant bands along Z
        w = node(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
        link(nt, position(nt), w.inputs["Vector"])
        w.inputs["Scale"].default_value = 9.0
        w.inputs["Distortion"].default_value = 4.0
        w.inputs["Detail"].default_value = 2.0
        link(nt, ramp(nt, w.outputs["Fac"], [(0.3, "#1f3f1c"), (0.7, "#4f7a33")]), bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.5

    def art(stops, kind="noise", scale=3.0):
        def f(nt, bsdf):
            p = position(nt)
            if kind == "noise":
                fac = noise(nt, p, scale, 4, 0.55, 0.6)
            elif kind == "wave":
                w = node(nt, "ShaderNodeTexWave", wave_type="RINGS")
                link(nt, p, w.inputs["Vector"])
                w.inputs["Scale"].default_value = scale
                w.inputs["Distortion"].default_value = 3.0
                fac = w.outputs["Fac"]
            else:
                v = node(nt, "ShaderNodeTexVoronoi")
                link(nt, p, v.inputs["Vector"])
                v.inputs["Scale"].default_value = scale
                fac = v.outputs["Distance"]
            link(nt, ramp(nt, fac, stops, "CONSTANT" if kind == "voronoi" else "LINEAR"),
                 bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.8
        return f

    def sky(nt, bsdf):
        # outdoor backdrop behind the window: tree line + warm evening sky
        p = position(nt)
        x, _, z = xyz(nt, p)
        # ColorRamp positions live in [0, 1]: z / 4
        sky_col = ramp(nt, math_op(nt, "ADD", math_op(nt, "MULTIPLY", z, 0.1), 0.5),
                       [(0.59, "#ffcf99"), (0.66, "#f6c9a6"), (0.85, "#9fb7d6")])
        bsdf.inputs["Base Color"].default_value = (0, 0, 0, 1)
        tree_n = noise(nt, mapping(nt, p, scale=(1.0, 1.0, 0.0)), 2.5, 4, 0.6)
        tree_h = math_op(nt, "ADD", math_op(nt, "MULTIPLY", tree_n, 0.9), 0.55)
        is_tree = math_op(nt, "LESS_THAN", z, tree_h)
        col = mix_color(nt, is_tree, sky_col, "#35462a")
        is_lawn = math_op(nt, "LESS_THAN", z, 0.05)
        col = mix_color(nt, is_lawn, col, "#5d7a3a")
        link(nt, col, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 2.2

    mats = {
        "floor": M.get("floor_wood", floor_wood),
        "wall": M.get("wall_plaster", plaster, rough=0.9),
        "ceiling": M.get("ceiling", ceiling, rough=0.9),
        "trim": M.get("trim_white", color="#e8e2d6", rough=0.4),
        "rug": M.get("rug", rug, rough=1.0),
        "couch": M.get("couch_fabric", fabric("#1f4a4c", "#2a5a5c")),
        "pillow_mustard": M.get("pillow_mustard", fabric("#c08a1e", "#d49a28", 60)),
        "pillow_rust": M.get("pillow_rust", fabric("#8f3a1c", "#a84624", 60)),
        "pillow_cream": M.get("pillow_cream", striped("#e2d6bc", "#9b5a3a", 14)),
        "wood_dark": M.get("wood_dark", wood("#3b2414", "#5a3a22")),
        "wood_mid": M.get("wood_mid", wood("#7a5030", "#9a6a42")),
        "wood_light": M.get("wood_light", wood("#b08a5c", "#c9a273")),
        "black": M.get("black_metal", color="#1c1c1c", rough=0.5),
        "brass": M.get("brass", color="#b08d4a", rough=0.35),
        "shade": M.get("lamp_shade", color="#efe0c2", emit="#ffb46a", emit_strength=4.0, rough=1.0),
        "bulb": M.get("bulb", color="#ffffff", emit="#ffd9a0", emit_strength=30.0),
        "books": M.get("books", attr_color, rough=0.6),
        "pages": M.get("pages", color="#e8dfc6", rough=0.9),
        "terracotta": M.get("terracotta", fabric("#a4552e", "#b8683c", 20)),
        "soil": M.get("soil", fabric("#2b1d12", "#3a2819", 90)),
        "plant": M.get("plant", plant),
        "frame_black": M.get("frame_black", color="#1d1b19", rough=0.5),
        "frame_gold": M.get("frame_gold", color="#b8924a", rough=0.4),
        "art_a": M.get("art_a", art([(0.3, "#2f4f6f"), (0.5, "#e0a458"), (0.7, "#c8553d")], "noise", 2.5)),
        "art_b": M.get("art_b", art([(0.0, "#264653"), (0.4, "#2a9d8f"), (0.6, "#e9c46a"), (0.9, "#f4a261")], "wave", 3.0)),
        "art_c": M.get("art_c", art([(0.0, "#f2e8cf"), (0.3, "#a7c957"), (0.55, "#6a994e"), (0.8, "#bc4749")], "voronoi", 6.0)),
        "art_d": M.get("art_d", art([(0.2, "#3d405b"), (0.5, "#81b29a"), (0.8, "#f2cc8f")], "noise", 1.5)),
        "curtain": M.get("curtain", fabric("#d8c7a3", "#e3d4b4", 30)),
        "sky": M.get("sky_backdrop", sky),
        "door": M.get("door", color="#ddd5c6", rough=0.5),
        "ceramic_red": M.get("ceramic_red", color="#b0503c", rough=0.3),
        "ceramic_blue": M.get("ceramic_blue", color="#3e6a80", rough=0.3),
        "candle": M.get("candle", color="#efe6d0", rough=0.6),
        "glass_green": M.get("glass_green", color="#5d7c5a", rough=0.2),
        # hidden objects
        "h_gold": M.get("h_gold", color="#f0c040", rough=0.3),
        "h_yellow": M.get("h_yellow", color="#ffd21a", rough=0.4),
        "h_orange": M.get("h_orange", color="#ff7a10", rough=0.4),
        "h_black": M.get("h_black", color="#101010", rough=0.4),
        "h_silver": M.get("h_silver", color="#c8ccd2", rough=0.3),
        "h_face": M.get("h_face", color="#f6efdc", rough=0.3),
        "h_red": M.get("h_red", color="#d8231a", rough=0.3),
        "h_glass": M.get("h_glass", color="#9fd4ff", rough=0.1),
        "h_gem": M.get("h_gem", color="#20b8e8", emit="#20b8e8", emit_strength=0.4, rough=0.1),
        "h_porcelain": M.get("h_porcelain", color="#f4f0ea", rough=0.2),
        "h_pink": M.get("h_pink", color="#f08aa0", rough=0.8),
    }
    return mats


# ------------------------------- mesh builder -------------------------------

class MB:
    """Accumulates multi-material geometry into one bmesh."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []
        self.col = None

    def _mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _finish(self, before_faces, mat, smooth, color=None):
        new = [f for f in self.bm.faces if f not in before_faces]
        mi = self._mi(mat)
        for f in new:
            f.material_index = mi
            f.smooth = smooth
        if color is not None:
            if self.col is None:
                self.col = self.bm.loops.layers.float_color.new("Col")
            for f in new:
                for l in f.loops:
                    l[self.col] = color
        return new

    def box(self, mn, mx, mat, bevel=0.0, seg=2, rot=None, smooth=False, color=None, pivot=None):
        before = set(self.bm.faces)
        mn, mx = Vector(mn), Vector(mx)
        c = (mn + mx) / 2
        s = mx - mn
        m = Matrix.Translation(c) @ Matrix.Diagonal((s.x, s.y, s.z, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        verts = res["verts"]
        if bevel > 0:
            edges = list({e for v in verts for e in v.link_edges})
            bmesh.ops.bevel(self.bm, geom=verts + edges, offset=bevel, offset_type="OFFSET",
                            segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
            verts = list({v for f in self.bm.faces if f not in before for v in f.verts})
        if rot is not None:
            pv = Vector(pivot) if pivot is not None else c
            R = Matrix.Translation(pv) @ rot.to_4x4() @ Matrix.Translation(-pv)
            bmesh.ops.transform(self.bm, matrix=R, verts=verts)
        return self._finish(before, mat, smooth or bevel > 0, color)

    def cyl(self, center, r1, r2, h, mat, seg=24, caps=True, matrix=None, smooth=True, color=None):
        before = set(self.bm.faces)
        m = Matrix.Translation(Vector(center) + Vector((0, 0, h / 2)))
        if matrix is not None:
            m = Matrix.Translation(Vector(center)) @ matrix @ Matrix.Translation((0, 0, h / 2))
        bmesh.ops.create_cone(self.bm, cap_ends=caps, cap_tris=False, segments=seg,
                              radius1=r1, radius2=r2, depth=h, matrix=m)
        new = self._finish(before, mat, smooth, color)
        # keep caps flat-shaded
        for f in new:
            if abs(f.normal.z) > 0.99 and matrix is None:
                f.smooth = False
        return new

    def sphere(self, center, radius, mat, scale=(1, 1, 1), seg=16, rings=10, rot=None, color=None):
        before = set(self.bm.faces)
        m = Matrix.Translation(center)
        if rot is not None:
            m = m @ rot.to_4x4()
        m = m @ Matrix.Diagonal((*scale, 1.0))
        bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=radius, matrix=m)
        return self._finish(before, mat, True, color)

    def grid(self, fn, nu, nv, mat, smooth=True, both=False, color=None):
        """Parametric surface; fn(u, v) -> (x, y, z) with u, v in [0, 1]."""
        before = set(self.bm.faces)
        vs = [[self.bm.verts.new(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
        for i in range(nu):
            for j in range(nv):
                self.bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
        return self._finish(before, mat, smooth, color)

    def torus(self, center, R, r, mat, seg=24, rseg=8, matrix=None, color=None):
        m = Matrix.Translation(center) @ (matrix.to_4x4() if matrix is not None else Matrix())

        def fn(u, v):
            a, b = u * 2 * math.pi, v * 2 * math.pi
            p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
            return m @ p

        before = set(self.bm.faces)
        vs = [[self.bm.verts.new(fn(i / seg, j / rseg)) for j in range(rseg)] for i in range(seg)]
        for i in range(seg):
            for j in range(rseg):
                i2, j2 = (i + 1) % seg, (j + 1) % rseg
                self.bm.faces.new((vs[i][j], vs[i2][j], vs[i2][j2], vs[i][j2]))
        return self._finish(before, mat, True, color)

    def poly(self, pts, mat, smooth=False):
        before = set(self.bm.faces)
        self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        return self._finish(before, mat, smooth)

    def build(self, name, coll, location=(0, 0, 0), rotation=(0, 0, 0)):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        ob.location = location
        ob.rotation_euler = rotation
        coll.objects.link(ob)
        return ob


def rot_z(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Z")


def rot_x(deg):
    return Matrix.Rotation(math.radians(deg), 3, "X")


def rot_y(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Y")


# ---------------------------------------------------------------------------
# The room
# ---------------------------------------------------------------------------

def build_shell(M, coll):
    mb = MB()
    X, Y, H = ROOM_X, ROOM_Y, ROOM_H
    # floor + ceiling
    mb.poly([(-X, -Y, 0), (X, -Y, 0), (X, Y, 0), (-X, Y, 0)], M["floor"])
    mb.poly([(-X, -Y, H), (-X, Y, H), (X, Y, H), (X, -Y, H)], M["ceiling"])
    # walls (single sided, facing inwards)
    mb.poly([(-X, -Y, 0), (-X, Y, 0), (-X, Y, H), (-X, -Y, H)], M["wall"])   # west
    mb.poly([(X, -Y, 0), (X, -Y, H), (X, Y, H), (X, Y, 0)], M["wall"])       # east
    mb.poly([(-X, -Y, 0), (-X, -Y, H), (X, -Y, H), (X, -Y, 0)], M["wall"])   # south
    # north wall with window hole, built from 4 quads
    x0, x1, z0, z1 = WIN_X0, WIN_X1, WIN_Z0, WIN_Z1
    mb.poly([(-X, Y, 0), (x0, Y, 0), (x0, Y, H), (-X, Y, H)], M["wall"])
    mb.poly([(x1, Y, 0), (X, Y, 0), (X, Y, H), (x1, Y, H)], M["wall"])
    mb.poly([(x0, Y, 0), (x1, Y, 0), (x1, Y, z0), (x0, Y, z0)], M["wall"])
    mb.poly([(x0, Y, z1), (x1, Y, z1), (x1, Y, H), (x0, Y, H)], M["wall"])
    # window reveal (wall depth 0.18)
    d = 0.18
    mb.poly([(x0, Y, z0), (x0, Y + d, z0), (x0, Y + d, z1), (x0, Y, z1)], M["wall"])
    mb.poly([(x1, Y, z0), (x1, Y, z1), (x1, Y + d, z1), (x1, Y + d, z0)], M["wall"])
    mb.poly([(x0, Y, z1), (x0, Y + d, z1), (x1, Y + d, z1), (x1, Y, z1)], M["wall"])
    # baseboards
    bh, bt = 0.1, 0.015
    # (pieces butt against each other instead of overlapping: coplanar
    # overlapping faces cause dark bake artifacts)
    mb.box((-X, -Y + bt, 0), (-X + bt, Y - bt, bh), M["trim"])
    mb.box((X - bt, -Y + bt, 0), (X, Y - bt, bh), M["trim"])
    mb.box((-X, -Y, 0), (X, -Y + bt, bh), M["trim"])
    mb.box((-X, Y - bt, 0), (X, Y, bh), M["trim"])
    # crown moulding
    cm = 0.03
    mb.box((-X, -Y + cm, H - 0.06), (-X + cm, Y - cm, H), M["trim"])
    mb.box((X - cm, -Y + cm, H - 0.06), (X, Y - cm, H), M["trim"])
    mb.box((-X, -Y, H - 0.06), (X, -Y + cm, H), M["trim"])
    mb.box((-X, Y - cm, H - 0.06), (X, Y, H), M["trim"])
    # window frame, mullions, sill
    fy0, fy1 = Y + 0.10, Y + 0.14
    fw = 0.05
    mb.box((x0, fy0, z0), (x0 + fw, fy1, z1), M["trim"])
    mb.box((x1 - fw, fy0, z0), (x1, fy1, z1), M["trim"])
    mb.box((x0 + fw, fy0, z0), (x1 - fw, fy1, z0 + fw), M["trim"])
    mb.box((x0 + fw, fy0, z1 - fw), (x1 - fw, fy1, z1), M["trim"])
    xm = (x0 + x1) / 2
    zm = z0 + (z1 - z0) * 0.62
    mb.box((xm - 0.02, fy0, z0 + fw), (xm + 0.02, fy1, z1 - fw), M["trim"])
    mb.box((x0 + fw, fy0, zm - 0.02), (xm - 0.02, fy1, zm + 0.02), M["trim"])
    mb.box((xm + 0.02, fy0, zm - 0.02), (x1 - fw, fy1, zm + 0.02), M["trim"])
    # interior casing around the window
    cw = 0.07
    mb.box((x0 - cw, Y - 0.02, z0), (x0, Y, z1), M["trim"])
    mb.box((x1, Y - 0.02, z0), (x1 + cw, Y, z1), M["trim"])
    mb.box((x0 - cw, Y - 0.02, z1), (x1 + cw, Y, z1 + cw), M["trim"])
    mb.box((x0 - 0.1, Y - 0.14, z0 - 0.03), (x1 + 0.1, Y + 0.1, z0), M["trim"], bevel=0.006)   # sill
    # door on the south wall
    dx0, dx1, dh = 0.75, 1.6, 2.05
    mb.box((dx0 + 0.02, -Y, 0.0), (dx1 - 0.02, -Y + 0.03, dh - 0.02), M["door"])
    for i in range(2):   # raised panels
        pz0 = 0.18 + i * 0.95
        mb.box((dx0 + 0.14, -Y + 0.03, pz0), (dx1 - 0.14, -Y + 0.045, pz0 + 0.75), M["door"], bevel=0.008)
    mb.box((dx0 - 0.07, -Y, 0), (dx0 + 0.02, -Y + 0.025, dh + 0.07), M["trim"])
    mb.box((dx1 - 0.02, -Y, 0), (dx1 + 0.07, -Y + 0.025, dh + 0.07), M["trim"])
    mb.box((dx0 - 0.07, -Y, dh - 0.02), (dx1 + 0.07, -Y + 0.025, dh + 0.07), M["trim"])
    mb.cyl((dx1 - 0.1, -Y + 0.045, 1.0), 0.03, 0.03, 0.05, M["brass"], seg=16,
           matrix=rot_x(-90).to_4x4())
    mb.sphere(Vector((dx1 - 0.1, -Y + 0.1, 1.0)), 0.03, M["brass"], seg=12, rings=8)
    # curtain rod
    mb.cyl((x0 - 0.5, Y - 0.08, 2.32), 0.012, 0.012, (x1 - x0) + 1.0, M["brass"], seg=10,
           matrix=rot_y(90).to_4x4())
    ob = mb.build("shell", coll)
    return ob


def build_backdrop(M, coll):
    mb = MB()
    # big enough that steep, sideways looks through the window never see past it
    Y = ROOM_Y + 1.6
    mb.grid(lambda u, v: (-9.0 + 18.0 * u, Y, -6.0 + 12.0 * v), 1, 1, M["sky"], smooth=False)
    ob = mb.build("backdrop", coll)
    # only seen by the camera: no shadows or bounce light from it
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_glossy = False
    ob.visible_transmission = False
    return ob


def build_curtains(M, coll):
    mb = MB()
    Y = ROOM_Y - 0.1
    for (xa, xb, phase) in ((WIN_X0 - 0.55, WIN_X0 + 0.05, 0.0), (WIN_X1 - 0.05, WIN_X1 + 0.55, 1.3)):
        def fn(u, v, xa=xa, xb=xb, phase=phase):
            x = xa + (xb - xa) * u
            folds = 0.035 * math.sin(u * math.pi * 9 + phase)
            flare = 0.02 * (1 - v)
            return (x, Y - folds - flare - 0.01, 0.03 + 2.27 * v)
        mb.grid(fn, 36, 6, M["curtain"])
    ob = mb.build("curtains", coll)
    return ob


def build_rug(M, coll):
    mb = MB()
    mb.box((-1.5, -1.3, 0.0), (0.3, 1.3, 0.012), M["rug"], bevel=0.004, seg=1)
    return mb.build("rug", coll)


def build_couch(M, coll):
    mb = MB()
    x0, x1, y0, y1 = -1.96, -1.08, -1.0, 1.0
    for (lx, ly) in ((x0 + 0.06, y0 + 0.06), (x0 + 0.06, y1 - 0.06), (x1 - 0.06, y0 + 0.06), (x1 - 0.06, y1 - 0.06)):
        mb.cyl((lx, ly, 0.0), 0.025, 0.018, 0.13, M["wood_dark"], seg=10)
    # base and back are inset so none of their faces coincide with the arms'
    mb.box((x0 + 0.01, y0 + 0.1, 0.13), (x1 - 0.012, y1 - 0.1, 0.40), M["couch"], bevel=0.03, seg=3)
    mb.box((x0, y0 + 0.01, 0.38), (x0 + 0.2, y1 - 0.01, 0.92), M["couch"], bevel=0.05, seg=3)
    mb.box((x0, y0, 0.12), (x1, y0 + 0.18, 0.64), M["couch"], bevel=0.06, seg=3)          # arms
    mb.box((x0, y1 - 0.18, 0.12), (x1, y1, 0.64), M["couch"], bevel=0.06, seg=3)
    # seat cushions
    mb.box((x0 + 0.2, y0 + 0.19, 0.40), (x1 - 0.01, -0.005, 0.55), M["couch"], bevel=0.045, seg=3)
    mb.box((x0 + 0.2, 0.005, 0.40), (x1 - 0.01, y1 - 0.19, 0.55), M["couch"], bevel=0.045, seg=3)
    # back cushions, leaning
    for (a, b) in ((y0 + 0.19, -0.005), (0.005, y1 - 0.19)):
        mb.box((x0 + 0.17, a, 0.55), (x0 + 0.37, b, 1.0), M["couch"], bevel=0.07, seg=3,
               rot=rot_y(-12), pivot=(x0 + 0.27, 0, 0.55))
    ob = mb.build("couch", coll)
    ob["collide"] = True

    # pillows (separate object, still part of the room bake)
    pb = MB()

    def pillow(center, size, mat, rot):
        pb.sphere(Vector(center), 1.0, mat, scale=size, seg=20, rings=12, rot=rot)

    pillow((-1.62, 0.62, 0.72), (0.08, 0.22, 0.2), M["pillow_mustard"], rot_z(8) @ rot_y(-20) @ rot_x(-10))
    pillow((-1.64, -0.66, 0.72), (0.08, 0.22, 0.2), M["pillow_rust"], rot_z(-10) @ rot_y(-18) @ rot_x(12))
    pillow((-1.52, -0.38, 0.66), (0.07, 0.18, 0.16), M["pillow_cream"], rot_z(-25) @ rot_y(-30) @ rot_x(5))
    # a folded throw blanket over the arm
    pb.box((-1.9, 0.83, 0.64), (-1.2, 1.01, 0.68), M["pillow_cream"], bevel=0.015, seg=2)
    pb.build("pillows", coll)
    return ob


def build_coffee_table(M, coll):
    mb = MB()
    x0, x1, y0, y1 = -0.95, -0.35, -0.6, 0.6
    mb.box((x0, y0, 0.40), (x1, y1, 0.44), M["wood_mid"], bevel=0.008)
    for (lx, ly) in ((x0 + 0.04, y0 + 0.04), (x0 + 0.04, y1 - 0.04), (x1 - 0.04, y0 + 0.04), (x1 - 0.04, y1 - 0.04)):
        mb.box((lx - 0.025, ly - 0.025, 0.0), (lx + 0.025, ly + 0.025, 0.40), M["wood_mid"], bevel=0.004)
    mb.box((x0 + 0.03, y0 + 0.03, 0.10), (x1 - 0.03, y1 - 0.03, 0.12), M["wood_mid"], bevel=0.004)
    # table top decor: books, mug, candle
    mb.box((-0.82, 0.12, 0.44), (-0.56, 0.44, 0.47), M["books"], bevel=0.003, color=srgb("#2d5d7b"))
    mb.box((-0.80, 0.15, 0.47), (-0.58, 0.41, 0.50), M["books"], bevel=0.003, color=srgb("#b3452c"), rot=rot_z(8))
    mb.cyl((-0.58, -0.22, 0.44), 0.04, 0.04, 0.09, M["ceramic_red"], seg=16)
    mb.torus(Vector((-0.535, -0.22, 0.49)), 0.022, 0.006, M["ceramic_red"], seg=12, rseg=6, matrix=rot_x(90))
    mb.cyl((-0.72, -0.35, 0.44), 0.06, 0.06, 0.02, M["brass"], seg=16)
    mb.cyl((-0.72, -0.35, 0.46), 0.04, 0.04, 0.10, M["candle"], seg=16)
    # magazines on the lower shelf (the toy car hides beside them)
    for i, c in enumerate(("#c9b458", "#4a6a8a", "#8a3a3a")):
        mb.box((-0.84 + 0.01 * i, -0.08 + 0.015 * i, 0.12 + 0.012 * i), (-0.54 + 0.01 * i, 0.32 + 0.015 * i, 0.132 + 0.012 * i),
               M["books"], color=srgb(c), rot=rot_z(4 * i - 4))
    ob = mb.build("coffee_table", coll)
    ob["collide"] = True
    return ob


def build_side_table(M, coll):
    mb = MB()
    cx, cy = -1.73, -1.33
    mb.cyl((cx, cy, 0.53), 0.23, 0.23, 0.03, M["wood_dark"], seg=32)
    mb.cyl((cx, cy, 0.0), 0.16, 0.14, 0.02, M["wood_dark"], seg=24)
    mb.cyl((cx, cy, 0.02), 0.03, 0.03, 0.51, M["wood_dark"], seg=12)
    # books + mug + plant cutting
    mb.box((cx - 0.1, cy - 0.14, 0.56), (cx + 0.1, cy + 0.02, 0.59), M["books"], bevel=0.003, color=srgb("#556b2f"))
    mb.box((cx - 0.09, cy - 0.13, 0.59), (cx + 0.08, cy + 0.01, 0.615), M["books"], bevel=0.003, color=srgb("#d9a441"), rot=rot_z(-10))
    mb.cyl((cx + 0.08, cy + 0.09, 0.56), 0.045, 0.045, 0.1, M["ceramic_blue"], seg=16)
    mb.torus(Vector((cx + 0.08, cy + 0.14, 0.61)), 0.024, 0.007, M["ceramic_blue"], seg=12, rseg=6,
             matrix=rot_z(90) @ rot_x(90))
    ob = mb.build("side_table", coll)
    ob["collide"] = True
    return ob


def build_lamp(M, coll):
    mb = MB()
    cx, cy = -1.70, 1.42
    mb.cyl((cx, cy, 0.0), 0.16, 0.15, 0.03, M["black"], seg=24)
    mb.cyl((cx, cy, 0.03), 0.013, 0.013, 1.40, M["brass"], seg=10)
    mb.cyl((cx, cy, 1.43), 0.03, 0.02, 0.06, M["brass"], seg=10)
    mb.sphere(Vector((cx, cy, 1.52)), 0.045, M["bulb"], seg=12, rings=8)
    # open shade (no caps)
    mb.cyl((cx, cy, 1.38), 0.24, 0.16, 0.30, M["shade"], seg=32, caps=False)
    ob = mb.build("floor_lamp", coll)
    ob["collide"] = True

    light = bpy.data.lights.new("lamp_light", "POINT")
    light.energy = 70.0
    light.color = (1.0, 0.68, 0.38)
    light.shadow_soft_size = 0.04
    lo = bpy.data.objects.new("lamp_light", light)
    lo.location = (cx, cy, 1.52)
    coll.objects.link(lo)
    return ob


def build_bookshelf(M, coll, rng):
    mb = MB()
    x0, x1, y0, y1, h = 1.62, 1.99, -0.3, 0.7, 1.9
    t = 0.025
    mb.box((x0, y0, 0), (x1, y0 + t, h), M["wood_dark"], bevel=0.003)
    mb.box((x0, y1 - t, 0), (x1, y1, h), M["wood_dark"], bevel=0.003)
    mb.box((x0, y0, h - t), (x1, y1, h), M["wood_dark"], bevel=0.003)
    mb.box((x1 - 0.01, y0, 0), (x1, y1, h), M["wood_dark"])
    mb.box((x0, y0, 0), (x1, y1, 0.08), M["wood_dark"], bevel=0.003)
    shelves = [0.08, 0.45, 0.82, 1.19, 1.56]
    for z in shelves[1:]:
        mb.box((x0, y0 + t, z - t), (x1 - 0.01, y1 - t, z), M["wood_dark"], bevel=0.003)

    palette = ["#7b2d26", "#2d4a6b", "#3e5f3a", "#b8892c", "#5b3a5e", "#1f3b4d", "#a4552e",
               "#d8cfb4", "#2b2b2b", "#6b7f3a", "#8c6a4a", "#9c3b52"]
    # gaps: (shelf index, y start, y end) left free for decor / hidden objects
    gaps = {1: [(-0.08, 0.14)], 2: [(0.40, 0.66)], 3: [(-0.27, -0.02)], 4: [(0.28, 0.66)]}
    shelf_h = [0.34, 0.34, 0.34, 0.34, 0.31]
    for si, z in enumerate(shelves):
        y = y0 + t + 0.005
        yend = y1 - t - 0.005
        while y < yend - 0.02:
            gap = next((g for g in gaps.get(si, []) if g[0] <= y < g[1]), None)
            if gap:
                y = gap[1]
                continue
            if rng.random() < 0.12 and si != 0:
                # a horizontal stack
                w = rng.uniform(0.16, 0.22)
                if y + w > yend:
                    break
                hz = z
                for k in range(rng.randint(2, 4)):
                    th = rng.uniform(0.025, 0.045)
                    d = rng.uniform(0.2, 0.26)
                    mb.box((x1 - 0.02 - d, y, hz), (x1 - 0.02, y + w - rng.uniform(0, 0.03), hz + th), M["books"],
                           bevel=0.002, color=srgb(rng.choice(palette)))
                    hz += th
                y += w + 0.01
                continue
            w = rng.uniform(0.022, 0.05)
            bh = rng.uniform(0.2, min(0.3, shelf_h[si] - 0.03))
            d = rng.uniform(0.18, 0.25)
            nxt = next((g[0] for g in gaps.get(si, []) if g[0] > y), yend)
            if y + w > min(nxt, yend):
                y = min(nxt, yend)
                continue
            lean = 0
            if rng.random() < 0.06:
                lean = rng.choice((-1, 1)) * rng.uniform(6, 12)
            col = srgb(rng.choice(palette))
            mb.box((x1 - 0.02 - d, y, z), (x1 - 0.02, y + w, z + bh), M["books"], bevel=0.002, color=col,
                   rot=rot_x(lean) if lean else None, pivot=(0, y + w / 2, z))
            y += w + rng.uniform(0.0, 0.004)
    # decor in some of the gaps
    mb.cyl((1.8, 0.58, 0.82), 0.045, 0.035, 0.16, M["ceramic_blue"], seg=16)     # vase (shelf 2)
    mb.cyl((1.82, 0.36, 1.56), 0.05, 0.05, 0.02, M["brass"], seg=16)             # candle holder, top shelf
    mb.cyl((1.82, 0.36, 1.58), 0.03, 0.03, 0.12, M["candle"], seg=16)
    mb.cyl((1.83, 0.60, 1.56), 0.05, 0.06, 0.13, M["glass_green"], seg=16)      # jar, top shelf
    mb.cyl((1.78, -0.16, 1.19), 0.07, 0.06, 0.09, M["terracotta"], seg=16)      # small pot, shelf 3
    mb.sphere(Vector((1.78, -0.16, 1.31)), 0.07, M["plant"], scale=(1, 1, 0.7), seg=12, rings=8)
    ob = mb.build("bookshelf", coll)
    ob["collide"] = True
    return ob


def build_plant(M, coll, rng):
    mb = MB()
    cx, cy = 1.55, 2.06
    mb.cyl((cx, cy, 0.0), 0.15, 0.2, 0.36, M["terracotta"], seg=28, caps=False)
    mb.cyl((cx, cy, 0.0), 0.15, 0.15, 0.001, M["terracotta"], seg=28)
    mb.torus(Vector((cx, cy, 0.355)), 0.2, 0.018, M["terracotta"], seg=28, rseg=6)
    mb.cyl((cx, cy, 0.31), 0.19, 0.19, 0.01, M["soil"], seg=28)
    for i in range(16):
        ang = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(0.0, 0.1)
        bx, by = cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)
        height = rng.uniform(0.55, 1.05)
        width = rng.uniform(0.04, 0.07)
        tilt = rng.uniform(0.05, 0.3)
        face = rng.uniform(0, math.pi)

        def fn(u, v, bx=bx, by=by, height=height, width=width, tilt=tilt, ang=ang, face=face):
            # u across the blade, v along it
            w = width * (1 - v ** 1.8) * (0.6 + 0.4 * math.sin(v * math.pi) + 0.2)
            s = (u - 0.5) * w
            cup = -abs(u - 0.5) * 0.02
            lean = tilt * v * v * height
            px = bx + math.cos(ang) * lean + math.cos(face) * s + math.cos(face + math.pi / 2) * cup
            py = by + math.sin(ang) * lean + math.sin(face) * s + math.sin(face + math.pi / 2) * cup
            return (px, py, 0.31 + v * height)
        mb.grid(fn, 2, 8, M["plant"])
    ob = mb.build("plant", coll)
    ob["collide"] = True
    return ob


def build_frames(M, coll):
    mb = MB()

    def wall_frame(wall, u, z, w, h, art, fmat, depth=0.03, b=0.035):
        # u = coordinate along the wall
        if wall == "W":
            base = -ROOM_X
            def P(a, d, zz): return (base + d, a, zz)
        elif wall == "E":
            base = ROOM_X
            def P(a, d, zz): return (base - d, a, zz)
        elif wall == "S":
            base = -ROOM_Y
            def P(a, d, zz): return (a, base + d, zz)
        else:
            base = ROOM_Y
            def P(a, d, zz): return (a, base - d, zz)

        def B(a0, a1, d0, d1, z0, z1, mat, bevel=0.004):
            p0, p1 = Vector(P(a0, d0, z0)), Vector(P(a1, d1, z1))
            mn = Vector((min(p0.x, p1.x), min(p0.y, p1.y), min(p0.z, p1.z)))
            mx = Vector((max(p0.x, p1.x), max(p0.y, p1.y), max(p0.z, p1.z)))
            mb.box(mn, mx, mat, bevel=bevel)

        a0, a1, z0, z1 = u - w / 2, u + w / 2, z - h / 2, z + h / 2
        B(a0, a1, 0, depth, z0, z0 + b, fmat)
        B(a0, a1, 0, depth, z1 - b, z1, fmat)
        B(a0, a0 + b, 0, depth, z0, z1, fmat)
        B(a1 - b, a1, 0, depth, z0, z1, fmat)
        B(a0 + b, a1 - b, 0, 0.012, z0 + b, z1 - b, M["pages"], bevel=0)        # mat board
        B(a0 + b + 0.04, a1 - b - 0.04, 0, 0.016, z0 + b + 0.04, z1 - b - 0.04, art, bevel=0)

    wall_frame("W", -0.42, 1.45, 0.52, 0.42, M["art_a"], M["frame_black"])
    wall_frame("W", 0.38, 1.5, 0.36, 0.48, M["art_c"], M["frame_gold"])
    wall_frame("S", -0.7, 1.5, 0.8, 0.6, M["art_b"], M["wood_dark"], b=0.045)
    wall_frame("E", -1.3, 1.45, 0.42, 0.55, M["art_d"], M["frame_black"])
    wall_frame("E", -1.95, 1.25, 0.26, 0.32, M["art_a"], M["frame_gold"])
    return mb.build("frames", coll)


# ---------------------------------------------------------------------------
# Hidden objects (each its own object, named hidden_*)
# ---------------------------------------------------------------------------

def build_hidden(M, coll):
    objs = []

    # key: ~7 cm, on the floor half under the couch front, just past the coffee table
    mb = MB()
    mb.torus(Vector((0, 0, 0.004)), 0.014, 0.004, M["h_silver"], seg=20, rseg=6)
    mb.box((0.012, -0.0035, 0.0), (0.07, 0.0035, 0.008), M["h_silver"])
    mb.box((0.048, -0.014, 0.0), (0.054, 0, 0.007), M["h_silver"])
    mb.box((0.06, -0.012, 0.0), (0.066, 0, 0.007), M["h_silver"])
    objs.append(mb.build("hidden_key", coll, (-1.03, 0.74, 0.012), (0, 0, math.radians(195))))   # on the rug

    # coin: leaning against the window casing on the sill
    mb = MB()
    mb.cyl((0, 0, -0.0015), 0.017, 0.017, 0.003, M["h_gold"], seg=24, smooth=False)
    mb.torus(Vector((0, 0, 0)), 0.016, 0.0018, M["h_gold"], seg=24, rseg=4)
    objs.append(mb.build("hidden_coin", coll, (1.1, 2.415, WIN_Z0 + 0.018), (math.radians(75), 0, math.radians(8))))

    # rubber duck: in a gap on the second bookshelf shelf
    mb = MB()
    mb.sphere(Vector((0, 0, 0.022)), 0.028, M["h_yellow"], scale=(1.25, 1.0, 0.8))
    mb.sphere(Vector((0.022, 0, 0.052)), 0.018, M["h_yellow"])
    mb.cyl((0.037, 0, 0.049), 0.008, 0.002, 0.018, M["h_orange"], seg=10, matrix=rot_y(90).to_4x4())
    mb.sphere(Vector((0.034, 0.011, 0.058)), 0.003, M["h_black"], seg=8, rings=6)
    mb.sphere(Vector((0.034, -0.011, 0.058)), 0.003, M["h_black"], seg=8, rings=6)
    mb.sphere(Vector((-0.03, 0, 0.034)), 0.01, M["h_yellow"], scale=(1.2, 0.8, 1.2))
    objs.append(mb.build("hidden_duck", coll, (1.8, 0.03, 0.45), (0, 0, math.radians(165))))

    # pocket watch: on the side table, behind the mug
    mb = MB()
    mb.cyl((0, 0, 0), 0.024, 0.024, 0.009, M["h_silver"], seg=24)
    mb.cyl((0, 0, 0.009), 0.021, 0.021, 0.001, M["h_face"], seg=24)
    mb.box((-0.0008, 0, 0.0102), (0.0008, 0.016, 0.0108), M["h_black"])
    mb.box((0, -0.0008, 0.0102), (0.011, 0.0008, 0.0108), M["h_black"])
    mb.cyl((0, 0.026, 0.0045), 0.004, 0.004, 0.006, M["h_silver"], seg=10, matrix=rot_x(-90).to_4x4())
    mb.torus(Vector((0, 0.035, 0.0045)), 0.006, 0.0015, M["h_silver"], seg=12, rseg=4, matrix=rot_x(90))
    objs.append(mb.build("hidden_watch", coll, (-1.62, -1.2, 0.56), (0, 0, math.radians(-30))))

    # toy car: lower shelf of the coffee table, next to the magazines
    mb = MB()
    mb.box((-0.045, -0.02, 0.008), (0.045, 0.02, 0.03), M["h_red"], bevel=0.006)
    mb.box((-0.022, -0.017, 0.028), (0.018, 0.017, 0.048), M["h_red"], bevel=0.006)
    mb.box((-0.018, -0.0175, 0.031), (0.014, 0.0175, 0.044), M["h_glass"], bevel=0.003)
    for wx in (-0.028, 0.028):
        for wy in (-0.021, 0.021):
            mb.cyl((wx, wy, 0.011), 0.011, 0.011, 0.008, M["h_black"], seg=14,
                   matrix=Matrix.Translation((0, -0.004, 0)) @ rot_x(-90).to_4x4())
    objs.append(mb.build("hidden_car", coll, (-0.46, -0.44, 0.12), (0, 0, math.radians(75))))

    # gem: in the plant pot, on the soil
    mb = MB()
    before = set(mb.bm.faces)
    bmesh.ops.create_cone(mb.bm, cap_ends=True, segments=8, radius1=0.022, radius2=0.013, depth=0.01,
                          matrix=Matrix.Translation((0, 0, 0.025)))
    bmesh.ops.create_cone(mb.bm, cap_ends=False, segments=8, radius1=0.0, radius2=0.022, depth=0.02,
                          matrix=Matrix.Translation((0, 0, 0.01)))
    mb._finish(before, M["h_gem"], False)
    objs.append(mb.build("hidden_gem", coll, (1.43, 1.98, 0.318), (math.radians(20), math.radians(10), 0.3)))

    # cat figurine: on the couch seat, tucked beside the mustard pillow
    mb = MB()
    mb.sphere(Vector((0, 0, 0.024)), 0.026, M["h_porcelain"], scale=(1.0, 0.8, 1.1))
    mb.sphere(Vector((0.012, 0, 0.062)), 0.018, M["h_porcelain"])
    for s in (-1, 1):
        mb.cyl((0.012, s * 0.009, 0.074), 0.006, 0.0, 0.012, M["h_porcelain"], seg=6,
               matrix=rot_x(s * -15).to_4x4())
        mb.sphere(Vector((0.028, s * 0.007, 0.066)), 0.0025, M["h_black"], seg=6, rings=4)
    mb.torus(Vector((-0.012, 0, 0.012)), 0.025, 0.004, M["h_porcelain"], seg=16, rseg=5,
             matrix=Matrix.Diagonal((0.9, 1.1, 1.0)))
    objs.append(mb.build("hidden_cat", coll, (-1.56, 0.36, 0.55), (0, 0, math.radians(-10))))

    # paper crane: top bookshelf shelf, beside the green jar
    mb = MB()
    body = [(-0.03, 0, 0.02), (0.03, 0, 0.02), (0, 0.012, 0.0), (0, -0.012, 0.0), (0, 0, 0.035)]
    b = [Vector(p) for p in body]
    mb.poly([b[0], b[2], b[1], b[4]], M["h_pink"])
    mb.poly([b[0], b[4], b[1], b[3]], M["h_pink"])
    mb.poly([b[0], b[3], b[1], b[2]], M["h_pink"])
    mb.poly([(0.0, 0.0, 0.03), (0.02, 0.06, 0.05), (-0.015, 0.05, 0.055)], M["h_pink"])     # wing
    mb.poly([(0.0, 0.0, 0.03), (-0.015, -0.05, 0.055), (0.02, -0.06, 0.05)], M["h_pink"])   # wing
    mb.poly([(0.025, 0, 0.02), (0.07, 0.0, 0.07), (0.035, 0.003, 0.025)], M["h_pink"])       # neck
    mb.poly([(0.07, 0.0, 0.07), (0.082, 0.0, 0.062), (0.066, 0.002, 0.064)], M["h_pink"])    # head
    mb.poly([(-0.025, 0, 0.02), (-0.065, 0.0, 0.068), (-0.035, -0.003, 0.025)], M["h_pink"])  # tail
    objs.append(mb.build("hidden_crane", coll, (1.8, 0.47, 1.56), (0, 0, math.radians(100))))

    for ob in objs:
        # make every face double sided-safe for the bake (crane wings are single polys)
        ob.data.update()
    return objs


# ---------------------------------------------------------------------------
# Lighting / render setup
# ---------------------------------------------------------------------------

def setup_lighting(scene, coll):
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = srgb("#bcd0ea")
    bg.inputs["Strength"].default_value = 1.2

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 14.0
    sun.color = (1.0, 0.7, 0.42)
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new("sun", sun)
    # low late-afternoon sun: travels towards -Y (into the room), down, slightly towards -X
    d = Vector((-0.25, -0.85, -0.45)).normalized()
    so.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(so)

    # soft skylight fill coming through the window
    fill = bpy.data.lights.new("window_fill", "AREA")
    fill.shape = "RECTANGLE"
    fill.size = WIN_X1 - WIN_X0
    fill.size_y = WIN_Z1 - WIN_Z0
    fill.energy = 90.0
    fill.color = (0.85, 0.9, 1.0)
    fo = bpy.data.objects.new("window_fill", fill)
    fo.location = ((WIN_X0 + WIN_X1) / 2, ROOM_Y + 0.05, (WIN_Z0 + WIN_Z1) / 2)
    fo.rotation_euler = Vector((0, -1, 0)).to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(fo)


def setup_cycles(scene, samples):
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.device = "CPU"
    cy.samples = samples
    cy.use_adaptive_sampling = False
    cy.max_bounces = 6
    cy.diffuse_bounces = 4
    cy.glossy_bounces = 2
    cy.transmission_bounces = 2
    cy.transparent_max_bounces = 4
    cy.sample_clamp_indirect = 6.0
    cy.use_denoising = True
    scene.render.threads_mode = "AUTO"
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    vs.exposure = 0.9
    vs.gamma = 1.0


def render_preview(scene, path, cam_loc, look_at, lens=18, samples=48, res=(1280, 720)):
    cam_data = bpy.data.cameras.new("preview_cam")
    cam_data.lens = lens
    cam = bpy.data.objects.new("preview_cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = cam_loc
    cam.rotation_euler = (Vector(look_at) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = path
    old = scene.cycles.samples
    scene.cycles.samples = samples
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"  preview {os.path.basename(path)} rendered in {time.time() - t:.1f}s")
    scene.cycles.samples = old
    bpy.data.objects.remove(cam)


def build_scene(scene):
    rng = random.Random(7)
    coll = scene.collection
    room_coll = bpy.data.collections.new("room")
    hidden_coll = bpy.data.collections.new("hidden")
    light_coll = bpy.data.collections.new("lights")
    for c in (room_coll, hidden_coll, light_coll):
        coll.children.link(c)
    M = build_materials()
    build_shell(M, room_coll)
    build_backdrop(M, room_coll)
    build_curtains(M, room_coll)
    build_rug(M, room_coll)
    build_couch(M, room_coll)
    build_coffee_table(M, room_coll)
    build_side_table(M, room_coll)
    build_lamp(M, light_coll)
    build_bookshelf(M, room_coll, rng)
    build_plant(M, room_coll, rng)
    build_frames(M, room_coll)
    # the lamp mesh belongs to the room; the point light stays in lights
    lamp = bpy.data.objects["floor_lamp"]
    light_coll.objects.unlink(lamp)
    room_coll.objects.link(lamp)
    hidden = build_hidden(M, hidden_coll)
    setup_lighting(scene, light_coll)
    return room_coll, hidden_coll, hidden


# ---------------------------------------------------------------------------
# Bake
# ---------------------------------------------------------------------------

def to_three(v):
    """Blender (x, y, z) Z-up -> three.js (x, y, z) Y-up."""
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]


def world_aabb(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def collect_colliders(room_coll):
    out = []
    for ob in room_coll.objects:
        if ob.type != "MESH" or not ob.get("collide"):
            continue
        mn, mx = world_aabb(ob)
        if ob.name == "plant":   # the blades spread wide; collide with the pot only
            mn.x, mn.y, mx.x, mx.y = 1.55 - 0.22, 2.06 - 0.22, 1.55 + 0.22, 2.06 + 0.22
        a, b = to_three(mn), to_three(mx)
        out.append({"name": ob.name,
                    "min": [min(a[i], b[i]) for i in range(3)],
                    "max": [max(a[i], b[i]) for i in range(3)]})
    return out


def select_only(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def join_room(room_coll):
    objs = [o for o in room_coll.objects if o.type == "MESH"]
    select_only(objs, objs[0])
    bpy.ops.object.join()
    room = bpy.context.view_layer.objects.active
    room.name = "room"
    room.data.name = "room"
    return room


def strip_unseen_faces(room):
    """Delete faces nobody can see (undersides on the floor, backs against
    walls) so they don't waste lightmap space."""
    bm = bmesh.new()
    bm.from_mesh(room.data)
    eps = 0.013
    dead = []
    for f in bm.faces:
        c, n = f.calc_center_median(), f.normal
        if c.y > ROOM_Y + 0.01:
            continue    # window frame / backdrop
        if n.z < -0.9 and c.z < eps:
            dead.append(f)
        elif n.x > 0.9 and c.x > ROOM_X - eps:
            dead.append(f)
        elif n.x < -0.9 and c.x < -ROOM_X + eps:
            dead.append(f)
        elif n.y > 0.9 and c.y > ROOM_Y - eps:
            dead.append(f)
        elif n.y < -0.9 and c.y < -ROOM_Y + eps:
            dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(room.data)
    bm.free()
    print(f"  stripped {len(dead)} hidden faces")


def lightmap_unwrap(objs, margin_px, size, shrink=None):
    """Smart UV Project into a second UV map called 'lightmap', shared by all
    `objs`, then pack. `shrink` maps material name -> texel density factor."""
    for o in objs:
        me = o.data
        if "UVMap" not in me.uv_layers:
            me.uv_layers.new(name="UVMap")
        lm = me.uv_layers.get("lightmap") or me.uv_layers.new(name="lightmap")
        me.uv_layers.active = lm
    select_only(objs)
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    if shrink:
        for o in objs:
            me = o.data
            uv = me.uv_layers["lightmap"].data
            for mname, factor in shrink.items():
                idx = [i for i, m in enumerate(me.materials) if m and m.name == mname]
                for poly in me.polygons:
                    if poly.material_index not in idx:
                        continue
                    loops = list(poly.loop_indices)
                    cu = sum(uv[i].uv.x for i in loops) / len(loops)
                    cv = sum(uv[i].uv.y for i in loops) / len(loops)
                    for i in loops:
                        uv[i].uv.x = cu + (uv[i].uv.x - cu) * factor
                        uv[i].uv.y = cv + (uv[i].uv.y - cv) * factor
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=margin_px / size)
    bpy.ops.object.mode_set(mode="OBJECT")


def set_bake_target(objs, image):
    """Point every material of `objs` at `image` (active image node)."""
    for o in objs:
        for m in o.data.materials:
            nt = m.node_tree
            n = nt.nodes.get("__bake__")
            if n is None:
                n = nt.nodes.new("ShaderNodeTexImage")
                n.name = "__bake__"
                uvn = nt.nodes.new("ShaderNodeUVMap")
                uvn.uv_map = "lightmap"
                nt.links.new(uvn.outputs["UV"], n.inputs["Vector"])
            n.image = image
            for other in nt.nodes:
                other.select = False
            n.select = True
            nt.nodes.active = n


def bake(scene, objs, image, kind, margin, samples, pass_filter=None):
    set_bake_target(objs, image)
    select_only(objs)
    scene.cycles.samples = samples
    rb = scene.render.bake
    rb.margin = margin
    rb.margin_type = "EXTEND"
    rb.use_clear = True
    t = time.time()
    kw = {"type": kind, "margin": margin, "use_clear": True}
    if pass_filter is not None:
        kw["pass_filter"] = pass_filter
    bpy.ops.object.bake(**kw)
    print(f"  baked {kind:8s} -> {image.name} ({image.size[0]}px, {samples} spp) in {time.time() - t:.1f}s")


def new_float_image(name, size):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Linear Rec.709"
    return img


def denoise_and_save(scene, image, albedo, out_path, quality=92):
    """OIDN-denoise a baked float image in the compositor and save it through
    the scene's view transform (AgX) as JPEG."""
    size = image.size[0]
    ng = bpy.data.node_groups.new("bake_denoise", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    n_img = ng.nodes.new("CompositorNodeImage")
    n_img.image = image
    n_alb = ng.nodes.new("CompositorNodeImage")
    n_alb.image = albedo
    dn = ng.nodes.new("CompositorNodeDenoise")
    for name, val in (("HDR", True),):
        if name in dn.inputs:
            dn.inputs[name].default_value = val
    try:
        dn.inputs["Prefilter"].default_value = "Accurate"
    except Exception:
        pass
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(n_img.outputs["Image"], dn.inputs["Image"])
    ng.links.new(n_alb.outputs["Image"], dn.inputs["Albedo"])
    ng.links.new(dn.outputs["Image"], out.inputs[0])

    prev = (scene.render.engine, scene.render.resolution_x, scene.render.resolution_y,
            scene.render.filepath, scene.camera, scene.compositing_node_group)
    cam = bpy.data.objects.new("tmp_cam", bpy.data.cameras.new("tmp_cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.compositing_node_group = ng
    scene.render.use_compositing = True
    scene.render.engine = "BLENDER_WORKBENCH"     # scene render is thrown away; keep it cheap
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = quality
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    (scene.render.engine, scene.render.resolution_x, scene.render.resolution_y,
     scene.render.filepath, scene.camera, scene.compositing_node_group) = prev
    bpy.data.objects.remove(cam)
    bpy.data.node_groups.remove(ng)
    print(f"  wrote {os.path.relpath(out_path, ROOT)} ({os.path.getsize(out_path) / 1024:.0f} KB)")


def pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a


def bake_all(scene, room, hidden, args):
    scene.world.light_settings.distance = 0.35     # AO distance
    S, HS = args.size, args.hidden_size

    # --- room atlas: hidden objects must not leave shadows behind once found
    for h in hidden:
        h.hide_render = True
    room_col = new_float_image("room_bake", S)
    room_ao = new_float_image("room_ao", S)
    room_alb = new_float_image("room_albedo", S)
    bake(scene, [room], room_col, "COMBINED", 16, args.samples,
         {"EMIT", "DIRECT", "INDIRECT", "DIFFUSE"})
    bake(scene, [room], room_ao, "AO", 16, max(16, args.samples // 2))
    bake(scene, [room], room_alb, "DIFFUSE", 16, 1, {"COLOR"})
    col, ao = pixels(room_col), pixels(room_ao)
    k = 0.45   # AO strength on top of the path-traced GI
    col[0::4] *= (1 - k) + k * ao[0::4]
    col[1::4] *= (1 - k) + k * ao[1::4]
    col[2::4] *= (1 - k) + k * ao[2::4]
    room_col.pixels.foreach_set(col)
    room_col.update()
    denoise_and_save(scene, room_col, room_alb, os.path.join(PUBLIC, "room.jpg"))

    # --- hidden objects atlas (lit by the room around them)
    for h in hidden:
        h.hide_render = False
    hid_col = new_float_image("hidden_bake", HS)
    hid_alb = new_float_image("hidden_albedo", HS)
    bake(scene, hidden, hid_col, "COMBINED", 3, args.samples,
         {"EMIT", "DIRECT", "INDIRECT", "DIFFUSE"})
    bake(scene, hidden, hid_alb, "DIFFUSE", 3, 1, {"COLOR"})
    # found objects are shown up close; lift the shadows a little so they read well
    col = pixels(hid_col)
    alb = pixels(hid_alb)
    col = col * 0.8 + alb * 0.12
    col[3::4] = 1.0
    hid_col.pixels.foreach_set(col)
    hid_col.update()
    denoise_and_save(scene, hid_col, hid_alb, os.path.join(PUBLIC, "hidden.jpg"), quality=94)


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_glb(scene, room, hidden, path):
    for o in [room] + hidden:
        me = o.data
        if "UVMap" in me.uv_layers:
            me.uv_layers.remove(me.uv_layers["UVMap"])
        for a in [a.name for a in me.attributes if a.name == "Col"]:
            me.attributes.remove(me.attributes[a])
    select_only([room] + hidden, room)
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
              export_texcoords=True, export_normals=False, export_materials="NONE",
              export_yup=True, export_cameras=False, export_lights=False, export_extras=False,
              export_draco_mesh_compression_enable=True,
              export_draco_mesh_compression_level=7,
              export_draco_position_quantization=14,
              export_draco_texcoord_quantization=14,
              export_draco_generic_quantization=12)
    try:
        bpy.ops.export_scene.gltf(export_vertex_color="NONE", **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    print(f"  wrote {os.path.relpath(path, ROOT)} ({os.path.getsize(path) / 1024:.0f} KB)")


def write_manifest(colliders, hidden, path):
    files = {}
    for fn in ("room.glb", "room.jpg", "hidden.jpg"):
        files[fn] = os.path.getsize(os.path.join(PUBLIC, fn))
    yaw = math.radians(SPAWN_YAW_DEG)
    data = {
        "version": int(time.time()),
        "files": files,
        "eyeHeight": EYE_H,
        "bounds": {"min": [-ROOM_X, 0, -ROOM_Y], "max": [ROOM_X, ROOM_H, ROOM_Y]},
        "spawn": {"position": to_three((SPAWN[0], SPAWN[1], EYE_H)), "yaw": round(yaw, 4)},
        "colliders": colliders,
        "hidden": [
            {"name": h.name, "label": HIDDEN_LABELS[h.name][0], "icon": HIDDEN_LABELS[h.name][1],
             "position": to_three(h.matrix_world.translation)}
            for h in hidden
        ],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    print(f"  wrote {os.path.relpath(path, ROOT)}")


def main():
    args = parse_args()
    t0 = time.time()
    scene = reset_scene()
    room_coll, hidden_coll, hidden = build_scene(scene)
    setup_cycles(scene, args.samples)
    print(f"scene built in {time.time() - t0:.1f}s")

    if not args.no_preview:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        render_preview(scene, os.path.join(PREVIEW_DIR, "preview_entry.png"),
                       (SPAWN[0], SPAWN[1], EYE_H), (-0.8, 1.2, 0.9))
        render_preview(scene, os.path.join(PREVIEW_DIR, "preview_window.png"),
                       (1.5, -0.6, EYE_H), (-1.4, 1.6, 0.7))
        render_preview(scene, os.path.join(PREVIEW_DIR, "preview_shelf.png"),
                       (-0.9, -1.6, EYE_H), (1.9, 0.9, 0.9))
    if args.preview_only:
        return

    os.makedirs(PUBLIC, exist_ok=True)
    os.makedirs(WORK_DIR, exist_ok=True)
    colliders = collect_colliders(room_coll)
    room = join_room(room_coll)
    strip_unseen_faces(room)
    print(f"room mesh: {len(room.data.polygons)} faces, "
          f"{sum(len(h.data.polygons) for h in hidden)} faces in hidden objects")
    lightmap_unwrap([room], 6, args.size, shrink={"sky_backdrop": 0.12, "ceiling": 0.55})
    lightmap_unwrap(hidden, 3, args.hidden_size)
    bake_all(scene, room, hidden, args)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK_DIR, "room_baked.blend"))
    export_glb(scene, room, hidden, os.path.join(PUBLIC, "room.glb"))
    write_manifest(colliders, hidden, os.path.join(PUBLIC, "scene.json"))
    total = sum(os.path.getsize(os.path.join(PUBLIC, f)) for f in ("room.glb", "room.jpg", "hidden.jpg"))
    print(f"assets total: {total / 1024 / 1024:.2f} MB")
    print(f"done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
