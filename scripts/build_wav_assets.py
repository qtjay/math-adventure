# -*- coding: utf-8 -*-
r"""算术大冒险 - WAV 静态语音素材构建器

背景
----
真机实测语音卡顿根因：JS 侧 speakSequence() 每段都 new Audio() 串行播放，
8 段语音的段间隔达 600~730ms（WebView 每段解码 / 焦点开销），而每段音节
本身只有 0.34~0.44s。解决方案分三步：

  1. 采用 wav 格式（PCM，浏览器无需逐段解码，可直接按采样点拼 PCM）；
  2. 裁剪掉所有静音帧（不只是首尾）——现有 mp3 内部仍有大量静音帧；
  3. 答案语音在内存中淡入淡出拼成一个文件后播放（JS 侧实现，本脚本不管）。

本脚本负责第 1、2 步：把 audio/*.mp3 全部 41 个转换为同名 audio/*.wav，
统一为 24000Hz / 16bit / mono 的 PCM s16le，并对「拼接用素材」执行全静音
帧裁剪。原 mp3 一律保留不动，作为兜底与既有校验链（gen_number_audio.py /
trim_audio_silence.py --verify）的输入。

素材分两类
----------
* 拼接用素材（17 个）：num_*.mp3（14 个）+ say_correct_is_1 / say_half_1 /
  say_ten_1（3 个）。这些是会被 JS 逐段拼接的音节 / 短词，内部静音会直接
  累加成拖沓，因此执行「全静音帧裁剪」。
* 整句场景语音（24 个）：correct_* / wrong_* / achieve_* / combo_* /
  perfect_* / levelup_* / lucky_* / end_* / travel_arrive_* 等。句内自然停顿
  是语义的一部分，全部裁掉会让句子连得太死，因此只做 wav 转换、内容原样
  保留（它们此前已被 trim_audio_silence.py 裁过首尾静音）。

裁剪算法
--------
用 wave 读 PCM，按 10ms 窗口（24000Hz * 0.01 = 240 帧）计算 RMS：
    rms = sqrt( sum(s_i^2) / N )
rms < 200（16bit 满幅 32768）判为静音窗口，整窗删除；相邻非静音窗口
之间直接拼接、不留白。为不吞掉音节起始辅音 / 尾音，每个连续有声段的
首尾各保留 5ms（120 帧）余量（帧级 keep 掩码实现，重叠不重复）。

输出与一致性
------------
所有 wav 均由本脚本用标准库 wave 写标准 44 字节头，格式固定为
(framerate=24000, sampwidth=2, nchannels=1)，即 (24000, 2, 1)；末尾如为
奇数帧则补一个 0 采样点，保证偶数帧长度，方便 JS 侧直接按 16bit 采样点
拼 PCM。

原子写入 / 幂等
--------------
先写 <name>.wav.part，校验非空且 wave 可解析、格式正确后 os.replace；
任何失败都清理 .part 并保留原 wav。脚本每次都从 mp3 重新生成 wav（从不
读取 / 二次裁剪已有 wav），因此重复运行 md5 稳定。

用法
----
  python scripts/build_wav_assets.py            # 生成全部 41 个 wav
  python scripts/build_wav_assets.py --verify   # 只读校验，不改动任何文件

依赖：优先系统 ffmpeg；否则 imageio-ffmpeg 自带二进制
（GitHub Actions ubuntu-24.04 runner 自带系统 ffmpeg，本机用 imageio-ffmpeg）。

注意：本脚本不使用任何正则（Git Bash/MSYS 会把命令行参数里的反斜杠转义
改写成路径分隔符），ffmpeg 参数与文件名判定全部走字符串比较 / split。
"""
import argparse
import glob
import math
import os
import shutil
import struct
import subprocess
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO = os.path.join(ROOT, "audio")

