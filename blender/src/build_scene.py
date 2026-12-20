# -*- coding: utf-8 -*-
"""Сборка сцены «Плоский конденсатор».

Запуск:
    blender -b --factory-startup --python build_scene.py -- [--render all|dev|none] [--quick]

Все размеры в коде — в миллиметрах, при записи в меш переводятся в метры (MM).
"""
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import *

EXPORT = os.path.dirname(HERE)
TEX = os.path.join(HERE, "tex")
MM = 0.001
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        return ARGS[i + 1] if i + 1 < len(ARGS) and not ARGS[i + 1].startswith("--") else True
    return default


# ======================================================================= утилиты
def T(x, y, z):
    return Matrix.Translation((x, y, z))


def Rx(a):
    return Matrix.Rotation(math.radians(a), 4, "X")


def Ry(a):
    return Matrix.Rotation(math.radians(a), 4, "Y")


def Rz(a):
    return Matrix.Rotation(math.radians(a), 4, "Z")


# локальная (u, v, w) -> мировая (Y, Z, X): профиль в плоскости YZ, выдавливание вдоль X
YZX = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
# декаль/профиль в плоскости XZ, нормаль к студенту (-Y)
FRONT = Rx(90)


def srgb(c):
    out = []
    for v in c[:3]:
        v = v / 255.0
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return out


# ======================================================================= материалы
MATS = {}
IMGS = {}


def load_img(name):
    if name not in IMGS:
        IMGS[name] = bpy.data.images.load(os.path.join(TEX, name), check_existing=True)
    return IMGS[name]


def mat(name, color=(200, 200, 200), metallic=0.0, rough=0.5, tex=None, alpha=1.0,
        emission=None, coat=0.0):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*srgb(color), 1.0)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = load_img(tex)
        t.location = (-420, 260)
        nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    if alpha < 1.0:
        p.inputs["Alpha"].default_value = alpha
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    if emission is not None:
        p.inputs["Emission Color"].default_value = (*srgb(emission), 1.0)
        p.inputs["Emission Strength"].default_value = 1.0
    if coat:
        p.inputs["Coat Weight"].default_value = coat
    m.diffuse_color = (*srgb(color), alpha)
    MATS[name] = m
    return m


def build_materials():
    mat("MAT_Plate_Upper", (206, 209, 213), 1.0, 0.30, tex="alu_brushed.jpg")
    mat("MAT_Plate_Lower", (206, 209, 213), 1.0, 0.30, tex="alu_brushed.jpg")
    mat("MAT_Dielectric", (150, 176, 200), 0.0, 0.25, alpha=0.4)
    mat("MAT_STEF", (196, 184, 112), 0.0, 0.62, tex="stef.jpg")
    mat("MAT_Base_Alu", (182, 185, 190), 1.0, 0.45, tex="alu_milled.jpg")
    mat("MAT_Steel", (172, 175, 180), 1.0, 0.28)
    mat("MAT_Brass", (205, 165, 85), 1.0, 0.30)
    mat("MAT_Table_Top", (178, 178, 172), 0.0, 0.55, tex="table_top.jpg")
    mat("MAT_Table_Frame", (110, 114, 120), 0.8, 0.45)
    for n in ("LCR", "HeightGauge", "Caliper"):
        mat("MAT_Display_" + n, (0, 0, 0), 0.0, 0.3, emission=(0, 0, 0))
    # прочие
    mat("MAT_Steel_Black", (38, 38, 42), 0.7, 0.42)
    mat("MAT_Plastic_Black", (20, 20, 22), 0.0, 0.5)
    mat("MAT_Rubber_Black", (16, 16, 17), 0.0, 0.75)
    mat("MAT_Zinc", (196, 198, 202), 1.0, 0.33)
    mat("MAT_Seal_Red", (205, 32, 30), 0.0, 0.5)
    mat("MAT_Alu_Parts", (192, 195, 200), 1.0, 0.38)
    mat("MAT_Stainless", (196, 199, 204), 1.0, 0.24)
    mat("MAT_Caliper_Beam", (28, 92, 178), 0.35, 0.32, tex="caliper_beam.jpg")
    mat("MAT_Caliper_Face", (196, 200, 205), 0.75, 0.32, tex="caliper_face.jpg")
    mat("MAT_Caliper_Btn", (62, 66, 72), 0.0, 0.45)
    mat("MAT_HG_Base_Iron", (70, 72, 76), 0.3, 0.7, tex="cast_iron.jpg")
    mat("MAT_HG_Column_Face", (190, 194, 198), 0.8, 0.3, tex="hg_column.jpg")
    mat("MAT_HG_Frame", (24, 26, 29), 0.0, 0.42)
    mat("MAT_HG_Frame_Face", (24, 26, 29), 0.0, 0.38, tex="hg_face.jpg")
    mat("MAT_HG_Button", (30, 70, 160), 0.0, 0.38)
    mat("MAT_Knurl", (165, 168, 173), 1.0, 0.36)
    mat("MAT_LCR_Body", (36, 39, 44), 0.0, 0.48)
    mat("MAT_LCR_Blue", (46, 140, 232), 0.0, 0.5, tex="lcr_grip.jpg")
    mat("MAT_LCR_Panel", (40, 43, 48), 0.0, 0.32, tex="lcr_panel.jpg")
    mat("MAT_LCR_Button", (40, 43, 48), 0.0, 0.42, tex="lcr_buttons.jpg")
    mat("MAT_LCR_Adapter", (24, 26, 29), 0.0, 0.45, tex="lcr_adapter.jpg")
    mat("MAT_Jack_Red", (200, 36, 36), 0.0, 0.35)
    mat("MAT_Jack_Green", (40, 170, 80), 0.0, 0.35)
    mat("MAT_Jack_Gray", (60, 62, 66), 0.0, 0.35)
    mat("MAT_Gold", (225, 182, 92), 1.0, 0.25)
    mat("MAT_Clip_Body", (214, 216, 219), 0.0, 0.42)
    mat("MAT_Clip_Red", (200, 34, 34), 0.0, 0.5)
    mat("MAT_Clip_Black", (28, 28, 30), 0.0, 0.5)
    mat("MAT_Cable_Red", (175, 30, 30), 0.0, 0.42)
    mat("MAT_Cable_Black", (26, 26, 28), 0.0, 0.42)
    mat("MAT_Cable_Gray", (140, 142, 146), 0.0, 0.45)


# ======================================================================= геометрия (bmesh, мм)
def box_uv(P, tile):
    uvl = P.loops.layers.uv.active or P.loops.layers.uv.new("UVMap")
    P.normal_update()
    for f in P.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co
            if ax == 2:
                uv = (c.x, c.y)
            elif ax == 0:
                uv = (c.y, c.z)
            else:
                uv = (c.x, c.z)
            l[uvl].uv = (uv[0] / tile, uv[1] / tile)


def bevel(P, off, seg=1, min_angle=0.35):
    es = []
    for e in P.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > min_angle:
            es.append(e)
    if es:
        bmesh.ops.bevel(P, geom=es, offset=off, offset_type="OFFSET", segments=seg,
                        profile=0.5, affect="EDGES", clamp_overlap=True)


def p_box(x0, x1, y0, y1, z0, z1, bev=0.0, seg=1):
    P = bmesh.new()
    bmesh.ops.create_cube(P, size=1.0)
    bmesh.ops.scale(P, vec=(x1 - x0, y1 - y0, z1 - z0), verts=P.verts[:])
    bmesh.ops.translate(P, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=P.verts[:])
    if bev > 0:
        bevel(P, bev, seg)
    return P


def p_prism(pts, z0, z1, bev=0.0, seg=1):
    P = bmesh.new()
    n = len(pts)
    b = [P.verts.new((x, y, z0)) for x, y in pts]
    t = [P.verts.new((x, y, z1)) for x, y in pts]
    P.faces.new(b[::-1])
    P.faces.new(t)
    for i in range(n):
        j = (i + 1) % n
        P.faces.new([b[i], b[j], t[j], t[i]])
    bmesh.ops.recalc_face_normals(P, faces=P.faces[:])
    if bev > 0:
        bevel(P, bev, seg)
    return P


