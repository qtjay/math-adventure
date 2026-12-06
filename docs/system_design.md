# 算术大冒险 · 阶段 2 + 阶段 3 语音韵律优化与 0~99999 覆盖 —— 增量系统架构设计与任务分解

| 项 | 内容 |
|---|---|
| 文档版本 | **v1.3.2-design（增量修订版）** —— 依据 **PRD v1.5 定稿** + 主理人 4 组追加实测 + PM 三点确认修订；与 PRD v1.5 完全对齐 |
| 代码基线 | `cf44e53` = v1.2.9（已回退 v1.2.8 WAV/内存 crossfade，现为 mp3 逐段 `speakSequence()` 纯串行播放，无淡变、无相加）；T01 已由工程师提交 `dd9224d` / `5f077cd` |
| 需求基线 | PM 许清楚《增量 PRD **v1.5** 定稿》全文（R1~R18 / Q1~Q11 / 0~99999 读法规则 / 验收口径） |
| 用户原话 | 「阶段 2改善了很多，采用，另外加上阶段3，最大覆盖0-99999」 |
| 设计范围 | **只读分析 + 输出文档，不修改任何产品代码**；临时验证脚本放 `debug/`（已被 `.gitignore` 忽略） |
| 交付物 | `docs/system_design.md`、`docs/sequence-diagram.mermaid`、`docs/class-diagram.mermaid`；验证脚本 `debug/prosody_oracle_check.py`、`debug/verify_trim_idempotency.py`、`debug/verify_trim_minimal.py` |

> **v1.3.2 相对 v1.3.1**：按 PM v1.3 三点确认，修正 §1.8.3 的措辞 —— **`trim_one()` 的跳过 `if` 是既有逻辑，A+ 不新增、不重复、不改写它**；最小必需改动只是 `SKIP_TAIL` / `VERIFY_TAIL_MAX` 两个常量放宽到 0.16（+ 计数 78 + 基线说明），已用 `debug/verify_trim_minimal.py` 对照验证（`current` 版 3 个 CI 偏移素材 skip、字节不变、`VERIFY_OK`）。另精确化 §1.3.6 的 `speak()` 表述、把 §1.3.5 的「未来启用边界」明确标注为归档说明。**结论与 PRD v1.3 完全一致：R1 固定下限 ≥90ms、本轮不做淡变、C9 加固为 P2 可选。**
>
> **v1.3.2 追加（工程师只读反馈，见 §1.8.3「磁盘现状」框）**：磁盘上 `trim_one()` 实为**两段跳过 `if` 并存**（原有 `SKIP_*` 段 + 早期按 v1.3.1 语义统一加的 `VERIFY_*` 段）。主理人已明确要求保留第二段，工程师不擅自改。二者**行为等价、无副作用**；架构结论「只改 2 个常量即自动生效、无需新增跳过逻辑」**仍成立**（第二段是冗余的可选语义统一，不是缺陷修复的必要条件）。**T05 静态验收按「两段并存」核对，勿误判为「多了不该有的代码」。**

> **v1.3.1 相对 v1.3.0 的三处实质修订（务必以本版为准）**
> 1. **R1「90ms 气口」改判为「靠素材自带 `TAIL_PAD=80ms` 满足，`speakSequence` 零改动、JS 插定时器标为不做」** —— 主理人实测 11 个素材尾部连续静音 80~100ms；本地 `silencedetect` 实测 41 个素材 tail 0.073~0.089s；CI 侧 tail 0.126~0.142s。段间天然低能量区 ≥90ms，且 `onended`/切题链路零回归。详见 §1.3。
> 2. **新增 P0 阻塞任务：CI `trim_audio_silence.py` 幂等缺陷修复（方案 A+）** —— 主理人 CI 空跑 `47671783462` 失败，本轮 `force=true` 必踩。已用 `debug/verify_trim_idempotency.py` 在临时副本上验证修法有效。详见 §1.8 / T01。
> 3. **Q10 按「无 JS 气口 + 韵律单元 4~5 段」重算** —— 最坏句总链路估算降至 12.5~13.4s（原估算 14.6s），仍临界；结论维持「推荐上调 15000ms」，但紧迫度下降。详见 §1.7。
> 另按 PRD v1.1 修正 **R2 定性**：「不相加」是硬约束（本轮由纯串行单 `Audio` 保证，列为独立 P0 验收项）；「端点淡变」是**可选增强、本轮明确不启用**（登记决策，不写「已天然满足无需改动」）。

> **给工程师的一句话**：本轮**不要在 `speakSequence` 里插任何 `setTimeout` 气口**（`index.html` 播放链路一行不改）；**先修 `trim_audio_silence.py` 的幂等缺陷并把改动推到 CI ref**，再触发 `workflow_dispatch(force=true)` 真实验证 CI 全绿、从 `audio-assets` 取回 54 个素材，然后才改 JS、生成四份产物。详见 §1.3 / §1.8 / §7。

---

# Part A：系统设计

## 1. 实现方案与技术选型判定

### 1.1 核心技术难点

| # | 难点 | 结论 |
|---|---|---|
| D1 | **纯串行 mp3 播放下如何满足「段间 ≥90ms 低能量区」**，同时不回潮 v1.2.8 式波形相加/淡变、不拖慢节奏 | **靠素材自带 `TAIL_PAD=80ms`（+`HEAD_PAD=20ms`），`speakSequence` 零改动**；明确否决 JS `setTimeout` 气口（会拖长每段、放大 Q10）。见 §1.3 |
| D2 | 0~99999 读法在「数字+位权」韵律单元粒度下的正确性（万级补零、省「一」、连续零、末尾零） | 拆成 `numberToProsodyUnits(n)` + `_readBelow10000(r, hasHigher)` 两个纯函数；已用 Python oracle 对 25 必过 + 22 补充样例 + 全量 100000 个整数验证通过。见 §3.3 |
| D3 | **CI `trim_audio_silence.py` 幂等缺陷（P0 阻塞）**：已裁剪素材二次裁剪后尾部超 `VERIFY_TAIL_MAX=0.12` → `VERIFY_FAILED` → CI 不上传 artifact / 不 push `audio-assets` | 方案 **A+**：`SKIP_TAIL`/`VERIFY_TAIL_MAX` **两个常量同步放宽到 0.16**（`SKIP_TAIL` 就是既有跳过 `if` 的阈值，放宽后自动生效，**不新增/不改写跳过逻辑**）；`TAIL_PAD=0.08` 保持不动。见 §1.8 |
| D4 | 素材生成链路的环境约束 | 本地 edge-tts 连不上微软端点；edge-tts 不支持自定义 SSML；只能走 CI(`force=true`) → `audio-assets` 分支 → git 取回。工程师不调 TTS。见 §1.2 Q6/Q9 |
| D5 | 54 个 JOBS / manifest / 78 计数 / 两份 audio / 四份 HTML 的一致性 | 单一契约源：`gen_number_audio.py` 的 `JOBS` ↔ `index.html` 的 `NUMBER_VOICE` ↔ `audio/manifest.json`；`trim` 的 `EXPECTED_MP3_COUNT=78` 兜底计数；产物由三条生成命令齐跑。见 §3.5 / §8 |
| D6 | 切题节奏不回归（onDone 语义、硬兜底、SESSION 守卫、答对 650ms、1750ms 起播延迟） | 播放链路零改动 → 全部原样保留；唯一需按 §1.7 处理的是 `WRONG_VOICE_HARD_LIMIT_MS` |

### 1.2 框架 / 库选型与架构模式

| 层 | 选型 | 理由 |
|---|---|---|
| 素材生成层（仅 CI） | Python 3.12 + `edge-tts` + `ffmpeg`（`silencedetect` + `libmp3lame`） | 沿用现有通道；`Communicate(text, voice, rate=, pitch=)` 原生支持 Q2；runner `ubuntu-24.04` 自带 ffmpeg |
| 契约层 | `audio/manifest.json`（`voices`/`lines`/`files`/`rate`/`pitch`），由 `merge_manifest()` **单点写入** | `verify()` 校验「9 个原有场景不得丢失」，天然保护 24 场景语音登记 |
| 播放层 | **原生 HTML5 `Audio`**（现有 `speakSequence` 独立通道，**本轮一行不改**） | 全离线、零依赖、APK 不膨胀、零回归风险 |
| **明确否决** | ❌ Web Audio API / `AudioContext` / `GainNode` / `OfflineAudioContext` / overlap-add / crossfade / 解码重编码 / 多段合成单文件 / 两路波形相加 / **运行时「先淡出后淡入」** | R2 硬性：v1.2.8 回退原因即「机器人感太强 + 波形相加」。「不相加」由单 `Audio` 实例 + `onended` 串行保证；「端点淡变」是 PRD v1.1 明确的**可选增强，本轮不启用**（见 §1.3.5） |
| 产物同步层 | Python 标准库（`make_trial.py` / `make_preview.py`）+ Node 标准库（`sync-web.js`） | 三条命令齐跑，无第三方依赖 |
| 运行时 | **零新增依赖** | 全离线 / APK ≤4MB |

**架构模式**：单文件 SPA 内按「**配置（NUMBER_VOICE / 常量） → 纯函数（numberToProsodyUnits / answerVoiceFiles / answerDigits / wrongHoldMs） → 播放器（speakSequence，本轮不动） → 调度器（scheduleWrongAdvance / speakCorrectAnswer）**」四层组织。纯函数与副作用严格分离，便于 `debug/` 脚本独立复刻做 oracle 单测。

### 1.3 ★ R1「90ms 气口」机制判定（本轮最关键结论，已改判）

#### 1.3.1 三组实测数据

| 来源 | 口径 | 实测尾部静音 |
|---|---|---|
| 主理人（ffmpeg 解码 + 10ms 窗口 RMS<200） | 11 个现有 JOBS 素材 | **80~100ms**（`num_2` 100ms，其余 80~90ms） |
| 本设计本地复测 `trim_audio_silence.py --verify`（imageio-ffmpeg v9.0.2 / `silencedetect=-45dB:d=0.05`） | 仓库 41 个已裁剪 mp3 | **tail 0.073~0.089s，head 0.000s，VERIFY_OK** |
| 主理人 CI 空跑 `47671783462`（runner 系统 ffmpeg） | 同一批素材经 Trim 后 | **tail 0.126~0.142s**（版本相关编码/检测偏移约 +50ms） |

三组数据共同证明：**每个素材天然自带 ≥80ms 尾部静音**（`TAIL_PAD=0.08` 的产物），叠加 `HEAD_PAD=0.02`（20ms 头部），相邻两段拼接后的**连续低能量区 ≈100~160ms**，均 **≥90ms**。

#### 1.3.2 为什么「素材自带气口」在纯串行播放下确实成立

`index.html:1839-1864` 的 `playNext()` 中，`a.onended=advance` 在 **mp3 播放到文件末尾时**触发 —— 尾部静音是**文件内的 PCM 数据、会被真实播放出来**，不是元数据或可跳过的间隙。随后 `advance()` 立即 `playNext()` → `new Audio()` → 加载解码 → 播下一段（其开头有 20ms 头部静音）。因此：

```
段间低能量区 = 上一段尾部静音(80~142ms) 
             + WebView new Audio 解码/启动间隙(≥0，v1.2.7 实测段占用 600~730ms 的主要来源)
             + 下一段头部静音(20ms)
```

**验收只要求「≥90ms」这个下限**，而解码间隙只会让静音**更长**、不会更短 → 下限由素材波形确定性保证，可离线客观测量。我 v1.3.0 版把「素材自带 padding」判为「不可控、不可测」是**过度保守**：不可控的是**上限**（解码间隙），而验收约束的是**下限**，二者不能混淆。

#### 1.3.3 方案比较与最终判定

| 方案 | 判定 | 理由 |
|---|---|---|
| A. **沿用素材自带 `TAIL_PAD=80ms`（+`HEAD_PAD=20ms`）** | ✅ **采纳 / 推荐** | 实测 100~160ms ≥90ms；`TAIL_PAD` 是 `trim` 脚本**显式**保留的固定值（PRD R6 明确「尾部 80ms padding，现有 trim 已满足，复跑 --verify」）；`speakSequence` 一行不改 → 切题链路零回归；不额外拖长每段 |
| B. **JS 里 `setTimeout(playNext, 90)`**（我 v1.3.0 的原推荐） | ❌ **否决 / 标为不做** | ① 与 A 叠加会把气口拉到 170~250ms，与 Q3「固定 90ms」和「答题节奏不能明显拖慢」冲突；② 每段 +90ms，最坏句 12 段 **+990ms**，直接放大 Q10 的 12000ms 硬兜底风险；③ 与 R6「现有 trim 已满足」矛盾（若 R1 还得加 JS，R6 就不该写「已满足」）；④ 需要改 `_seqState`/`_seqAbortCurrent`/`advance`/`speak()`，引入回归面 |
| C. HTML5 `Audio` 音量淡出淡入 / Web Audio `GainNode` | ❌ **否决** | R2 明确禁止；需解码/重编码，引入相加风险与 APK 复杂度；PRD v1.1 已定性为「可选增强」，本轮不启用 |
| D. overlap-add / 多段合成单文件 crossfade | ❌ **否决** | R2 硬性禁止回潮 v1.2.8 |

**结论**：**R1 靠素材自带 `TAIL_PAD=80ms` 满足，不在 JS 里插任何定时器；`speakSequence` / `_seqState` / `_seqAbortCurrent` / `speak()` 全部零改动。** 「JS 插气口」在任务列表中明确标为 **不做**。