# ---- 目标格式：所有 wav 必须完全一致，JS 侧才能直接按 16bit 采样点拼 PCM ----
SAMPLE_RATE = 24000          # Hz
SAMPLE_WIDTH = 2             # 字节，16bit（s16le）
CHANNELS = 1                 # mono
EXPECTED_MP3_COUNT = 41
EXPECTED_WAV_COUNT = 41
EXPECTED_SPLICE_COUNT = 17

# ---- 静音检测 / 裁剪参数 ----
WINDOW_FRAMES = 240          # 10ms @ 24000Hz
WINDOW_SECONDS = 0.01
RMS_THRESHOLD = 200          # 16bit 满幅 32768
EDGE_MARGIN_FRAMES = 120     # 5ms，连续有声段首尾保留的余量

# 拼接用素材：num_*.mp3（14 个）+ 三个 say_* 短词（3 个），共 17 个。
# 这些会被 JS 逐段拼接，内部静音会累加成拖沓，故执行「全静音帧裁剪」。
# 其余 24 个整句场景语音句内自然停顿是语义的一部分，只做 wav 转换、内容原样保留。
SPLICE_EXACT = frozenset((
    "say_correct_is_1.mp3",
    "say_half_1.mp3",
    "say_ten_1.mp3",
))


def is_splice_material(mp3_name):
    """判断是否为需要全静音帧裁剪的「拼接用素材」。

    Args:
        mp3_name: mp3 文件名（含扩展名），如 "num_3.mp3"。

    Returns:
        bool: True 表示属于 17 个拼接素材之一。
    """
    return ((mp3_name.startswith("num_") and mp3_name.endswith(".mp3"))
            or mp3_name in SPLICE_EXACT)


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


def decode_mp3_to_samples(exe, path):
    """用 ffmpeg 把 mp3 解码为 24000Hz / mono / s16le 的原始 PCM 采样点列表。

    PCM 直接输出到 stdout（不落盘），使 --verify 保持只读。ffmpeg 承担
    「转换」职责：重采样到 24000Hz、下混为 mono、编码为 pcm_s16le。

    Args:
        exe: ffmpeg 可执行文件路径。
        path: mp3 文件路径。

    Returns:
        (samples, error): error 为 None 表示成功，否则为错误描述字符串。
    """
    cmd = [
        exe, "-hide_banner", "-loglevel", "error",
        "-i", path,
        "-ar", str(SAMPLE_RATE),
        "-ac", str(CHANNELS),
        "-c:a", "pcm_s16le",
        "-f", "s16le",
        "-",
    ]
    try:
        r = subprocess.run(cmd, capture_output=True)
    except Exception as e:                                   # noqa: BLE001
        return None, "ffmpeg 执行异常 " + str(e)[:120]
    if r.returncode != 0:
        detail = (r.stderr or b"").decode("utf-8", "replace").strip()[:120]
        return None, "ffmpeg 解码失败 rc=%d %s" % (r.returncode, detail)
    raw = r.stdout or b""
    usable = len(raw) - (len(raw) % SAMPLE_WIDTH)
    count = usable // SAMPLE_WIDTH
    if count <= 0:
        return None, "ffmpeg 未输出有效 PCM 数据"
    try:
        samples = list(struct.unpack("<%dh" % count, raw[:usable]))
    except struct.error as e:
        return None, "PCM 解析失败 " + str(e)[:120]
    return samples, None


def window_rms(samples, start, end):
    """计算 samples[start:end]（单个 10ms 窗口）的 RMS。

    Args:
        samples: 16bit 采样点列表。
        start: 窗口起始帧（含）。
        end: 窗口结束帧（不含）。

    Returns:
        float: 该窗口的均方根幅值。
    """
    if end <= start:
        return 0.0
    total = 0
    for i in range(start, end):
        s = samples[i]
        total += s * s
    return math.sqrt(total / (end - start))