def p_cyl(r, z0, z1, seg=32, r2=None):
    P = bmesh.new()
    bmesh.ops.create_cone(P, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=z1 - z0)
    bmesh.ops.translate(P, vec=(0, 0, (z0 + z1) / 2), verts=P.verts[:])
    return P


def p_lathe(prof, seg=32):
    """Тело вращения вокруг Z. prof — [(r, z)], r = 0 — точка на оси."""
    P = bmesh.new()
    poles = {}
    rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        ca, sa = math.cos(a), math.sin(a)
        rings.append([P.verts.new((r * ca, r * sa, z)) if r > 1e-6 else None for r, z in prof])
    for k, (r, z) in enumerate(prof):
        if r <= 1e-6:
            poles[k] = P.verts.new((0, 0, z))
    for i in range(seg):
        A, B = rings[i], rings[(i + 1) % seg]
        for k in range(len(prof) - 1):
            a0, a1, b0, b1 = A[k], A[k + 1], B[k], B[k + 1]
            if a0 is None and a1 is None:
                continue
            if a0 is None:
                P.faces.new([poles[k], b1, a1])
            elif a1 is None:
                P.faces.new([a0, b0, poles[k + 1]])
            else:
                P.faces.new([a0, b0, b1, a1])
    bmesh.ops.recalc_face_normals(P, faces=P.faces[:])
    return P


def p_decal(pts, u0, u1, v0, v1, z=0.0):
    """Плоский многоугольник в XY на высоте z, UV — по положению в прямоугольнике (u0..u1, v0..v1)."""
    P = bmesh.new()
    uvl = P.loops.layers.uv.new("UVMap")
    vs = [P.verts.new((x, y, z)) for x, y in pts]
    f = P.faces.new(vs)
    for l in f.loops:
        c = l.vert.co
        l[uvl].uv = ((c.x - u0) / (u1 - u0), (c.y - v0) / (v1 - v0))
    return P


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rrect(x0, y0, x1, y1, r, n=6):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def gear(r_out, r_in, teeth):
    pts = []
    for i in range(teeth * 2):
        a = math.pi * i / teeth
        r = r_out if i % 2 == 0 else r_in
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def p_tab(x0, x1, y0, y1, z0, z1, hc, hr, n=48):
    """Пластинка с круглым отверстием (лепесток)."""
    P = bmesh.new()
    cx, cy = hc
    outer, inner = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        dx, dy = math.cos(a), math.sin(a)
        ts = []
        if abs(dx) > 1e-9:
            ts += [(x0 - cx) / dx, (x1 - cx) / dx]
        if abs(dy) > 1e-9:
            ts += [(y0 - cy) / dy, (y1 - cy) / dy]
        t = min(t for t in ts if t > 0)
        outer.append((cx + dx * t, cy + dy * t))
        inner.append((cx + dx * hr, cy + dy * hr))
    ob_ = [P.verts.new((x, y, z0)) for x, y in outer]
    ot = [P.verts.new((x, y, z1)) for x, y in outer]
    ib = [P.verts.new((x, y, z0)) for x, y in inner]
    it = [P.verts.new((x, y, z1)) for x, y in inner]
    for i in range(n):
        j = (i + 1) % n
        P.faces.new([ot[i], ot[j], it[j], it[i]])
        P.faces.new([ob_[i], ib[i], ib[j], ob_[j]])
        P.faces.new([ob_[i], ob_[j], ot[j], ot[i]])
        P.faces.new([ib[i], it[i], it[j], ib[j]])
    bmesh.ops.recalc_face_normals(P, faces=P.faces[:])
    return P


class MB:
    """Сборщик меша из примитивов с материалами."""
    def __init__(s):
        s.bm = bmesh.new()
        s.uv = s.bm.loops.layers.uv.new("UVMap")
        s.mats = []

    def add(s, P, mat_name, xf=None, uv="box", tile=100.0, uv_xf=None):
        if uv == "box":
            if uv_xf is not None:
                bmesh.ops.transform(P, matrix=uv_xf, verts=P.verts[:])
            box_uv(P, tile)
            if uv_xf is not None:
                bmesh.ops.transform(P, matrix=uv_xf.inverted(), verts=P.verts[:])
        if xf is not None:
            bmesh.ops.transform(P, matrix=xf, verts=P.verts[:])
        if mat_name not in s.mats:
            s.mats.append(mat_name)
        mi = s.mats.index(mat_name)
        uvl = P.loops.layers.uv.active
        vmap = {v: s.bm.verts.new(v.co) for v in P.verts}
        for f in P.faces:
            try:
                nf = s.bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.material_index = mi
            nf.smooth = True
            if uvl is not None:
                for a, b in zip(nf.loops, f.loops):
                    a[s.uv].uv = b[uvl].uv
        P.free()
        return s


# ======================================================================= объекты и иерархия
COLL = None
WORLD = {}
TRIS = {}


def place(ob, origin, parent):
    o = Vector(origin)
    WORLD[ob.name] = o
    if parent is not None:
        ob.parent = parent
        ob.location = (o - WORLD[parent.name]) * MM
    else:
        ob.location = o * MM


def make_obj(name, mb, origin=(0, 0, 0), parent=None, sharp=35):
    me = bpy.data.meshes.new(name)
    bm = mb.bm
    bmesh.ops.translate(bm, vec=-Vector(origin), verts=bm.verts[:])
    bmesh.ops.scale(bm, vec=(MM, MM, MM), verts=bm.verts[:])
    bm.to_mesh(me)
    bm.free()
    for m in mb.mats:
        me.materials.append(MATS[m])
    try:
        me.set_sharp_from_angle(angle=math.radians(sharp))
    except Exception as e:
        print("set_sharp_from_angle:", e)
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    place(ob, origin, parent)
    assert ob.name == name, (ob.name, name)
    return ob


def empty(name, origin=(0, 0, 0), parent=None, size=0.04):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = size
    ob.empty_display_type = "ARROWS"
    COLL.objects.link(ob)
    place(ob, origin, parent)
    return ob


# ======================================================================= стол
def build_table(root):
    cy = 35.0
    mb = MB().add(p_box(-700, 700, cy - 375, cy + 375, -30, 0, 2.0, 2), "MAT_Table_Top", tile=500)
    table = make_obj("Table", mb, (0, 0, 0), root)
    fr = MB()
    lx, ly = 655.0, 330.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * lx, cy + sy * ly
            fr.add(p_box(x - 20, x + 20, y - 20, y + 20, -742, -30, 1.5, 2), "MAT_Table_Frame")
            fr.add(p_cyl(14, -750, -742, 24), "MAT_Plastic_Black", xf=T(x, y, 0))
    for sy in (-1, 1):
        y = cy + sy * ly
        fr.add(p_box(-635, 635, y - 12, y + 12, -110, -30, 1.0, 1), "MAT_Table_Frame")
    for sx in (-1, 1):
        x = sx * lx
        fr.add(p_box(x - 12, x + 12, cy - ly + 20, cy + ly - 20, -110, -30, 1.0, 1), "MAT_Table_Frame")
        fr.add(p_box(x - 12, x + 12, cy - ly + 20, cy + ly - 20, -650, -615, 1.0, 1), "MAT_Table_Frame")
    fr.add(p_box(-635, 635, cy + ly - 12, cy + ly + 12, -650, -615, 1.0, 1), "MAT_Table_Frame")
    make_obj("Table_Frame", fr, (0, 0, -30), table)
    return table


