# -*- coding: utf-8 -*-
"""生成一个演示页 map-preview.html：注入已点亮城市数据，打开世界地图，展示点亮效果。不改主文件。"""
h = open("index.html", encoding="utf-8").read()

# 演示点亮的城市（中国及周边连片，便于看清三态）
lit = ["beijing", "shanghai", "guangzhou", "shenzhen", "chengdu", "chongqing", "xian",
       "wuhan", "hangzhou", "nanjing", "qingdao", "harbin", "kunming", "hongkong", "taipei",
       "tokyo", "osaka", "seoul", "busan", "singapore", "bangkok", "hanoi"]
visited = "{" + ",".join('"%s":true' % c for c in lit) + "}"

inject = f'''load();
/* ===== 演示数据注入（仅 map-preview.html） ===== */
S.profile.travel = Object.assign(S.profile.travel||{{}}, {{
  gas: 2, tickets: 1, visited: {visited}, currentCity: "beijing",
  pickedToday: false, todayDate: today()
}});
save();
applySkin();rollDate();updateHeader();go("world");_warmVoice();'''

old = 'load();applySkin();rollDate();updateHeader();go("home");_warmVoice();'
assert old in h, "启动行未找到"
h = h.replace(old, inject, 1)

open("map-preview.html", "w", encoding="utf-8").write(h)
print(f"已生成 map-preview.html，注入 {len(lit)} 个已点亮城市，currentCity=beijing，gas=2，tickets=1")
