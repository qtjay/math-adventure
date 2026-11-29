# -*- coding: utf-8 -*-
"""删除布达佩斯「❤️亲戚在这里」特标（幂等，可重复运行）：
1) index.html 的 CITIES 字段 + tooltip 拼接
2) scripts/polish_map.py 历史生成脚本（避免以后重跑复活）
3) /tmp/mathtest/amap_color.js 测试断言改为验证「不含特标」
"""
import io, os, re

def clean(path, pairs, label):
    if not os.path.exists(path):
        print(f"{label}: 文件不存在，跳过")
        return
    s = io.open(path, encoding="utf-8").read()
    before = s
    for old, new in pairs:
        s = s.replace(old, new)
    io.open(path, "w", encoding="utf-8").write(s)
    left = len(re.findall(r"亲戚|特标", s))
    print(f"{label}: {'有改动' if s != before else '已干净'}，残留 {left}")

# 1) index.html
clean("index.html", [
    (',"特标":"❤️亲戚在这里"', ""),
    ("+(c['特标']?' · '+c['特标']:'')", ""),
], "1) index.html")

# 2) scripts/polish_map.py（历史脚本，逐处精确清理）
clean("scripts/polish_map.py", [
    ('2) 布达佩斯特别标记"亲戚在这里"', "2) （已移除布达佩斯特标）"),
    ('    extra = \',"特标":"❤️亲戚在这里"\' if cid == "budapest" else ""\n', ""),
    ("    return '{id:\"%s\",name:\"%s\",continent:\"%s\",country:\"%s\"%s' % (cid, name, cont, country, extra)",
     "    return '{id:\"%s\",name:\"%s\",continent:\"%s\",country:\"%s\"' % (cid, name, cont, country)"),
    ("；布达佩斯特标❤️亲戚在这里", ""),
    ("# tooltip 改为「国家 · 城市 · 景点」，特标追加", "# tooltip 改为「国家 · 城市 · 景点」"),
    ("+(c['特标']?' · '+c['特标']:'')", ""),
    (" + 布达佩斯特标", ""),
], "2) scripts/polish_map.py")

# 3) 测试断言
p = "/tmp/mathtest/amap_color.js"
if os.path.exists(p):
    s = io.open(p, encoding="utf-8").read()
    old = '''check("布达佩斯 hover 显示「❤️亲戚在这里」特标", () => {
  reset(); w.go("world");
  const bp = q('[data-city="budapest"]');
  if (!bp) throw new Error("无 budapest 区域");
  const c = w.cityById("budapest");
  if (c["特标"] !== "❤️亲戚在这里") throw new Error("特标数据丢失");
  hover(bp);
  const tip = q("#worldTip");
  if (tip.innerHTML.indexOf("❤️亲戚在这里") < 0) throw new Error("tip 缺特标");
  if (tip.innerHTML.indexOf(c.spot) < 0) throw new Error("tip 缺链子桥");
});'''
    new = '''check("布达佩斯 hover 只显示国家/城市/景点（无亲戚特标）", () => {
  reset(); w.go("world");
  const bp = q('[data-city="budapest"]');
  if (!bp) throw new Error("无 budapest 区域");
  const c = w.cityById("budapest");
  if (c["特标"]) throw new Error("特标字段应已删除");
  hover(bp);
  const tip = q("#worldTip");
  if (tip.innerHTML.indexOf("亲戚") >= 0) throw new Error("tip 仍显示亲戚特标");
  if (tip.innerHTML.indexOf("匈牙利") < 0) throw new Error("tip 缺国家");
  if (tip.innerHTML.indexOf(c.spot) < 0) throw new Error("tip 缺链子桥");
});'''
    if old in s:
        s = s.replace(old, new, 1)
        print("3) amap_color.js: 断言已改为验证「无特标」")
    elif "亲戚" in s or "特标" in s:
        print("3) amap_color.js: 断言段未精确匹配，但仍有残留，需人工检查")
    else:
        print("3) amap_color.js: 已干净")
    io.open(p, "w", encoding="utf-8").write(s)

# 语法校验
import py_compile
py_compile.compile("scripts/polish_map.py", doraise=True)
py_compile.compile("scripts/remove_bp_note.py", doraise=True)
print("4) py 脚本语法 OK")