**保留条件（必须同时成立，否则 R1 前提失效）**：
1. 54 个新素材**全部经 CI 的 Trim 步骤裁剪**（原始 edge-tts 素材尾部静音约 1.5s，未裁剪会让节奏崩坏）→ 依赖 §1.8 的 trim 修法生效 + T02 的 CI 真实验证；
2. `TAIL_PAD=0.08` / `HEAD_PAD=0.02` **列为受保护常量，本轮及后续不得调小**（§8）；
3. 「固定 90ms」按 **「固定下限 ≥90ms、不分级」** 理解（素材实测随 ffmpeg 版本在 80~142ms 波动）。若主理人要求「恰好 90ms」，需另议（只能回到 JS 定时器或改 trim 参数，均不推荐）→ 见 §5 待拍板 4。

#### 1.3.4 波形验收方法（`debug/measure_gap.py`，T05）

1. 取 `answerVoiceFiles(q)` 的文件名序列（例 `1425` → `[say_correct_is_1, num_1qian, num_4bai, num_2shi, num_5]`）。
2. 用 ffmpeg 把每段解码为统一 PCM（`-ar 24000 -ac 1 -f s16le`），按序列**首尾直接顺序拼接**（不 overlap、不 crossfade）成一条 WAV。
3. 在每个拼接点前后取 ±300ms 窗口，用 **10ms 帧、RMS < 200**（与主理人实测口径一致）判定低能量，测**连续低能量区长度**，要求 **≥90ms**（预期 100~160ms）。
4. **拼接无失真（R2 硬判据，T05 rev.2 修订）**：
   - **逐样本一致**：验收 WAV 的 PCM 与「各段原始解码 PCM 直接顺序拼接」逐样本完全相同（`diff_samples=0`、`max|Δsample|=0`）→ 证明无增益、无淡变、无 overlap、无相加、无重采样；
   - **同源对照 `|Δ(A,B)| ≤ 0.1dB`**：同一拼接点、同一测量口径下，A 路 = 各段原始 PCM 顺序拼接、B 路 = 验收 WAV 文件 PCM，分别测得 RMS 波动之差 ≤0.1dB → 证明拼接本身不引入额外响度变化；
   - 与第 3 条「气口 ≥90ms」、第 5 条「无两路相加」共同构成完整 P0 硬判据。
   > ⚠️ **原判据作废说明（架构侧自查，依据 `debug/t05_qa_report.md` rev.2 §2.2）**：原第 4 条为「拼接点前后各 100ms 有效语音段 `|20·log10(RMS_after/RMS_before)| ≤1.5dB`（同声线 / 同 rate·pitch / 同 trim 参数保证）」，其**前提不成立** —— 同声线只保证音色一致，**不保证不同音节**（「是 / 一千 / 四百 / 二十 / 五」）各自合成结果的 RMS 一致；基频、共振峰、时长的固有差异导致实测 **1.51~5.09dB**（QA 独立复现 **1.62~6.79dB**），属**素材属性**而非链路失真。且运行时是 mp3 逐段 `new Audio()` 播放，**物理上不存在「拼接点」**，离线 WAV 只是验收代理物。故原条降级为 **参考观测项（不参与 PASS/FAIL）**；若保留响度类指标，应测「同一拼接点拼接前/后的**同源** PCM 响度差」，而非「跨不同音节素材的响度是否相近」。
   > **⚠️ 治理状态：判据修订待 PM 同步 PRD §6.1 验收口径 + 主理人确认后生效。** 在确认前，T05 报告 §2.2.1 的 **`[FAIL]`（按原字面阈值 ≤1.5dB 不达标）必须保留记录、不得改写为 PASS**；§2.2.1 `[FAIL]` 与 §2.2.2「按失真判据 `[PASS]`」**两条并列归档**，不伪造通过。本轮已实测：逐样本 `diff_samples=0` / `max|Δ|=0`、同源对照 `0.000dB`、气口 `[100,110,110,100]ms`、播放链路 5 函数相对 v1.2.9 `IDENTICAL`。
5. **无两路相加（R2）**：拼接为顺序串接而非混流，波形上不存在任何时刻两路信号叠加；配合代码层断言（`speakSequence` 单 `Audio` 实例、`onended` 串行、`a.volume=1` 恒定、段间无重叠）双重证明。脚本输出逐拼接点表格。
6. **区分两类时长**（不要混为一谈）：「**素材内气口**」= 波形内的静音，离线拼接即可测，是本轮验收对象；「**播放链路开销**」= WebView 每段 `new Audio()` 的解码/焦点开销（v1.2.7 真机段占用 600~730ms），按**段数**计，阶段 3 把 7 段降到 4~5 段后自然减少，属真机节奏回归项，不参与「≥90ms」客观判定。

#### 1.3.5 R2 定性（按 PRD v1.1 修正，不能写「已天然满足无需改动」）

- **「不相加」= 硬约束（P0 验收项）**：由「单 `Audio` 实例 + `onended` 串行推进 + 段间无重叠 + `a.volume=1` 恒定」保证。**本轮不新增任何波形处理**，并在 T05 用 `debug/measure_gap.py` 客观验证「拼接点无两路叠加」。当前 v1.2.9 连淡变都没有，故「不相加」也是**必须显式验收**的约束，而非可以默认略过。
- **「端点淡变（先淡出后淡入）」= 本轮不做**（与 PRD v1.5 定稿一致：保持纯串行不相加；主理人原口径里的「淡变」本就是可选增强，经实测不启用）。理由同 §1.2。
  > **以下仅为归档说明，不属于本轮任务，工程师不得实现**：若未来启用，安全边界是「只允许离线预处理进素材、先淡出后淡入的短处理；禁止运行时两路波形相加、禁止 overlap-add、禁止多段合成单文件 crossfade」。本轮 `index.html` 播放链路不存在任何淡变实现。
- 任务分解里 R2 以 **T05 的独立 P0 验收项 + P2 可选增强（本轮不做）** 呈现，不作为「无需改动」项。

#### 1.3.6 对 `onDone` / 切题链路的影响（播放链路零改动 → 全部零影响）

| 链路环节 | 影响 |
|---|---|
| `speakSequence(files, delay, onDone)` 签名 / `onDone` = 整段真实播完 | **不变**（一行未改） |
| `finished()` / `st.lastEndTs` / `_seqPump` 的 `effDelay` 跨 task 压缩 | **不变** |
| `+1s 切题` / `WRONG_VOICE_TAIL_MS=1000` / 硬兜底 | **不变**；且因不加 JS 气口，语音串比「加气口」方案**短 (段数-1)×90ms**，直接缓解 Q10 |
| `stopSequence()` / `_seqAbortCurrent()` / `token` 守卫 / `SESSION!==s` | **不变**（无需新增 `gapTimer` 清理） |
| 语音关闭 / 素材缺失 / 无 `Audio` 的同步回吐 `onDone`（`returned/syncDone/played`） | **不变** |
| 答对 650ms / 进度提示单段 `speakSequence(extra,1900)` | **不变** |
| 1750ms 起播延迟（等 `wrong_*.mp3` 最长 1.63s） | **仍够**（24 场景语音未变） |
| `speak()` 防叠加守卫 `if(_seqState.running&&_seqState.audio)return` | **本轮不动 / P2 可选加固**（与 PRD v1.3 C9 一致，非必做、不阻塞验收）。改判后 `advance()` **同步**调用 `playNext()`，`st.audio` 由 `null` 变为新 `Audio` 在同一个调用栈内完成，`speak()` 作为另一个 task 无法插入观察 → **「`running===true && audio===null`」窗口在 JS 单线程内不可观测**，该风险前提消失（PM v1.3 的推理，比 v1.3.1 原表述更严谨）。`if(_seqState.running)return` 虽更严谨、仅 1 行，但本轮播放链路零改动，故不做 |

### 1.4 Q1~Q11 逐条技术判定（v1.1 修订）

| # | 判定 | 要点 |
|---|---|---|
| **Q1** | **采纳 + 精确化** | `VOICE_WRONG` **实际只服务 `say_correct_is_1`**（`JOBS` 里仅此一条 + `SCENE_VOICE.say_correct_is`），变量名误导 → 建议重命名 `VOICE_CORRECT_IS = VOICE_NUM`。`merge_manifest()` 只覆盖 4 个 key，`manifest.voices.wrong` 保持 Xiaoyi 不变。**边界**：答错链路 `wrong_*(Xiaoyi)` → `correctIs(Xiaoxiao)` 相隔 1750ms，属两句独立语音，声线跳变本轮接受（PRD 明确 24 场景不重生成） |
| **Q2** | **采纳 + 估算修正** | `RATE=+0%`/`PITCH=+0Hz` 仅作用 54 JOBS；`force=true` 只删 `num_*/say_*`，24 场景语音二进制保留旧参数。语速降 15% 使单条 mp3 体积约 **+15%** → 新增 37 条约 **190KB**、`audio/` ≈540KB、双份 ≈1.08MB，仍 <700KB / <4MB（T02 实测） |
| **Q3** | **修正（改判）** | 固定 90ms 不分级，**但靠素材自带 `TAIL_PAD` 满足，JS 不插定时器**（§1.3）。按「固定下限 ≥90ms」理解 |
| **Q4** | **采纳 + 精确化** | 纯兼容/兜底素材**恰好 3 个**：`num_100`(百)、`num_1000`(千)、`num_wan`(万)，登记 manifest 但算法不得引用。**`num_10`(十) 不是纯兼容**：R-3 省「一」(10~19) 必需；`num_yu`(余) 被余数题引用（已全量验证） |
| **Q5** | **采纳（已验证）** | 三层口径：**现有 41 = 24 场景 + 17 JOBS**；**新 JOBS = 54**（num 51 + say 3，新增 37）；**`audio/` 总数 = 78** → `EXPECTED_MP3_COUNT=78`；R13「总 mp3 ≤80」指 `audio/` 总数。命名无重名、全部 `num_`/`say_` 前缀（CI force 通配符全覆盖） |
| **Q6** | **明确否决 SSML（采纳）** | `Communicate.__init__` 对 text 执行 `escape(remove_incompatible_characters(text))`，`mkssml()` 塞进固定 `<speak><voice><prosody>` 模板 → `<break>` 被当正文念出。替代：**中文标点 + 只裁首尾静音、不裁句内静音**（现有 `trim` 已满足）；两条进度句自带「，」「！」词与标点不变；「正确答案是」与数字之间的停顿由 **R1 素材自带气口**承担 |
| **Q7** | **采纳 + 契约修正** | 严格类型契约 `typeof n==="number" && isFinite(n) && Math.floor(n)===n && 0<=n<=99999` 一次覆盖 >=100000/负数/小数/NaN/Infinity/null/字符串 → `[]` → `wrongHoldMs(q)` 兜底停留切题；绿色答案由 `fillAnswerInBlank` 独立显示。家长端文案改 `index.html:2854` |
| **Q8** | **采纳** | 估算 APK ≈1.5MB << 4MB，T04 实测记录 |
| **Q9** | **采纳 + 硬串行约束** | `gen_one()` 幂等跳过 → **CI 必须 `force=true`**，否则 17 个旧文件不替换、新声线/rate/pitch 全不生效。产物 push `audio-assets`（远端 sha `432f07af` 可取回），同步到 `audio/` **和** `apk/www/audio/` 两份。CI `git checkout -B audio-assets` 从触发 ref 检出 → **T01 改动必须先进入该 ref**，否则用旧 17 JOBS 生成 → `trim --verify` 期望 78 失败 |
| **Q10** | **修正（推荐上调 15000，紧迫度下降）** | 判定阈值应是 **`1750 + 语音串 + 1000 > 硬兜底`**（12000 → 语音串 > **9250ms**；15000 → >12250ms），而非字面 11s。按「无 JS 气口 + 4~5 段」重算见 §1.7：最坏句总链路 **12.5~13.4s**（原估算 14.6s，省约 1.0~1.1s），仍略超 12000 → **仍推荐 `12000→15000`**（零体验成本，硬兜底只在异常路径生效），R17 真机复测照做 |
| **Q11** | **采纳** | `index.html:3067/3095` `clamp(...,1,4)` 不放宽；0~99999 是「能力储备 + 家长端 `ansMax`（可到 9999999）场景」，T05 报告需明示此已知限制 |

**R5 技术澄清**：拼接句由每单元单独合成的 mp3 组成，**韵律单元台词里禁止任何标点/SSML**；「中文标点自然停顿」落地于 3 条 `say_*` 整句（`say_half_1`/`say_ten_1` 保留逗号），`say_correct_is_1`「正确答案是」**保持无标点**（加逗号会被念出）；拼接句停顿由「韵律单元整段合成 + 素材自带气口」承担。现有 `trim.measure()` 只识别首尾静音 → R5/R6 已天然满足，`HEAD_PAD/TAIL_PAD` 一律不动。

### 1.5 R3~R6 阶段 2 落地方式