def classify_windows(samples):
    """把采样点切成非重叠 10ms 窗口，返回 [(start, end, is_silent), ...]。

    末尾不足 240 帧的残窗也参与判定（RMS 按实际帧数计算），保证不丢尾音。

    Args:
        samples: 16bit 采样点列表。

    Returns:
        list[tuple[int, int, bool]]: 窗口列表。
    """
    n = len(samples)
    windows = []
    for start in range(0, n, WINDOW_FRAMES):
        end = min(start + WINDOW_FRAMES, n)
        windows.append((start, end, window_rms(samples, start, end) < RMS_THRESHOLD))
    return windows


def silent_window_ratio(samples):
    """返回 (静音窗口数, 窗口总数, 静音窗口占比)。

    Args:
        samples: 16bit 采样点列表。

    Returns:
        tuple[int, int, float]: 占比取值 [0, 1]。
    """
    windows = classify_windows(samples)
    total = len(windows)
    silent = sum(1 for _s, _e, is_silent in windows if is_silent)
    return silent, total, (silent / total if total else 0.0)


def trim_all_silence(samples):
    """对拼接素材执行全静音帧裁剪。

    步骤：
      1. 按 10ms 窗口算 RMS，rms < 200 判静音窗口；
      2. 找连续有声段（相邻非静音窗口合并）；
      3. 帧级 keep 掩码：非静音窗口整窗保留，每个有声段首尾各额外保留
         5ms（120 帧）余量以保护起始辅音 / 尾音；
      4. 按 keep 顺序拼接保留帧，静音帧整窗删除、段间不留白。

    Args:
        samples: 16bit 采样点列表（来自 ffmpeg 解码的 mp3）。

    Returns:
        (out, deleted, n_before, n_after):
            out 为裁剪后采样点列表；deleted 为整窗删除的静音窗口数；
            n_before / n_after 为裁剪前后帧数。
    """
    n = len(samples)
    if n == 0:
        return [], 0, 0, 0
    windows = classify_windows(samples)
    if not any(not w[2] for w in windows):
        # 极端兜底：整段都判为静音则不裁剪，避免产出空文件
        return list(samples), 0, n, n

    # 连续有声段：相邻的非静音窗口合并为一段
    segments = []
    cur_start = None
    cur_end = None
    for start, end, is_silent in windows:
        if not is_silent:
            if cur_start is None:
                cur_start = start
            cur_end = end
        elif cur_start is not None:
            segments.append((cur_start, cur_end))
            cur_start = None
            cur_end = None
    if cur_start is not None:
        segments.append((cur_start, cur_end))

    # 帧级 keep 掩码（字节数组，1 表示保留该帧）
    keep = bytearray(n)
    for start, end, is_silent in windows:
        if not is_silent:
            keep[start:end] = b"\x01" * (end - start)
    for seg_start, seg_end in segments:
        pre = max(0, seg_start - EDGE_MARGIN_FRAMES)
        post = min(n, seg_end + EDGE_MARGIN_FRAMES)
        keep[pre:seg_start] = b"\x01" * (seg_start - pre)
        keep[seg_end:post] = b"\x01" * (post - seg_end)

    out = [samples[i] for i in range(n) if keep[i]]
    # 「整窗删除」只统计所有帧都被丢弃的静音窗口（被 5ms 余量覆盖的不算）
    deleted = sum(1 for start, end, is_silent in windows
                  if is_silent and not any(keep[start:end]))
    return out, deleted, n, len(out)


def pad_to_even_frames(samples):
    """末尾补 0 采样点，保证帧数为偶数（避免奇数帧）。

    Args:
        samples: 16bit 采样点列表（原地可能被修改）。

    Returns:
        list[int]: 偶数帧长度的采样点列表。
    """
    if len(samples) % 2 == 1:
        samples.append(0)
    return samples