# ======================================================================= основание
def foot(mb, x, y):
    xf = T(x, y, 0)
    mb.add(p_lathe([(0, 0), (30, 0), (30, 2.5), (28, 5.0), (19, 11), (12.5, 14), (10, 16), (0, 16)], 48),
           "MAT_Rubber_Black", xf=xf, uv="none")
    mb.add(p_cyl(9.8, 16, 22, 6), "MAT_Zinc", xf=xf)
    mb.add(p_lathe([(0, 21.5), (6.5, 21.5), (6.5, 22.5), (0, 23.5)], 24), "MAT_Zinc", xf=xf, uv="none")
    mb.add(p_cyl(5.0, 22, ZB0 + 2, 20), "MAT_Zinc", xf=xf)
    mb.add(p_cyl(9.8, ZB0 - 7, ZB0, 6), "MAT_Zinc", xf=xf @ Rz(30))
    for k in range(12):
        z = 23.5 + k * 1.5
        if z > ZB0 - 7:
            break
        mb.add(p_cyl(5.25, z, z + 0.6, 20), "MAT_Zinc", xf=xf)


def socket_screw(mb, x, y, z, r=4.25, h=5.0, mat_name="MAT_Steel_Black", xf=None):
    base = (xf or Matrix()) @ T(x, y, z)
    mb.add(p_lathe([(0, 0), (r, 0), (r, h - 0.5), (r - 0.5, h), (0, h)], 24), mat_name, xf=base, uv="none")
    mb.add(p_cyl(r * 0.45, h - 0.4, h + 0.03, 6), "MAT_Plastic_Black", xf=base)


def build_base(root):
    mb = MB()
    mb.add(p_box(-250, 250, -130, 200, ZB0, ZB, 1.0, 1), "MAT_Base_Alu", tile=330)
    for x in (-210, 210):
        for y in (-90, 160):
            foot(mb, x, y)
    # упоры каретки (x = 0 слева, x = 150 справа)
    for x0 in (-126.0, 106.0):
        mb.add(p_box(x0, x0 + 20, 10, 30, ZB, ZB + 15, 0.6, 1), "MAT_Steel_Black")
        socket_screw(mb, x0 + 10, 20, ZB + 15, 4.0, 4.0)
    # винты крепления рельса на торцах основания не видны — пропущены
    return make_obj("Base", mb, (0, 0, ZB0), root)


# ======================================================================= рельс
def build_rail(root):
    prof = [(-7.5, 0), (7.5, 0), (7.5, 9.0), (6.2, 10.2), (6.2, 11.8), (7.5, 13.0), (7.5, 14.4), (7.1, 15),
            (-7.1, 15), (-7.5, 14.4), (-7.5, 13.0), (-6.2, 11.8), (-6.2, 10.2), (-7.5, 9.0)]
    mb = MB()
    mb.add(p_prism(prof, -200, 200), "MAT_Steel", xf=T(0, 0, ZB) @ YZX, tile=60)
    for x in range(-180, 181, 60):
        mb.add(p_cyl(3.9, ZR - 0.4, ZR + 0.06, 20), "MAT_Plastic_Black", xf=T(x, 0, 0))
    return make_obj("Rail", mb, (0, 0, ZB), root)


# ======================================================================= зажим Кельвина
def build_clip(name, hole, handle_mat, parent):
    """Зажим вдоль -Y от отверстия лепестка. Возвращает объект и мировую точку выхода кабеля."""
    hx, hy, hz = hole
    mb = MB()
    xf = T(hx, hy, hz)
    for sgn in (1, -1):
        # позолоченные губки (две изолированные половинки Кельвина)
        for x0, x1 in ((-4.2, -0.6), (0.6, 4.2)):
            z0, z1 = (1.0, 2.2) if sgn > 0 else (-2.2, -1.0)
            mb.add(p_box(x0, x1, -9.0, 4.5, z0, z1, 0.3, 1), "MAT_Gold", xf=xf)
        # корпус половинки губок
        prof = [(4.5, 2.1), (4.5, 3.4), (-22, 7.6), (-31, 7.6), (-31, 2.6), (-9, 2.1)]
        prof = [(u, v * sgn) for u, v in prof]
        mb.add(p_prism(prof, -6.0, 6.0, 0.6, 2), "MAT_Clip_Body", xf=xf @ YZX)
        # ручка с цветной накладкой
        prof = [(-31, 2.6), (-31, 7.6), (-62, 10.8), (-71, 9.4), (-71, 4.0)]
        prof = [(u, v * sgn) for u, v in prof]
        mb.add(p_prism(prof, -6.5, 6.5, 1.0, 2), handle_mat, xf=xf @ YZX)
    # ось и пружина
    mb.add(p_cyl(3.0, -7.0, 7.0, 20), "MAT_Steel", xf=xf @ T(0, -29, 0) @ Ry(90))
    # хвостовик кабеля
    mb.add(p_lathe([(0, 0), (4.2, 0), (4.2, 4), (3.0, 10), (0, 10)], 20), "MAT_Clip_Body",
           xf=xf @ T(0, -68, 0) @ Rx(90), uv="none")
    ob = make_obj(name, mb, hole, parent)
    return ob, Vector((hx, hy - 77.5, hz))


# ======================================================================= ось X: каретка, нижняя пластина, ползун штангенциркуля
T_CAL = T(-104.0, -110.0, 70.0) @ Rx(20)       # лок. система штангенциркуля (0 = грань неподвижной губки)


def carriage_U(o, zb, zt, inner=8.6, zi=ZR + 1.0):
    return [(-o, zb), (-inner, zb), (-inner, zi), (inner, zi), (inner, zb), (o, zb), (o, zt), (-o, zt)]