| 需求 | 落地 | 注意 |
|---|---|---|
| **R3 声线统一** | 只改 `gen_number_audio.py`：`VOICE_CORRECT_IS = VOICE_NUM = zh-CN-XiaoxiaoNeural`，`SCENE_VOICE.say_correct_is` 同步 | **24 个场景语音（含 `wrong_*` 的 Xiaoyi）本轮一律不动**：不重生成、不裁剪改写、不换声线。修法 A+ 生效后 `trim_one()` 会对它们 `skip`，字节不变（T02 hash 校验） |
| **R4 语速/音调** | `RATE="+0%"`、`PITCH="+0Hz"`；`merge_manifest()` 写 `manifest.rate/pitch`；`verify()` 校验 | `manifest.voices.wrong` 必须保持 Xiaoyi |
| **R5 句内自然停顿** | 见 §1.4 Q6 / R5 澄清 | `say_correct_is_1` 台词**无标点** |
| **R6 只裁首尾 / 尾部 80ms** | `HEAD_PAD=0.02` / `TAIL_PAD=0.08` / `SILENCE_DETECT` **全部不动**（受保护常量）；CI 里 `trim` + `trim --verify` 复跑 | **唯一改动**是 §1.8 的幂等修法 + `EXPECTED_MP3_COUNT=78` + 基线说明；`TAIL_PAD` 也是 R1 素材气口的来源，不得调小 |
| **R13 体积** | 新增 37 条 ≈190KB；`audio/` ≈540KB ≤700KB；双份 ≈1.08MB；APK ≤4MB | T02/T04 实测 |

### 1.6 R7 / R8 / R9 / R12 阶段 3 落地方式

- **R7**：`numberToSyllables(n)` → `numberToProsodyUnits(n)`，粒度升级为「数字+位权韵律单元」。`1425` 由 7 段降为 **4 段**（`一千/四百/二十/五`）；`99999` = **5 段**。**最大韵律单元数为 5**（全量验证，`10101 → 一万/零/一百/零/一`）。
- **R8 / R-1~R-5**：读法规则映射见 §3.3；oracle 验证 **25 必过 + 22 补充样例 + 全量 100000 个整数**，不变量「无连续零 / 末尾零不读 / 句首无『一十』 / 无空数组」全部 0 命中。两个易错点已覆盖：`W>0 且 0<R<1000` 才补零（`10001→一万零一`、`10500→一万零五百`、`11000→一万一千` 不加零、`10000→一万` 不补零）；省「一」仅 `n∈[10,19]`，前面有百/千/万位时十位 1 必须读「一十」（`110→一百一十`、`10010→一万零一十`）。
- **R9**：`NUMBER_VOICE` 新增 `wan/qian/bai/shi` 四组映射；`answerVoiceFiles` 结构不变（只换函数名）；`answerDigits` 注释「0~9999」→「0~99999」；`manifest.lines.num`/`files.num` 扩到 **51 条**；`trim` 计数 78；`num_yu.mp3`「余」必须保留。
- **R12**：四份 HTML + 两份 audio + manifest 一致性由 §8 同步顺序保证，T04 内容 hash 校验。

### 1.7 ★ Q10 硬兜底重算（按「无 JS 气口 + 韵律单元 4~5 段」）

**与参数无关的硬判定公式**（优先于任何估算）：

```
硬兜底从「答错瞬间」计时 = 1750ms 起播延迟 + 语音串 + 1000ms 尾等
→ 12000ms 对应语音串上限 = 9250ms
→ 15000ms 对应语音串上限 = 12250ms
```

PRD 的「最坏句 <11s」是**产品体验上限（语音串）**，是另一个约束，不能与硬兜底判定混用。

**估算模型**（由现有实测反推，区间给出，需 T05 真机复核）：
旧注释（`:1889-1892`）「4 位答案(7 音节/8 段)拼接语音约 7.63s，播完 +1s ≈8.63s」为**从答错瞬间计** → 语音串 ≈`7630-1750 = 5880ms`，**735ms/段**。拆为「有效语音 `E`（∝汉字数）+ 播放链路开销 `D`（∝段数）+ 素材 padding `段数×100ms`」：`E+D = 5880-800 = 5080ms`。取 `D=350ms/段` 中值 → `E=2280ms / 12 字 = 190ms/字`(+15%) → `+0%` 语速 `e'≈219ms/字`；给出 `D∈[350,500]`、`e'∈[104,219]` 的区间。

| 场景 | 段数 | 汉字数 | 估算语音串（中值） | 总链路 `1750+串+1000` | 对 12000ms | 对 15000ms |
|---|---|---|---|---|---|---|
| 旧基线 `1425`（8 段 / +15%） | 8 | 12 | 5.88s（实测） | 8.63s | ✅ | ✅ |
| 新 `1425`（5 段 / +0% / 素材气口） | 5 | 12 | ≈4.9s | ≈7.6s | ✅ | ✅ |
| 盲听样本「1499 余 3」 | 7 | 14 | ≈6.2s | ≈9.0s | ✅ | ✅ |
| **现实最坏「99999 余 9999」** | 11 | 22 | ≈9.8s | **≈12.5s** | ❌ 临界 | ✅ |
| **理论最坏「99999 余 99999」**（业务不产生） | 12 | 24 | ≈10.7s | **≈13.4s** | ❌ | ✅ |
| 对照：若插 JS 90ms 气口（已否决） | 12 | 24 | ≈11.7s | ≈14.5s | ❌ | ❌ 临界 |

> 余数业务上 `< 除数`，且 `c.digits clamp(1,4)`（Q11）使除数 ≤4 位 → 现实上界是「5 位主答案 + 4 位余数」= 11 段。理论 12 段仅作压力上界。区间估算：乐观 ≈10.7s、中值 12.5~13.4s、悲观 ≈15.2s（总链路）。

**结论**：
1. **不插 JS 气口是 Q10 的最大缓解措施**：最坏句省 `(段数-1)×90ms`（12 段省 990ms），总链路从原估算 14.6s 降到 12.5~13.4s；「最坏句 <11s」（语音串）中值 9.8~10.7s **基本达标**。
2. **12000ms 在中值下仍临界/略超**（12.5~13.4s），存在抢跑截断尾巴的风险 → **推荐上调 `WRONG_VOICE_HARD_LIMIT_MS` 到 15000（主理人已拍板并落地）**：硬兜底只在 `onDone` 永不回调的异常路径生效，正常「播完 +1s」由真实回调驱动，**上调对正常切题节奏零影响**；15000 覆盖到语音串 12250ms，按中值估算余量充足。
   > **两条约束的大小关系（按 PM v1.4 C2 补充，避免误以为「满足一条即可」）**：「语音串 ≤9250ms（硬兜底 12000）/ ≤12250ms（硬兜底 15000）」与「最坏句 <11s」**都是对「语音串」的约束、彼此独立且不能互相替代**。硬兜底取 12000 时 9250ms 更严；**上调到 15000 后安全线放宽到 12250ms，此时 11s 体验线反而成为更严的一条**，验收需两条同时满足。
3. **R17 真机复测仍照做**，且 T05 需**额外补测** `99999 余 9999` / `99999 余 99999` 两句总链路（PRD 14 句盲听样本未覆盖极端）。判定用精确公式；若实测 >15000ms 再评审。
4. **状态更新（PRD v1.5 定稿）**：主理人**已拍板上调到 15000，且 `index.html` 已落地**（`WRONG_VOICE_HARD_LIMIT_MS=15000`），本项不再是待拍板项。R17 真机复测仍照做；若实测 `1750 + 语音串 + 1000 > 15000`（语音串 >12250ms）再评审，届时若需调整须**重跑 T04 三条生成命令**。

> **T05 实测回填（`debug/t05_qa_report.md` rev.2，静态 + 主理人轮次1 校准）**：真机校准得 **D≈265.9ms/段**，低于本节估算的 `D∈[350,500]ms` → 外推两句总链路 **≈12307ms / ≈13149ms**（均 <15000ms），(a) 安全线余量 1.8~2.7s；但 12 段的 **(b) 体验线余量收窄到约 600ms**。静态估算总链路 `9382.6 / 9958.6ms`、语音串 `6632.6 / 7208.6ms`，4 个判定全 PASS（静态）。
> ⚠️ **7.10/7.11 两句真机计时因出题方案生成不了 ≥100000 答案仍为 `[PENDING-主理人真机]`；静态与外推均不作真机 PASS 依据**。两条约束必须分别真机计时（见 §7 T05 R17/Q10），若真机 `1750 + 语音串 + 1000 > 15000` 立即上报评审。

### 1.8 ★ P0 阻塞缺陷：CI `trim_audio_silence.py` 幂等失败（修法 A+）

#### 1.8.1 主理人 CI 实测与根因（已采信）

- CI 空跑 `47671783462`（`force=false`）→ `Generate number audio` **success**（runner edge-tts 正常），`Trim leading/trailing silence` 步骤 `--verify` **VERIFY_FAILED**，17 个文件「尾部静音 0.126~0.142s > 0.12s」。
- 常量：`HEAD_PAD=0.02`、`TAIL_PAD=0.08`、`SKIP_HEAD=0.05`、`SKIP_TAIL=0.12`、`VERIFY_HEAD_MAX=0.06`、`VERIFY_TAIL_MAX=0.12`、`EXPECTED_MP3_COUNT=41`。
- `trim_one()`：`if head<=0.05 and tail<=0.12: skip`；否则 `end = total - tail + TAIL_PAD(0.08)` → 重新加回 80ms 尾部。
- **本轮为什么必踩**：`force=true` 只删 `audio/num_*.mp3 audio/say_*.mp3`（不删 24 个场景语音）；`trim_audio_silence.py` 全量遍历 `audio/*.mp3`（78 个）→ 24 个场景语音被二次裁剪 → `--verify` 失败 → **CI 不上传 artifact、不 push `audio-assets`**，整条素材链路断掉。

#### 1.8.2 架构侧补充实测（`debug/verify_trim_idempotency.py`，临时副本，零产品改动）

| 实测 | 结果 |
|---|---|
| 本地 `python scripts/trim_audio_silence.py --verify`（imageio-ffmpeg v9.0.2，**修复前基线、彼时 `EXPECTED_MP3_COUNT=41`**） | 41 个文件 **tail 0.073~0.089s、head 0.000s、VERIFY_OK**（本地无法复现 CI 失败） |
| 构造 tail≈0.129~0.135s 的「CI 偏移」素材，跑**原版** `run_trim` | 不 skip（>0.12）→ 重裁剪 → 本地编码后 tail 回到 0.081~0.085 → 本地 `VERIFY_OK` |
| 同一批素材跑**修法版**（两阈值 0.16）`run_trim` | **3 个 CI 偏移素材全部 `skip`、字节 hash 不变**；1 个「原始长静音 tail 1.079s」仍被正常裁剪到 0.079s；`run_verify` **VERIFY_OK** |

> 注：该脚本的「修法版」额外把跳过 `if` 里的 `SKIP_HEAD` 换成 `VERIFY_HEAD_MAX`（可选语义统一）；**最小修法不需要动这行**，已由 `debug/verify_trim_minimal.py` 单独对照验证，见附录 C2 与 §1.8.3。

**根因精确化**：这不是纯逻辑死循环，而是 **CI runner 系统 ffmpeg / libmp3lame 与本地 imageio-ffmpeg 的「编码后尾部静音」测量偏移约 +50ms**（CI 侧裁剪后 tail 恒为 0.126~0.142s），使 `VERIFY_TAIL_MAX=0.12` 无论如何过不了；同时 `SKIP_TAIL=0.12` 会让 CI 上的 24 个场景语音被误判为「未达标」而二次改写，违反「24 场景语音字节不变」。

#### 1.8.3 修法判定：**A+ = 两个阈值同步放宽；不新增、不改写跳过逻辑**

> **PM v1.3 指出的关键歧义（已核实并采纳）**：`trim_one()` **本来就有**幂等跳过：
> ```python
> if head <= SKIP_HEAD and tail <= SKIP_TAIL:
>     return ("skip", total, total)
> ```
> 其中 **`SKIP_TAIL` 正是跳过判定所用的阈值**。因此把 `SKIP_TAIL` 从 `0.12` 放宽到 `0.16` 后，**原有 `if` 自动**让 CI 侧 tail 0.126~0.142 的 24 个场景语音 `skip`，**不需要新增任何跳过逻辑，也不需要改写这行 `if`**。v1.3.1 里「`trim_one()` 改用『已达标即跳过』」的措辞容易被误读成「要重复实现已有逻辑」，本版更正。

| 方案 | 判定 |
|---|---|
| A（主理人倾向）「已达标则跳过」 | ⚠️ **不用新增**：跳过 `if` 已存在。**关键是阈值** —— 若 `SKIP_TAIL` 仍为 0.12，CI 上 tail 0.126~0.142 **不会 skip**，24 场景语音照样被二次改写 |
| C 只放宽 `VERIFY_TAIL_MAX` | ❌ **不推荐（治标）**：`--verify` 能过，但 `SKIP_TAIL` 仍 0.12 → `trim_one()` 仍二次裁剪 24 场景语音、字节被改写，违反 R3/验收 |
| B CI 只对本次新生成文件 trim | ⚠️ 可行但改动大（需给 trim 传文件列表 + `--verify` 分组校验），本轮不取 |
| **A+ = `SKIP_TAIL` 与 `VERIFY_TAIL_MAX` 同步放宽到 0.16（推荐）** | ✅ **采纳**：两者必须**一起**改（一个管「跳过」、一个管「校验」）；**跳过逻辑无需新增**（原有 `if` 自动生效）。磁盘上现为两段并存，属冗余可选语义统一、行为等价，见下方「磁盘现状」框 |

**最小必需改动（`scripts/trim_audio_silence.py`）**：