def write_wav(path, samples):
    """用标准库 wave 写 24000Hz / 16bit / mono 的标准 PCM wav。

    Args:
        path: 输出路径（可为 .part 临时文件）。
        samples: 16bit 采样点列表。
    """
    data = struct.pack("<%dh" % len(samples), *samples) if samples else b""
    with wave.open(path, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(data)


def read_wav_info(path):
    """校验 wav：存在、非空、wave 可解析、格式 (24000,2,1)、数据完整。

    Args:
        path: wav 文件路径。

    Returns:
        (params, nframes, error): error 为 None 表示通过。
    """
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        return None, 0, "文件缺失或为空"
    try:
        with wave.open(path, "rb") as wf:
            params = wf.getparams()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)
    except (wave.Error, EOFError, OSError, ValueError) as e:
        return None, 0, "wave 无法解析: " + str(e)[:100]
    if (params.framerate, params.sampwidth, params.nchannels) != (
            SAMPLE_RATE, SAMPLE_WIDTH, CHANNELS):
        return None, 0, "格式不符 rate=%d width=%d ch=%d" % (
            params.framerate, params.sampwidth, params.nchannels)
    expected_bytes = nframes * SAMPLE_WIDTH * CHANNELS
    if nframes <= 0 or len(raw) != expected_bytes:
        return None, 0, "数据不完整 nframes=%d bytes=%d (期望 %d)" % (
            nframes, len(raw), expected_bytes)
    return params, nframes, None


def cleanup(path):
    """删除临时文件（忽略不存在 / 删除失败），保证失败时不残留 .part。"""
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def read_wav_samples(path, nframes):
    """从 wav 读出全部 16bit 采样点列表（供 --verify 统计静音占比）。

    Args:
        path: wav 文件路径。
        nframes: 该 wav 的帧数。

    Returns:
        list[int]: 16bit 采样点列表。
    """
    with wave.open(path, "rb") as wf:
        raw = wf.readframes(nframes)
    count = len(raw) // SAMPLE_WIDTH
    return list(struct.unpack("<%dh" % count, raw[:count * SAMPLE_WIDTH]))


def build_one(exe, mp3_path):
    """从单个 mp3 生成同名 wav（原子写入、失败保留原文件）。

    Args:
        exe: ffmpeg 可执行文件路径。
        mp3_path: mp3 文件路径。

    Returns:
        dict: 含 wav / splice / ok / error / 裁剪前后帧数、时长、删窗数。
    """
    name = os.path.basename(mp3_path)
    base = os.path.splitext(name)[0]
    wav_path = os.path.join(AUDIO, base + ".wav")
    part = wav_path + ".part"
    splice = is_splice_material(name)
    result = {
        "wav": base + ".wav",
        "splice": splice,
        "ok": False,
        "error": "",
        "before_frames": 0,
        "after_frames": 0,
        "deleted_windows": 0,
        "before_sec": 0.0,
        "after_sec": 0.0,
    }

    samples, err = decode_mp3_to_samples(exe, mp3_path)
    if err:
        result["error"] = err
        cleanup(part)
        return result
    result["before_frames"] = len(samples)
    result["before_sec"] = len(samples) / SAMPLE_RATE

    if splice:
        out, deleted, _n0, _n1 = trim_all_silence(samples)
        result["deleted_windows"] = deleted
    else:
        out = list(samples)                       # 场景语音保留内容原样
    out = pad_to_even_frames(out)
    result["after_frames"] = len(out)
    result["after_sec"] = len(out) / SAMPLE_RATE

    cleanup(part)
    try:
        write_wav(part, out)
        _params, _nframes, verr = read_wav_info(part)
        if verr:
            result["error"] = "产物校验失败: " + verr
            cleanup(part)
            return result
        os.replace(part, wav_path)
    except OSError as e:
        result["error"] = "写入失败 " + str(e)[:100]
        cleanup(part)
        return result
    result["ok"] = True
    return result