def build_x_axis(root):
    xa = empty("X_Axis", (0, 0, 0), root, 0.06)
    xa["param"] = "x"
    xa["offset_m"] = "x/1000 - 0.150"
    cx = 75.0
    mb = MB()
    zb = ZB + 4.3
    mb.add(p_prism(carriage_U(17, zb, ZC), cx - 19.7, cx + 19.7), "MAT_Steel", xf=YZX, tile=40)
    # продольная канавка на боках блока
    for sy in (-1, 1):
        mb.add(p_box(cx - 19.7, cx + 19.7, sy * 17.0 - 0.15, sy * 17.0 + 0.15, 70.5, 71.3), "MAT_Steel_Black")
    for sx in (-1, 1):
        a = cx + sx * 19.7
        b = cx + sx * 27.7
        mb.add(p_prism(carriage_U(16.2, zb + 0.6, ZC - 0.8, 8.2), min(a, b), max(a, b), 0.4, 1), "MAT_Plastic_Black", xf=YZX)
        for k in (-1, 1):
            mb.add(p_cyl(1.6, 0, 0.8, 12), "MAT_Steel", xf=T(b, k * 10, 78) @ Ry(90 * sx))
        a2 = cx + sx * 30.7
        mb.add(p_prism(carriage_U(16.6, zb + 0.3, ZC - 0.5, 7.9), min(b, a2), max(b, a2), 0.4, 1), "MAT_Seal_Red", xf=YZX)
    # проставка СТЭФ
    mb.add(p_box(cx - 75, cx + 75, -50, 50, ZC, ZC + 10, 0.5, 1), "MAT_STEF", tile=150)
    # тяга к штангенциркулю (полоса 10 x 3) + уголок крепления
    rx = cx + 30.0
    mb.add(p_box(rx - 1.5, rx + 1.5, -99.5, -50, ZC, ZC + 10, 0.3, 1), "MAT_Alu_Parts")
    mb.add(p_box(rx - 11, rx + 11, -53, -50, ZC, ZC + 10, 0.3, 1), "MAT_Alu_Parts")
    for dx in (-6.5, 6.5):
        socket_screw(mb, 0, 0, 0, 2.6, 2.5, "MAT_Steel", xf=T(rx + dx, -53, ZC + 5) @ Rx(90))
    mb.add(p_box(rx - 6, rx + 6, -101, -95, ZC + 1.5, ZC + 10, 0.3, 1), "MAT_Alu_Parts")
    car = make_obj("Carriage", mb, (cx, 0, ZC), xa)

    # ручка
    hm = MB()
    hm.add(p_cyl(3.0, 0, 7, 20), "MAT_Plastic_Black")
    hm.add(p_lathe([(0, 6), (6.6, 6), (7.2, 7), (7.2, 17.5), (6.4, 19.3), (4.5, 20), (0, 20)], 32), "MAT_Plastic_Black", uv="none")
    handle_o = (cx - 22, -50, ZC + 2.6)
    for P in ():
        pass
    hm2 = MB()
    hm2.add(p_cyl(3.0, 0, 7, 20), "MAT_Plastic_Black", xf=T(*handle_o) @ Rx(90))
    hm2.add(p_lathe([(0, 6), (6.6, 6), (7.2, 7), (7.2, 17.5), (6.4, 19.3), (4.5, 20), (0, 20)], 32),
            "MAT_Plastic_Black", xf=T(*handle_o) @ Rx(90), uv="none")
    hm.bm.free()
    make_obj("Carriage_Handle", hm2, handle_o, car)

    # нижняя пластина
    pm = MB().add(p_box(cx - 75, cx + 75, -75, 75, ZC + 10, Z0, 0.5, 1), "MAT_Plate_Lower", tile=150,
                  uv_xf=T(-(cx - 75), 75, 0))
    make_obj("Plate_Lower", pm, (cx, 0, Z0), car)
    # лепесток и зажим (левый передний угол)
    tx = cx - 75 + 15
    tz = Z0 - 5
    tm = MB().add(p_tab(tx - 10, tx + 10, -85, -73, tz - 1, tz + 1, (tx, -80), 2.0), "MAT_Brass")
    make_obj("Tab_Lower", tm, (tx, -79, tz), car)
    clip, lower_end = build_clip("Clip_Lower", (tx, -80, tz), "MAT_Clip_Black", car)

    # ползун штангенциркуля
    s = 150.0 + CAL_S0
    SX = T_CAL @ T(s, 0, 0)
    sm = MB()
    jaw_lo = [(0, -50), (3, -50), (16, -30), (16, -8.2), (0, -8.2)]
    jaw_up = [(0, 8.2), (14, 8.2), (14, 12), (8, 13.5), (2.5, 24), (0, 24)]
    for pts in (jaw_lo, jaw_up):
        sm.add(p_prism(pts, 0, CAL_BEAM_T, 0.25, 1), "MAT_Stainless", xf=SX)
    sm.add(p_box(0, CAL_SLIDER_L, -11, 12, -3, 7, 1.2, 2), "MAT_Stainless", xf=SX)
    sm.add(p_box(12, 66, -13, 16, 3, 11, 2.5, 3), "MAT_Stainless", xf=SX)
    lx0, lx1, ly0, ly1 = CAL_FACE
    sm.add(p_decal(rect(lx0, ly0, lx1, ly1), lx0, lx1, ly0, ly1, 11.02), "MAT_Caliper_Face", xf=SX, uv="none")
    for bx in (lx0 + 12, lx0 + 25, lx0 + 39):
        sm.add(p_box(bx - 3.2, bx + 3.2, -8.0, -5.0, 10.6, 11.8, 0.6, 2), "MAT_Caliper_Btn", xf=SX)
    # винт фиксации рамки (сверху) и ролик
    sm.add(p_prism(gear(3.6, 3.2, 18), 0, 4.5), "MAT_Knurl", xf=SX @ T(34, 16, 5) @ Rx(-90))
    sm.add(p_cyl(1.5, -3, 0.5, 12), "MAT_Steel", xf=SX @ T(34, 16, 5) @ Rx(-90))
    sm.add(p_prism(gear(5.2, 4.7, 24), -1.0, 2.5), "MAT_Knurl", xf=SX @ T(20, -15.5, 0))
    cal_sl = make_obj("Caliper_Slider", sm, (SX @ Vector((0, 0, 0))), car)
    dx0, dx1, dy0, dy1 = CAL_DISP
    dm = MB().add(p_decal(rect(dx0, dy0, dx1, dy1), dx0, dx1, dy0, dy1, 11.02 + 0.2), "MAT_Display_Caliper", xf=SX, uv="none")
    make_obj("Display_Caliper", dm, SX @ Vector(((dx0 + dx1) / 2, (dy0 + dy1) / 2, 11.22)), cal_sl)
    return xa, lower_end


def build_caliper_fixed(root):
    mb = MB()
    mb.add(p_box(CAL_BEAM_X0, CAL_BEAM_X1, -CAL_BEAM_W / 2, CAL_BEAM_W / 2, 0, CAL_BEAM_T, 0.3, 1), "MAT_Stainless", xf=T_CAL)
    mb.add(p_decal(rect(CAL_BEAM_X0, -8, CAL_BEAM_X1, 8), CAL_BEAM_X0, CAL_BEAM_X1, -8, 8, CAL_BEAM_T + 0.02),
           "MAT_Caliper_Beam", xf=T_CAL, uv="none")
    jaw_lo = [(-16, -8.2), (0, -8.2), (0, -50), (-3, -50), (-16, -30)]
    jaw_up = [(-14, 8.2), (0, 8.2), (0, 24), (-2.5, 24), (-8, 13.5), (-14, 12)]
    for pts in (jaw_lo, jaw_up):
        mb.add(p_prism(pts, 0, CAL_BEAM_T, 0.25, 1), "MAT_Stainless", xf=T_CAL)
    # стойки (верх повторяет наклон штанги)
    t20 = math.tan(math.radians(20))
    prof = [(-121, ZB), (-99, ZB), (-99, 70 + 11 * t20 - 0.2), (-121, 70 - 11 * t20 - 0.2)]
    for x0 in (-119.0, 151.0):
        mb.add(p_prism([(y, z) for y, z in prof], x0, x0 + 12, 0.5, 1), "MAT_Alu_Parts", xf=YZX)
        socket_screw(mb, x0 + 6, -103, ZB, 3.5, 0.01)
    # прижимная планка на правой стойке
    mb.add(p_box(255, 267, -10, 10, CAL_BEAM_T, CAL_BEAM_T + 2.5, 0.4, 1), "MAT_Alu_Parts", xf=T_CAL)
    socket_screw(mb, 261, 0, CAL_BEAM_T + 2.5, 2.6, 2.5, "MAT_Steel", xf=T_CAL)
    return make_obj("Caliper_Fixed", mb, T_CAL @ Vector((0, 0, 0)), root)


# ======================================================================= штангенрейсмас
def build_hg_fixed(root):
    mb = MB()
    mb.add(p_prism(rrect(33, 118, 117, 192, 5), ZB, ZB + 9, 1.0, 1), "MAT_HG_Base_Iron", tile=80)
    mb.add(p_prism(rrect(37, 122, 113, 188, 4), ZB + 9, ZB + 30, 2.0, 2), "MAT_HG_Base_Iron", tile=80)
    x0, x1, y0, y1 = HG_COL
    mb.add(p_box(x0, x1, y0, y1, HG_COL_Z[0], HG_COL_Z[1], 0.4, 1), "MAT_Stainless", tile=60)
    z0, z1 = HG_COL_DECAL_Z
    mb.add(p_decal(rect(x0, z0, x1, z1), x0, x1, z0, z1, 0.03), "MAT_HG_Column_Face", xf=T(0, y0, 0) @ FRONT, uv="none")
    mb.add(p_box(x0 - 0.6, x1 + 0.6, y0 - 0.6, y1 + 0.6, HG_COL_Z[1] - 4, HG_COL_Z[1] + 1, 0.6, 2), "MAT_Plastic_Black")
    # нижний упор рамки — хомут на колонне
    zt = HG_FRAME_Z0
    mb.add(p_box(56, 94, 151.5, 168, zt - 18, zt, 1.0, 1), "MAT_Steel_Black")
    mb.add(p_prism(gear(3.4, 3.0, 16), 0, 5), "MAT_Knurl", xf=T(94, 160, zt - 9) @ Ry(90))
    return make_obj("HeightGauge_Fixed", mb, (HG_X, HG_Y, ZB), root)