```python
# 1) 两个阈值同步放宽到 0.16（覆盖 CI 最坏 0.142 + 18ms 余量）
SKIP_TAIL = 0.16            # 原 0.12 —— 既有跳过 if 用的就是它，改值即生效
VERIFY_TAIL_MAX = 0.16      # 原 0.12 —— --verify 的上限

# 2) 数量
EXPECTED_MP3_COUNT = 78     # 原 41

# 3) DEFAULT_BASELINE_TOTAL=94.14 改为「非阻塞历史基线」：
#    数值可不改；在文档字符串与 --verify 汇总输出注明「41 文件时代历史值，
#    仅供估算展示，78 素材可用 --baseline-total 覆盖，不影响 VERIFY 判定」。
#
# ❌ 不需要（也不要）新增/改写：
#    if head <= SKIP_HEAD and tail <= SKIP_TAIL: return ("skip", total, total)
# 该 if 已存在；把 SKIP_HEAD 换成 VERIFY_HEAD_MAX 只是可选语义统一
# （head 实测 0.000s，无实际影响），当前实现未采用，也不要求采用。
```

**保持不动（受保护）**：`TAIL_PAD=0.08`、`HEAD_PAD=0.02`、`SILENCE_DETECT=-45dB:d=0.05`、`SKIP_HEAD=0.05`、`VERIFY_HEAD_MAX=0.06`、`trim_one()` 的跳过 `if` 与裁剪主体、`measure()`、`run_trim` / `run_verify` 判定结构。

**已验证（`debug/verify_trim_minimal.py`，对照 `old` 0.12 vs `current` 0.16，`if` 均不动）**：
```
old      trim=True verify=True | CI 偏移素材全部 skip(字节不变): False | 原始长静音仍被裁剪: True
current  trim=True verify=True | CI 偏移素材全部 skip(字节不变): True  | 原始长静音仍被裁剪: True
VERIFY_OK 最小修法有效：只放宽 SKIP_TAIL/VERIFY_TAIL_MAX 到 0.16，trim_one() 的既有跳过 if 无需改动
```
> **当前仓库状态（磁盘实测）**：工程师已落地并提交 `dd9224d` / `5f077cd`；实测 `EXPECTED_MP3_COUNT=78`、`SKIP_TAIL=VERIFY_TAIL_MAX=0.16`、`SKIP_HEAD=0.05`、`VERIFY_HEAD_MAX=0.06`、`HEAD_PAD=0.02`、`TAIL_PAD=0.08` ✅。
>
> **★ 磁盘现状：`trim_one()` 是两段跳过 `if` 并存，不是单段**（工程师只读反馈，架构侧已核实 `scripts/trim_audio_silence.py:152-155`）：
> ```python
> if head <= SKIP_HEAD and tail <= SKIP_TAIL:              return ("skip", total, total)   # 原有
> if head <= VERIFY_HEAD_MAX and tail <= VERIFY_TAIL_MAX:  return ("skip", total, total)   # 早期按 v1.3.1 语义统一加的
> ```
> - 因 `SKIP_TAIL == VERIFY_TAIL_MAX == 0.16` 且 `SKIP_HEAD(0.05) < VERIFY_HEAD_MAX(0.06)`，**第一段是第二段的子集**；第二段仅在 `head ∈ (0.05, 0.06]` 且 `tail ≤ 0.16` 时额外生效 —— 该区间本就在 `--verify` 允许范围内，skip 合理。实测 head 全为 0.000s → **行为等价、无副作用**。
> - 主理人已明确要求**保留第二段**，工程师不擅自回退；**架构侧结论不变**：最小必需改动仍是「2 个常量 + 计数 + 基线说明」，第二段只是冗余的可选语义统一，不是缺陷修复的必要条件。
> - **T05 静态验收请按「两段并存」核对，不要误判为「多了不该有的代码」**；严格收敛成单段须主理人发话，本轮不做。
> - 工程师静态实测：本地 78 个 mp3 跑 trim → `处理 0 / 跳过 78 / 失败 0`、`TRIM_OK`、md5 零变化；`--verify` → `VERIFY_OK`（tail 0.073~0.087s，零超阈）；模拟 3 个长静音新素材裁剪后 tail 0.075~0.084s，均 ≤0.16 —— 与 `debug/verify_trim_minimal.py` 结论一致。

**为什么安全**：
- CI 上 24 个场景语音 tail 0.126~0.142 ≤0.16 → `skip`，**字节不变** ✅；
- 54 个新生成的原始素材 tail ≈1.5s >0.16 → 正常裁剪，裁剪后 tail ≈0.126~0.142 ≤0.16 → `--verify` 通过 ✅；
- 原始长静音素材不会被误 skip（oracle 已验证）✅；
- `TAIL_PAD=80ms` 保持 → R6 满足、R1 素材气口保持 ✅；
- `EXPECTED_MP3_COUNT=78` 仍会拦住素材缺失 ✅。

**验收（T01 本地 + T02 CI）**：
- 本地：对当前仓库 41 个已裁剪素材跑 `--verify` → VERIFY_OK；`debug/verify_trim_idempotency.py` → `VERIFY_OK 修法有效`；`python -m py_compile` 通过；
- CI：**必须先跑一次 `force=true` 真实验证**（主理人要求），确认 `Generate / Trim / Trim --verify / gen_number_audio.py --verify / artifact / push audio-assets` 全绿，且 runner 能调通微软 TTS 生成 **54 个**素材；日志存 `debug/ci_logs.zip` 备查；
- `force=true` 清理命令 `rm -f audio/num_*.mp3 audio/say_*.mp3` **已能覆盖全部 54 个新素材**（oracle 验证所有命名均以 `num_` 开头）→ **确认够用，不改通配符**；workflow 注释 41→78。

---

## 2. 文件清单

> **类型**：`修改`=工程师编辑源文件；`由脚本生成`=不得手改、必须跑生成命令；`CI 生成`=GitHub Actions 产出后 git 取回；`不修改`=明确不要改；`新增(debug/)`=临时验证脚本（`.gitignore` 已忽略）。

| # | 相对路径 | 类型 | 任务 | 改动说明 |
|---|---|---|---|---|
| 1 | `scripts/gen_number_audio.py` | 修改 | T01 | `RATE="+0%"`、`PITCH="+0Hz"`；`VOICE_WRONG`→`VOICE_CORRECT_IS=VOICE_NUM`；`JOBS` 17→**54**；`SCENE_VOICE.say_correct_is` 同步；`gen_one/verify/merge_manifest/clean_stale` **逻辑不动**；文档字符串（17→54、0~9999→0~99999、声线、rate/pitch）更新 |
| 2 | `scripts/trim_audio_silence.py` | 修改（**T01 已落地** `5f077cd`） | **T01（P0 阻塞）** | **§1.8 A+ 最小修法**：`SKIP_TAIL`/`VERIFY_TAIL_MAX` → `0.16`（**两者必须同步改**）；`EXPECTED_MP3_COUNT: 41→78`；`DEFAULT_BASELINE_TOTAL` 改非阻塞历史基线说明；注释 24+17→24+54。**`trim_one()` 既有的跳过 `if` 不新增、不改写**（`SKIP_TAIL` 改值后自动生效）；**`TAIL_PAD/HEAD_PAD/SILENCE_DETECT/SKIP_HEAD/VERIFY_HEAD_MAX` 与裁剪算法一律不动** |
| 3 | `.github/workflows/gen-audio.yml` | 修改 | T01 | 注释 41→78；确认 `force=true` 的 `rm -f audio/num_*.mp3 audio/say_*.mp3` 覆盖全部 54 个（**不改通配符**）；步骤顺序 Generate → Trim → Trim `--verify` → `gen_number_audio.py --verify` 不变；artifact / `audio-assets` 提交逻辑不变 |
| 4 | `audio/manifest.json` | CI 生成 | T01(契约)/T02(产物) | `merge_manifest()` 写 `voices.say_correct_is=Xiaoxiao`、`rate="+0%"`、`pitch="+0Hz"`、`lines.num`/`files.num`=51 条；**9 个原有场景（含 `wrong`）保持原值**；不手改 |
| 5 | `audio/*.mp3` | CI 生成 | T02 | **37 新增 + 17 force 重生成 = 54 个** `num_*`/`say_*`；24 个场景语音**字节不变**（A+ skip 保证）；合计 **78** |
| 6 | `index.html` | 修改 | T03 | ① `NUMBER_VOICE` 新映射（`:1074`）；② `numberToSyllables`→`numberToProsodyUnits` + `_readBelow10000`（`:1082-1108`）；③ `answerVoiceFiles` 换函数名 + 注释（`:1109-1118`）；④ `WRONG_VOICE_HARD_LIMIT_MS`（`:1893`，按 Q10 拍板）；⑤ 注释（声线/rate/pitch/0~99999/`answerDigits` 契约）；⑥ **家长端 R14 文案**（`:2854`）；⑦ `APP_VERSION`（`:414`）**不动**。**⚠️ `speakSequence`/`_seqState`/`_seqAbortCurrent`/`speak()` 一律零改动（R1 靠素材气口）** |
| 7 | `trial.html` | 由脚本生成 | T04 | `python scripts/make_trial.py` |
| 8 | `map-preview.html` | 由脚本生成 | T04 | `python scripts/make_preview.py` |
| 9 | `apk/www/index.html` + `apk/www/audio/*` + `apk/www/sw.js` | 由脚本生成 | T04 | `node apk/scripts/sync-web.js` 清空 www 后全量复制 6 个根文件 + `audio/` 下所有 `mp3\|json`（**78 个 mp3 + manifest**），无需手工拷贝 |
| 10 | `apk/scripts/sync-web.js` | **不修改(仅执行)** | T04 | 过滤 `/\.(mp3\|json)$/i` 已天然覆盖 78 mp3 + manifest；`FILES` 含 `sw.js` → v5 自动同步。**本轮不要改** |
| 11 | `scripts/make_trial.py` / `scripts/make_preview.py` | **不修改(仅执行)** | T04 | `assert` 锚点（`KEY` 定义 / 启动行）本轮未被触碰，直接跑 |
| 12 | `sw.js` + `apk/www/sw.js` | 修改 / 由脚本生成 | T04 | `var CACHE="math-adventure-v4"` → **`math-adventure-v5`**（唯一改动） |
| 13 | 家长端「最终答案范围」文案 | 修改（`index.html:2854`） | T03 | 追加 §8 第 12 条文案，纯文案不改逻辑 |
| 14 | `debug/prosody_oracle_check.py` + `debug/prosody_oracle_report.json` | 新增(debug/) | 已产出 | 读法规则 + 54 JOBS 命名全量验证（主理人已采信） |
| 15 | `debug/verify_trim_idempotency.py` + `debug/trim_fix_check/` | 新增(debug/) | 已产出 | CI trim 幂等缺陷复现 + A+ 修法验证 |
| 16 | `debug/verify_assets.py` | 新增(debug/) | T02 | 78 个 mp3 / 命名 / 体积 ≤700KB / 24 场景语音 hash 不变 / manifest 字段 |
| 17 | `debug/verify_prosody_units.py` + `debug/prosody_cases.json` | 新增(debug/) | T03 | 0~99999 全量 + 边界样例 + 降级契约单测 |
| 18 | `debug/measure_gap.py` / `debug/t05_qa_wave_verify.py` | 新增(debug/) | T05 | §1.3.4 波形验收：拼接点低能量区 ≥90ms、**逐样本一致 + 同源对照 ≤0.1dB**（原「跨音节 RMS ≤1.5dB」已降级为参考观测项）、无两路相加、最坏句时长 |
| 19 | `debug/ab_listening.md` | 新增(debug/) | T05 | R16 ≥14 句样本 + ≥8 人评分表 |
| 20 | `debug/ci_logs.zip` | 主理人产出 | T02 | CI 空跑失败日志 + `force=true` 真实验证日志备查 |
| 21 | `docs/system_design.md` / `sequence-diagram.mermaid` / `class-diagram.mermaid` | 新增（本设计，v1.3.1） | — | 本次交付 |

---

## 3. 数据结构与接口

### 3.1 类图（Mermaid classDiagram）

```mermaid
classDiagram
    class Question {
        +number ans
        +number remainder
        +string op
        +string expr
    }
    class NUMBER_VOICE {
        +string[] digits
        +string[] wan
        +string[] qian
        +string[] bai
        +string[] shi
        +string ten
        +string hundred
        +string thousand
        +string wanUnit
        +string yu
        +string correctIs
        +string half
        +string tenLeft
    }
    class ProsodyConverter {
        +numberToProsodyUnits(n) string[]
        -_readBelow10000(r, hasHigher) string[]
    }
    class AnswerVoiceBuilder {
        +answerVoiceFiles(q) string[]
    }
    class SeqState {
        +Task[] queue
        +Task current
        +boolean running
        +number lastEndTs
        +number token
        +Audio audio
        +number timer
        +number guard
    }
    class SequencePlayer {
        +_seqState : SeqState
        +speakSequence(files, delay, onDone) void
        -_seqPump() void
        -playNext() void
        -advance() void
        -finished() void
        -_seqAbortCurrent() void
        +stopSequence() void
        +speak(scene, extra) void
    }
    class WrongAdvanceScheduler {
        +CORRECT_ANSWER_VOICE_DELAY : number
        +WRONG_VOICE_TAIL_MS : number
        +WRONG_VOICE_HARD_LIMIT_MS : number
        +WRONG_HOLD_MAX : number
        +speakCorrectAnswer(q, onDone) boolean
        +scheduleWrongAdvance(q, advance) void
        +wrongHoldMs(q) number
        +answerDigits(q) number
    }
    class AudioGenJob {
        +JOBS : Job[]
        +SCENE_VOICE : map
        +RATE : string
        +PITCH : string
        +VOICE_NUM : string
        +VOICE_CORRECT_IS : string
        +gen_one(sem, item, retries) int
        +merge_manifest() void
        +verify() string[]
    }
    class TrimVerifier {
        +EXPECTED_MP3_COUNT : int
        +TAIL_PAD : float
        +HEAD_PAD : float
        +SKIP_TAIL : float
        +VERIFY_TAIL_MAX : float
        +trim_one(exe, path) tuple
        +run_trim(exe) boolean
        +run_verify(exe, baseline) boolean
        +measure(exe, path) tuple
    }
    class AudioManifest {
        +voices : map
        +lines : map
        +files : map
        +rate : string
        +pitch : string
    }
    class SyncWeb {
        +FILES : string[]
        +main() void
    }

    Question ..> AnswerVoiceBuilder : 作为 q 传入
    AnswerVoiceBuilder ..> ProsodyConverter : 主答案/余数各调用一次
    ProsodyConverter ..> NUMBER_VOICE : 查韵律单元文件名
    AnswerVoiceBuilder ..> NUMBER_VOICE : correctIs / yu
    WrongAdvanceScheduler ..> AnswerVoiceBuilder : speakCorrectAnswer 取 files
    WrongAdvanceScheduler ..> SequencePlayer : speakSequence(files,1750,onDone)
    SequencePlayer *-- SeqState : 持有单例状态
    SequencePlayer ..> WrongAdvanceScheduler : finished 回吐 onDone
    SequencePlayer ..> Question : 不读题面, 仅播 files
    AudioGenJob ..> AudioManifest : merge_manifest 只覆盖 4 场景
    TrimVerifier ..> AudioManifest : 只读(不写 manifest)
    TrimVerifier ..> SequencePlayer : TAIL_PAD 提供段间 90ms 素材气口
    AudioGenJob ..> NUMBER_VOICE : JOBS 命名与 JS 映射严格一致
    SyncWeb ..> AudioManifest : 复制 audio 全量到 apk/www/audio
```

