# -*- coding: utf-8 -*-
"""马卡龙配色调鲜艳：淡粉彩 -> 高饱和糖果色"""
import io

OLD = '"#FFB3BA","#FFDFBA","#FFFFBA","#BAFFC9","#BAE1FF","#E8BAFF","#FFBAE8","#B9F3E4","#FFC9B9","#D4BAFF"'
NEW = '"#FF6B9A","#FF9F43","#FFD93D","#5BE38C","#4CB4FF","#B57BFF","#FF7BD5","#2DD4BF","#FF8A5B","#8C7BFF"'

p = "index.html"
s = io.open(p, encoding="utf-8").read()
assert OLD in s, "MACARON 数组未找到"
s = s.replace(OLD, NEW, 1)
# 图例渐变同步鲜艳
s = s.replace(
    "background:linear-gradient(135deg,#FFB3BA,#BAE1FF,#BAFFC9)",
    "background:linear-gradient(135deg,#FF6B9A,#FFD93D,#5BE38C,#4CB4FF)",
    1)
# 描边加深一点点，让鲜艳色块边界清晰
s = s.replace("stroke=shade(mk,-18);", "stroke=shade(mk,-28);", 1)
io.open(p, "w", encoding="utf-8").write(s)
print("index.html 配色已调鲜艳 + 图例渐变更新 + 描边加深")

# 更新测试断言里的色数组
p2 = "/tmp/mathtest/regions.js"
t = io.open(p2, encoding="utf-8").read()
cnt = t.count(OLD)
t = t.replace(OLD, NEW)
io.open(p2, "w", encoding="utf-8").write(t)
print(f"regions.js 测试断言已更新（{cnt} 处）")
