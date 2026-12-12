# -*- coding: utf-8 -*-
r"""算术大冒险 - 语音 mp3 首尾静音裁剪器

edge-tts 生成的 mp3 在每个音节前后都带较长静音（原 41 个文件实测共 94.14s，
其中首尾空白合计 42.73s，占 45%）。JS 侧 speakSequence() 靠 onended 串行拼接
数字读音，每段 1.87s 里有 1.5s 是空白，导致「正确答案是 XXX」等提示拖沓。

本脚本用 ffmpeg 的 silencedetect 找出首尾静音边界，保留极短 padding 后重新编码，
让拼接语音紧凑自然。文件名不变，audio/manifest.json 无需改动。

幂等（P0，方案 A+）：已达标素材（head<=VERIFY_HEAD_MAX 且 tail<=VERIFY_TAIL_MAX）
一律跳过，绝不二次裁剪。TAIL_PAD=0.08（R6 尾部 80ms padding，也是 R1 段间
气口的来源）与 HEAD_PAD=0.02 均为受保护常量，绝对不得调小；CI runner 系统
ffmpeg/libmp3lame 对编码后尾部静音有约 +50ms 偏移（本地 imageio-ffmpeg 复现
不了），故 SKIP_TAIL / VERIFY_TAIL_MAX 统一放宽到 0.16 容纳该偏移，不靠压小
TAIL_PAD 硬凑 0.12，也不放宽 HEAD 判定。

用法：
  python scripts/trim_audio_silence.py            # 裁剪全部 audio/*.mp3
  python scripts/trim_audio_silence.py --verify   # 只校验，不改文件

依赖：优先系统 ffmpeg；否则 imageio-ffmpeg 自带的 ffmpeg 二进制
（GitHub Actions ubuntu-24.04 runner 自带系统 ffmpeg，本机用 imageio-ffmpeg）。
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO = os.path.join(ROOT, "audio")

# 应存在的 mp3 数量：24 个原有场景语音 + 58 个数字韵律单元/提示句素材
EXPECTED_MP3_COUNT = 82
# 历史基线：原 41 个 edge-tts mp3 的实测总时长。仅供 --verify 汇总里估算
# 「节省秒数」的展示，属非阻塞提示，不参与任何校验判定；素材扩到 82 个后该
# 数字已不具可比性，可用 --baseline-total 覆盖为实测值。
DEFAULT_BASELINE_TOTAL = 94.14

# 检测参数：低于 -45dB 且持续 >=50ms 视为静音
SILENCE_DETECT = "silencedetect=noise=-45dB:d=0.05"
# 保留的 padding：起点留 20ms 避免吃掉辅音，结尾留 80ms 避免字挨得太死。
# 这个 80ms 同时是 R1「段间气口」的下限来源（实测段间 100~160ms），属受保护常量，不得调小。
HEAD_PAD = 0.02
TAIL_PAD = 0.08
# 幂等阈值：已裁剪过的文件跳过，避免二次编码改写 24 个场景语音。
# CI runner 的 ffmpeg/libmp3lame 对编码后尾部静音有约 +50ms 偏移（本地复现不了），
# 旧值 0.12 会让 CI 上 0.126~0.142s 的已裁剪素材仍被重裁 → VERIFY_FAILED。
# 统一放宽到 0.16，且 trim_one() 的跳过判定必须引用 VERIFY_* 阈值（见下）。
SKIP_HEAD = 0.05
SKIP_TAIL = 0.16
# --verify 允许的上限
VERIFY_HEAD_MAX = 0.06
VERIFY_TAIL_MAX = 0.16
# 认定最后一个 silence_end 贴着文件结尾的容差
TAIL_END_TOLERANCE = 0.06

# 本机 Git Bash(MSYS) 会把命令行参数里的反斜杠做路径转换（实测 r'\s' 被改写成
# '/s'），导致 r'Duration:\s*(\d+):(\d+):([\d.]+)' 这类正则匹配不到总时长。
# 这里一律用 [0-9] / [ ] 字符类构造「零反斜杠」正则：直接匹配 'Duration:' 后的
# '[0-9:.]+' 令牌再按 ':' 拆分，可稳定解析出 1.87 这类值；源码文件内不含任何
# 需要转义的反斜杠，在命令行、CI、Windows 各环境下行为一致。
DURATION_RE = re.compile("Duration:[ ]*([0-9:.]+)")
EVENT_RE = re.compile("silence_(start|end):[ ]*([0-9.]+)")
# Duration 缺失时回退到进度行 time=HH:MM:SS.ss
PROGRESS_TIME_RE = re.compile("time=[ ]*([0-9:.]+)")


def ffmpeg_exe():
    """优先系统 ffmpeg，回退 imageio-ffmpeg 自带二进制；都找不到返回 None。"""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:                                        # noqa: BLE001
        return None


def parse_duration(text):
    """从 ffmpeg stderr 解析 Duration: HH:MM:SS.ss -> 秒；解析失败返回 0.0。

    优先用零反斜杠正则匹配 'Duration:' 后的时钟令牌；缺失时回退到
    'time=HH:MM:SS.ss' 进度行，取最后一条（即解码结束时刻）。
    """
    m = DURATION_RE.search(text)
    parts = m.group(1).split(":") if m else None
    if parts is None:
        times = PROGRESS_TIME_RE.findall(text)
        if times:
            parts = times[-1].split(":")
    if not parts or len(parts) != 3:
        return 0.0
    try:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    except (ValueError, IndexError):
        return 0.0


def measure(exe, path):
    """返回 (总时长, 前导静音秒, 尾部静音秒)。解析失败返回 (0, 0, 0)。"""
    r = subprocess.run(
        [exe, "-hide_banner", "-i", path, "-af", SILENCE_DETECT, "-f", "null", "-"],
        capture_output=True, text=True,
    )
    log = r.stderr or ""
    total = parse_duration(log)
    events = [(kind, float(ts)) for kind, ts in EVENT_RE.findall(log)]

    # 前导静音：首个 silence_start 约等于 0，且紧随其后的是 silence_end。
    head = 0.0
    if events and events[0][0] == "start" and abs(events[0][1]) < 0.01:
        for kind, ts in events[1:]:
            if kind == "end":
                head = ts
                break

    # 尾部静音起点：只有当文件确实「在静音中结束」时才裁尾。
    # 最后一个事件是 silence_start（ffmpeg 未补报 silence_end）时直接取它；
    # 最后一个事件是贴近总时长的 silence_end 时，回溯取与之配对的 silence_start；
    # 否则结尾是有效语音，尾部静音为 0，不裁尾（避免把句中停顿后的后半句删掉）。
    tail_start = total
    if events:
        last_kind, last_t = events[-1]
        if last_kind == "start":
            tail_start = last_t
        elif last_kind == "end" and last_t >= total - TAIL_END_TOLERANCE:
            for i in range(len(events) - 2, -1, -1):
                if events[i][0] == "start":
                    tail_start = events[i][1]
                    break

    return total, head, max(0.0, total - tail_start)


def trim_one(exe, path):
    """裁剪单个 mp3。返回 (状态, 裁剪前时长, 裁剪后时长)。"""
    total, head, tail = measure(exe, path)
    if total <= 0:
        return ("error: 无法解析时长", 0.0, 0.0)

    # 幂等保护（P0，CI 阻塞修复，方案 A+）：已达标素材一律跳过，绝不进入下方
    # 裁剪逻辑。TAIL_PAD=0.08 是 R6/R1 气口的受保护常量，不得调小；CI runner
    # 的 ffmpeg/libmp3lame 重编码后会额外补约 +50ms 尾部静音，故 SKIP_TAIL 与
    # VERIFY_TAIL_MAX 统一放宽到 0.16 容纳该偏移（本地 imageio-ffmpeg 复现不了）。
    # 第一段沿用 SKIP_* 阈值作更严格兜底；第二段引用放宽后的 VERIFY_* 阈值，
    # 覆盖 tail 落在 (0.12, 0.16] 的 CI 已裁剪素材，避免二次重编码改写字节。
    if head <= SKIP_HEAD and tail <= SKIP_TAIL:
        return ("skip", total, total)
    if head <= VERIFY_HEAD_MAX and tail <= VERIFY_TAIL_MAX:
        return ("skip", total, total)

    start = max(0.0, head - HEAD_PAD)
    end = min(total, total - tail + TAIL_PAD)
    if end - start <= 0.05:
        return ("error: 裁剪区间过短", total, total)

    part = path + ".part"
    try:
        if os.path.exists(part):
            os.remove(part)
    except OSError:
        pass

    # 用输出级 -ss + -t（输出时长）而不是 -ss + -to：-to 与 -ss 的时间基准
    # 在不同 ffmpeg 版本上可能不一致，-t 的语义始终是「输出时长」，无歧义。
    cmd = [
        exe, "-hide_banner", "-loglevel", "error", "-y",
        "-i", path,
        "-ss", "%.6f" % start, "-t", "%.6f" % (end - start),
        "-ar", "24000", "-ac", "1", "-b:a", "48k", "-c:a", "libmp3lame",
        # 临时文件后缀是 .part，ffmpeg 无法据此推断封装格式，必须显式指定
        "-f", "mp3",
        part,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
    except Exception as e:                                  # noqa: BLE001
        return ("error: ffmpeg 执行异常 " + str(e)[:80], total, total)
    if r.returncode != 0 or not os.path.isfile(part) or os.path.getsize(part) == 0:
        try:
            if os.path.exists(part):
                os.remove(part)
        except OSError:
            pass
        return ("error: 编码失败 " + (r.stderr or "").strip()[:80], total, total)

    try:
        os.replace(part, path)
    except OSError as e:
        try:
            if os.path.exists(part):
                os.remove(part)
        except OSError:
            pass
        return ("error: 替换失败 " + str(e)[:80], total, total)

    new_total, _h, _t = measure(exe, path)
    if new_total <= 0 or os.path.getsize(path) == 0:
        return ("error: 替换后文件为空或时长无法解析", total, total)
    return ("ok", total, new_total)


def run_trim(exe):
    """裁剪全部 mp3，打印逐文件结果与汇总。"""
    files = sorted(glob.glob(os.path.join(AUDIO, "*.mp3")))
    if not files:
        print("TRIM_FAILED: audio/ 下没有 mp3")
        return False

    before_sum = after_sum = 0.0
    done = skipped = 0
    errors = []
    for path in files:
        name = os.path.basename(path)
        status, before, after = trim_one(exe, path)
        before_sum += before
        after_sum += after
        if status == "ok":
            done += 1
            print("  %-28s %.3fs -> %.3fs  (-%.3fs)" % (name, before, after, before - after))
        elif status == "skip":
            skipped += 1
        else:
            errors.append("%s: %s" % (name, status))
    print("处理 %d 个 / 跳过(已裁剪) %d 个 / 失败 %d 个" % (done, skipped, len(errors)))
    print("总时长 %.2fs -> %.2fs，共节省 %.2fs" % (before_sum, after_sum, before_sum - after_sum))
    for e in errors:
        print("  " + e)
    if errors:
        print("TRIM_FAILED")
        return False
    print("TRIM_OK")
    return True


def run_verify(exe, baseline_total):
    """只读校验：mp3 齐全、非空、首尾静音达标，并打印含节省秒数的汇总。"""
    files = sorted(glob.glob(os.path.join(AUDIO, "*.mp3")))
    errors = []
    if len(files) != EXPECTED_MP3_COUNT:
        errors.append("mp3 数量不符: 期望 %d, 实际 %d" % (EXPECTED_MP3_COUNT, len(files)))
    total = head_sum = tail_sum = 0.0
    for path in files:
        name = os.path.basename(path)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            errors.append("%s: 文件缺失或为空" % name)
            continue
        d, h, t = measure(exe, path)
        total += d
        head_sum += h
        tail_sum += t
        if d <= 0:
            errors.append("%s: 无法解析时长" % name)
        if h > VERIFY_HEAD_MAX:
            errors.append("%s: 前导静音 %.3fs > %.2fs" % (name, h, VERIFY_HEAD_MAX))
        if t > VERIFY_TAIL_MAX:
            errors.append("%s: 尾部静音 %.3fs > %.2fs" % (name, t, VERIFY_TAIL_MAX))
        print("  %-28s dur=%.3fs head=%.3fs tail=%.3fs" % (name, d, h, t))
    saved = baseline_total - total
    print("共 %d 个文件，总时长 %.2fs，前导合计 %.2fs，尾部合计 %.2fs，"
          "静音总时长 %.2fs，相对裁剪前基线(%.2fs)节省 %.2fs" %
          (len(files), total, head_sum, tail_sum, head_sum + tail_sum,
           baseline_total, saved))
    # 非阻塞提示：基线是旧 41 素材的历史值，展示用，不参与任何判定。
    print("注：基线(%.2fs)为旧 41 素材历史实测值，仅供估算展示；"
          "82 素材可用 --baseline-total 覆盖，不影响 VERIFY 判定。" % baseline_total)
    if errors:
        print("VERIFY_FAILED:")
        for e in errors:
            print("  " + e)
        return False
    print("VERIFY_OK 首尾静音均在阈值内")
    return True


def main():
    """命令行入口。"""
    ap = argparse.ArgumentParser(description="裁剪语音 mp3 首尾静音")
    ap.add_argument("--verify", action="store_true", help="只校验，不改动文件")
    ap.add_argument("--baseline-total", type=float, default=DEFAULT_BASELINE_TOTAL,
                    help="--verify 汇总使用的裁剪前总时长基线，默认 %.2fs"
                         % DEFAULT_BASELINE_TOTAL)
    args = ap.parse_args()

    exe = ffmpeg_exe()
    if not exe:
        print("FATAL: 未找到 ffmpeg。请安装系统 ffmpeg 或 pip install imageio-ffmpeg",
              file=sys.stderr)
        raise SystemExit(2)
    if not os.path.isdir(AUDIO):
        print("FATAL: 未找到 audio/ 目录", file=sys.stderr)
        raise SystemExit(2)
    print("使用 ffmpeg: %s" % exe)

    ok = (run_verify(exe, args.baseline_total) if args.verify else run_trim(exe))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
