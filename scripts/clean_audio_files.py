# -*- coding: utf-8 -*-
"""删除死音频素材（28 个），并更新 manifest.json 与 gen_audio.py，
确保以后重新生成不会再产出这些无调用场景的音频。

死素材：
  signin_1/2.mp3         签到功能已删
  city_*.mp3 (20)        国内旧城市，世界地图 210 城已不用
  travel_next_1..4.mp3   无调用点
  travel_done_1..2.mp3   无调用点
保留 24 个实际使用：correct4/combo3/perfect3/levelup2/achieve2/lucky2/wrong3/end2/travel_arrive3
"""
import io, os, json, re

KEEP_SCENES = ["correct", "combo", "perfect", "levelup", "achieve", "lucky", "wrong", "end", "travel_arrive"]

# 1) 删除 mp3
removed = []
for f in os.listdir("audio"):
    if not f.endswith(".mp3"):
        continue
    scene = f.rsplit("_", 1)[0]
    if scene not in KEEP_SCENES:
        os.remove(os.path.join("audio", f))
        removed.append(f)
print(f"1) 删除死音频 {len(removed)} 个: {', '.join(sorted(removed))}")

# 2) 更新 manifest.json
mp = "audio/manifest.json"
m = json.load(open(mp, encoding="utf-8"))
m["files"] = {k: v for k, v in m["files"].items() if k in KEEP_SCENES}
m["lines"] = {k: v for k, v in m["lines"].items() if k in KEEP_SCENES}
m["voices"] = {k: v for k, v in m["voices"].items() if k in KEEP_SCENES}
m.pop("cities", None)
json.dump(m, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"2) manifest.json 精简到 {len(m['files'])} 场景")

# 3) 更新 gen_audio.py：删除 signin/travel_next/travel_done/city 语料与生成逻辑
gp = "scripts/gen_audio.py"
g = io.open(gp, encoding="utf-8").read()
# 删 VOICE_MAP 中的 signin / travel_next / travel_done / city 行
for key in ["signin", "travel_next", "travel_done", "city"]:
    g = re.sub(r'\s*"' + key + r'":\s*"[^"]*",?\n', '\n', g, count=1)
# 删 LINES 里的 signin / travel_next / travel_done 块（含多条）
for key in ["signin", "travel_next", "travel_done"]:
    g = re.sub(r'\s*"' + key + r'":\s*\[[\s\S]*?\],\n', '\n', g, count=1)
# 删 CITIES_TTS 整块
g = re.sub(r'CITIES_TTS\s*=\s*\{[\s\S]*?\n\}\n', '', g, count=1)
# 删 main() 里城市生成段
g = re.sub(r'\s*# 20 城到站语料[\s\S]*?manifest\["city"\] = city_files\n', '\n', g, count=1)
# 简化 manifest_out / 统计
g = g.replace('"voices": VOICE_MAP, "lines": LINES, "files": manifest,\n        "cities": CITIES_TTS, "rate": RATE, "pitch": PITCH,',
              '"voices": VOICE_MAP, "lines": LINES, "files": manifest,\n        "rate": RATE, "pitch": PITCH,')
g = g.replace('total = sum(len(v) for v in LINES.values()) + len(CITIES_TTS)\n', 'total = sum(len(v) for v in LINES.values())\n')
g = g.replace('print("GEN_OK 共 %d 条 / %d 场景 + %d 城 / %.1f KB -> audio/" % (\n        total, len(LINES), len(CITIES_TTS), size / 1024))',
              'print("GEN_OK 共 %d 条 / %d 场景 / %.1f KB -> audio/" % (\n        total, len(LINES), size / 1024))')
# 文档字符串说明更新
g = g.replace('用 edge-tts（微软 Azure 神经声音，免费）预生成中文鼓励语 + 旅行话术 + 20 城到站语音。\n输出到 ../audio/<scene>_<idx>.mp3 + city_<id>.mp3 + manifest.json。',
              '用 edge-tts（微软 Azure 神经声音，免费）预生成中文鼓励语（仅保留实际被调用的 9 场景）。\n输出到 ../audio/<scene>_<idx>.mp3 + manifest.json。')
io.open(gp, "w", encoding="utf-8").write(g)
print("3) gen_audio.py 已同步精简（删 signin/travel_next/travel_done/city 语料与生成逻辑）")

# 4) 校验 gen_audio.py 语法
import py_compile
py_compile.compile(gp, doraise=True)
print("4) gen_audio.py 语法 OK")
print("\n剩余 mp3:", len([f for f in os.listdir("audio") if f.endswith(".mp3")]))