def build_z_axis(root):
    za = empty("Z_Axis", (0, 0, 0), root, 0.06)
    za["param"] = "d"
    za["offset_m"] = "d/1000"
    z0 = HG_FRAME_Z0
    sm = MB()
    sm.add(p_box(51, 99, 133, 155, z0, z0 + 90, 3.0, 3), "MAT_HG_Frame")
    sm.add(p_box(51, 58, 154, 165, z0, z0 + 90, 1.0, 1), "MAT_HG_Frame")
    sm.add(p_box(92, 99, 154, 165, z0, z0 + 90, 1.0, 1), "MAT_HG_Frame")
    sm.add(p_box(51, 99, 165, 171, z0, z0 + 90, 1.5, 2), "MAT_HG_Frame")
    fx0, fx1, fz0, fz1 = HG_FACE
    sm.add(p_decal(rect(fx0, fz0, fx1, fz1), fx0, fx1, fz0, fz1, 0.03), "MAT_HG_Frame_Face", xf=T(0, 133, 0) @ FRONT, uv="none")
    bx0, bx1 = HG_BTN_X
    for t, z in HG_BUTTONS:
        sm.add(p_box(bx0 + 0.4, bx1 - 0.4, 131.8, 133.2, z - 2.0, z + 2.0, 0.8, 2), "MAT_HG_Button")
    # узел микроподачи над рамкой
    sm.add(p_box(54, 96, 140, 170, z0 + 102, z0 + 118, 1.0, 1), "MAT_Steel")
    sm.add(p_cyl(2.2, z0 + 88, z0 + 104, 16), "MAT_Steel", xf=T(88, 146, 0))
    sm.add(p_prism(gear(4.0, 3.5, 18), 0, 6), "MAT_Knurl", xf=T(96, 155, z0 + 110) @ Ry(90))
    # стопорный винт рамки (слева)
    sm.add(p_prism(gear(4.0, 3.5, 18), 0, 6), "MAT_Knurl", xf=T(51, 146, z0 + 80) @ Ry(-90))
    hs = make_obj("HeightGauge_Slider", sm, (HG_X, 152, z0), za)

    # маховик микроподачи (ось вращения — мировая X)
    knob_c = Vector((103.0, 146.0, z0 + 48.0))
    km = MB()
    km.add(p_cyl(3.0, -4.0, 0.0, 16), "MAT_Steel", xf=T(*knob_c) @ Ry(90))
    km.add(p_prism(gear(10.0, 9.3, 40), 0.0, 7.0, 0.3, 1), "MAT_Knurl", xf=T(*knob_c) @ Ry(90))
    km.add(p_cyl(6.0, 6.9, 7.4, 24), "MAT_Steel", xf=T(*knob_c) @ Ry(90))
    make_obj("HeightGauge_Knob", km, knob_c, hs)

    dx0, dx1, dz0, dz1 = HG_DISP
    dm = MB().add(p_decal(rect(dx0, dz0, dx1, dz1), dx0, dx1, dz0, dz1, 0.23), "MAT_Display_HeightGauge",
                  xf=T(0, 133, 0) @ FRONT, uv="none")
    make_obj("Display_HeightGauge", dm, ((dx0 + dx1) / 2, 133 - 0.23, (dz0 + dz1) / 2), hs)

    # кронштейн СТЭФ (Г-образный, с лапкой под 2 винта М4)
    shelf_top = z0
    prof = [(150, shelf_top), (10, shelf_top), (10, Z0 + 20), (-15, Z0 + 20), (-15, Z0 + 10), (20, Z0 + 10),
            (20, shelf_top - 10), (150, shelf_top - 10)]
    bm_ = MB().add(p_prism(prof, 55, 95, 0.5, 1), "MAT_STEF", xf=YZX, tile=100)
    for x in (65, 85):
        socket_screw(bm_, x, -3, Z0 + 20, 3.5, 4.0, "MAT_Steel")
    make_obj("Bracket_Upper", bm_, (75, 70, shelf_top - 10), hs)

    pm = MB().add(p_box(0, 150, -75, 75, Z0, Z0 + 10, 0.5, 1), "MAT_Plate_Upper", tile=150, uv_xf=T(0, 75, 0))
    make_obj("Plate_Upper", pm, (75, 0, Z0), hs)
    tz = Z0 + 5
    tm = MB().add(p_tab(130, 150, -85, -73, tz - 1, tz + 1, (140, -80), 2.0), "MAT_Brass")
    make_obj("Tab_Upper", tm, (140, -79, tz), hs)
    clip, upper_end = build_clip("Clip_Upper", (140, -80, tz), "MAT_Clip_Red", hs)
    return za, upper_end


# ======================================================================= LCR-метр
XF_LCR = T(420.0, -56.0, 0.0) @ Rx(-20)        # опирается на задний нижний край и подставку
FRONTF = T(-LCR_W / 2, -LCR_D, 0) @ FRONT        # координаты лица: x 0..92, y 0..176, z — к студенту


CABLE_DY = 4.0      # полуразнос выходов кабелей на колодке, мм
CABLE_EXIT = Vector((-1, 0, 0))   # направление выхода кабеля из хвостовика (уточняется в build_lcr)


