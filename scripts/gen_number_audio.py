# -*- coding: utf-8 -*-
"""算术大冒险 - 数字语音拼接素材生成器（音节 mp3 + 进度提示句）

沿用 scripts/gen_audio.py 的 edge-tts 方式、同音色与同参数：
  rate=+15%、pitch=+10Hz、并发 4、重试 4 次、幂等（已存在且非空则跳过）。

音色分配（与现有 24 条场景语音一致）：
  num_* / say_half_* / say_ten_*      -> zh-CN-XiaoxiaoNeural（活泼女声，正确/鼓励类）
  say_correct_is_*                    -> zh-CN-XiaoyiNeural（温柔女声，答错安抚类）

产出 17 个 mp3，并把新场景合并进 audio/manifest.json（保留原有 9 场景不动）：
  num_0..num_9  零 一 二 三 四 五 六 七 八 九
  num_10        十        num_100  百        num_1000 千
  num_yu        余（余数题「2 余 1」）
  say_correct_is_1  正确答案是
  say_half_1        已经做完一半啦，加油！
  say_ten_1         还剩十道题，冲刺啦！

JS 侧由 numberToSyllables() 把 0~9999 转成音节文件名数组，speakSequence() 顺序播放。

用法：
  python scripts/gen_number_audio.py            # 生成并合并 manifest
  python scripts/gen_number_audio.py --verify   # 只校验 17 个文件 + manifest 声明一致
依赖：
  pip install edge-tts
"""
import argparse
import asyncio
import json
import os
import sys

try:
    import edge_tts
except ImportError:
    edge_tts = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "audio")
MANIFEST = os.path.join(OUT, "manifest.json")

RATE = "+15%"
PITCH = "+10Hz"
CONCURRENCY = 4
RETRIES = 4

VOICE_NUM = "zh-CN-XiaoxiaoNeural"
VOICE_WRONG = "zh-CN-XiaoyiNeural"

# (场景, 文件名, 台词, 音色)
JOBS = [
    ("num", "num_0.mp3", "零", VOICE_NUM),
    ("num", "num_1.mp3", "一", VOICE_NUM),
    ("num", "num_2.mp3", "二", VOICE_NUM),
    ("num", "num_3.mp3", "三", VOICE_NUM),
    ("num", "num_4.mp3", "四", VOICE_NUM),
    ("num", "num_5.mp3", "五", VOICE_NUM),
    ("num", "num_6.mp3", "六", VOICE_NUM),
    ("num", "num_7.mp3", "七", VOICE_NUM),
    ("num", "num_8.mp3", "八", VOICE_NUM),
    ("num", "num_9.mp3", "九", VOICE_NUM),
    ("num", "num_10.mp3", "十", VOICE_NUM),
    ("num", "num_100.mp3", "百", VOICE_NUM),
    ("num", "num_1000.mp3", "千", VOICE_NUM),
    ("num", "num_yu.mp3", "余", VOICE_NUM),
    ("say_correct_is", "say_correct_is_1.mp3", "正确答案是", VOICE_WRONG),
    ("say_half", "say_half_1.mp3", "已经做完一半啦，加油！", VOICE_NUM),
    ("say_ten", "say_ten_1.mp3", "还剩十道题，冲刺啦！", VOICE_NUM),
]

SCENE_VOICE = {
    "num": VOICE_NUM,
    "say_correct_is": VOICE_WRONG,
    "say_half": VOICE_NUM,
    "say_ten": VOICE_NUM,
}


def expected_files():
    """返回 {场景: [文件名...]}, 台词表 {场景: [台词...]}。"""
    files, lines = {}, {}
    for scene, fn, text, _voice in JOBS:
        files.setdefault(scene, []).append(fn)
        lines.setdefault(scene, []).append(text)
    return files, lines


def verify():
    """校验素材存在且非空、manifest 已合并。返回错误列表。"""
    files, lines = expected_files()
    errors = []
    for scene, fn, text, _voice in JOBS:
        p = os.path.join(OUT, fn)
        if not os.path.isfile(p):
            errors.append("缺少文件 %s (%s)" % (fn, text))
        elif os.path.getsize(p) == 0:
            errors.append("空文件 %s" % fn)
    if not os.path.isfile(MANIFEST):
        errors.append("缺少 audio/manifest.json")
    else:
        with open(MANIFEST, "r", encoding="utf-8") as f:
            m = json.load(f)
        for scene, fns in files.items():
            if m.get("voices", {}).get(scene) != SCENE_VOICE[scene]:
                errors.append("manifest.voices.%s 音色不符" % scene)
            if m.get("lines", {}).get(scene) != lines[scene]:
                errors.append("manifest.lines.%s 台词不符" % scene)
            if m.get("files", {}).get(scene) != fns:
                errors.append("manifest.files.%s 文件清单不符" % scene)
        if m.get("rate") != RATE or m.get("pitch") != PITCH:
            errors.append("manifest 的 rate/pitch 不符")
        # 原有 9 场景不得被覆盖丢失
        for scene in ("correct", "combo", "perfect", "levelup", "achieve",
                      "lucky", "wrong", "end", "travel_arrive"):
            if scene not in m.get("files", {}):
                errors.append("原有场景 %s 在 manifest 中丢失" % scene)
    return errors


