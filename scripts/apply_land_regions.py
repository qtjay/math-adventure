# -*- coding: utf-8 -*-
"""1) 用裁剪到陆地的 regions_land.json 替换 CITY_REGIONS
   2) 无起点时不给任何区域加 pickable 黄边（去蜘蛛网）
   3) 点亮色改青色（参考高德足迹），城市名全部 hover 显示（删常显文字）
"""
import json, re

h = open("index.html", encoding="utf-8").read()

# 1) 替换 CITY_REGIONS
regions = json.load(open("scripts/regions_land.json", encoding="utf-8"))
new_cr = "var CITY_REGIONS=" + json.dumps(regions, ensure_ascii=False, separators=(",", ":")) + ";"
h2, n = re.subn(r"var CITY_REGIONS=\{[\s\S]*?\};", lambda m: new_cr, h, count=1)
assert n == 1, f"CITY_REGIONS 替换次数 {n}"
h = h2
print(f"1) CITY_REGIONS 替换: {len(regions)} 城（裁剪到陆地，海洋留白）")

# 2) 无起点时不高亮：pick 条件加 t.currentCity
old_pick = "var pick=!v&&!t.pickedToday&&canPick(city);"
new_pick = "var pick=!v&&!t.pickedToday&&!!t.currentCity&&canPick(city);"
assert old_pick in h, "pick 条件未找到"
h = h.replace(old_pick, new_pick, 1)
print("2) 无起点时不高亮全部区域（去蜘蛛网）")

# 3) 点亮色改青色（参考高德足迹）
color_repls = [
    ('fill=cur?"#3DD698":"#37BE86";', 'fill=cur?"#22C1D6":"#17A2B8";'),
    ('stroke=cur?"#1F8F5A":"#2BAE6F";', 'stroke=cur?"#117A8B":"#0E7C8A";'),
    ('fill="#1F6F4A" text-anchor="middle">\'', 'fill="#0E6B78" text-anchor="middle">\''),
    ('.world-legend .dot.visited{background:#37BE86}', '.world-legend .dot.visited{background:#17A2B8}'),
    ('#37BE86",name:"已点亮', '#17A2B8",name:"已点亮'),
]
for old, new in color_repls:
    if old in h:
        h = h.replace(old, new, 1)
        print(f"   颜色替换: {old[:40]} -> {new[:40]}")

# 4) 城市名全部 hover 显示：删除已点亮城市的常显名字 text（保留 emoji）
name_line = "'<text x=\"'+cx+'\" y=\"'+(cy+16)+'\" font-size=\"8\" font-weight=\"700\" fill=\"#0E6B78\" text-anchor=\"middle\">'+city.name+'</text>';"
if name_line in h:
    h = h.replace(name_line + "\n", "", 1)
    print("4) 删除已点亮城市常显名字（全部 hover 显示）")
else:
    # 尝试原色版本
    name_line2 = "'<text x=\"'+cx+'\" y=\"'+(cy+16)+'\" font-size=\"8\" font-weight=\"700\" fill=\"#1F6F4A\" text-anchor=\"middle\">'+city.name+'</text>';"
    if name_line2 in h:
        h = h.replace(name_line2 + "\n", "", 1)
        print("4) 删除已点亮城市常显名字（全部 hover 显示，原色版）")
    else:
        print("4) 警告：常显名字行未找到，请检查")

open("index.html", "w", encoding="utf-8").write(h)
print("写入完成")