> `TrimVerifier ..> SequencePlayer` 是 v1.3.1 修订后的关键关系：**R1 气口由素材层 `TAIL_PAD` 提供，播放器层不做任何处理**。

### 3.2 `NUMBER_VOICE` 新映射（完整 JS）

```js
/* ---------- 数字语音韵律单元素材（edge-tts 生成，见 scripts/gen_number_audio.py） ----------
   与 AUDIO_MAP 分开维护：AUDIO_MAP 是整句场景语音，这里是可拼接的韵律单元/提示句。
   全部为打包进 APK 的本地 mp3，应用内不发起任何网络请求。
   拼接句内部统一 zh-CN-XiaoxiaoNeural、rate=+0%、pitch=+0Hz；24 个场景语音不动。
   段间 90ms 气口由素材自带 TAIL_PAD=80ms（+HEAD_PAD=20ms）提供，speakSequence 不插定时器。 */
var NUMBER_VOICE={
  /* 个位数字 / 独立「零」：索引 0~9 */
  digits:["num_0.mp3","num_1.mp3","num_2.mp3","num_3.mp3","num_4.mp3",
          "num_5.mp3","num_6.mp3","num_7.mp3","num_8.mp3","num_9.mp3"],
  /* 「数字+位权」韵律单元：索引 1~9 有效，索引 0 占位空串 */
  wan :["","num_1wan.mp3","num_2wan.mp3","num_3wan.mp3","num_4wan.mp3","num_5wan.mp3","num_6wan.mp3","num_7wan.mp3","num_8wan.mp3","num_9wan.mp3"],
  qian:["","num_1qian.mp3","num_2qian.mp3","num_3qian.mp3","num_4qian.mp3","num_5qian.mp3","num_6qian.mp3","num_7qian.mp3","num_8qian.mp3","num_9qian.mp3"],
  bai :["","num_1bai.mp3","num_2bai.mp3","num_3bai.mp3","num_4bai.mp3","num_5bai.mp3","num_6bai.mp3","num_7bai.mp3","num_8bai.mp3","num_9bai.mp3"],
  shi :["","num_1shi.mp3","num_2shi.mp3","num_3shi.mp3","num_4shi.mp3","num_5shi.mp3","num_6shi.mp3","num_7shi.mp3","num_8shi.mp3","num_9shi.mp3"],
  /* 省「一」的独立「十」：10~19 读「十/十一…」时会用到，必须保留 */
  ten:"num_10.mp3",
  /* ↓ 纯兼容/兜底素材：登记在 manifest 中，但 numberToProsodyUnits 不得引用 */
  hundred:"num_100.mp3", thousand:"num_1000.mp3", wanUnit:"num_wan.mp3",
  yu:"num_yu.mp3", correctIs:"say_correct_is_1.mp3",
  half:"say_half_1.mp3", tenLeft:"say_ten_1.mp3"
};
```

### 3.3 `numberToProsodyUnits` 签名 / 返回 / 参考实现

| 项 | 契约 |
|---|---|
| 签名 | `function numberToProsodyUnits(n)`（ES5 纯函数，无副作用、不读 DOM、不发网络请求） |
| 输入 | **仅 `number` 类型的 `[0,99999]` 非负整数** |
| 非法输入 | 负数 / 小数 / `NaN` / `Infinity` / `null` / `undefined` / 字符串 / `>=100000` → **`[]`**（不播半句） |
| 返回 | `string[]`：`audio/` 下的相对 mp3 文件名数组，按**韵律单元**顺序；`n=0` → `["num_0.mp3"]` |
| 段数上界 | **5**（全量验证；`10101 → 一万/零/一百/零/一`） |
| 辅助函数 | `function _readBelow10000(r, hasHigher)`；`hasHigher=true` 表示万级已读出，用于 R-3 十位 1 必须读「一十」 |
| 不变量 | 不得连续两个「零」；末尾连续 0 不读；中间连续多个 0 只读一个「零」；句首不出现「一十」 |

```js
/* 纯函数：0~99999 的非负整数 -> 「数字+位权」韵律单元 mp3 文件名数组。
   R-1 零 / R-2 万级衔接 / R-3 省「一」 / R-4 个级逐位 / R-5 余数各自独立。
   输入契约：仅 number 类型 [0,99999] 整数；其余一律返回 []（整句静默）。 */
function numberToProsodyUnits(n){
  if(typeof n!=="number"||!isFinite(n)||Math.floor(n)!==n||n<0||n>99999)return [];
  var V=NUMBER_VOICE;
  if(n===0)return [V.digits[0]];                       /* R-1：零 */
  var W=Math.floor(n/10000),R=n%10000;
  if(W===0)return _readBelow10000(n,false);            /* R-2：W=0 按个级读 */
  var out=[V.wan[W]];                                  /* 「X万」，W∈1..9 */
  if(R===0)return out;                                 /* R-2：R=0 → 「X万」 */
  if(R>=1000)return out.concat(_readBelow10000(R,true));  /* R-2：R≥1000 不加零 */
  out.push(V.digits[0]);                               /* R-2：0<R<1000 → 补「零」 */
  return out.concat(_readBelow10000(R,true));
}
function _readBelow10000(r,hasHigher){
  var V=NUMBER_VOICE,out=[],zeroPending=false,sawDigit=false;
  for(var pos=3;pos>=0;pos--){
    var d=Math.floor(r/Math.pow(10,pos))%10;
    if(d===0){if(sawDigit)zeroPending=true;continue}   /* 末尾零不读 */
    if(zeroPending&&out.length)out.push(V.digits[0]);  /* 中间连续零只读一个 */
    zeroPending=false;
    if(pos===1&&d===1&&!sawDigit&&!hasHigher)out.push(V.ten);  /* 省「一」：仅 10~19 */
    else if(pos===0)out.push(V.digits[d]);             /* 个位只数字 */
    else if(pos===1)out.push(V.shi[d]);
    else if(pos===2)out.push(V.bai[d]);
    else out.push(V.qian[d]);
    sawDigit=true;
  }
  return out;
}
```

**已验证样例（节选）**：`0→零`、`10→十`、`19→十九`、`110→一百一十`、`1010→一千零一十`、`1425→一千/四百/二十/五(4段)`、`9999→九千九百九十九`、`10000→一万`、`10001→一万/零/一(3段)`、`10010→一万零一十`、`10100→一万零一百`、`10500→一万零五百`、`11000→一万一千`、`11001→一万一千零一`、`20000→二万`、`99999→九万/九千/九百/九十/九(5段)`、`100000→[]`。

### 3.4 `answerVoiceFiles` 降级契约

```js
/* 组装「正确答案是 XXX [余 XXX]」的语音序列。
   R10/R11：主答案或余数任一超 [0,99999] / 非法 -> 返回 []（整句静默）。 */
function answerVoiceFiles(q){
  var ans=numberToProsodyUnits(q&&q.ans);
  if(!ans.length)return [];
  var rem=q.remainder?numberToProsodyUnits(q.remainder):[];
  if(q.remainder&&!rem.length)return [];
  var files=[NUMBER_VOICE.correctIs].concat(ans);
  if(q.remainder)files=files.concat([NUMBER_VOICE.yu],rem);
  return files;
}
```

| 输入 | 返回 | 后续行为 |
|---|---|---|
| `q.ans ∈ [0,99999]` 整数 | `[correctIs, ...主单元]` | 正常入队播放 |
| 余数题且余数合法 | `[correctIs, ...主, yu, ...余]` | 正常入队播放 |
| `q.ans` 越界/负数/小数/NaN/null/字符串/`q` 缺失 | `[]` | `speakCorrectAnswer→false` → `wrongHoldMs(q)` 位数兜底停留切题 |
| 余数越界/非法（`q.remainder` truthy） | `[]` | 同上（整句静默，不播半句） |
| `q.remainder === 0` / `undefined` | 不追加「余」 | 正常播主答案；余数 0 视作「无余数」，不触发降级 |
| `q.ans === 0`（合法） | `[correctIs, num_0.mp3]` | 播「正确答案是 零」 |

> **UI 解耦**：绿色正确答案由 `fillAnswerInBlank(q,shown,false)`（`:3205`）显示，静默时答案仍可见。

### 3.5 ★ 54 个 JOBS 完整命名清单

**命名规则**：全部 ASCII 小写，前缀必须为 `num_` 或 `say_`（保证 CI `force=true` 的 `rm -f audio/num_*.mp3 audio/say_*.mp3` 全覆盖；oracle 已验证 54 条全部命中）。`num_<数字><位权拼音>.mp3` 表示「数字+位权」韵律单元；位权拼音 `wan/qian/bai/shi`。scene 归入 `num`(51) / `say_*`(3)；声线统一 Xiaoxiao、`+0%`/`+0Hz`。

| # | scene | 文件名 | 台词 | 状态 | 读法引用 |
|---|---|---|---|---|---|
| 1 | num | `num_0.mp3` | 零 | 保留 | ✅ 个位/补零 |
| 2 | num | `num_1.mp3` | 一 | 保留 | ✅ |
| 3 | num | `num_2.mp3` | 二 | 保留 | ✅ |
| 4 | num | `num_3.mp3` | 三 | 保留 | ✅ |
| 5 | num | `num_4.mp3` | 四 | 保留 | ✅ |
| 6 | num | `num_5.mp3` | 五 | 保留 | ✅ |
| 7 | num | `num_6.mp3` | 六 | 保留 | ✅ |
| 8 | num | `num_7.mp3` | 七 | 保留 | ✅ |
| 9 | num | `num_8.mp3` | 八 | 保留 | ✅ |
| 10 | num | `num_9.mp3` | 九 | 保留 | ✅ |
| 11 | num | `num_10.mp3` | 十 | 保留 | ✅ 省「一」(10~19) |
| 12 | num | `num_100.mp3` | 百 | 保留 | ❌ 纯兼容/兜底 |
| 13 | num | `num_1000.mp3` | 千 | 保留 | ❌ 纯兼容/兜底 |
| 14 | num | `num_yu.mp3` | 余 | 保留 | ✅ 余数题（**必须保留**） |
| 15 | num | `num_wan.mp3` | 万 | **新增** | ❌ 纯兼容/兜底（独立「万」） |
| 16 | num | `num_1wan.mp3` | 一万 | **新增** | ✅ |
| 17 | num | `num_2wan.mp3` | 二万 | **新增** | ✅ |
| 18 | num | `num_3wan.mp3` | 三万 | **新增** | ✅ |
| 19 | num | `num_4wan.mp3` | 四万 | **新增** | ✅ |
| 20 | num | `num_5wan.mp3` | 五万 | **新增** | ✅ |
| 21 | num | `num_6wan.mp3` | 六万 | **新增** | ✅ |
| 22 | num | `num_7wan.mp3` | 七万 | **新增** | ✅ |
| 23 | num | `num_8wan.mp3` | 八万 | **新增** | ✅ |
| 24 | num | `num_9wan.mp3` | 九万 | **新增** | ✅ |
| 25 | num | `num_1qian.mp3` | 一千 | **新增** | ✅ |
| 26 | num | `num_2qian.mp3` | 二千 | **新增** | ✅ |
| 27 | num | `num_3qian.mp3` | 三千 | **新增** | ✅ |
| 28 | num | `num_4qian.mp3` | 四千 | **新增** | ✅ |
| 29 | num | `num_5qian.mp3` | 五千 | **新增** | ✅ |
| 30 | num | `num_6qian.mp3` | 六千 | **新增** | ✅ |
| 31 | num | `num_7qian.mp3` | 七千 | **新增** | ✅ |
| 32 | num | `num_8qian.mp3` | 八千 | **新增** | ✅ |
| 33 | num | `num_9qian.mp3` | 九千 | **新增** | ✅ |
| 34 | num | `num_1bai.mp3` | 一百 | **新增** | ✅ |
| 35 | num | `num_2bai.mp3` | 二百 | **新增** | ✅ |
| 36 | num | `num_3bai.mp3` | 三百 | **新增** | ✅ |
| 37 | num | `num_4bai.mp3` | 四百 | **新增** | ✅ |
| 38 | num | `num_5bai.mp3` | 五百 | **新增** | ✅ |
| 39 | num | `num_6bai.mp3` | 六百 | **新增** | ✅ |
| 40 | num | `num_7bai.mp3` | 七百 | **新增** | ✅ |
| 41 | num | `num_8bai.mp3` | 八百 | **新增** | ✅ |
| 42 | num | `num_9bai.mp3` | 九百 | **新增** | ✅ |
| 43 | num | `num_1shi.mp3` | 一十 | **新增** | ✅ 110/1010/10010 |
| 44 | num | `num_2shi.mp3` | 二十 | **新增** | ✅ |
| 45 | num | `num_3shi.mp3` | 三十 | **新增** | ✅ |
| 46 | num | `num_4shi.mp3` | 四十 | **新增** | ✅ |
| 47 | num | `num_5shi.mp3` | 五十 | **新增** | ✅ |
| 48 | num | `num_6shi.mp3` | 六十 | **新增** | ✅ |
| 49 | num | `num_7shi.mp3` | 七十 | **新增** | ✅ |
| 50 | num | `num_8shi.mp3` | 八十 | **新增** | ✅ |
| 51 | num | `num_9shi.mp3` | 九十 | **新增** | ✅ |
| 52 | say_correct_is | `say_correct_is_1.mp3` | 正确答案是 | 保留（**声线改 Xiaoxiao**） | ✅ 句首，**无标点** |
| 53 | say_half | `say_half_1.mp3` | 已经做完一半啦，加油！ | 保留 | ✅ 保留中文逗号 |
| 54 | say_ten | `say_ten_1.mp3` | 还剩十道题，冲刺啦！ | 保留 | ✅ 保留中文逗号 |

