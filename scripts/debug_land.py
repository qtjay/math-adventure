# -*- coding: utf-8 -*-
import re
from shapely.geometry import Polygon

h = open("index.html", encoding="utf-8").read()
cm = re.search(r"var CONTINENTS=\[([\s\S]*?)\n\];", h)
cont_raw = cm.group(1)
print("CONTINENTS 原始长度:", len(cont_raw))
print("path 数量:", len(re.findall(r'path:"([^"]+)"', cont_raw)))

# 逐条看带 name 的大陆
pat = re.compile(r'\{name:"([^"]*)",lx:[\d.]+,ly:[\d.]+,path:"([^"]+)"\}')
for m in pat.finditer(cont_raw):
    name, d = m.group(1), m.group(2)
    subs = re.findall(r"M([^Z]*?)Z", d)
    print(f"{name}: {len(subs)} 子路径, path长度{len(d)}")
    for s in subs[:1]:
        pts = [(float(a), float(b)) for a, b in re.findall(r"(-?[\d.]+)\s+(-?[\d.]+)", s)]
        p = Polygon(pts)
        print(f"   点数{len(pts)} valid={p.is_valid} area={p.area:.0f} bounds={tuple(round(x) for x in p.bounds)}")
