# -*- coding: utf-8 -*-
"""为 210 城生成 Voronoi 区域色块 path（用于地图分块点亮）。
镜像法保证所有真实点单元有限；shapely 裁剪到 [0,1000]x[0,500]。
输出 scripts/voronoi_regions.json {cityId: svgPathString}
"""
import json
import numpy as np
from scipy.spatial import Voronoi
from shapely.geometry import Polygon, box

W, H = 1000, 500
cities = json.load(open("scripts/cities_coords.json", encoding="utf-8"))
pts = [(c["x"] * 10, c["y"] * 5) for c in cities]  # 百分比 -> 地图坐标

# 镜像点（四边 + 四角），让真实点单元都有限
mirrors = []
for (x, y) in pts:
    mirrors += [
        (-x, y), (2 * W - x, y), (x, -y), (x, 2 * H - y),
        (-x, -y), (2 * W - x, -y), (-x, 2 * H - y), (2 * W - x, 2 * H - y)
    ]
allpts = np.array(pts + mirrors)
vor = Voronoi(allpts)
bbox = box(0, 0, W, H)

regions = {}
skipped = []
for i in range(len(pts)):  # 前 210 真实点
    reg_idx = vor.point_region[i]
    reg = vor.regions[reg_idx]
    if not reg or -1 in reg:
        skipped.append(cities[i]["id"])
        continue
    verts = [vor.vertices[j] for j in reg]
    if len(verts) < 3:
        skipped.append(cities[i]["id"])
        continue
    poly = Polygon(verts).intersection(bbox)
    if poly.is_empty:
        skipped.append(cities[i]["id"])
        continue
    if poly.geom_type == "MultiPolygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    coords = list(poly.exterior.coords)
    path = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in coords) + " Z"
    regions[cities[i]["id"]] = path

json.dump(regions, open("scripts/voronoi_regions.json", "w", encoding="utf-8"), ensure_ascii=False)
print(f"生成 {len(regions)} 区域 / 跳过 {len(skipped)}")
if skipped:
    print("跳过:", skipped[:10], "...")
# 统计平均顶点数
avg_v = sum(p.count(" L") + 1 for p in regions.values()) / max(len(regions), 1)
print(f"平均顶点数: {avg_v:.1f}")
# 抽样
for cid in ["beijing", "newyork", "rio", "sydney", "london"]:
    if cid in regions:
        print(f"  {cid}: {regions[cid][:80]}...")