**计数核对**：保留 17（14 num + 3 say）+ 新增 37（`num_wan`×1 + `X万`×9 + `X千`×9 + `X百`×9 + `X十`×9）= **54 JOBS = 51 num + 3 say**；`24 场景 + 54 = 78 mp3`；`EXPECTED_MP3_COUNT=78`。oracle 验证：无重名、全部 `num_`/`say_` 前缀、读法引用文件全部在 JOBS 内、未被引用集合恰为 `{num_100, num_1000, num_wan}`。

**`SCENE_VOICE` 契约（4 个 key，其余 9 场景由 `verify()` 保护）**：

```python
VOICE_NUM        = "zh-CN-XiaoxiaoNeural"
VOICE_CORRECT_IS = VOICE_NUM          # 原 VOICE_WRONG，仅服务 say_correct_is_1
SCENE_VOICE = {
    "num": VOICE_NUM,
    "say_correct_is": VOICE_CORRECT_IS,  # 由 Xiaoyi 改为 Xiaoxiao（Q1/R3）
    "say_half": VOICE_NUM,
    "say_ten":  VOICE_NUM,
}
```

### 3.6 `speakSequence` 契约：**本轮零改动**

`speakSequence(files, delay, onDone)` 签名、`onDone`（整段真实播完）、`_seqState`、`_seqPump`、`playNext`/`advance`/`finished`、`_seqAbortCurrent`、`stopSequence`、`guard=5000`、`a.volume=1` —— **全部保持 `cf44e53` 原样**。R1 气口由素材层 `TAIL_PAD` 提供，R2「不相加」由单 `Audio` 实例 + `onended` 串行保证。**工程师不得在播放链路插入任何 `setTimeout` 气口、淡变或 Web Audio 处理。**

### 3.7 `audio/manifest.json` 契约（CI 生成，不手改）

| 字段 | 目标值 |
|---|---|
| `voices.num` / `say_correct_is` / `say_half` / `say_ten` | `zh-CN-XiaoxiaoNeural` |
| `voices.wrong` / 其余 8 个原有场景 | **保持原值**（`wrong` = `zh-CN-XiaoyiNeural`） |
| `lines.num` / `files.num` | **51 条**（与 `JOBS` 中 `scene=="num"` 顺序严格一致） |
| `lines.say_correct_is` / `files.say_correct_is` | `["正确答案是"]` / `["say_correct_is_1.mp3"]` |
| `rate` / `pitch` | `"+0%"` / `"+0Hz"` |
| 9 个原有场景 | `files`/`lines`/`voices` 一字不动，`verify()` 强制存在 |

---

## 4. 程序调用流程（答错 → 语音 → 素材气口 → onDone → +1s 切题）

```mermaid
sequenceDiagram
    autonumber
    actor U as 儿童用户
    participant RQ as renderQuestion/判题
    participant SP as speak() 整句场景语音
    participant WA as scheduleWrongAdvance
    participant SC as speakCorrectAnswer
    participant AV as answerVoiceFiles
    participant PU as numberToProsodyUnits
    participant SQ as speakSequence/_seqPump
    participant AU as new Audio() 逐段
    participant AD as advance() 切题守卫

    U->>RQ: 提交答案(错误)
    RQ->>SP: speak("wrong") 播整句安抚(Xiaoyi, 本轮不变)
    RQ->>RQ: fillAnswerInBlank() 显示绿色正确答案
    RQ->>WA: scheduleWrongAdvance(q, advance)
    WA->>WA: hardTimer = setTimeout(doAdvance, 15000)
    WA->>SC: speakCorrectAnswer(q, onDone)
    SC->>AV: answerVoiceFiles(q)
    AV->>PU: numberToProsodyUnits(q.ans)
    PU-->>AV: 主答案韵律单元数组 或 [] (R10)
    alt 余数题
        AV->>PU: numberToProsodyUnits(q.remainder)
        PU-->>AV: 余数韵律单元数组 或 [] (R11)
    end
    alt 任一返回 [] → 整句静默降级
        AV-->>SC: []
        SC-->>WA: played = false (同步回吐由 syncDone 记下)
        WA->>WA: setTimeout(doAdvance, wrongHoldMs(q)) 位数兜底停留
        Note over RQ,WA: UI 绿色答案已独立显示，不受语音降级影响
    else 正常序列
        AV-->>SC: [correctIs, ...主单元, (yu), ...余单元]
        SC->>SQ: speakSequence(files, 1750, onDone)
        SC-->>WA: played = true
        SQ->>SQ: _seqPump: effDelay=1750, setTimeout(kick, 1750)
        SQ->>SP: kick(): pause _voiceEl() 防叠加
        loop 每个韵律单元 (共 N 段, 播放链路一行未改)
            SQ->>AU: new Audio("audio/"+file), onended=advance, volume=1
            SQ->>SQ: guard = setTimeout(advance, 5000) 播放期兜底
            AU-->>SQ: onended (该段真实播完)
            Note over SQ,AU: ★R1 气口来自素材自带 TAIL_PAD 80ms 尾部静音<br/>(onended 时已被真实播放) + HEAD_PAD 20ms<br/>→ 段间连续低能量区 ≈100~160ms ≥90ms<br/>播放器层不插任何 setTimeout / 淡变 / 波形相加
            SQ->>AU: advance() 直接 playNext() 播下一段(纯串行, 无 overlap)
        end
        SQ->>SQ: finished(): running=false, lastEndTs=Date.now()
        SQ-->>WA: _seqFinish(task) → onDone() 整段真实播完
        WA->>WA: clearTimeout(hardTimer)
        WA->>WA: setTimeout(doAdvance, 1000) 播完 +1s
    end
    WA->>AD: doAdvance() → advance()
    AD->>AD: if(!SESSION || SESSION.finished || SESSION!==s) return
    AD->>RQ: renderQuestion() / finishSession() 切下一题
    Note over SQ,AD: 退出练习时 stopSequence() 清 timer/guard 并 token++<br/>回吐的 onDone 在 +1s 后被 SESSION 守卫挡住，不会误切新轮
```

**旁支**：语音关闭 / 素材缺失 / 无 `Audio` 时 `speakSequence` **同步**回吐 `onDone`，由 `returned/syncDone/played` 三标志区分，走 `wrongHoldMs(q)` 位数兜底；答对 `setTimeout(advance, 650)` 不经过本链路；`maybeProgressVoice` 单段提示句直接 `finished()`。

---

## 5. Anything UNCLEAR / 待明确事项（需主理人或用户拍板）

> **状态更新（PRD v1.5 定稿）**：原第 1 项「Q10 硬兜底 `12000→15000`」已由主理人**拍板并落地**（`WRONG_VOICE_HARD_LIMIT_MS=15000`），移出待拍板清单 → **剩余待拍板 3 项（下表 2~4）+ 其余提示性事项**。下表第 1 行保留作为决策依据与回归要求的记录。

| # | 事项 | 架构推荐 | 影响 |
|---|---|---|---|
| **1**（已关闭） | **Q10 硬兜底 `12000 → 15000`** | ✅ **已拍板 / 已落地**（`index.html` 现为 `15000`）。决策依据：按「无 JS 气口 + 4~5 段」重算，最坏句总链路 12.5~13.4s（原 14.6s），仍略超 12000ms；上调对正常「播完+1s」零影响，覆盖到语音串 12250ms | R17 真机复测仍做；若实测 `1750+语音串+1000>15000`（语音串 >12250ms）再评审，调整须**重跑 T04 三条命令** |
| **2** | **Q1 声线范围边界** | **接受** `wrong_*(Xiaoyi)` → `correctIs(Xiaoxiao)` 跳变（相隔 1750ms 的独立前句，PRD 明确 24 场景不重生成） | 若盲听差评集中在此，属下轮范围（需重生成 `wrong_*`，突破「24 场景不动」） |
| **3** | **CI 触发时机 + 真实验证（硬串行）** | ① T01 的脚本改动（含 A+ 修法）必须已进入 `workflow_dispatch` 检出的 ref（当前 `main`，`origin` = `git@github.com:qtjay/math-adventure.git`）；② **修完后必须先跑一次 `force=true` 真实验证**（workflow id `442652726`，历史成功 run `47609311041`，产物 push `audio-assets` 远端 sha `432f07af`），确认 runner 能调通微软 TTS 生成 54 个素材且 CI 全绿；③ 主理人 git 取回；④ **之后才允许工程师改 JS** | 触发/取回由主理人负责（本地 edge-tts 不通）；工程师不调 TTS |
| **4** | **R1 口径澄清**：Q3「固定 90ms」是「固定下限 ≥90ms」还是「恰好 90ms」 | **按「固定下限 ≥90ms、不分级」设计**（素材实测随 ffmpeg 版本 80~142ms 波动，PRD R6 明确「尾部 80ms padding，现有 trim 已满足」） | 若要求严格恰好 90ms，只能回到 JS 定时器或改 `TAIL_PAD`，都会拖慢节奏 / 破坏 R6 → **不推荐** |
| **5** | **素材体积实测** | `+0%` 语速使单条增大约 15%，估算 `audio/` ≈540KB；T02 用 `debug/verify_assets.py` 实测 | 若 >700KB 上报而非删素材 |
| **6** | **`num_1shi`「一十」单独合成自然度** | 保留（110/1010/10010 必需单元），盲听重点观察 | 备选拆成「一」+「十」会破坏韵律单元粒度与 `1425=4 段` 验收 → 不建议 |
| **7** | **5 位答案可达性**（Q11 `clamp(1,4)` 不放宽） | 明确为「能力储备 + 家长端 `ansMax`（可到 9999999）场景」 | T05 回归报告需明示，避免误判「5 位能力未生效」 |
| **8** | **余数 `0` 是否播「余零」** | 不播（现有 `q.remainder` truthy 判断，本轮保持） | 若产品要求播报属新需求 |
| **9** | **盲听 A/B 样本来源**（R16 ≥14 句 / ≥8 人） | 主理人组织；`debug/ab_listening.md` 提供清单与评分表；`debug/arch_ab_*.wav` 是 v1.2.8 遗留，**不得作为本轮新版样本** | 影响主观验收 |

**已做出的假设**：① `q.ans`/`q.remainder` 运行时为 `number` 类型，严格类型契约不误伤正常题；② CI runner 上 edge-tts 可连微软端点（CI 空跑 Generate 步骤已 success）；③ A+ 修法生效后 24 个场景语音在 CI 上 `skip`、字节不变；④ 四份 HTML 生成脚本的 `assert` 锚点本轮未触碰。

---

# Part B：任务分解

## 6. Required Packages（**无需新增任何运行时依赖**）

| 环境 | 包 / 工具 | 说明 |
|---|---|---|
| CI（GitHub Actions `ubuntu-24.04`, Python 3.12） | `edge-tts`（workflow 已装，CI 空跑 Generate success 已证明可用）、`ffmpeg`（runner 自带，缺则 apt 装） | 生成 54 个 mp3 + `silencedetect`/`libmp3lame` 裁剪 |
| 本地校验 | `ffmpeg`（系统或 `imageio-ffmpeg` 内置二进制）+ Python 标准库（`argparse/asyncio/json/os/glob/re/shutil/subprocess/sys/io/hashlib/importlib`） | 两个 `--verify`、`debug/*.py` |
| 产物同步 | Node 标准库 `fs/path` | `apk/scripts/sync-web.js` 无第三方包 |
| APK（已有，不改） | `@capacitor/* ^6.2.0` | 打包壳 |
| 运行时 | 原生 `Audio` + `setTimeout` + ES5 JS | **零 npm 包、零 Web Audio、零网络请求** |