def build_lcr(root):
    F = XF_LCR @ FRONTF
    mb = MB()
    mb.add(p_prism(rrect(0, 0, LCR_W, LCR_H, 9.0, 6), -LCR_D, 0, 1.6, 2), "MAT_LCR_Body", xf=F, uv="none")
    mb.add(p_box(-1.0, LCR_W + 1.0, 169.5, LCR_H + 1.5, -LCR_D - 1, 1.0, 3.0, 3), "MAT_LCR_Blue", xf=F, tile=60)
    for x0 in (-1.3, LCR_W - 0.7):
        mb.add(p_box(x0, x0 + 2.0, 28, 126, -LCR_D + 5, -5, 0.8, 2), "MAT_LCR_Blue", xf=F, tile=51.2)
    mb.add(p_decal(rrect(0.6, 0.6, LCR_W - 0.6, LCR_H - 0.6, 8.4, 6), 0, LCR_W, 0, LCR_H, 0.05),
           "MAT_LCR_Panel", xf=F, uv="none")
    # гнёзда
    jm = {"red": "MAT_Jack_Red", "green": "MAT_Jack_Green", "gray": "MAT_Jack_Gray"}
    for x, y, col in LCR_JACKS:
        mb.add(p_lathe([(0, 0), (6.6, 0), (6.6, 2.0), (6.0, 2.6), (4.0, 2.6), (3.8, 0.8), (0, 0.8)], 32),
               jm[col], xf=F @ T(x, y, 0), uv="none")
        mb.add(p_cyl(1.3, 0.8, 2.0, 12), "MAT_Gold", xf=F @ T(x, y, 0))
    # колодка зажимов Кельвина (PUSH)
    ax0, ax1, ay0, ay1 = LCR_ADAPTER
    mb.add(p_box(ax0, ax1, ay0, ay1, 0, 13, 2.0, 2), "MAT_LCR_Body", xf=F)
    mb.add(p_box(ax1 - 14, ax1 - 2, ay0 + 3, ay1 - 3, 12.9, 13.4, 0.4, 1), "MAT_Plastic_Black", xf=F)
    mb.add(p_decal(rect(ax0 + 2, ay0 + 2, ax1 - 16, ay1 - 2), ax0 + 2, ax1 - 16, ay0 + 2, ay1 - 2, 13.03), "MAT_LCR_Adapter", xf=F, uv="none")
    for dy in (-CABLE_DY, CABLE_DY):
        mb.add(p_lathe([(0, 0), (3.4, 0), (3.4, 3), (2.7, 9), (0, 9)], 20), "MAT_Cable_Gray",
               xf=F @ T(ax0, (ay0 + ay1) / 2 + dy, 6.5) @ Ry(-90), uv="none")
    # откидная подставка
    gam = 40.0
    L = 120.0 * math.cos(math.radians(20)) / math.cos(math.radians(gam - 20)) + 1.5
    S = XF_LCR @ T(0, 1.8, 120) @ Rx(gam)
    mb.add(p_box(-24, 24, -1.8, 1.8, -L, 0, 0.8, 1), "MAT_LCR_Body", xf=S)
    mb.add(p_box(-24, 24, -2.4, 2.4, -L, -L + 6, 1.0, 1), "MAT_Rubber_Black", xf=S)
    mb.add(p_cyl(2.6, -25, 25, 16), "MAT_LCR_Body", xf=XF_LCR @ T(0, 1.8, 120) @ Ry(90))
    lcr = make_obj("LCR_Meter", mb, XF_LCR @ Vector((0, -LCR_D / 2, 0)), root)

    # дисплей
    sx0, sy0, sx1, sy1 = LCR_SCREEN
    dm = MB().add(p_decal(rect(sx0, sy0, sx1, sy1), sx0, sx1, sy0, sy1, 0.25), "MAT_Display_LCR", xf=F, uv="none")
    make_obj("Display_LCR", dm, F @ Vector(((sx0 + sx1) / 2, (sy0 + sy1) / 2, 0.25)), lcr)

    # кнопки — отдельные меши
    N = LCR_ATLAS_N
    names = []
    for i, (name, label, cx, cy, w, h, kind) in enumerate(LCR_BUTTONS):
        r = min(w, h) * (0.42 if kind == "arrow" else 0.3)
        P = p_prism(rrect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, r, 4), 0, 1.6, 0.45, 2)
        uvl = P.loops.layers.uv.new("UVMap")
        col, row = i % N, i // N
        sc, sr = (N * N - 1) % N, (N * N - 1) // N
        P.normal_update()
        for f in P.faces:
            top = f.normal.z > 0.5
            for l in f.loops:
                c = l.vert.co
                if top:
                    u = (c.x - (cx - w / 2)) / w
                    v = (c.y - (cy - h / 2)) / h
                    u = min(max(u, 0.02), 0.98)
                    v = min(max(v, 0.02), 0.98)
                    l[uvl].uv = ((col + u) / N, 1.0 - (row + 1 - v) / N)
                else:
                    l[uvl].uv = ((sc + 0.5) / N, 1.0 - (sr + 0.5) / N)
        bm_ = MB().add(P, "MAT_LCR_Button", xf=F, uv="none")
        nm = "LCR_Btn_" + name
        make_obj(nm, bm_, F @ Vector((cx, cy, 1.6)), lcr)
        names.append(nm)
    global CABLE_EXIT
    CABLE_EXIT = (F @ Vector((ax0 - 9, 0, 6.5)) - F @ Vector((ax0, 0, 6.5))).normalized()
    start_u = F @ Vector((ax0 - 9, (ay0 + ay1) / 2 + CABLE_DY, 6.5))
    start_l = F @ Vector((ax0 - 9, (ay0 + ay1) / 2 - CABLE_DY, 6.5))
    return lcr, names, start_u, start_l


# ======================================================================= кабели (с морф-таргетами)
def fillet_path(pts, radii, n_line=10, n_arc=18):
    """Ломаная со скруглёнными углами: прямые участки + дуги окружности заданного радиуса.
    Число точек на каждом участке фиксировано, поэтому у морф-состояний с одинаковым числом
    вершин ломаной точки соответствуют друг другу по участкам (стояк — стояку, трасса — трассе)."""
    P = [Vector(p) for p in pts]
    arcs = []
    for i in range(1, len(P) - 1):
        a, b = P[i] - P[i - 1], P[i + 1] - P[i]
        la, lb = a.length, b.length
        a.normalize()
        b.normalize()
        th = math.acos(max(-1.0, min(1.0, a.dot(b))))
        if th < 1e-4:
            arcs.append([P[i]] * (n_arc + 1))
            continue
        # крайний участок отдаётся одному углу почти целиком (остаётся короткий прямой выход)
        ka = 0.85 if i == 1 else 0.45
        kb = 0.85 if i == len(P) - 2 else 0.45
        t = min(radii[i - 1] * math.tan(th / 2), ka * la, kb * lb)
        r = t / math.tan(th / 2)
        S = P[i] - a * t
        m = (b - a * a.dot(b)).normalized()
        C = S + m * r
        arcs.append([C - m * (r * math.cos(f)) + a * (r * math.sin(f))
                     for f in (th * k / n_arc for k in range(n_arc + 1))])
    out, prev = [], P[0]
    for arc in arcs:
        out += [prev.lerp(arc[0], k / n_line) for k in range(n_line)]
        out += arc[:-1]
        prev = arc[-1]
    out += [prev.lerp(P[-1], k / n_line) for k in range(n_line)]
    out.append(P[-1])
    return out


def ribbon(center, n0, off):
    """Смещение осевой линии на off вдоль нормали, переносимой параллельно (без кручения).
    Даёт пару кабелей, идущих рядом с постоянным расстоянием между осями."""
    out, nrm = [], n0.copy()
    for i, p in enumerate(center):
        t = (center[min(i + 1, len(center) - 1)] - center[max(i - 1, 0)]).normalized()
        nrm = (nrm - t * nrm.dot(t)).normalized()
        out.append(p + nrm * off)
    return out


def tube(pts, r, sides):
    verts = []
    t0 = (pts[1] - pts[0]).normalized()
    nrm = t0.orthogonal().normalized()
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        nrm = (nrm - t * nrm.dot(t)).normalized()
        bin_ = t.cross(nrm)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(p + (nrm * math.cos(a) + bin_ * math.sin(a)) * r)
    verts.append(pts[0])
    verts.append(pts[-1])
    return verts


def tube_faces(n, sides):
    faces = []
    for i in range(n - 1):
        for k in range(sides):
            a = i * sides + k
            b = i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    c0, c1 = n * sides, n * sides + 1
    for k in range(sides):
        faces.append((c0, (k + 1) % sides, k))
        faces.append((c1, (n - 1) * sides + k, (n - 1) * sides + (k + 1) % sides))
    return faces


def build_cable(name, mat_name, start, paths, key_name, root, r=2.3, sides=10):
    """paths: точки оси кабеля для базового состояния и для морфа (одинаковое число точек)."""
    origin = Vector(start)
    n = len(paths[0])
    assert all(len(p) == n for p in paths)
    states = [tube(p, r, sides) for p in paths]
    me = bpy.data.meshes.new(name)
    me.from_pydata([(v - origin) * MM for v in states[0]], [], tube_faces(n, sides))
    me.materials.append(MATS[mat_name])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    place(ob, origin, root)
    ob.shape_key_add(name="Basis", from_mix=False)
    sk = ob.shape_key_add(name=key_name, from_mix=False)
    for i, v in enumerate(states[1]):
        sk.data[i].co = (v - origin) * MM
    return ob


