# -*- coding: utf-8 -*-
"""把动画场景标签 signin 改为 arrive（语义清晰，避免与已删的签到混淆）；
列出所有 scenes 标签供核对。"""
import io, re
p = "index.html"
s = io.open(p, encoding="utf-8").read()
print("所有 scenes 标签:", sorted(set(re.findall(r'scenes:\[([^\]]*)\]', s))))
s = s.replace('"combo3","signin"', '"combo3","arrive"', 1)
s = s.replace('launchVehicle("signin")', 'launchVehicle("arrive")', 1)
io.open(p, "w", encoding="utf-8").write(s)
print("已把 signin 动画标签改为 arrive")
print("剩余 signin 字样:", len(re.findall(r'signin', s)))
