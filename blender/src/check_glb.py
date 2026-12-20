# -*- coding: utf-8 -*-
"""Проверка setup.glb: имена узлов, материалы, иерархия, морфы. python check_glb.py setup.glb"""
import json, struct, sys
p = sys.argv[1]
b = open(p, "rb").read()
magic, ver, ln = struct.unpack("<4sII", b[:12])
clen, ctype = struct.unpack("<I4s", b[12:20])
g = json.loads(b[20:20 + clen])
nodes = g["nodes"]
names = [n.get("name") for n in nodes]
parent = {}
for i, n in enumerate(nodes):
    for c in n.get("children", []):
        parent[c] = i
need_tree = {
    "Rig_Root": None, "Table": "Rig_Root", "Base": "Rig_Root", "Rail": "Rig_Root", "X_Axis": "Rig_Root",
    "Carriage": "X_Axis", "Carriage_Handle": "Carriage", "Plate_Lower": "Carriage", "Tab_Lower": "Carriage",
    "Clip_Lower": "Carriage", "Caliper_Slider": "Carriage", "Display_Caliper": "Caliper_Slider",
    "Caliper_Fixed": "Rig_Root", "HeightGauge_Fixed": "Rig_Root", "Z_Axis": "Rig_Root",
    "HeightGauge_Slider": "Z_Axis", "HeightGauge_Knob": "HeightGauge_Slider", "Display_HeightGauge": "HeightGauge_Slider",
    "Bracket_Upper": "HeightGauge_Slider", "Plate_Upper": "HeightGauge_Slider", "Tab_Upper": "HeightGauge_Slider",
    "Clip_Upper": "HeightGauge_Slider", "Dielectric_Slab": "Rig_Root", "LCR_Meter": "Rig_Root",
    "Display_LCR": "LCR_Meter", "Cable_Upper": "Rig_Root", "Cable_Lower": "Rig_Root", "Cam_Student": "Rig_Root",
}
errs = []
for n, par in need_tree.items():
    if n not in names:
        errs.append("нет узла " + n); continue
    i = names.index(n)
    pn = names[parent[i]] if i in parent else None
    if pn != par:
        errs.append("%s: родитель %s, ожидался %s" % (n, pn, par))
btn = [n for n in names if n and n.startswith("LCR_Btn_")]
for n in btn:
    if names[parent[names.index(n)]] != "LCR_Meter":
        errs.append(n + " не под LCR_Meter")
mats = [m["name"] for m in g["materials"]]
need_m = ["MAT_Plate_Upper", "MAT_Plate_Lower", "MAT_Dielectric", "MAT_STEF", "MAT_Base_Alu", "MAT_Steel", "MAT_Brass",
          "MAT_Table_Top", "MAT_Table_Frame", "MAT_Display_LCR", "MAT_Display_HeightGauge", "MAT_Display_Caliper"]
for m in need_m:
    if m not in mats:
        errs.append("нет материала " + m)
# отдельные материалы пластин
def node_mats(n):
    m = g["meshes"][nodes[names.index(n)]["mesh"]]
    return sorted({g["materials"][p["material"]]["name"] for p in m["primitives"]})
for n, m in (("Plate_Upper", "MAT_Plate_Upper"), ("Plate_Lower", "MAT_Plate_Lower"), ("Dielectric_Slab", "MAT_Dielectric"),
             ("Display_LCR", "MAT_Display_LCR"), ("Display_HeightGauge", "MAT_Display_HeightGauge"), ("Display_Caliper", "MAT_Display_Caliper")):
    if node_mats(n) != [m]:
        errs.append("%s: материалы %s" % (n, node_mats(n)))
diel = g["materials"][mats.index("MAT_Dielectric")]
morph = {}
for n in ("Cable_Upper", "Cable_Lower"):
    m = g["meshes"][nodes[names.index(n)]["mesh"]]
    morph[n] = m.get("extras", {}).get("targetNames")
cam = [n for n in nodes if "camera" in n]
xa = nodes[names.index("X_Axis")]; za = nodes[names.index("Z_Axis")]
tris = 0
for m in g["meshes"]:
    for p in m["primitives"]:
        tris += g["accessors"][p["indices"]]["count"] // 3
print(json.dumps({
    "nodes": len(nodes), "buttons": btn, "materials": len(mats), "dielectric_alpha": diel.get("alphaMode"),
    "morphs": morph, "cameras": [c["name"] for c in cam], "X_Axis_t": xa.get("translation"), "Z_Axis_t": za.get("translation"),
    "images": [(i.get("name"), i.get("mimeType")) for i in g.get("images", [])], "triangles": tris,
    "dielectric_extras": nodes[names.index("Dielectric_Slab")].get("extras"),
    "errors": errs}, ensure_ascii=False, indent=1))