def build_cables(root, start_u, start_l, upper_end, lower_end):
    # От колодки до стола и дальше по столу кабели идут парой («лентой») с постоянным
    # расстоянием между осями 8 мм: прямой выход из хвостовиков, концентрические изгибы вниз,
    # на стол и вдоль дорожки Y = BUNDLE_Y. Красный (верхний выход) — внутренний, т. е. сзади.
    # У X = 200 пара расходится: красный поднимается к зажиму верхней пластины (X = 140),
    # чёрный продолжает влево к зажиму нижней. Изгибы — дуги окружности (радиусы в мм).
    su, sl = Vector(start_u), Vector(start_l)
    ex = CABLE_EXIT
    ue, le = Vector(upper_end), Vector(lower_end)
    ZT, BUNDLE_Y, X_SPLIT = 2.3, -230.0, 200.0
    c0 = (su + sl) / 2
    n0 = (su - sl).normalized()           # от чёрного выхода к красному
    off = (su - sl).length / 2            # 4 мм
    # нормаль после изгиба вниз горизонтальна; дорожка с колодки идёт перпендикулярно ей
    A1 = c0 + ex * 20
    Z = Vector((0, 0, 1))
    q = ex.rotation_difference(-Z)
    n1 = q @ n0
    H = Z.cross(n1).normalized()
    if H.y > 0:
        H = -H
    A2 = Vector((A1.x, A1.y, ZT))
    L = (BUNDLE_Y - A2.y) / H.y
    A3 = A2 + H * L
    A4 = Vector((X_SPLIT, BUNDLE_Y, ZT))
    center = fillet_path([c0, A1, A2, A3, A4], [12, 18, 45], n_line=8, n_arc=16)
    red_b = ribbon(center, n0, off)[:-1]
    blk_b = ribbon(center, n0, -off)[:-1]
    yr, yb = red_b[-1].y, blk_b[-1].y      # дорожки после разделения

    def tail(p0, x, y, e):
        # дорожка -> подъём наклонной прямой -> одна плавная дуга -> короткий прямой вход в хвостовик зажима
        pts = [p0, (x, y, ZT), (x, -203, e.z - 2), tuple(e)]
        return fillet_path(pts, [30, 36], n_line=8, n_arc=20)

    def upper(dz):
        e = ue + Vector((0, 0, dz))
        return red_b + tail(red_b[-1] + Vector((-1e-3, 0, 0)), e.x, yr, e)

    def lower(dx):
        e = le + Vector((dx, 0, 0))
        return blk_b + tail(blk_b[-1] + Vector((-1e-3, 0, 0)), e.x, yb, e)

    cu = build_cable("Cable_Upper", "MAT_Cable_Red", start_u, [upper(0), upper(50)], "d50", root)
    cl = build_cable("Cable_Lower", "MAT_Cable_Black", start_l, [lower(0), lower(-150)], "x0", root)
    cu["morph"] = "d50: weight = d / 50"
    cl["morph"] = "x0: weight = (150 - x) / 150"
    return cu, cl


# ======================================================================= сборка
def clean():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.images):
        for x in list(coll):
            coll.remove(x)


def build():
    global COLL
    clean()
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.unit_settings.length_unit = "MILLIMETERS"
    COLL = sc.collection
    build_materials()
    root = empty("Rig_Root", (0, 0, 0), None, 0.1)
    build_table(root)
    build_base(root)
    build_rail(root)
    xa, lower_end = build_x_axis(root)
    build_caliper_fixed(root)
    build_hg_fixed(root)
    za, upper_end = build_z_axis(root)
    dm = MB().add(p_box(0, 150, -75, 75, Z0, Z0 + 1), "MAT_Dielectric", tile=150, uv_xf=T(0, 75, 0))
    diel = make_obj("Dielectric_Slab", dm, (75, 0, Z0), root)
    diel["default_visible"] = False
    diel.hide_render = True
    lcr, btn_names, su, sl = build_lcr(root)
    build_cables(root, su, sl, upper_end, lower_end)
    # камера студента
    cam_d = bpy.data.cameras.new("Cam_Student")
    cam_d.lens_unit = "FOV"
    cam_d.sensor_fit = "HORIZONTAL"
    cam_d.angle = math.radians(40)
    cam_d.clip_start = 0.01
    cam_d.clip_end = 20
    cam = bpy.data.objects.new("Cam_Student", cam_d)
    COLL.objects.link(cam)
    place(cam, (0, -650, 450), root)
    look_at(cam, Vector((70, 0, 105)) * MM)
    sc.camera = cam
    return dict(root=root, xa=xa, za=za, buttons=btn_names, diel=diel)


def look_at(ob, target):
    bpy.context.view_layer.update()
    loc = ob.matrix_world.translation
    q = (target - loc).to_track_quat("-Z", "Y")
    ob.rotation_euler = q.to_euler()


# ======================================================================= состояние, освещение, рендер
def set_state(x, d):
    xa = bpy.data.objects["X_Axis"]
    za = bpy.data.objects["Z_Axis"]
    xa.location.x = (x - 150.0) * MM
    za.location.z = d * MM
    bpy.data.objects["Cable_Lower"].data.shape_keys.key_blocks["x0"].value = (150.0 - x) / 150.0
    bpy.data.objects["Cable_Upper"].data.shape_keys.key_blocks["d50"].value = d / 50.0
    bpy.context.view_layer.update()


def setup_world_and_lights():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("World") if not sc.world else sc.world
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    sl = os.path.join(os.path.dirname(bpy.app.binary_path), "%d.%d" % bpy.app.version[:2],
                      "datafiles", "studiolights", "world", "interior.exr")
    if os.path.exists(sl):
        env.image = bpy.data.images.load(sl, check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.35

    def area(name, loc, target, power, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = power
        ld.size = size
        ob = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(ob)
        ob.location = Vector(loc) * MM
        look_at(ob, Vector(target) * MM)
        return ob
    area("Light_Key", (-500, -900, 1100), (80, 0, 100), 130, 1.2)
    area("Light_Fill", (1100, -500, 600), (200, 0, 80), 40, 1.0)
    area("Light_Rim", (-200, 900, 900), (80, 100, 150), 70, 1.0)


def setup_render(quick):
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except Exception:
            continue
    sc.render.resolution_x = 1600
    sc.render.resolution_y = 1000
    sc.render.resolution_percentage = 60 if quick else 100
    ee = sc.eevee
    for attr, val in (("taa_render_samples", 24 if quick else 96), ("use_raytracing", True),
                      ("use_shadows", True), ("use_gtao", True)):
        try:
            setattr(ee, attr, val)
        except Exception:
            pass
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
        sc.view_settings.exposure = -0.4
    except Exception:
        pass


PREVIEW_NODES = []


def display_previews(tag):
    for n in PREVIEW_NODES:
        n.id_data.nodes.remove(n)
    PREVIEW_NODES.clear()
    for mname, f in (("MAT_Display_LCR", "lcr"), ("MAT_Display_HeightGauge", "hg"), ("MAT_Display_Caliper", "cal")):
        m = MATS.get(mname) or bpy.data.materials[mname]
        nt = m.node_tree
        p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TEX, "preview", "%s_%s.png" % (f, tag)), check_existing=True)
        nt.links.new(t.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = 0.9 if f == "lcr" else 0.55
        PREVIEW_NODES.append(t)


def cam(name, loc, target, fov=None, ortho=None, lens=None):
    cd = bpy.data.cameras.new(name)
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho
    else:
        cd.lens_unit = "FOV"
        cd.sensor_fit = "HORIZONTAL"
        cd.angle = math.radians(fov)
    cd.clip_start = 0.005
    cd.clip_end = 20
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc) * MM
    look_at(ob, Vector(target) * MM)
    return ob


def render(camobj, path):
    sc = bpy.context.scene
    sc.camera = camobj
    sc.render.filepath = path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print("render", path)


