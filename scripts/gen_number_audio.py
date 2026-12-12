# -*- coding: utf-8 -*-
"""算术大冒险 - 数字语音韵律单元素材生成器（韵律单元 mp3 + 进度提示句）

沿用 scripts/gen_audio.py 的 edge-tts 方式、同参数：
  rate=+0%、pitch=+0Hz、并发 4、重试 4 次、幂等（已存在且非空则跳过）。

音色分配（拼接句内部统一；24 条原有场景语音本轮不重生成、manifest 保持原值）：
  num_* / say_correct_is_* / say_half_* / say_ten_* / say_result_* -> zh-CN-XiaoxiaoNeural

产出 58 个 mp3，并把这 5 个场景合并进 audio/manifest.json（保留原有 9 场景不动）：
  num_0..num_9          零 一 二 三 四 五 六 七 八 九
  num_10 十 / num_100 百 / num_1000 千 / num_yu 余 / num_wan 万
          （num_100 / num_1000 / num_wan 为纯兼容兜底素材，读法不引用）
  num_1wan..num_9wan    一万 ~ 九万
  num_1qian..num_9qian  一千 ~ 九千
  num_1bai..num_9bai    一百 ~ 九百
  num_1shi..num_9shi    一十 ~ 九十（num_1shi 台词必须是「一十」）
  say_correct_is_1      正确答案是（无标点）
  say_half_1            已经做完一半啦，加油！
  say_ten_1             还剩十道题，冲刺啦！
  say_result_score_1    本轮得分（结算播报，无标点）
  say_result_unit_1     分
  say_result_stars_1    获得
  say_result_starunit_1 颗星星

台词一律纯汉字、禁止任何 SSML 标签（edge_tts 会 escape(text)，<break> 会被当
正文念出）；两条进度句保留中文逗号/感叹号产生自然停顿，四条结算提示句纯汉字无标点。

JS 侧由 numberToProsodyUnits() 把 0~99999 转成韵律单元文件名数组，
speakSequence() 顺序播放（段间 90ms 气口）。

用法：
  python scripts/gen_number_audio.py            # 生成并合并 manifest
  python scripts/gen_number_audio.py --verify   # 只校验 58 个文件 + manifest 声明一致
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

RATE = "+0%"
PITCH = "+0Hz"
CONCURRENCY = 4
RETRIES = 4

# 拼接句内部统一声线；VOICE_CORRECT_IS 原为 VOICE_WRONG(Xiaoyi)，
# 按 Q1/R3 改为与 num_* 一致的 Xiaoxiao，避免「正确答案是 + 数字」声线跳变。
VOICE_NUM = "zh-CN-XiaoxiaoNeural"
VOICE_CORRECT_IS = VOICE_NUM

# (场景, 文件名, 台词, 音色)
# 顺序与 debug/prosody_oracle_report.json 的「JOBS 清单」逐条一致，
# 也决定 manifest.lines.<scene> / manifest.files.<scene> 的列表顺序。
JOBS = [
    # 个位数字 / 独立「零」 + 省「一」的「十」 + 兼容兜底素材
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
    ("num", "num_wan.mp3", "万", VOICE_NUM),
    # 「数字+位权」韵律单元：万级
    ("num", "num_1wan.mp3", "一万", VOICE_NUM),
    ("num", "num_2wan.mp3", "二万", VOICE_NUM),
    ("num", "num_3wan.mp3", "三万", VOICE_NUM),
    ("num", "num_4wan.mp3", "四万", VOICE_NUM),
    ("num", "num_5wan.mp3", "五万", VOICE_NUM),
    ("num", "num_6wan.mp3", "六万", VOICE_NUM),
    ("num", "num_7wan.mp3", "七万", VOICE_NUM),
    ("num", "num_8wan.mp3", "八万", VOICE_NUM),
    ("num", "num_9wan.mp3", "九万", VOICE_NUM),
    # 「数字+位权」韵律单元：千级
    ("num", "num_1qian.mp3", "一千", VOICE_NUM),
    ("num", "num_2qian.mp3", "二千", VOICE_NUM),
    ("num", "num_3qian.mp3", "三千", VOICE_NUM),
    ("num", "num_4qian.mp3", "四千", VOICE_NUM),
    ("num", "num_5qian.mp3", "五千", VOICE_NUM),
    ("num", "num_6qian.mp3", "六千", VOICE_NUM),
    ("num", "num_7qian.mp3", "七千", VOICE_NUM),
    ("num", "num_8qian.mp3", "八千", VOICE_NUM),
    ("num", "num_9qian.mp3", "九千", VOICE_NUM),
    # 「数字+位权」韵律单元：百级
    ("num", "num_1bai.mp3", "一百", VOICE_NUM),
    ("num", "num_2bai.mp3", "二百", VOICE_NUM),
    ("num", "num_3bai.mp3", "三百", VOICE_NUM),
    ("num", "num_4bai.mp3", "四百", VOICE_NUM),
    ("num", "num_5bai.mp3", "五百", VOICE_NUM),
    ("num", "num_6bai.mp3", "六百", VOICE_NUM),
    ("num", "num_7bai.mp3", "七百", VOICE_NUM),
    ("num", "num_8bai.mp3", "八百", VOICE_NUM),
    ("num", "num_9bai.mp3", "九百", VOICE_NUM),
    # 「数字+位权」韵律单元：十级（num_1shi 必须读「一十」，不得省「一」）
    ("num", "num_1shi.mp3", "一十", VOICE_NUM),
    ("num", "num_2shi.mp3", "二十", VOICE_NUM),
    ("num", "num_3shi.mp3", "三十", VOICE_NUM),
    ("num", "num_4shi.mp3", "四十", VOICE_NUM),
    ("num", "num_5shi.mp3", "五十", VOICE_NUM),
    ("num", "num_6shi.mp3", "六十", VOICE_NUM),
    ("num", "num_7shi.mp3", "七十", VOICE_NUM),
    ("num", "num_8shi.mp3", "八十", VOICE_NUM),
    ("num", "num_9shi.mp3", "九十", VOICE_NUM),
    # 提示句：correctIs 无标点；两条进度句保留中文逗号/感叹号产生自然停顿
    ("say_correct_is", "say_correct_is_1.mp3", "正确答案是", VOICE_CORRECT_IS),
    ("say_half", "say_half_1.mp3", "已经做完一半啦，加油！", VOICE_NUM),
    ("say_ten", "say_ten_1.mp3", "还剩十道题，冲刺啦！", VOICE_NUM),
    # 结算播报提示句（纯汉字无标点，与 num_* 同声线，供 resultVoiceFiles 拼接）
    ("say_result", "say_result_score_1.mp3", "本轮得分", VOICE_NUM),
    ("say_result", "say_result_unit_1.mp3", "分", VOICE_NUM),
    ("say_result", "say_result_stars_1.mp3", "获得", VOICE_NUM),
    ("say_result", "say_result_starunit_1.mp3", "颗星星", VOICE_NUM),
]

# merge_manifest() 只覆盖这 5 个 key；其余 9 个原有场景由 verify() 保护。
SCENE_VOICE = {
    "num": VOICE_NUM,
    "say_correct_is": VOICE_CORRECT_IS,
    "say_half": VOICE_NUM,
    "say_ten": VOICE_NUM,
    "say_result": VOICE_NUM,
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
    ap = argparse.ArgumentParser(description="生成数字语音韵律单元素材")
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