def run_build(exe):
    """生成全部 wav，打印逐文件结果与汇总。

    Args:
        exe: ffmpeg 可执行文件路径。

    Returns:
        bool: 全部成功返回 True。
    """
    mp3s = sorted(glob.glob(os.path.join(AUDIO, "*.mp3")))
    if not mp3s:
        print("BUILD_FAILED: audio/ 下没有 mp3")
        return False

    results = []
    for mp3 in mp3s:
        r = build_one(exe, mp3)
        results.append(r)
        if r["splice"]:
            print("  %-26s [拼接] %.3fs -> %.3fs  删窗 %2d  (-%.3fs)" % (
                r["wav"], r["before_sec"], r["after_sec"],
                r["deleted_windows"], r["before_sec"] - r["after_sec"]))
        else:
            print("  %-26s [场景] %.3fs -> %.3fs  原样保留（删窗 0）" % (
                r["wav"], r["before_sec"], r["after_sec"]))
        if not r["ok"]:
            print("       错误: %s" % r["error"])

    ok_count = sum(1 for r in results if r["ok"])
    file_errors = [(r["wav"], r["error"]) for r in results if not r["ok"]]
    summary_errors = []
    if len(results) != EXPECTED_MP3_COUNT:
        summary_errors.append("mp3 数量不符: 期望 %d, 实际 %d" % (
            EXPECTED_MP3_COUNT, len(results)))
    splice_all = [r for r in results if r["splice"]]
    if len(splice_all) != EXPECTED_SPLICE_COUNT:
        summary_errors.append("拼接素材数量不符: 期望 %d, 实际 %d" % (
            EXPECTED_SPLICE_COUNT, len(splice_all)))
    all_errors = file_errors + [("汇总", m) for m in summary_errors]

    # 以磁盘实际产物统计总字节 / 总时长
    total_bytes = 0
    total_frames = 0
    for r in results:
        wp = os.path.join(AUDIO, r["wav"])
        if os.path.isfile(wp):
            total_bytes += os.path.getsize(wp)
            _p, nf, e = read_wav_info(wp)
            if e is None:
                total_frames += nf

    ok_splice = [r for r in splice_all if r["ok"]]
    s_before = sum(r["before_sec"] for r in ok_splice)
    s_after = sum(r["after_sec"] for r in ok_splice)
    s_deleted = sum(r["deleted_windows"] for r in ok_splice)
    trimmed = s_before - s_after
    saved_ratio = (trimmed / s_before * 100.0) if s_before > 0 else 0.0

    print("处理 %d / %d 个，失败 %d 个" % (
        ok_count, len(results), len(results) - ok_count))
    print("wav 总字节 %d (%.1f KB)，总时长 %.2fs（%d 个文件）" % (
        total_bytes, total_bytes / 1024.0, total_frames / SAMPLE_RATE,
        len(results)))
    print("17 个拼接素材：整窗删除静音窗口 %d 个（约 %.2fs），时长 %.2fs -> %.2fs，"
          "合计裁掉 %.2fs 静音，节省 %.1f%%" % (
              s_deleted, s_deleted * WINDOW_SECONDS, s_before, s_after,
              trimmed, saved_ratio))
    for w, e in all_errors:
        print("  !! %s: %s" % (w, e))
    if all_errors or ok_count != len(results):
        print("BUILD_FAILED")
        return False
    print("BUILD_OK")
    return True


