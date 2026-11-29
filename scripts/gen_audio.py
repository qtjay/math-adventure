# -*- coding: utf-8 -*-
"""算术大冒险 - 高质量神经语音鼓励素材生成器（v2 激昂版 + 全国旅行主题）

用 edge-tts（微软 Azure 神经声音，免费）预生成中文鼓励语（仅保留实际被调用的 9 场景）。
输出到 ../audio/<scene>_<idx>.mp3 + manifest.json。

声音分配（儿童向 + 激昂）：
  correct/combo/perfect/signin/lucky/end/travel_next/travel_arrive/travel_done/city -> zh-CN-XiaoxiaoNeural（活泼女声）
  levelup/achieve -> zh-CN-YunxiNeural（年轻男声，仪式感）
  wrong -> zh-CN-XiaoyiNeural（温柔女声，安抚，不激昂）

激昂参数：rate +15%、pitch +10Hz（相比 v1 的 +8%/+6Hz 更有激情，仍不失真）。

用法： python gen_audio.py
依赖： pip install edge-tts
"""
import asyncio
import edge_tts
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "audio")
os.makedirs(OUT, exist_ok=True)

VOICE_MAP = {
    "correct": "zh-CN-XiaoxiaoNeural",
    "combo": "zh-CN-XiaoxiaoNeural",
    "perfect": "zh-CN-XiaoxiaoNeural",
    "levelup": "zh-CN-YunxiNeural",
    "achieve": "zh-CN-YunxiNeural",
    "lucky": "zh-CN-XiaoxiaoNeural",
    "wrong": "zh-CN-XiaoyiNeural",
    "end": "zh-CN-XiaoxiaoNeural",
    "travel_arrive": "zh-CN-XiaoxiaoNeural",
}

# 激昂鼓励语（相比 v1 更有激情）
LINES = {
    "correct": [
        "答对啦！太棒了！",
        "完全正确！继续前进！",
        "漂亮！你真厉害！",
        "答对了！你是最棒的！",
    ],
    "combo": [
        "连击！势不可挡！",
        "火力全开！太强啦！",
        "连连答对！超厉害！",
    ],
    "perfect": [
        "满分通关！你是冠军！",
        "全部答对！无敌啦！",
        "完美！为你骄傲！",
    ],
    "levelup": [
        "升级啦！越来越强！",
        "恭喜升级！向更高目标进发！",
    ],
    "achieve": [
        "成就解锁！太厉害啦！",
        "新成就！恭喜你！",
    ],
    "lucky": [
        "中奖啦！运气真好！",
        "翻到好礼！恭喜你！",
    ],
    "wrong": [
        "没关系，下次一定行！",
        "别灰心，再试一次！",
        "差一点点，继续加油！",
    ],
    "end": [
        "练习完成！辛苦啦！",
        "本次结束，休息一下！",
    ],
    "travel_arrive": [
        "到达新城市！太棒了！",
        "又解锁一座城！厉害！",
        "欢迎来到新地方！",
    ],
}

# 20 城到站专属语音（每城一条，能喊出城市名+特色）
# 城市覆盖全国，纯地名不涉及地图数据/领土表述问题

# 激昂参数（v2）
RATE = "+15%"
PITCH = "+10Hz"

CONCURRENCY = 4


async def gen_one(sem, text, voice, path):
    # 幂等：已存在且非空则跳过（运行前清空 audio 可强制全重新生成）
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return os.path.getsize(path)
    async with sem:
        last = None
        for attempt in range(4):
            try:
                c = edge_tts.Communicate(text, voice, rate=RATE, pitch=PITCH)
                await c.save(path)
                if os.path.exists(path) and os.path.getsize(path) > 0:
                    return os.path.getsize(path)
                last = "empty output"
            except Exception as e:
                last = str(e)
                await asyncio.sleep(1.5 * (attempt + 1))
        raise RuntimeError(last or "unknown")


async def main():
    sem = asyncio.Semaphore(CONCURRENCY)
    manifest = {}
    jobs = []

    # 场景语料
    for scene, lines in LINES.items():
        voice = VOICE_MAP[scene]
        files = []
        for i, text in enumerate(lines, 1):
            fn = "%s_%d.mp3" % (scene, i)
            fp = os.path.join(OUT, fn)
            files.append(fn)
            jobs.append((scene, i, text, voice, fp))
        manifest[scene] = files

    results = await asyncio.gather(
        *[gen_one(sem, t, v, p) for (_, _, t, v, p) in jobs],
        return_exceptions=True
    )

    failed = []
    for (scene, ident, text, voice, fp), r in zip(jobs, results):
        if isinstance(r, Exception):
            failed.append(("%s_%s" % (scene, ident), str(r)))
        else:
            tag = ident if scene == "city" else "%s_%s" % (scene, ident)
            print("  + %-16s %s  (%d KB)" % (tag, voice, r // 1024))

    manifest_out = {
        "voices": VOICE_MAP, "lines": LINES, "files": manifest,
        "rate": RATE, "pitch": PITCH,
    }
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest_out, f, ensure_ascii=False, indent=2)

    if failed:
        print("FAILED %d 条:" % len(failed))
        for tag, e in failed:
            print("  %s: %s" % (tag, e))
        raise SystemExit(1)

    total = sum(len(v) for v in LINES.values())
    size = sum(os.path.getsize(os.path.join(OUT, fn)) for fns in manifest.values() for fn in fns)
    print("GEN_OK 共 %d 条 / %d 场景 / %.1f KB -> audio/" % (
        total, len(LINES), size / 1024))


if __name__ == "__main__":
    asyncio.run(main())