> 唯一外部输入是 CI 生成的 mp3 二进制（主理人从 `audio-assets` 分支 git 取回）。

---

## 7. Task List（有序；≤5 个任务，每任务 ≥3 个相关文件；T01 为基础设施）

> **主串行链（主理人明确要求，不可并行）**：
> **T01 改生成脚本 + 修 trim 幂等缺陷 → 推送 CI ref → T02 触发 CI(`force=true`) 真实验证 → 取回素材 → T03 改 JS → T04 四份产物 → T05 QA**

### T01 — 素材生成基础设施 + **CI trim 幂等缺陷修复（P0 阻塞）** · **P0**

- **源文件**：`scripts/gen_number_audio.py`、`scripts/trim_audio_silence.py`、`.github/workflows/gen-audio.yml`、`audio/manifest.json`（契约登记）、`debug/verify_trim_idempotency.py`（验证）
- **依赖**：无
- **内容**：
  1. `gen_number_audio.py`：`RATE="+0%"`、`PITCH="+0Hz"`、`VOICE_CORRECT_IS=VOICE_NUM`、`JOBS` 按 §3.5 扩到 **54 条**、文档字符串更新；`gen_one/verify/merge_manifest` 逻辑不动。
  2. **`trim_audio_silence.py` A+ 最小修法（§1.8.3，P0 阻塞）**：`SKIP_TAIL`/`VERIFY_TAIL_MAX` **两个常量同步** → `0.16`；`EXPECTED_MP3_COUNT: 41→78`；`DEFAULT_BASELINE_TOTAL` 改非阻塞历史基线说明；注释 24+17→24+54。**`trim_one()` 既有的跳过 `if head<=SKIP_HEAD and tail<=SKIP_TAIL` 不新增、不改写**（`SKIP_TAIL` 改值后自动生效，见 §1.8.3）；**`TAIL_PAD=0.08`/`HEAD_PAD=0.02` 等受保护常量一律不动**。
     > 现状（架构侧只读观察）：T01 已由工程师落地并提交 `dd9224d` / `5f077cd`；当前 `JOBS=54`、`RATE="+0%"`、`PITCH="+0Hz"`、`VOICE_CORRECT_IS` 已就位，trim 各常量与跳过 `if` 均符合本节口径。**T02 素材已取回**：`audio/` 78 个 mp3，`manifest` 为 `rate=+0%` / `pitch=+0Hz` / `voices.say_correct_is=Xiaoxiao` / `voices.wrong=Xiaoyi` / `files.num=51`，根目录 `trim --verify` 已 `VERIFY_OK`。`index.html`（T03）与 `sw.js`（T04）、`apk/www/audio/`（41 个，待 T04 同步）尚未改动，符合串行链 → **T03 可开始**。
  3. `gen-audio.yml`：注释 41→78；**确认** `force=true` 的 `rm -f audio/num_*.mp3 audio/say_*.mp3` 已覆盖全部 54 个新素材（oracle 已验证，不改通配符）；步骤顺序不变。
  4. **关键前置**：把改动**推送/合入 `workflow_dispatch` 所检出的 ref**（当前 `main`）。
- **验收点**：
  - `python -m py_compile scripts/gen_number_audio.py scripts/trim_audio_silence.py` 通过；
  - `JOBS` = **54**（51 num + 3 say），文件名/台词与 §3.5 表逐项一致、无重名、全 `num_`/`say_` 前缀；`RATE=="+0%" && PITCH=="+0Hz" && SCENE_VOICE.say_correct_is=="zh-CN-XiaoxiaoNeural"`，脚本不写 `voices.wrong`；
  - `EXPECTED_MP3_COUNT==78`、`SKIP_TAIL==VERIFY_TAIL_MAX==0.16`、`TAIL_PAD==0.08`、`HEAD_PAD==0.02`；**跳过逻辑无需新增**（`SKIP_TAIL` 改值后原有 `if` 自动生效）。⚠️ **磁盘现状是两段跳过 `if` 并存**（原有 `SKIP_*` 段 + 冗余的 `VERIFY_*` 段，主理人已确认保留、行为等价）→ 按「两段并存」核对，**勿按单段误判**，详见 §1.8.3「磁盘现状」框；
  - **修法验证（T01 阶段，不依赖素材数量）**：`python debug/verify_trim_idempotency.py` → `VERIFY_OK 修法有效`；`python debug/verify_trim_minimal.py` → `VERIFY_OK 最小修法有效`（两脚本均在临时副本上覆盖 `EXPECTED_MP3_COUNT`，因此 41 或 78 个素材都能跑）。
    > ⚠️ **不要在 T01 阶段用根目录 `python scripts/trim_audio_silence.py --verify` 做验收**：`EXPECTED_MP3_COUNT` 已改为 78，而素材尚未取回时根目录只有 41 个 mp3，会报「mp3 数量不符」而失败。该命令的 `VERIFY_OK` 应在 **T02 取回 78 个素材后**验证（当前已通过：`共 78 个文件 … VERIFY_OK`）。
  - 主理人确认改动已进入 CI ref。
- **并行性**：3 个脚本改动彼此可并行编码；`debug/verify_assets.py`、`debug/verify_prosody_units.py`、`debug/measure_gap.py`、`debug/ab_listening.md` 可在等待 CI 期间提前编写。

### T02 — CI `force=true` 真实验证 + 素材取回 + 双份校验（主理人触发） · **P0（硬阻塞）**

- **源文件 / 产物**：`audio/*.mp3`（37 新增 + 17 重生成 = 54 条）、`audio/manifest.json`、`apk/www/audio/`（T04 落地）、`debug/verify_assets.py`、`debug/ci_logs.zip`
- **依赖**：**T01 硬串行**
- **严格串行顺序**：① T01 改动进入 CI ref → ② 主理人触发 `workflow_dispatch(force=true)`（workflow id `442652726`）→ ③ **必须先跑一次真实验证**：CI 全绿（删 `num_*/say_*` → 生成 54 条 → Trim → Trim `--verify` → `gen_number_audio.py --verify` → 上传 artifact → push `audio-assets`），确认 runner 能调通微软 TTS 并生成 **54 个**素材 → ④ 主理人从 `audio-assets` 分支（远端 sha `432f07af` 可作对照）git 取回覆盖 `audio/` → ⑤ 工程师本地校验。**本任务全绿后，才放行 T03 的 JS 编码。**
- **验收点**：
  - `audio/` 恰好 **78 个 mp3**（24 场景 + 54）；`python scripts/gen_number_audio.py --verify` → `VERIFY_OK`；`python scripts/trim_audio_silence.py --verify` → `VERIFY_OK`（**两个 --verify 都过，且不再出现 tail>0.12 的失败**）；
  - **24 个场景语音 hash 与基线完全一致**（A+ 修法让它们 `skip`，证明未被二次裁剪）；
  - `manifest.voices` 4 个拼接场景 = Xiaoxiao、`voices.wrong` 仍 Xiaoyi、`rate="+0%"`、`pitch="+0Hz"`、`lines.num`/`files.num` = 51 条；
  - `audio/` 实测体积 ≤ **700KB**；CI step summary / artifact 完整；日志归档 `debug/ci_logs.zip`；
  - 若 CI 仍失败：回到 T01 复查 A+ 修法是否落在触发 ref 上，**不得带病进入 T03**。
- **并行性**：CI 等待期可并行准备 T03/T05 的 `debug/` 脚本与文档；**JS 编码本身必须等本任务放行**（主理人明确要求串行）。

### T03 — JS 核心改造（韵律单元 + 降级 + 家长端文案；**播放链路零改动**） · **P0**

- **源文件**：`index.html`、`debug/verify_prosody_units.py`、`debug/prosody_cases.json`
- **依赖**：**T02（放行）**、T01（命名契约）
- **内容**：
  1. `NUMBER_VOICE` 按 §3.2 全量替换；
  2. `numberToSyllables` → `numberToProsodyUnits` + `_readBelow10000`（§3.3）；
  3. `answerVoiceFiles` 按 §3.4 换函数名并保持降级契约；
  4. `WRONG_VOICE_HARD_LIMIT_MS` → **`15000`**（主理人已拍板，当前 `index.html` 已落地）；
  5. 注释更新（声线 / rate / pitch / 0~99999 / `answerDigits` 契约 / **R1 气口来自素材 TAIL_PAD**）；
  6. **R14 家长端文案**（`index.html:2854` 追加 §8 第 12 条）；
  7. `APP_VERSION` **不动**。
  - **⚠️ 明确不做（本轮标为不做）**：`SEQ_GAP_MS` / `_seqState.gapTimer` / `setTimeout(playNext,90)` / `_seqAbortCurrent` 改动 / `speak()` 防叠加加固 / 任何淡变或 Web Audio。`speakSequence` 及其全部相关函数**一行不改**（§3.6）。
  - **R2 处理**：「不相加」作为 T05 独立 P0 波形验收项；「端点淡变」作为 P2 可选增强**本轮明确不启用**（登记决策，不写「已天然满足无需改动」）。
- **验收点**：
  - 25 必过样例 100% 匹配；**全量 0~99999 共 100000 个整数**与 oracle 一致；不变量 0 命中；`1425=4 段`、`99999=5 段`、`10001=3 段`；
  - `100000 / -1 / 1.5 / NaN / Infinity / null / "100" / undefined` 全部 `[]`；余数越界 → 整句 `[]`；余数 0 不追加「余」；
  - **`git diff index.html` 确认 `speakSequence` / `_seqState` / `_seqAbortCurrent` / `speak()` 零改动**；`SESSION!==s`、答对 650ms、`syncDone/played`、`effDelay`、1750ms 全部未改；
  - `debug/verify_prosody_units.py` → `VERIFY_OK`。

### T04 — 四份产物同步 + SW 缓存 v5 + APK 音频同步 · **P0**

- **源文件**：`sw.js`（修改）、`trial.html`、`map-preview.html`、`apk/www/index.html` + `apk/www/audio/*` + `apk/www/sw.js`（由脚本生成）、`scripts/make_trial.py` / `make_preview.py` / `apk/scripts/sync-web.js`（**不修改仅执行**）
- **依赖**：**T02、T03 硬串行**
- **严格顺序**：① 先改 `sw.js` `CACHE v4→v5` → ② **三条生成命令齐跑**：
  ```bash
  python scripts/make_trial.py
  python scripts/make_preview.py
  node apk/scripts/sync-web.js
  ```
  → ③ 一致性校验。
- **验收点**：四份 HTML 中 `NUMBER_VOICE`、`numberToProsodyUnits`、`_readBelow10000`、`WRONG_VOICE_HARD_LIMIT_MS`、家长端文案内容 hash 一致（除两份生成页各自注入差异）；`apk/www/audio/` = **78 个 mp3 + manifest**，与根 `audio/` 逐文件 hash 一致；两份 `sw.js` 均为 `math-adventure-v5`；`APP_VERSION` 占位符未被替换；APK 实测 ≤4MB。
- **并行性**：三条生成命令彼此独立但**必须齐跑**（缺一即产物不一致）。

### T05 — 回归 + **R1/R2 波形验收** + 盲听 + 硬兜底复测（验收收口） · **P0 / P1 / P2**

- **源文件**：`debug/measure_gap.py`、`debug/ab_listening.md`、`docs/system_design.md`（登记）、`index.html`（**仅当** Q10 实测命中上调时才改，并**回跑 T04 三条命令**）
- **依赖**：**T04 硬串行**
- **验收点（分层，含 PM v1.5 复审补充的 4 处易漏项）**：
  - **P0 静态审查（R5/Q6「句内停顿」，★ PM 补充项 1）**：**这不是纯波形指标，只跑波形会漏掉一半** —— 需查 `JOBS` 台词表三分法：`say_correct_is_1`「正确答案是」**无标点**、全部 `num_*` **纯汉字且禁标点/禁 SSML**、`say_half_1`/`say_ten_1` 保留「，」「！」；**再叠加** trim 波形确认句内静音未被裁掉（现有 `trim.measure()` 只识别首尾静音，R6 已满足）。台词表 + 波形两部分都要勾。
  - **P0 客观（R1/R2）**：按 §1.3.4 用 `debug/measure_gap.py` 顺序拼接波形 → 每个拼接点连续低能量区 **≥90ms**（预期 100~160ms）；**逐样本一致（`diff_samples=0`）+ 同源对照 `≤0.1dB`**（T05 rev.2 修订的「拼接无失真」硬判据；原「跨音节 RMS ≤1.5dB」前提不成立已降级为参考观测项，**修订待 PM 同步 PRD §6.1 + 主理人确认**，原字面 `[FAIL]` 保留记录）；**无两路波形相加**（纯串行单 `Audio`、无 overlap）；manifest 声线/rate/pitch 正确；两个 `--verify` 通过；全量读法 100%；`1425=4 段`；**最坏句 <11s**；素材 ≤80 个 / `audio/` ≤700KB / APK ≤4MB；
  - **P0 真机回归**：播完 +1s 切题；`15000ms` 硬兜底；语音关闭兜底；离线可用；四份产物一致；**★ PM 补充项 3（§6.3 第 7/8 条）**：`>=100000` 整句静默 **且 UI 绿色正确答案仍显示**（视觉兜底，不能只验「没声音」）；余数题「X 余 Y」**主答案或余数任一超范围 → 整句静默**（重点测 5 位答案 + 余数组合）；**24 场景语音未变**；1750ms 起播延迟仍够；答对 650ms；退出练习后重开不误切（`SESSION!==s`）；**播放链路未引入任何新定时器**；
  - **R15**：`answerDigits`/`wrongHoldMs` 对 5 位答案（5200ms）与 5 位 + 4 位余数（7200ms）均 <8000ms 封顶；
  - **R17/Q10（★ PM 补充项 2：两条约束独立、不能互相替代）**：真机测最坏句总链路，**额外补测 `99999 余 9999` / `99999 余 99999`**；**15000 已落地后安全线放宽到语音串 12250ms，此时 11s 体验线反而更严** → 「最坏句没触发硬兜底」**不等于**「体验达标」，**两条都要真机计时并同时满足**；若 `1750 + 语音串 + 1000 > 15000` 立即上报评审；
  - **T05 归档勾选项（§6.3 第 5/11/12 条，★ PM 补充项 4）**：第 5 条（四份 HTML + 两份 audio + manifest 一致 + **`sw.js` v5**）与第 11 条（播放链路零改动 git diff）**架构侧已实证通过 ✅**；归档时补勾第 12 条 —— CI artifact 与 `audio-assets` 分支齐全、**24 场景语音字节不变**、两个 `--verify` OK、`EXPECTED_MP3_COUNT=78`；
  - **R16（P2）**：≥14 句样本覆盖 `0/10/19/110/1001/1425/9999/10000/10001/10010/10500/11000/99999/「1499余3」`；≥8 人；MOS ≥3.8、自然度/连贯度较旧版 +0.5；差评 <10%；听写正确率 ≥95%。