def do_renders(mode, quick):
    R = os.path.join(EXPORT, "renders")
    student = bpy.data.objects["Cam_Student"]
    jobs = []
    if mode in ("all", "final"):
        jobs += [
            ("front", student, 120, 5, "x120_d5"),
            ("iso", cam("RC_iso", (950, -980, 820), (90, 10, 120), 34), 120, 5, "x120_d5"),
            ("top", cam("RC_top", (110, 20, 1800), (110, 20.5, 0), ortho=0.80), 120, 5, "x120_d5"),
            ("zero_d", cam("RC_zero", (-70, -300, 150), (45, -75, 104), 22), 150, 0, "zero"),
            ("x_150_d_5", cam("RC_x150", (-330, -520, 380), (75, 0, 110), 34), 150, 5, "x150_d5"),
        ]
    if mode in ("all", "dev"):
        D = "dev"
        jobs += [
            (D + "/lcr", cam("RC_lcr", (430, -560, 230), (420, -60, 80), 26), 120, 5, "x120_d5"),
            (D + "/caliper", cam("RC_cal", (30, -360, 280), (30, -110, 75), 42), 120, 5, "x120_d5"),
            (D + "/hg", cam("RC_hg", (60, -260, 330), (80, 120, 200), 40), 120, 5, "x120_d5"),
            (D + "/carriage", cam("RC_car", (240, -260, 160), (40, -20, 85), 40), 60, 20, "x120_d5"),
            (D + "/x0_d50", cam("RC_x0", (500, -700, 500), (0, 0, 120), 40), 0, 50, "x120_d5"),
            (D + "/top_x0_d50", cam("RC_top2", (110, -60, 1800), (110, -59.5, 0), ortho=0.80), 0, 50, "x120_d5"),
            (D + "/cables_lcr", cam("RC_cab", (250, -420, 200), (360, -120, 20), 36), 120, 5, "x120_d5"),
            (D + "/cables_lcr_side", cam("RC_cab2", (230, -260, 110), (370, -100, 25), 34), 120, 5, "x120_d5"),
            (D + "/clip_upper", cam("RC_clipu", (20, -380, 240), (130, -185, 80), 36), 120, 5, "x120_d5"),
            (D + "/clip_lower", cam("RC_clipl", (130, -380, 240), (0, -185, 75), 36), 120, 5, "x120_d5"),
        ]
    for name, c, x, d, tag in jobs:
        set_state(x, d)
        display_previews(tag)
        render(c, os.path.join(R, name + ".png"))
    set_state(150, 0)


# ======================================================================= экспорт и nodes.json
def g(v):
    """Блендер (Z вверх, мм или м) -> glTF (Y вверх)."""
    return [round(v[0], 6), round(v[2], 6), round(-v[1], 6)]


def write_nodes_json(info):
    knob = bpy.data.objects["HeightGauge_Knob"].matrix_world.translation
    disp = {}
    for n, m, asp, px in (("Display_LCR", "MAT_Display_LCR", None, (320, 240)),
                          ("Display_HeightGauge", "MAT_Display_HeightGauge", None, (300, 100)),
                          ("Display_Caliper", "MAT_Display_Caliper", None, (300, 100))):
        ob = bpy.data.objects[n]
        vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
        uvs = ob.data.uv_layers.active.data
        # ширина/высота по UV-направлениям
        loops = ob.data.loops
        pu = {}
        for li, l in enumerate(loops):
            pu[l.vertex_index] = tuple(uvs[li].uv)
        def find(u, v):
            return next(vs[i] for i, uv in pu.items() if abs(uv[0] - u) < 1e-3 and abs(uv[1] - v) < 1e-3)
        w = (find(1, 0) - find(0, 0)).length
        h = (find(0, 1) - find(0, 0)).length
        disp[n] = {"material": m, "aspect": round(w / h, 3), "size_m": [round(w, 5), round(h, 5)],
                   "px_hint": list(px), "center_m": g(ob.matrix_world.translation),
                   "uv": "0..1, U вправо, V вверх (как видит студент)"}
    data = {
        "units": "m",
        "up": "+Y (glTF)",
        "zero_state": {"x_mm": 150, "d_mm": 0},
        "axes": {
            "X_Axis": {"type": "translate", "axis": [1, 0, 0], "param": "x",
                       "offset_m_at_param": "x/1000 - 0.150", "range_param_mm": [0, 150]},
            "Z_Axis": {"type": "translate", "axis": [0, 1, 0], "param": "d",
                       "offset_m_at_param": "d/1000", "range_param_mm": [0, 50]},
            "HeightGauge_Knob": {"type": "rotate", "axis": [1, 0, 0], "pivot_m": g(knob),
                                 "note": "ось маховика микроподачи, pivot узла совпадает с осью; например 1 оборот = 1 мм"},
        },
        "morphs": {
            "Cable_Lower": {"target": "x0", "weight": "(150 - x) / 150",
                            "note": "кабель нижней пластины: 0 при x = 150, 1 при x = 0"},
            "Cable_Upper": {"target": "d50", "weight": "d / 50",
                            "note": "кабель верхней пластины: 0 при d = 0, 1 при d = 50"},
        },
        "plates": {
            "Plate_Upper": {"size_m": [0.150, 0.010, 0.150], "working_face": "bottom", "material": "MAT_Plate_Upper",
                            "pivot": "центр нижней грани", "pivot_m_zero": g(bpy.data.objects["Plate_Upper"].matrix_world.translation)},
            "Plate_Lower": {"size_m": [0.150, 0.010, 0.150], "working_face": "top", "material": "MAT_Plate_Lower",
                            "pivot": "центр верхней грани", "pivot_m_zero": g(bpy.data.objects["Plate_Lower"].matrix_world.translation)},
        },
        "dielectric": {"node": "Dielectric_Slab", "material": "MAT_Dielectric", "default_visible": False,
                       "pivot": "center of bottom face", "size_m": [0.150, 0.001, 0.150],
                       "pivot_m": g(bpy.data.objects["Dielectric_Slab"].matrix_world.translation),
                       "note": "толщина 1 мм по glTF Y — масштабировать по Y до d"},
        "displays": disp,
        "clickable": ["Carriage_Handle", "HeightGauge_Knob"] + info["buttons"],
        "camera": "Cam_Student",
        "materials": sorted(m.name for m in bpy.data.materials if m.users and m.name.startswith("MAT_")),
    }
    with open(os.path.join(EXPORT, "nodes.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def export(info):
    set_state(150, 0)
    path = os.path.join(EXPORT, "setup.glb")
    bpy.ops.object.select_all(action="DESELECT")
    kw = dict(filepath=path, export_format="GLB", export_apply=True, export_cameras=True,
              export_extras=True, export_yup=True, export_lights=False, export_morph=True)
    bpy.ops.export_scene.gltf(**kw)
    print("glb", os.path.getsize(path))
    write_nodes_json(info)


def cable_clearance():
    """Минимальное расстояние между осями кабелей по сетке (x, d) с учётом морфов, мм."""
    def centers(name):
        ob = bpy.data.objects[name]
        kb = ob.data.shape_keys.key_blocks
        sides, out = 10, []
        for k in (kb[0], kb[1]):
            co = [ob.matrix_world.to_3x3() @ v.co * 1000 + ob.matrix_world.translation * 1000 for v in k.data]
            n = (len(co) - 2) // sides
            out.append([sum(co[i * sides:(i + 1) * sides], Vector()) / sides for i in range(n)])
        return out
    set_state(150, 0)
    U0, U1 = centers("Cable_Upper")
    L0, L1 = centers("Cable_Lower")
    worst = (1e9, None)
    for x in range(0, 151, 25):
        for d in range(0, 51, 10):
            wl, wu = (150 - x) / 150, d / 50
            U = [a.lerp(b, wu) for a, b in zip(U0, U1)]
            L = [a.lerp(b, wl) for a, b in zip(L0, L1)]
            for p in U[8:]:          # без самых первых точек у прибора (там разнос задан колодкой)
                for q in L[8:]:
                    dd = (p - q).length
                    if dd < worst[0]:
                        worst = (dd, (x, d, tuple(round(c) for c in p)))
    # у самой колодки
    near = min((U0[i] - L0[i]).length for i in range(8))
    print("CABLE_CLEARANCE min_axis_dist=%.1f mm at x,d,pt=%s ; near_adapter=%.1f mm (диаметр кабеля 4.6)" % (worst[0], worst[1], near))


def stats():
    tri = 0
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            ob.data.calc_loop_triangles()
            tri += len(ob.data.loop_triangles)
    print("TRIANGLES", tri)


if __name__ == "__main__":
    quick = bool(arg("--quick", False))
    mode = arg("--render", "dev")
    info = build()
    setup_world_and_lights()
    stats()
    cable_clearance()
    set_state(150, 0)
    if not arg("--no-export", False):
        export(info)
        try:
            bpy.ops.file.pack_all()
        except Exception as e:
            print("pack_all:", e)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(EXPORT, "setup.blend"))
    setup_render(quick)
    if mode != "none":
        do_renders(mode, quick)
    print("DONE")