def run_verify(exe):
    """只读校验：41 个 wav 齐全、格式一致、拼接素材静音显著下降。

    把 mp3 解码到内存（stdout，不落盘）后与对应 wav 分别统计 10ms 静音
    窗口占比：逐文件要求不高于原 mp3，整体要求平均占比至少下降一半。

    Args:
        exe: ffmpeg 可执行文件路径。

    Returns:
        bool: 全部通过返回 True。
    """
    mp3s = sorted(glob.glob(os.path.join(AUDIO, "*.mp3")))
    wavs = sorted(glob.glob(os.path.join(AUDIO, "*.wav")))
    errors = []
    if len(mp3s) != EXPECTED_MP3_COUNT:
        errors.append("mp3 数量不符: 期望 %d, 实际 %d" % (
            EXPECTED_MP3_COUNT, len(mp3s)))
    if len(wavs) != EXPECTED_WAV_COUNT:
        errors.append("wav 数量不符: 期望 %d, 实际 %d" % (
            EXPECTED_WAV_COUNT, len(wavs)))

    total_frames = 0
    total_bytes = 0
    splice_count = 0
    r_mp3_sum = 0.0
    r_wav_sum = 0.0
    for mp3 in mp3s:
        name = os.path.basename(mp3)
        wav_path = os.path.join(AUDIO, os.path.splitext(name)[0] + ".wav")
        wav_name = os.path.basename(wav_path)
        _params, nframes, verr = read_wav_info(wav_path)
        if verr:
            errors.append("%s: %s" % (wav_name, verr))
            continue
        total_frames += nframes
        total_bytes += os.path.getsize(wav_path)
        if not is_splice_material(name):
            print("  %-26s [场景] %.3fs  格式 (24000,2,1) OK" % (
                wav_name, nframes / SAMPLE_RATE))
            continue

        splice_count += 1
        m_samples, m_err = decode_mp3_to_samples(exe, mp3)
        if m_err:
            errors.append("%s: 对应 mp3 无法解码用于对比: %s" % (wav_name, m_err))
            continue
        m_silent, m_total, r_mp3 = silent_window_ratio(m_samples)
        w_samples = read_wav_samples(wav_path, nframes)
        w_silent, w_total, r_wav = silent_window_ratio(w_samples)
        r_mp3_sum += r_mp3
        r_wav_sum += r_wav
        ok_ratio = r_wav <= r_mp3 + 0.02
        if not ok_ratio:
            errors.append("%s: 静音占比未下降 mp3=%.1f%% wav=%.1f%%" % (
                wav_name, r_mp3 * 100, r_wav * 100))
        print("  %-26s [拼接] mp3静音 %2d/%-2d=%5.1f%%  wav静音 %2d/%-2d=%5.1f%%  %s" % (
            wav_name, m_silent, m_total, r_mp3 * 100,
            w_silent, w_total, r_wav * 100,
            "OK" if ok_ratio else "偏高"))

    if splice_count != EXPECTED_SPLICE_COUNT:
        errors.append("拼接素材数量不符: 期望 %d, 实际 %d" % (
            EXPECTED_SPLICE_COUNT, splice_count))
    if r_mp3_sum > 0 and r_wav_sum > r_mp3_sum * 0.5:
        errors.append("拼接素材整体静音占比下降不足: mp3 合计 %.1f%%, wav 合计 %.1f%%" % (
            r_mp3_sum * 100, r_wav_sum * 100))

    print("共 %d 个 wav，总时长 %.2fs，总字节 %d (%.1f KB)" % (
        len(wavs), total_frames / SAMPLE_RATE, total_bytes, total_bytes / 1024.0))
    if splice_count:
        print("17 个拼接素材静音窗口占比：mp3 平均 %.1f%% -> wav 平均 %.1f%%"
              "（下降 %.1f 个百分点，整体降幅 %.1f%%）" % (
                  r_mp3_sum / splice_count * 100, r_wav_sum / splice_count * 100,
                  (r_mp3_sum - r_wav_sum) / splice_count * 100,
                  (1 - r_wav_sum / r_mp3_sum) * 100 if r_mp3_sum else 0.0))
    if errors:
        print("VERIFY_FAILED:")
        for e in errors:
            print("  " + e)
        return False
    print("VERIFY_OK 41 个 wav 齐全，格式统一 24000Hz/16bit/mono，拼接素材静音已显著裁剪")
    return True


def main():
    """命令行入口。"""
    ap = argparse.ArgumentParser(
        description="构建 WAV 静态语音素材（mp3 转 PCM + 拼接素材全静音帧裁剪）")
    ap.add_argument("--verify", action="store_true",
                    help="只校验，不改动文件")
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
    ok = run_verify(exe) if args.verify else run_build(exe)
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
