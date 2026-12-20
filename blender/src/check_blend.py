# -*- coding: utf-8 -*-
"""Геометрические проверки в setup.blend (чек-лист SPEC разд. 7)."""
import bpy, sys, os
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_scene import set_state
O = bpy.data.objects
def bb(n):
    ob = O[n]
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    return [min(v[i] for v in vs) * 1000 for i in range(3)], [max(v[i] for v in vs) * 1000 for i in range(3)]
def r(v): return [round(x, 3) for x in v]
res = {}
set_state(150, 0)
res["d0_upper_bottom"] = r(bb("Plate_Upper")[0])[2]; res["d0_lower_top"] = r(bb("Plate_Lower")[1])[2]
res["d0_bracket_min_z"] = r(bb("Bracket_Upper")[0])[2]
res["x150_upper_x"] = [r(bb("Plate_Upper")[0])[0], r(bb("Plate_Upper")[1])[0]]
res["x150_lower_x"] = [r(bb("Plate_Lower")[0])[0], r(bb("Plate_Lower")[1])[0]]
res["pivot_upper"] = r(O["Plate_Upper"].matrix_world.translation * 1000)
res["pivot_lower"] = r(O["Plate_Lower"].matrix_world.translation * 1000)
set_state(0, 50)
res["x0_lower_x"] = [r(bb("Plate_Lower")[0])[0], r(bb("Plate_Lower")[1])[0]]
res["x0_carriage_x"] = [r(bb("Carriage")[0])[0], r(bb("Carriage")[1])[0]]
res["x0_caliper_slider_x"] = [r(bb("Caliper_Slider")[0])[0], r(bb("Caliper_Slider")[1])[0]]
res["d50_upper_bottom"] = r(bb("Plate_Upper")[0])[2]
res["d50_hg_slider_top"] = r(bb("HeightGauge_Slider")[1])[2]
res["column_top"] = r(bb("HeightGauge_Fixed")[1])[2]
set_state(150, 0)
res["x150_caliper_slider_x"] = [r(bb("Caliper_Slider")[0])[0], r(bb("Caliper_Slider")[1])[0]]
res["caliper_beam_x"] = [r(bb("Caliper_Fixed")[0])[0], r(bb("Caliper_Fixed")[1])[0]]
nonapplied = [o.name for o in O if o.type == "MESH" and (any(abs(a) > 1e-6 for a in o.rotation_euler) or any(abs(s - 1) > 1e-6 for s in o.scale))]
res["mesh_with_rot_or_scale"] = nonapplied
print("CHECK", res)