def clean_stale():
    """自愈：删除上次失败残留的 0 字节素材与 .part 临时文件，绝不留下静默占位音频。"""
    for _scene, fn, _text, _voice in JOBS:
        p = os.path.join(OUT, fn)
        if os.path.isfile(p) and os.path.getsize(p) == 0:
            os.remove(p)
    for name in os.listdir(OUT):
        if name.endswith(".part"):
            os.remove(os.path.join(OUT, name))


async def gen_one(sem, item, retries=RETRIES):
    """幂等生成单条 mp3；先写 .part 再原子替换，失败绝不留下空 mp3。"""
    _scene, fn, text, voice = item
    path = os.path.join(OUT, fn)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return os.path.getsize(path)
    tmp = path + ".part"
    async with sem:
        last = "unknown"
        for attempt in range(retries):
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
                c = edge_tts.Communicate(text, voice, rate=RATE, pitch=PITCH)
                await c.save(tmp)
                if os.path.exists(tmp) and os.path.getsize(tmp) > 0:
                    os.replace(tmp, path)
                    return os.path.getsize(path)
                last = "empty output"
            except Exception as e:                      # noqa: BLE001 - 保留真实错误给调用方
                last = str(e)
                await asyncio.sleep(1.5 * (attempt + 1))
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
        raise RuntimeError("%s (%s): %s" % (fn, text, last))


def merge_manifest():
    """把新场景合并进现有 manifest.json，保留原有 9 场景。"""
    with open(MANIFEST, "r", encoding="utf-8") as f:
        m = json.load(f)
    files, lines = expected_files()
    m.setdefault("voices", {})
    m.setdefault("lines", {})
    m.setdefault("files", {})
    for scene, voice in SCENE_VOICE.items():
        m["voices"][scene] = voice
        m["lines"][scene] = lines[scene]
        m["files"][scene] = files[scene]
    m["rate"] = RATE
    m["pitch"] = PITCH
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
        f.write("\n")


async def main(retries=RETRIES):
    if edge_tts is None:
        print("FATAL: 未安装 edge_tts，请先 pip install edge-tts", file=sys.stderr)
        raise SystemExit(2)
    os.makedirs(OUT, exist_ok=True)
    clean_stale()
    sem = asyncio.Semaphore(CONCURRENCY)
    results = await asyncio.gather(
        *[gen_one(sem, item, retries) for item in JOBS], return_exceptions=True
    )
    failed = []
    for item, r in zip(JOBS, results):
        if isinstance(r, Exception):
            failed.append(str(r))
        else:
            print("  + %-24s %-10s (%d KB)" % (item[1], item[2], r // 1024))
    if failed:
        print("FAILED %d 条（未写 manifest）：" % len(failed))
        for e in failed:
            print("  " + e)
        raise SystemExit(1)
    merge_manifest()
    errors = verify()
    if errors:
        print("VERIFY_FAILED:")
        for e in errors:
            print("  " + e)
        raise SystemExit(1)
    total = sum(os.path.getsize(os.path.join(OUT, item[1])) for item in JOBS)
    print("GEN_OK 共 %d 条素材 / %.1f KB -> audio/，manifest.json 已合并 %d 个新场景"
          % (len(JOBS), total / 1024, len(SCENE_VOICE)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="生成数字语音拼接素材")
    ap.add_argument("--verify", action="store_true", help="只校验素材与 manifest，不生成")
    ap.add_argument("--retries", type=int, default=RETRIES,
                    help="单条素材失败重试次数（默认 4；本机快速探测可设 1）")
    args = ap.parse_args()
    if args.verify:
        errs = verify()
        if errs:
            print("VERIFY_FAILED:")
            for e in errs:
                print("  " + e)
            raise SystemExit(1)
        print("VERIFY_OK 素材齐全，manifest 已合并")
    else:
        asyncio.run(main(max(1, args.retries)))
