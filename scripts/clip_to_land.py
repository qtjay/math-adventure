# -*- coding: utf-8 -*-
"""把 210 个 Voronoi 区域裁剪到陆地轮廓内，生成仅陆地的色块 path。
解析 index.html 的 CONTINENTS（陆地多边形）和 CITY_REGIONS（Voronoi 区域），
对每个区域做 intersection(陆地 union)，输出 scripts/regions_land.json。
"""
import json, re
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

h = open("index.html", encoding="utf-8").read()

# 解析 CONTINENTS 的 path，提取所有多边形（一个 path 可能含多个 M...Z 子路径）
cm = re.search(r"var CONTINENTS=\[([\s\S]*?)\n\];", h)
cont_raw = cm.group(1)
cont_paths = re.findall(r'path:"([^"]+)"', cont_raw)

def subpaths(d):
    """返回 path 中每个闭合子路径的点列表"""
    out = []
    for sub in re.findall(r"M([^Z]*?)Z", d):
        pts = re.findall(r"(-?[\d.]+)\s+(-?[\d.]+)", sub)
        ps = [(float(a), float(b)) for a, b in pts]
        if len(ps) >= 3:
            out.append(ps)
    return out

def fix_poly(poly):
    """修复自相交等无效多边形"""
    if poly.is_valid:
        return poly
    try:
        from shapely.validation import make_valid
        return make_valid(poly)
    except Exception:
        return poly.buffer(0)

land_polys = []
for d in cont_paths:
    for ps in subpaths(d):
        poly = fix_poly(Polygon(ps))
        if poly.is_empty:
            continue
        if poly.geom_type == "MultiPolygon":
            land_polys.extend([p for p in poly.geoms if p.area > 0.5])
        elif poly.is_valid and poly.area > 0.5:
            land_polys.append(poly)
land = unary_union(land_polys)
print(f"陆地多边形: {len(land_polys)} 个, union面积: {land.area:.0f}")

# 解析 CITY_REGIONS
rm = re.search(r"var CITY_REGIONS=\{([\s\S]*?)\};", h)
regions_raw = rm.group(1)
regions = {}
for cid, d in re.findall(r'"([^"]+)":"([^"]+)"', regions_raw):
    regions[cid] = d
print(f"Voronoi 区域: {len(regions)}")

# 裁剪到陆地
bbox = box(0, 0, 1000, 500)
out = {}
skipped = []
for cid, d in regions.items():
    polys = subpaths(d)
    clipped = []
    for ps in polys:
        vp = Polygon(ps)
        if not vp.is_valid:
            continue
        inter = vp.intersection(land)
        if inter.is_empty:
            continue
        if inter.geom_type == "Polygon":
            clipped.append(inter)
        elif inter.geom_type == "MultiPolygon":
            clipped.extend(inter.geoms)
    clipped = [p for p in clipped if p.area > 0.3]
    if not clipped:
        skipped.append(cid)
        continue
    # 生成 path：每个多边形一个 M...Z 子路径
    parts = []
    for p in clipped:
        coords = list(p.exterior.coords)
        parts.append("M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in coords) + " Z")
    out[cid] = "".join(parts)

json.dump(out, open("scripts/regions_land.json", "w", encoding="utf-8"), ensure_ascii=False)
print(f"裁剪后区域: {len(out)} / 跳过(无陆地): {len(skipped)}")
if skipped:
    print("跳过:", skipped)
# 面积对比
def area_of(d):
    return sum(Polygon(ps).area for ps in subpaths(d))
before = sum(area_of(d) for d in regions.values())
after = sum(area_of(d) for d in out.values())
print(f"总面积: 裁剪前 {before:.0f} -> 裁剪后 {after:.0f} ({after/before*100:.1f}%, 即陆地占比)")
for cid in ["beijing", "newyork", "rio", "sydney", "london", "harbin", "tokyo", "durban"]:
    if cid in out:
        print(f"  {cid}: 面积 {area_of(regions[cid]):.0f} -> {area_of(out[cid]):.0f}")