- **并行性**：验证脚本与盲听表可与 T03/T04 并行准备；**实测本身必须在 T04 产物上进行**。

---

## 8. Shared Knowledge / 跨文件约定

1. **文件命名规范**：新素材一律 ASCII 小写 `num_<数字><位权拼音>.mp3`（`wan/qian/bai/shi`）或 `say_*.mp3`；**前缀必须是 `num_`/`say_`**，否则 CI `force=true` 清理不到 → 残留旧二进制、`trim --verify` 数量错。24 个场景语音命名一字不动。
2. **台词规范**：韵律单元台词**纯汉字、无标点、无 SSML 标签**；3 条 `say_*` 整句保留中文标点；`say_correct_is_1` =「正确答案是」**无标点**。`manifest.lines/files` 顺序与 `JOBS` 同 scene 出现顺序严格全等（`verify()` 按列表全等比较）。
3. **manifest 写入边界**：`merge_manifest()` **只覆盖 `SCENE_VOICE` 的 4 个 key**；`verify()` 强制 9 个原有场景存在 → `voices.wrong` 保持 Xiaoyi。**任何人不得手改 `audio/manifest.json`**（CI 产物）。
4. **声线边界（Q1）**：拼接句内部统一 Xiaoxiao / `+0%` / `+0Hz`；24 个场景语音（含 `wrong_*`）不动；`wrong → correctIs` 相隔 1750ms 的声线跳变本轮接受。
5. **★ R1 气口约定（v1.3.1 改判）**：**气口由素材层 `TAIL_PAD=0.08`（+`HEAD_PAD=0.02`）提供，`speakSequence` 播放链路零改动**。禁止在 JS 插 `setTimeout` 气口、禁止任何波形淡变 / crossfade / overlap-add / Web Audio（R2）。**`TAIL_PAD` / `HEAD_PAD` 为受保护常量，不得调小**（否则 R1 失效）。验收用离线顺序拼接波形（§1.3.4），区分「素材内气口」与「WebView 解码开销」。
6. **★ trim 幂等约定（v1.3.2 精确化）**：**只把 `SKIP_TAIL` 与 `VERIFY_TAIL_MAX` 两个常量同步放宽到 0.16**；**跳过逻辑无需新增**（`trim_one()` 既有的 `if head<=SKIP_HEAD and tail<=SKIP_TAIL` 因 `SKIP_TAIL` 改值即自动生效）；`TAIL_PAD=0.08` / `HEAD_PAD=0.02` / `SILENCE_DETECT` / `SKIP_HEAD=0.05` / `VERIFY_HEAD_MAX=0.06` 不动；`DEFAULT_BASELINE_TOTAL=94.14` 仅作汇总打印、**不参与 PASS/FAIL**（素材重生成后可用 `--baseline-total` 覆盖）。**禁止只放宽 `VERIFY_TAIL_MAX`**（`SKIP_TAIL` 仍 0.12 会让 24 场景语音被二次裁剪）。**磁盘现状：`trim_one()` 为两段跳过 `if` 并存**（原有 `SKIP_*` 段 + 冗余的 `VERIFY_*` 段，主理人已确认保留、行为等价、不擅自回退）；T05 按两段核对，见 §1.8.3。
7. **降级契约**：`answerVoiceFiles` 返回 `string[]`（`audio/` 相对文件名）或 `[]`；`[]` = 整句静默 + `wrongHoldMs(q)` 位数兜底停留切题；UI 绿色答案始终显示。
8. **四份产物同步顺序（缺一不可）**：`index.html`（唯一手改源）→ 改 `sw.js` → `python scripts/make_trial.py` → `python scripts/make_preview.py` → `node apk/scripts/sync-web.js`（自动清空 `apk/www/` 并全量复制 6 个根文件 + `audio/` 下所有 `mp3|json`）。**三条生成命令必须齐跑**；`trial.html` / `map-preview.html` / `apk/www/*` **一律不得手改**。
9. **SW 缓存**：`sw.js` `CACHE` `math-adventure-v4` → **`math-adventure-v5`**（`activate` 删除所有非 v5 缓存，确保旧 mp3 不被命中）；`SHELL` 与 fetch 策略不变。
10. **`APP_VERSION` 占位符**：`index.html:414` `var APP_VERSION="__APP_VERSION__";` **不动**。
11. **不发网络请求 / 零新增依赖**：所有语音为打包进 APK 的本地 mp3；运行时零 Web Audio、零 TTS 回退。
12. **家长端 R14 文案（追加到 `index.html:2854` 现有 `.tiny.muted` 之后）**：
    ```js
    +'<div class="tiny muted" style="margin-top:4px">答案语音播报支持 0~99999；超过 99999 时只显示正确答案、不播报语音</div>';
    ```
    纯文案，不改 `readCond` / `ansInRange` / `normalizeCond`（Q11 保持 `clamp(...,1,4)`）。
13. **常量清单**：不变 —— `CORRECT_ANSWER_VOICE_DELAY=1750`、`WRONG_VOICE_TAIL_MS=1000`、`WRONG_HOLD_MS=3200`、`WRONG_DIGIT_BONUS_MS=500`、`WRONG_HOLD_MAX=8000`、`PROGRESS_VOICE_DELAY=1900`、答对 `650ms`、`_voiceGap=900`、`guard=5000`、`HEAD_PAD=0.02`、`TAIL_PAD=0.08`；已拍板调整为 `15000` —— `WRONG_VOICE_HARD_LIMIT_MS`；按 A+ 调整 —— `SKIP_TAIL`/`VERIFY_TAIL_MAX`（`0.16`）、`EXPECTED_MP3_COUNT`（`78`）。
14. **debug/ 约定**：临时验证脚本放 `debug/`（已被 gitignore），不得写入产品目录。已产出 `prosody_oracle_check.py` / `prosody_oracle_report.json` / `verify_trim_idempotency.py` / `trim_fix_check/`。

---

## 9. Task Dependency Graph

```mermaid
graph TD
    T01["T01 素材生成基础设施 + CI trim 幂等修复 P0<br/>gen_number_audio.py / trim_audio_silence.py<br/>gen-audio.yml / manifest 契约"]
    T02["T02 CI force=true 真实验证 + 素材取回 P0<br/>54 素材 / manifest / 双份 audio<br/>verify_assets.py / ci_logs.zip"]
    T03["T03 JS 核心改造 P0<br/>index.html / verify_prosody_units.py<br/>prosody_cases.json｜播放链路零改动"]
    T04["T04 四份产物 + SW v5 + APK 同步 P0<br/>trial / map-preview / apk/www / sw.js"]
    T05["T05 回归 + R1/R2 波形验收 + 盲听 P0/P1/P2<br/>measure_gap.py / ab_listening.md / R17"]

    T01 -->|"① 硬串行：修法+脚本须先进入 CI ref"| T02
    T02 -->|"② 硬串行：CI 全绿且取回素材后才放行 JS"| T03
    T03 -->|"③ 硬串行：源改完才能生成四份"| T04
    T04 -->|"④ 硬串行：实测基于最终产物"| T05

    T01 -.->|"54 JOBS 命名契约先行（debug 脚本可提前写）"| T03
    T02 -.->|"双份 audio 由 T04 的 sync-web.js 落地"| T04
    T01 -.->|"measure_gap / ab_listening 可并行准备"| T05

    style T01 fill:#fee2e2,stroke:#dc2626,stroke-width:3px
    style T02 fill:#fff4e5,stroke:#f59e0b,stroke-width:2px
    style T03 fill:#e8f0fe,stroke:#1a73e8,stroke-width:2px
    style T04 fill:#e8f0fe,stroke:#1a73e8,stroke-width:2px
    style T05 fill:#e9f7ef,stroke:#16a34a,stroke-width:2px
```

**必须串行（实线，主理人明确要求）**：
- `T01 → T02`：CI 从触发 ref 检出脚本，且 `force=true` 必踩 trim 幂等缺陷 → 修法未合入 ref 就触发必然失败。
- `T02 → T03`：**必须先跑一次 `force=true` 真实验证** runner 能调通微软 TTS 并生成 54 个素材、CI 全绿、从 `audio-assets` 取回，才允许改 JS。
- `T03 → T04`：四份产物由 `index.html` 生成，源未定稿就同步会产出不一致半成品。
- `T04 → T05`：波形测量与真机回归必须基于最终四份产物；若 T05 触发硬兜底上调，需改 `index.html` 并**回跑 T04 三条命令**。

**可并行（虚线）**：T01 的 3 个脚本改动彼此并行；T02 的 CI 等待期可并行编写全部 `debug/` 验证脚本、盲听表与文档（**但 JS 编码本身必须等 T02 放行**）；T04 三条生成命令彼此独立（但必须齐跑）。

---

## 附：设计阶段已完成的只读验证

**A. 读法与命名（`debug/prosody_oracle_check.py`，主理人已采信）**

```
样例: 25 必过 + 22 补充 | 全量 0~99999 校验完成
最大韵律单元数: 5 (n=10101)
最坏句段数(99999 余 99999): 12
JOBS: 54 = num 51 + say 3 | 未被引用(兼容素材): ['num_100.mp3', 'num_1000.mp3', 'num_wan.mp3']
  1425 -> 一千/四百/二十/五           4 段
 10001 -> 一万/零/一                 3 段
 99999 -> 九万/九千/九百/九十/九      5 段
VERIFY_OK 全部读法规则与命名清单通过
```
全量 100000 个整数不变量命中：`连续零 0 / 末尾零 0 / 句首一十 0 / 空数组 0 / 单元超5 0`。报告：`debug/prosody_oracle_report.json`（含完整 54 条 JOBS 清单）。

**B. 本地 `--verify` 基线（`imageio-ffmpeg v9.0.2`）**：41 个文件 `tail 0.073~0.089s`、`head 0.000s`、总时长 55.55s、**VERIFY_OK** → 与 CI 报的 0.126~0.142s 差异证明存在 ffmpeg 版本相关偏移。

**C. trim 幂等修法（`debug/verify_trim_idempotency.py`，临时副本，零产品改动）**

```
原版  : 构造态 ci_shift_* tail=0.129~0.135s → 不 skip → 重裁剪 4 个 / 字节未变 0 个
修法版: 同上素材 → skip 3 个 / 字节未变 3 个；raw_long_tail(1.079s) 仍正常裁剪到 0.079s
        run_verify -> VERIFY_OK
VERIFY_OK 修法有效
```
结论：**A+ = `SKIP_TAIL` 与 `VERIFY_TAIL_MAX` 两个阈值同步放宽到 0.16** —— 既保住 24 场景语音字节不变，又让新素材正常裁剪、`--verify` 通过；单独放宽 `VERIFY_TAIL_MAX`（C）或沿用 `SKIP_TAIL=0.12`（A）都不完备。

**C2. 最小修法对照（`debug/verify_trim_minimal.py`，`trim_one()` 的跳过 `if` 两版均不动）**

```
old     (SKIP_TAIL=VERIFY_TAIL_MAX=0.12) : CI 偏移素材全部 skip(字节不变)=False | 原始长静音仍被裁剪=True
current (SKIP_TAIL=VERIFY_TAIL_MAX=0.16) : CI 偏移素材全部 skip(字节不变)=True  | 原始长静音仍被裁剪=True | VERIFY_OK
VERIFY_OK 最小修法有效：只放宽 SKIP_TAIL/VERIFY_TAIL_MAX 到 0.16，trim_one() 的既有跳过 if 无需改动
```
→ 这直接回答 PM v1.3 的第 3 点：**不需要新增/重复实现跳过逻辑**；`SKIP_TAIL` 是既有 `if` 的阈值，改常量值即生效。当前仓库已按此最小修法落地（`5f077cd`）。

**D. 代码改动归属**：架构师本人**未修改任何产品代码**，仅产出 `docs/` 三份文档与 `debug/` 只读验证脚本。工程师已按 T01 提交脚本层 `dd9224d` / `5f077cd`；主理人已从 `audio-assets` 取回 78 个素材（工作区可见 `audio/` 的 staged 变更）；`index.html`（T03）、四份产物与 `sw.js`（T04）尚未改动，符合串行链。
