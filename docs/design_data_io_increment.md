# 算术大冒险 · 数据导入导出（增量）—— 架构设计与任务分解

| 项 | 内容 |
|---|---|
| 文档名 | 数据导入导出增量架构设计（增量，不重写基线架构） |
| 文档版本 | v1.0-design |
| 需求基线 | PM 许清楚《数据导入导出增量 PRD v1.0》（25 项：P0×17 / P1×5 / P2×3，R1~R10 校验、A1~A20 验收、Q1~Q6），全文为权威输入 |
| 主理人拍板 | **批准引入 `@capacitor/filesystem` + `@capacitor/share`，APK 内真正落盘导出 `.json`（非复制文本兜底）**；Web 保留 Blob 下载；Q2 备份含 `parentPin`；Q3 成功后回首页刷新头部；Q4 PIN 复验列 P1（首版只做显式二次确认）；Q5 不允许强制导入；Q6 脏元素过滤+计数；策略=完全覆盖（覆盖前 best-effort 备份 + 二次确认）；入口=家长后台「💾 数据」tab（PIN 保护） |
| 代码基线 | 唯一手改源 `index.html`（4913 行，原生 JS 单页、无框架、无构建）；HEAD `b62c2f9`；v1.5.3；SW `math-adventure-v10`；四产物由三命令生成 |
| 设计范围 | **只写增量**；不改播放/计分/世界旅行/普通出题/已有方案/自定义出题/错题开关；不发版、不打 tag |
| 交付物 | 本文档 + `docs/data-io-class-diagram.mermaid` + `docs/data-io-sequence-diagram.mermaid`（增量专属命名，**不覆盖**基线 `class-diagram.mermaid` / `sequence-diagram.mermaid`） |

> **给工程师的一句话**：本功能 = 「在 `index.html` 加一组纯函数（信封/校验/迁移）+ 改 `load()` 抽出 `normalizeState` + 家长后台加 1 个 tab 和 2 条导出/覆盖链路」；产品代码全在 `index.html` 一个文件，另改 `apk/package.json` + `package-lock.json` 引入两插件、bump 两份 SW。**CI workflow 的 npm/add/sync 三步都不用改**（这点是本次 hardest point，见 §1.2）；纯函数挂 `window.__dataIO` 供 QA 用 jsdom 直接单测。

---

# Part A：系统设计

## 1. 实现方案与技术选型

### 1.1 核心技术难点与结论

| # | 难点 | 结论 |
|---|---|---|
| D1 | APK 内 WebView 的 Blob `<a download>` 不可靠，`blob:` URI 被 DownloadManager 拒绝，点了导出"没反应" | **双路径分层**：Web 走 Blob 下载；Native 走 `@capacitor/filesystem` 写沙箱 + `@capacitor/share` 调系统分享面板（用户从面板"保存到文件"）。统一入口 `exportBackup()` 按 `IS_NATIVE` 分流，业务层只认一个函数 |
| D2 | CI 无本机 JDK/SDK/CLI，插件原生同步无法本地验证 | **无需改 workflow**：CI 每次 `npm install`（82 行）装好两插件 → `npx cap add android`（114 行）现场生成含插件的原生工程 → `patch-android`（118 行）不碰插件 → `npx cap sync android`（225 行）再同步。只要 `package.json` + lock 加对插件即可。硬验收走 CI 触发（见 §2.3 / T05） |
| D3 | `load()` 的迁移逻辑与导入复用，但 `load()` 内 `rollDate()` 会 `save()`（写全局 `S`） | 抽 `normalizeState(o)` **纯函数**：只做「构造 S + 迁移」，不调 `rollDate`、不 `save`、不碰 `localStorage`、返回新对象。`load()` 变为 `S=normalizeState(JSON.parse(raw));rollDate()`；导入走 `candidate=normalizeState(data)` 不触发副作用。`rollDate` 留在 `load()` 与启动流程，保证老行为逐字不变 |
| D4 | 生成脚本 `make_trial.py` / `make_preview.py` 用**精确字符串**匹配启动行与 KEY 行 | 这两处字符串（`load();applySkin();rollDate();updateHeader();go("home");_warmVoice();` 与 `var KEY = "math_adventure_v1";`）**一字不改**；新增代码只在这两行之外追加。改了会导致生成脚本 `assert` 失败、四产物出不来（列为禁改锚点，§2.1-E / §10） |
| D5 | PRD §3.2 与 §4 的 checksum 顺序矛盾：R8 净化在前会改变 `data`，导致 R9 用净化后数据算 checksum 必然不匹配 | **实现顺序调整为**：R1→R2→R3→R4→R5→R6→R7→**R9（对原始 `data` 原样 re-stringify 校验）**→R8（净化）→R10。文案按 PRD，顺序为功能正确性所必需。列为待明确事项 Q-D1，建议采纳 |
| D6 | PRD 的 FNV-1a 公式用朴素 `*0x01000193`，在 JS 里当 `h` 接近 2³² 时乘积 ~7e16 > 2⁵³，双精度丢低位，`>>>0` 结果错误 | 用 **`Math.imul(h ^ c, 0x01000193) >>> 0`** 做 32 位乘法，符合标准 FNV-1a 且跨引擎一致。导出/导入共用同一函数，round-trip 自洽。列为共享知识 + 待明确 Q-D2 |
| D7 | 通过全局 `window.Capacitor.Plugins` 访问插件时，`Directory` / `Encoding` 枚举拿不到（那是 ES module 导出） | 用**字符串字面量**：`directory:'CACHE'`、`encoding:'utf8'`（Capacitor 6 filesystem 的 `Directory`/`Encoding` 底层即这些字符串），与现有 `window.Capacitor.Plugins.App`（4880 行）用法一致，无需构建/import |
| D8 | `toast()` 用 `innerHTML=msg`（1329 行），传入含文件来源字符串即 DOM 注入 | **toast 只传固定文案**；文件名/昵称/摘要一律先 `esc()`（1288 行）再进 modal/反馈区；错误文案不得回显文件原始内容（PRD §4 补充规则） |
| D9 | 覆盖前必须备份，但 Web 下载无法可靠感知成功 | `backupCurrent()` best-effort 返回 `{ok,filename}`；Web 以"已触发下载"记 ok 并提示检查下载目录；Native 以 `Filesystem.writeFile` 成功记 ok、Share 失败仍算文件已落盘。结果必传确认弹窗，绝不静默跳过（PRD §5.2） |

### 1.2 CI 插件同步方案结论（硬性验收点 · 重点）

**这是主理人指定的最大技术范围，也是本机无法验证的部分。已逐行核对 `.github/workflows/release-apk.yml`（451 行）与 `apk/scripts/patch-android.js`（373 行），结论如下。**

**CI 现有步骤链（相关步）**：

```
Checkout → Setup Node(20) → Setup JDK(17) → Install Android platform(34)
→ ① npm install (apk/)                       [workflow 82 行]
→ Resolve tag & inject APP_VERSION           [88 行]
→ Sync web assets (sync-web.js)              [110 行]
→ ② npx cap add android                      [114 行]
→ ③ node scripts/patch-android.js            [118 行]
→ Decode keystore
→ ④ npx cap sync android                     [225 行]
→ Harden Gradle wrapper                      [231 行]
→ Build release APK (init.gradle 交替源)      [266 行]
→ Sign / Verify / Publish
```

**结论：workflow 的 ①②③④ 四步一个都不用改。** 理由：

1. `apk/android/` 在根 `.gitignore` 中（`apk/android/`），**每次 CI 都是全新 checkout、现场 `npx cap add android` 生成原生工程**，不存在"旧原生工程缺插件"的滞留问题。
2. ① `npm install --no-audit --no-fund`（用的是 `npm install` 而非 `npm ci`）会把 `package.json` 里新增的两插件装进 `apk/node_modules`。
3. ② `npx cap add android` 读取 `package.json`/已安装插件，生成原生工程时就把 `@capacitor/filesystem`、`@capacitor/share` 的 Android 库与插件注册写进 `settings.gradle` / `variables.gradle` / `MainActivity` 的插件桥。
4. ③ `patch-android.js` 的主 manifest 补丁**只**改：删 `INTERNET` 权限、解除屏幕方向、`configChanges`、明文流量（205-243 行）；`patchMainActivity` 默认模式 `off`，**不生成/不碰 Java**（270-273 行）。它不处理插件 FileProvider —— Share 插件的 `FileProvider` 由其自身 manifest 在 **Gradle 构建阶段**经 manifest merger 合并，不落地到主 `AndroidManifest.xml` 文件，故不被文本替换误伤。
5. ④ `npx cap sync android` 再次把插件 native 源 copy 进原生工程并刷新依赖，双保险。
6. ⑥ Gradle 构建（266-345 行）的 init.gradle 交替主源（阿里云/官方）在 `allprojects.repositories` 与 `dependencyResolutionManagement` 中均含 `google()` + 两个 maven 源，新插件的 Android 依赖（`androidx.core` 等）走同一批仓库即可，**不破坏 commit `9c5fe1e` 的镜像修复**，无需新增仓库。

**唯一需要改的 CI 相关文件**：`apk/package.json`（dependencies 加两插件）、`apk/package-lock.json`（同步更新，保证可复现）。本机无 JDK/SDK/CLI，**无法本地 build APK**，插件原生同步的正确性必须在 CI 验证（T05）。

**硬验收（T05 必须执行）**：触发 `workflow_dispatch`（或打测试 tag）跑一次 release，检查三点：① `cap add`/`cap sync` 日志出现 filesystem/share 插件；② `assembleRelease` 成功；③（可选）`unzip -p` APK 的 `classes*.dex` 含插件类标记。

**构建失败回退**：若插件引入导致 Android 构建失败（manifest merge 冲突 / FileProvider authority 冲突 / 依赖拉取失败），回退路径 = 从 `package.json` 移除两插件 → `exportNative()` 走"复制文本"降级分支（PRD §7.3），其余校验/UI/覆盖逻辑完全不变（这就是分层的好处：导出实现可替换，业务层不动）。**不得改动 Gradle 镜像修复段**。

### 1.3 选型与架构模式

| 层 | 选型 | 理由 |
|---|---|---|
| 运行时 | 原生 HTML + 内联 JS（现状） | 单文件 SPA、无框架、无构建；新增代码就地追加，四产物链路不变 |
| 数据/校验 | 纯函数组（`normalizeState` / `fnv1a32` / `buildEnvelope` / `sanitizeDeep` / `validateImport`） | 无 DOM 依赖、不碰全局 `S`/`localStorage`、确定性、可独立单测；复刻成 Node oracle 做 R1~R10 交叉验证成本低 |
| 迁移复用 | **从 `load()` 抽出 `normalizeState(o)`**，下游复用 `migrateTravel`/`prizeBase`/`prizeCost`/`normalizeNeedStars`/`pruneDailyPrizeGrants` | 老存档/自定义方案/错题开关/奖品迁移口径 100% 复用，避免两套迁移漂移（G1/A4/A5） |
| 导出 Native | `@capacitor/filesystem` 写 `Directory.Cache` + `@capacitor/share` 分享 `uri` | Capacitor 官方"share a file"做法；Cache 目录必被 Share 插件 FileProvider 授权，`Share.share({files:[uri]})` 稳定生成 `content://` URI；用户在系统面板即时保存，不依赖 cache 长期存活 |
| 导出 Web | `Blob` + `URL.createObjectURL` + `<a download>` | PRD §7.2 主方案，浏览器/PWA 正常 |
| 依赖 | 新增 2 个 Capacitor 6 插件（主理人批准）；Web/App 其余仍零依赖 | 仅 APK 体积增加，Web/PWA 不加载插件代码（全局对象不存在时自动降级） |
| 测试暴露 | `window.__dataIO` 命名空间挂纯函数 | 零生产开销、不改产物；QA 用 jsdom（`runScripts:'dangerously'`）加载 `index.html` 后直接调，无需抽源码 |

**架构模式**：`index.html` 内按「**纯函数层（信封/校验/迁移）→ 导出适配层（Web/Native 双路径）→ 覆盖编排层（validate→备份→确认→写盘）→ UI 层（家长后台 data tab）**」组织，纯函数与副作用严格分离；导出实现可替换（插件 ↔ 复制文本兜底）而不动业务层。

### 1.4 明确否决项（本功能绝不引入）

- ❌ **合并导入 / 选择性导入**：覆盖是唯一语义（PRD §0.1、Q5）。
- ❌ **强制导入绕过校验**：任何 R1~R10 失败即中止，不给"忽略并导入"按钮（Q5）。
- ❌ **云同步 / 账号 / 上传**：数据仍只在 `localStorage`，应用不联网、不上传；备份是本地文件（PRD G3/§6）。
- ❌ **改数据模型 / 计分 / 语音 / 出题 / 世界旅行 / 已有方案 / 自定义出题 / 错题开关**：`defaults()` 顶层字段不变，全部下游链路零改动。
- ❌ **改 CI 的 Gradle 镜像修复段 / npm install / cap add / cap sync 步骤**：只在 `package.json`/lock 加插件（§1.2）。
- ❌ **发版 / 打 release tag**：用户未要求，插件验证用 `workflow_dispatch`（见 T05 与待明确 Q-D3）。
- ❌ **首版做 PIN 复验（P1-19）**：Q4 拍板列 P1，首版只做显式二次确认 + tab 的 PIN 门禁。

---

## 2. 文件列表及改动范围

> 只列必要文件。行号为当前基线（`b62c2f9`）锚点，实现时以**函数名 + 精确字符串**为准。

### 2.1 `index.html`（主源 · 全部产品代码改动集中于此）

**A. 新增纯函数（建议插在工具区 `esc()` 之后、`toast()` 之前，约 1288 行锚点；或集中放家长后台区前）**

| 新函数 | 作用 | 关键契约 |
|---|---|---|
| `normalizeState(o)` | **从 `load()` 抽出**：接收解析后的原始对象，返回完整 S 对象 | 纯函数：只构造+迁移，不 `rollDate`/`save`/碰 `localStorage`/改全局 `S`；产出的 S 必须与老 `load()` 在 `rollDate()` 前逐字段一致（A5 回归） |
| `fnv1a32(s)` | FNV-1a 32 位 hex（8 位小写） | `h=0x811c9dc5; h=Math.imul(h^s.charCodeAt(i),0x01000193)>>>0`；对 UTF-16 码元逐个算（PRD §3.2） |
| `envelopeChecksum(data)` | `fnv1a32(JSON.stringify(data))` | 导出与导入共用；导入必须对**原始 `data`**（净化前）调用 |
| `backupFilename(d)` | `math-adventure-backup-YYYYMMDD-HHmm.json`（本地时间） | 用 `pad()`（1155 行）；严格匹配 `^math-adventure-backup-\d{8}-\d{4}\.json$`（A2） |
| `buildEnvelope(data)` | 组装备份信封 | `{format:'math-adventure-backup',version:1,exportedAt:new Date().toISOString(),appVersion:appVersionLabel(),checksum:envelopeChecksum(data),data}` |
| `sanitizeDeep(v,stats)` | 递归净化：剔除 `__proto__`/`constructor`/`prototype` 键；字符串 >2000 截断；`NaN`/`Infinity`/非有限数归零或 null | 纯函数，返回净化后的值；把计数累加到 `stats`；用 `Object.create(null)`/`hasOwnProperty` 防护原型污染；不中止导入（R8/Q6） |
| `validateImport(text,ctx)` | R1~R10 校验管线（统一入口，文件/文本共用） | `text` 为已读入字符串，`ctx` 可带 `fileName`/`fileSizeMB`；返回 `ImportResult`（§3.3）；顺序见 §1.1-D5 |
| `window.__dataIO={...}` | 暴露纯函数供 QA 单测 | 挂 `normalizeState/fnv1a32/sanitizeDeep/validateImport/buildEnvelope/backupFilename`；仅纯函数 |

**B. 修改的既有函数（逐函数列锚点）**

| 函数 / 位置 | 改动 | 说明 |
|---|---|---|
| `load()`（1179-1256） | 把 try 内 1183-1253 行的"构造 S + 全部迁移"替换为 `S=normalizeState(JSON.parse(raw))`；保留 `if(!raw){S=defaults();save();return}` 与 `catch(e){S=defaults();save()}`；`rollDate()` 保留在 try 末尾 | 行为必须逐字等价（D3）。这是**唯一**对既有核心函数的结构性改动，风险最高 |
| `PARENT_TABS`（4215-4218） | 数组末尾追加 `["data","💾 数据"]`（7→8 项） | 位于家长后台内，沿用 `enterParent()` PIN 门禁（P0-1） |
| `parentBody()`（4412-4431） | 增加 `if(parentTab==="data")return dataTabHtml()` 分支 | 三卡：导出/导入/风险（P0-16） |
| `bindParentBody()`（4565-4576） | 增加 `else if(parentTab==="data"){bindDataTab()}` 分支 | 复用现有 `#pBody` 重绘+重绑定机制（P0-2） |
| 启动行（4869） | **一字不改** | 生成脚本精确匹配锚点（D4） |
| `var KEY = ...`（422） | **一字不改** | 生成脚本精确匹配锚点（D4） |

**C. 新增编排/UI 函数（建议放家长后台区，`parentBody` 之前）**

| 函数 | 作用 | 关键契约 |
|---|---|---|
| `nativePlugin(name)` | 安全取 `window.Capacitor.Plugins[name]`，缺失返回 `null` | 全程 try/catch；Web 端返回 null |
| `exportWeb(jsonText,filename)` | Blob + `<a download>` 触发下载 | `URL.revokeObjectURL` 延迟释放；Web 主方案 |
| `exportNative(jsonText,filename)` | `Filesystem.writeFile({path:filename,data:jsonText,directory:'CACHE',encoding:'utf8',recursive:true})` → `Share.share({title:filename,text:'算术大冒险数据备份',files:[uri],dialogTitle:'保存备份文件'})` | 返回 `Promise<{ok,uri?,fallback?}>`；插件缺失或异常 → `{ok:false,fallback:true}`，由调用方弹复制文本 modal（D1/D7） |
| `showCopyFallback(jsonText,filename)` | 只读 `<textarea>` 自动全选 + 「复制到剪贴板」按钮 | Native 降级与 P1-21 共用；文案按 PRD §7.3 |
| `exportBackup()` | 统一导出入口：`buildEnvelope(S)` → `IS_NATIVE ? exportNative : exportWeb` → toast | 导出**完整 S 含 `parentPin`**（Q2）；Web 端 toast「备份已开始下载 ✅」，Native toast「备份已保存到分享面板 ✅」或降级 modal |
| `backupCurrent()` | 覆盖前 best-effort 备份：调 `buildEnvelope(S)` 与导出，返回 `Promise<{ok,filename}>` | 不因失败中断导入；结果传确认弹窗（P0-13/§5.2） |
| `dataTabHtml()` | 渲染三卡 HTML | 所有文件来源字符串位用 `esc()`；Native 显示粘贴入口（P1-22），Web 默认隐藏 |
| `bindDataTab()` | 绑定导出按钮、`<input type=file>`、粘贴入口按钮 | 文件选择走 `handleImportFile` |
| `handleImportFile(file)` | `file.size>10MB` 读前拒绝（R5）→ `FileReader.readAsText` → `runImport(text,fileName)` | 读后长度校验在 `validateImport` 内（R5 双保险） |
| `runImport(text,sourceName)` | `validateImport` → 失败则反馈区红字停住；通过则 `backupCurrent()` → `confirmImport()` | 校验通过前**绝不写盘**（P0-12） |
| `confirmImport(result,sourceName,backupInfo)` | 确认 modal：风险文案 + 文件名 + exportedAt + 摘要 + 备份状态 + `[取消][确认覆盖]` | 取消默认焦点/更醒目；"确认覆盖"显式点击（§5.3）；Q4 首版不叠 PIN |
| `applyImport(candidate)` | `localStorage.setItem(KEY,JSON.stringify(candidate))` → `S=candidate` → `go('home')` → `toast("导入成功，数据已恢复 ✅")` | Q3 回首页刷新头部（`go('home')` 内 `updateHeader` + `checkPrizeNotify`，2710/2708 行）；不残留家长后台旧引用 |

**D. `ImportResult` / `ImportSummary` / `SanitizeStats` 结构定义见 §3.3。**

**E. 禁改锚点（改了就破坏四产物生成，见 D4）**
- `var KEY = "math_adventure_v1";`（422 行）—— `make_trial.py` 第 26 行精确替换。
- `load();applySkin();rollDate();updateHeader();go("home");_warmVoice();`（4869 行）—— `make_trial.py` 第 31 行、`make_preview.py` 第 20 行精确替换。
- 新增代码只能在这两行之外追加/在函数体内改，不得改动上述字符串本身。

### 2.2 配置与依赖文件

| 文件 | 改动 | 说明 |
|---|---|---|
| `apk/package.json` | `dependencies` 增加 `"@capacitor/filesystem":"^6.0.0"`、`"@capacitor/share":"^6.0.0"`（与 `@capacitor/core ^6.2.0` 主版本对齐，Capacitor 6 系列） | CI ① npm install 与 ② cap add 读取此文件同步插件（§1.2） |
| `apk/package-lock.json` | 同步新增两插件的解析版本/integrity/依赖树 | CI 用 `npm install` 非 `npm ci`，lock 非硬性但必须更新以保持可复现；本机 `npm install` 即可更新（无需 SDK） |

### 2.3 SW 与四产物

| 文件 | 改动 | 说明 |
|---|---|---|
| `sw.js` | `CACHE = "math-adventure-v10"` → `"math-adventure-v11"`（第 2 行） | 让 PWA 用户拿到新版本；sw.js 已含 `skipWaiting`+`clients.claim` |
| `apk/www/sw.js` | 同步为 v11 | 由 `sync-web.js` 从根 `sw.js` 复制（FILES 含 `sw.js`，111-125 行）；先改根 sw.js 再跑同步即可自动同步，QA 验收检查两份均为 v11 |
| `trial.html` | 由 `python scripts/make_trial.py` 重新生成 | 自动含「💾 数据」tab 与实现（试用页用独立 KEY）；生成依赖 D4 禁改锚点 |
| `map-preview.html` | 由 `python scripts/make_preview.py` 重新生成 | 同上（演示页） |
| `apk/www/index.html` | 由 `node apk/scripts/sync-web.js` 重新生成 | CI 110 行也会跑此脚本；本地同步三命令之一 |

**四产物同步三命令（顺序）**：
```
python scripts/make_trial.py
python scripts/make_preview.py
node apk/scripts/sync-web.js     # 同时把根 sw.js(v11) 同步到 apk/www/sw.js
```

### 2.4 明确不改的文件

`.github/workflows/release-apk.yml`（§1.2）、`apk/scripts/patch-android.js`、`apk/scripts/build-apk.js`、`apk/capacitor.config.json`、三份生成脚本、所有 `audio/`、图标、`manifest.webmanifest`、基线两份 mermaid —— 全部不动。

---

## 3. 数据结构与接口

### 3.1 导出信封（envelope）

```json
{
  "format": "math-adventure-backup",
  "version": 1,
  "exportedAt": "2026-11-26T09:22:11.000Z",
  "appVersion": "本地预览",
  "checksum": "a1b2c3d4",
  "data": {
    "profile": { "nickname": "小学霸", "parentPin": "1234", "...": "完整 profile，含 travel/opCorrect/prizes/dailyPrizes/shopPrices/reviewInPractice" },
    "records": [], "mistakes": [], "plans": [],
    "defaultPlanId": null, "lastCondition": null, "createdAt": 1760000000000
  }
}
```

| 字段 | 类型 | 必填 | 校验/生成 |
|---|---|---|---|
| `format` | string | ✅ | 固定 `math-adventure-backup`（R3） |
| `version` | number | ✅ | 初版 1，正整数且 ≤1（R4） |
| `exportedAt` | string | ✅ | ISO 8601 UTC，仅展示（确认弹窗）不参与校验 |
| `appVersion` | string | ✅ | `appVersionLabel()`（418 行） |
| `checksum` | string | P1 | `envelopeChecksum(data)`；缺失跳过校验（R9），存在则比对 |
| `data` | object | ✅ | 完整 S，`defaults()` 顶层字段一致（R6/R7） |

### 3.2 `normalizeState(o)` 抽取规格

```js
function normalizeState(o){
  // o: 已 JSON.parse 的原始对象（普通 object）
  // 返回: 完整 S 对象（与老 load() 在 rollDate() 前逐字段一致）
  var d=defaults(), s;
  s={profile:Object.assign({},d.profile,o.profile||{}),
     records:o.records||[],mistakes:o.mistakes||[],plans:o.plans||[],
     defaultPlanId:o.defaultPlanId||null,lastCondition:o.lastCondition||null,
     createdAt:o.createdAt||Date.now()};
  /* 以下迁移逐字复制 load() 1188-1253 行，把全局 S 改为局部 s：
     opCorrect 合并 / inventory / migrateTravel / prizes(baseStars,cost,id) /
     pendingRedeems / shopPrices 老存档×10 一次性标记 / cleanPrices /
     redeemNotified / dailyPrizes(id 收敛 dp_) / dailyPrizeGranted 去重 /
     streakShield / food 清洗 */
  return s;   // ← 不调用 rollDate()
}
function load(){
  try{
    var raw=localStorage.getItem(KEY);
    if(!raw){S=defaults();save();return}
    S=normalizeState(JSON.parse(raw));
    rollDate();                 // ← 保留在 load()，副作用不外泄到导入
  }catch(e){S=defaults();save()}
}
```

- `load()` 改造后行为与基线**完全等价**：`normalizeState` 产出 = 老 load 在 1253 行后的 `S`，随后同样的 `rollDate()`；异常同样回落 defaults。
- 数组脏元素过滤（Q6）：导入侧在 `sanitizeDeep` 阶段过滤 `records/mistakes/plans` 中的非对象元素并计数（提示"已跳过 N 条无效记录"）；`normalizeState` 本身对 `prizes`/`dailyPrizes` 已有 `.filter(obj)` 逻辑，两者叠加不冲突。

### 3.3 校验管线 `validateImport(text,ctx)` 接口

```js
// 返回 ImportResult
{
  ok:boolean,
  error:string|null,          // R1~R10 对应文案；成功为 null
  errorCode:string|null,      // 'R1'..'R10'
  candidate:object|null,      // ok 时为 normalizeState(data) 结果（未写盘）
  summary:{                   // P1-20 摘要
    nickname:string, planCount:number, mistakeCount:number, recordCount:number
  }|null,
  notices:{                   // Q6 净化/修复计数
    dangerousKeys:number, truncatedStrings:number, skippedElements:number,
    fixedFields:number, pinReset:boolean
  },
  meta:{                      // 确认弹窗展示
    fileName:string, exportedAt:string, sizeMB:number
  }
}
```

**校验顺序（实现序，文案按 PRD §4）**：

| 序 | 规则 | 判定 | 失败处理 |
|---|---|---|---|
| R5a | `ctx.fileSizeMB>10` 或 `text.length>10*1024*1024` | 读前/读后双拦截 | 中止，`errorCode:'R5'` |
| R1 | `JSON.parse(text)` 抛异常 | 非有效 JSON | 中止，R1 文案 |
| R2 | 结果非 object / 为数组 / 为 null | 顶层非对象 | 中止，R2 文案 |
| R3 | `format!=='math-adventure-backup'` | 非本应用备份 | 中止，R3 文案（P2-23 兼容模式首版不做，列待明确 Q-D4） |
| R4 | `version` 缺失/非正整数/`>1` | 版本不符 | 中止，缺失与过大两种文案 |
| R6 | 缺 `data` / `data` 非 plain object | 缺数据 | 中止，R6 文案 |
| R7 | `data.profile` 非对象；`records/mistakes/plans` 非数组 | 结构错误 | 中止，R7 文案（指出具体字段） |
| **R9** | `checksum` 存在时，`envelopeChecksum(envelope.data) !== checksum` | 内容损坏/被改 | 中止，R9 文案；**字段缺失则跳过**（对原始 data 校验，见 D5） |
| R8 | `sanitizeDeep(data,stats)` | 危险键/超长串/脏数字/脏元素 | 净化后继续，累加 notices；**始终执行**，含 parentPin 规则 |
| R10 | `normalizeState(cleanData)` 抛异常或产出为空 | 无法识别 | 中止，R10 文案 |
| — | 成功 | — | 返回 `{ok:true,candidate,summary,notices,meta}` |

- `parentPin`：非 `""` 且非 4 位数字 → 置 `""` 并 `notices.pinReset=true`（安全字段不中止，PRD §4 补充）。
- `defaultPlanId`/`lastCondition`/`createdAt` 类型不符 → 分别回退 `null`/`null`/`Date.now()`，`notices.fixedFields++`（不中止）。
- 所有错误文案为**固定字符串**，不拼接文件原始内容（D8）。

### 3.4 Native 导出与统一入口接口

```js
// 写沙箱 + 系统分享；插件缺失/异常返回 fallback
async function exportNative(jsonText,filename){
  var FS=nativePlugin('Filesystem'), SH=nativePlugin('Share');
  if(!FS||!SH||!FS.writeFile||!SH.share) return {ok:false,fallback:true};
  try{
    var r=await FS.writeFile({path:filename,data:jsonText,directory:'CACHE',encoding:'utf8',recursive:true});
    await SH.share({title:filename,text:'算术大冒险数据备份',files:[r.uri],dialogTitle:'保存备份文件'});
    return {ok:true,uri:r.uri};
  }catch(e){ return {ok:false,fallback:true}; }
}
function exportWeb(jsonText,filename){ /* Blob + <a download> */ }
async function exportBackup(){ /* buildEnvelope(S) → IS_NATIVE?exportNative:exportWeb → toast/降级 */ }
async function backupCurrent(){ /* best-effort，返回 {ok,filename} */ }
```

---

## 4. 程序调用流程（Mermaid 时序图）

> 完整图另存 `docs/data-io-sequence-diagram.mermaid`。

### 4.1 链路 A：家长 tab 点导出 → Web 下载 / Native 落盘+分享

```mermaid
sequenceDiagram
    actor P as 家长
    participant UI as 家长后台 data tab
    participant EB as exportBackup (index.html)
    participant EN as buildEnvelope/fnv1a32 (纯)
    participant W as exportWeb
    participant N as exportNative
    participant FS as Capacitor.Plugins.Filesystem
    participant SH as Capacitor.Plugins.Share
    P->>UI: 进入家长后台(PIN)→💾数据→点「下载备份文件」
    UI->>EB: exportBackup()
    EB->>EN: buildEnvelope(S)（含 parentPin + checksum）
    EN-->>EB: envelope 对象
    EB->>EB: JSON.stringify(envelope) → jsonText<br/>filename=backupFilename()
    alt IS_NATIVE 且插件可用
        EB->>N: exportNative(jsonText,filename)
        N->>FS: writeFile(path,directory:'CACHE',encoding:'utf8')
        FS-->>N: {uri}
        N->>SH: share({files:[uri],title,dialogTitle})
        SH-->>N: 系统分享面板已弹出
        N-->>EB: {ok:true,uri}
        EB-->>UI: toast「备份已保存到分享面板 ✅」
    else Native 插件缺失/异常
        N-->>EB: {ok:false,fallback:true}
        EB->>UI: showCopyFallback(jsonText,filename)
        UI-->>P: 只读全文 textarea + 复制按钮
    else Web (trial/preview/PWA)
        EB->>W: exportWeb(jsonText,filename)
        W->>W: Blob + createObjectURL + <a download> click
        W-->>EB: 已触发下载
        EB-->>UI: toast「备份已开始下载 ✅」
        UI-->>P: 浏览器下载 .json
    end
```

### 4.2 链路 B：覆盖导入 → 备份当前 → 二次确认 → 校验 → normalize → 写盘 → 回首页

```mermaid
sequenceDiagram
    actor P as 家长
    participant UI as data tab 导入卡
    participant H as handleImportFile
    participant V as validateImport (纯)
    participant B as backupCurrent
    participant C as confirmImport
    participant A as applyImport
    participant LS as localStorage
    P->>UI: 点「选择 JSON 文件」或粘贴文本
    UI->>H: handleImportFile(file) / runImport(text,name)
    H->>H: 读前查 file.size>10MB → 拒绝(R5)
    H->>H: FileReader.readAsText(UTF-8)
    H->>V: validateImport(text,{fileName,fileSizeMB})
    V->>V: R1解析→R2顶层→R3format→R4version→R6data→R7结构<br/>→R9 checksum(原始data)→R8 sanitizeDeep→R10 normalizeState
    alt 任一校验失败
        V-->>UI: {ok:false,errorCode,error}
        UI-->>P: 反馈区红字「❌ + 文案」，当前 S/LS 零改动
    else 校验通过
        V-->>H: {ok:true,candidate,summary,notices,meta}
        H->>B: backupCurrent()
        B->>B: buildEnvelope(当前 S) → Web下载/Native落盘分享(best-effort)
        B-->>H: {ok,filename}
        H->>C: confirmImport(result,sourceName,backupInfo)
        C-->>P: 确认modal(风险+文件名+exportedAt+摘要+备份状态<br/>+[取消][确认覆盖])
        alt 点「取消」
            P->>C: 取消
            C-->>UI: 关闭，不写盘
        else 点「确认覆盖」(Q4首版不叠PIN)
            P->>C: 确认覆盖
            C->>A: applyImport(candidate)
            A->>LS: setItem(KEY, JSON.stringify(candidate))
            A->>A: S=candidate → go('home')(刷新头部+首页)
            A-->>P: toast「导入成功，数据已恢复 ✅」
        end
    end
```

### 4.3 链路 C：校验失败 → 零破坏反馈

```mermaid
sequenceDiagram
    actor P as 家长
    participant UI as data tab 导入卡
    participant V as validateImport
    participant LS as localStorage
    participant App as 内存 S
    P->>UI: 导入损坏/恶意文件
    UI->>V: validateImport(text,ctx)
    V->>V: 命中 R1~R10 任一条
    V-->>UI: {ok:false,errorCode:'Rn',error:固定文案}
    Note over UI: 反馈区显示红字文案<br/>不回显文件原始内容(全 esc)
    Note over LS,App: 全程未调用 setItem / 未改 S / 未调 save
    UI-->>P: 「❌ + 文案」，可重新选择文件
    P->>App: 刷新页面
    App->>LS: load() 读到原始存档
    LS-->>App: 昵称/记录/存储内容与操作前完全一致（A14）
```

---

## 5. 待明确事项（不改 PRD，仅列歧义与建议）

| # | 事项 | 建议（实现层默认按此执行，待主理人/QA 确认） |
|---|---|---|
| Q-D1 | PRD §3.2 说 checksum 对"解析后 data 再序列化"算，§4 却把 R8 净化排在 R9 之前，二者矛盾（净化会改变 data 导致 checksum 必失败） | **R9 在 R8 之前、对原始 `data` 原样 re-stringify 校验**（§1.1-D5）；文案沿用 PRD。否则正常使用含被净化字段的备份会误报损坏 |
| Q-D2 | PRD 给的 FNV-1a 用 `*0x01000193`，JS 双精度在 `h` 接近 2³² 时丢精度 | 改用 `Math.imul(...)>>>0`（§1.1-D6）；仍输出 8 位小写 hex，与 PRD 语义一致 |
| Q-D3 | 插件验证是否允许打 release tag（会触发公开发布） | 首选用 `workflow_dispatch` 手动触发 CI 验证（不发 Release）；若必须打 tag，请主理人确认 tag 名与是否公开 |
| Q-D4 | P2-23「兼容裸 S 文件（无 format）」是否首版做 | 首版**不做**（保持 R3 严格），列 P2 后续；如需做，提示后按 version 1 走 `normalizeState` |
| Q-D5 | `Directory.Cache` 可能被系统清理 vs `Documents` 更持久 | 采用 `Cache`（Share 插件 FileProvider 必授权，分享即时完成，不依赖长期存活）；用户从系统面板保存到自己的目录即持久 |
| Q-D6 | Native 端 `<input type=file>` 读 `content://` 在部分 WebView 配置可能被拦 | 已按 PRD §7.1 认定可行；真机回归重点项，若失败则引导用户用"粘贴文本导入"（P1-22，Native 默认显示） |

---

# Part B：任务分解

## 6. 依赖包（Required Packages）

```
- @capacitor/filesystem@^6.0.0 : APK 内写应用沙箱（WriteFile → uri），与 core 主版本 6 对齐
- @capacitor/share@^6.0.0      : 把 uri 交系统分享面板（用户保存到文件）
```
- 写入 `apk/package.json` 的 `dependencies`；本机在 `apk/` 目录跑 `npm install` 更新 `apk/package-lock.json`（无需 SDK）。
- Web/PWA/trial/preview 不引入任何新包；插件全局对象不存在时自动走 Web 分支/复制兜底。

## 7. 任务列表（按依赖顺序，交工程师逐条执行）

> 共 5 个任务。T01 与 T02 操作文件互不重叠（配置 vs `index.html`），可并行开发；T03/T04 依赖 T02 的纯函数就绪；T05 依赖全部完成。

### T01 · 依赖与 SW 基础设施 〔P0〕
- **源文件**：`apk/package.json`、`apk/package-lock.json`、`sw.js`、`apk/www/sw.js`
- **依赖**：无
- **改动**：① `package.json` dependencies 加 `@capacitor/filesystem ^6.0.0`、`@capacitor/share ^6.0.0`；② `apk/` 下 `npm install` 更新 lock（确认无 peer 冲突、版本锁到 6.x）；③ 根 `sw.js` 第 2 行 v10→v11。
- **验收**：`npm ls @capacitor/filesystem @capacitor/share` 显示 6.x 且无 invalid；`sw.js` 与 `apk/www/sw.js`（同步后）均为 `math-adventure-v11`；**未改** workflow / patch-android / Gradle 段。

### T02 · 纯函数层与 `load()` 迁移抽取 〔P0〕
- **源文件**：`index.html`（工具区 + `load()` 1179-1256）
- **依赖**：可与 T01 并行；T03/T04 依赖本任务
- **改动**：新增 `normalizeState/fnv1a32/envelopeChecksum/backupFilename/buildEnvelope/sanitizeDeep/validateImport` + `window.__dataIO`；按 §3.2 改 `load()`。
- **验收**：① `normalizeState` 产出与老 `load()` 在 `rollDate()` 前逐字段一致——用老存档样本（缺 `shopPricesScaled`/`baseStars`）经 jsdom 对比（A5）；② R1~R10 每条命中返回正确 `errorCode` 且 `ok:false`（A6~A13）；③ checksum 缺失可导入、篡改 data 保留 checksum 被 R9 拒（A12）；④ FNV-1a 向量与 Node `crypto`/独立实现交叉一致；⑤ D4 两个禁改锚点字符串原样；⑥ 校验全程不写 `localStorage`（A14）。

### T03 · 导出双路径（Web Blob / Native 插件 + 降级） 〔P0〕
- **源文件**：`index.html`（新增 `nativePlugin/exportWeb/exportNative/showCopyFallback/exportBackup/backupCurrent`）
- **依赖**：T02（用 `buildEnvelope`/`backupFilename`）
- **改动**：按 §3.4 实现；`exportNative` 用 `directory:'CACHE'`、`encoding:'utf8'`，uri 交 `Share.share({files:[uri]})`；插件缺失/异常返回 fallback 并弹复制文本 modal。
- **验收**：① Web 点导出下载文件名匹配 `^math-adventure-backup-\d{8}-\d{4}\.json$`（A1/A2）；② 信封含全部字段、`data` 含完整 S 含 `parentPin`（Q2/A1）；③ mock 插件时 `writeFile`+`share` 调用参数正确（D7）；④ 插件缺失时弹只读全文 modal，不出现"点了没反应"（A19）；⑤ `backupCurrent` 失败不影响流程、返回可被确认弹窗读取。

### T04 · 家长后台 data tab 与覆盖导入 UI 〔P0〕
- **源文件**：`index.html`（`PARENT_TABS` 4215、`parentBody` 4412、`bindParentBody` 4565，新增 `dataTabHtml/bindDataTab/handleImportFile/runImport/confirmImport/applyImport`）
- **依赖**：T02、T03
- **改动**：加 tab（PIN 门禁沿用）、三卡 UI、文件选择/粘贴入口、确认 modal（风险+文件名+exportedAt+摘要+备份状态）、`applyImport` 写盘回首页。所有文件来源字符串 `esc()`，toast 只传固定文案。
- **验收**：① 未输 PIN 看不到/进不去 tab（A17）；② 校验通过后弹确认，取消不写盘、确认才写（A15）；③ 确认前有一次备份动作，失败时确认框显示 ⚠️（A16）；④ 成功 toast + 回首页 + 头部刷新、无旧引用（A18/Q3）；⑤ 覆盖后全部字段变为文件值、无合并残留（A3）、往返一致（A4）；⑥ 反馈区文案不回显原始内容、无 innerHTML 注入（D8）。

### T05 · 四产物同步、回归与 CI 插件验证 〔P0〕
- **源文件**：`index.html`、`trial.html`、`map-preview.html`、`apk/www/index.html`、`apk/www/sw.js`（产物）；CI 触发（不改 workflow 文件）
- **依赖**：T01~T04 全部完成
- **改动**：依次跑 `make_trial.py`、`make_preview.py`、`sync-web.js`；触发 CI `workflow_dispatch`（见 Q-D3）。
- **验收**：① A1~A20 全表通过，重点 A14 零破坏、A20 四产物均含「💾 数据」与实现、SW v11；② CI 日志 `cap add`/`cap sync` 出现两插件、`assembleRelease` 成功；③ Gradle 镜像修复段原样、无构建失败；④ 老存档回归与试用页/演示页功能正常。

## 8. 共享知识 / 跨文件约定

- **信封**：`format='math-adventure-backup'`、`version=1`、`data`=完整 S（含 `parentPin`），不加密、不压缩、不裁剪字段。
- **checksum**：`fnv1a32` 用 `Math.imul(h^c,0x01000193)>>>0`，输出 8 位小写 hex；导出/导入共用 `envelopeChecksum(data)`；导入对**原始 data（净化前）**校验；字段缺失跳过。
- **校验顺序**：R5a→R1→R2→R3→R4→R6→R7→**R9**→R8→R10；先校验后写盘，校验期零 `localStorage` 访问。
- **净化**：危险键 `__proto__/constructor/prototype` 剔除，字符串 >2000 截断，数字脏值清洗，`parentPin` 非法重置为 `""`；均不中止、计数进 `notices`。
- **文件名**：`math-adventure-backup-YYYYMMDD-HHmm.json`（本地时间，`pad()`）；同一分钟允许同名。
- **分支判定**：`IS_NATIVE`（2647 行，`window.Capacitor.isNativePlatform()`）；插件取用一律经 `nativePlugin(name)` 安全包装，缺失返回 null。
- **Native 写盘**：`directory:'CACHE'`、`encoding:'utf8'`、`recursive:true`；`Share.share` 的 `files` 用 writeFile 返回的 `uri`；不写外部公共目录、不申请存储权限。
- **PIN 保护**：tab 位于家长后台内，`enterParent()` 已强制 4 位 PIN；导出只读沿用门禁；Q4 首版覆盖时不叠 PIN 复验。
- **错误文案**：固定字符串，不回显文件原始内容；`toast()` 走 `innerHTML`，**只传固定文案**；文件名/昵称/摘要一律 `esc()` 后进 DOM。
- **禁改锚点**：`var KEY = "math_adventure_v1";` 与启动行 `load();applySkin();...` 字符串（生成脚本精确匹配）。
- **SW**：两份均 v11；`sync-web.js` 从根同步到 `apk/www/sw.js`。
- **CI**：workflow 四步（npm install / cap add / patch / cap sync）不改；只改 package.json + lock；Gradle 镜像修复段（commit `9c5fe1e`）不动。

## 9. 任务依赖图

```mermaid
graph TD
    T01[T01 依赖与SW基础设施<br/>package.json/lock/sw.js] --> T03
    T01 --> T05
    T02[T02 纯函数层 + load抽取<br/>index.html] --> T03[T03 导出双路径]
    T02 --> T04[T04 data tab + 覆盖导入UI]
    T01 -.可并行.-> T02
    T03 --> T05[T05 四产物同步 + 回归 + CI插件验证]
    T04 --> T05
```

## 10. 风险与回归面

### 10.1 绝不触碰的既有链路（改了即回归失败）

播放/计分（`calcPoints`/`grantPoints`/`finishSession`）、语音（`speak*`/语音素材）、世界旅行/成就/每日目标、普通出题（`genQuestions`/`genOne`/`genChain`）、已有方案与自定义出题（`normalizeCond`/`cloneCond`/`genCustomQuestions`/`addMistake`）、错题复习开关（`reviewInPractice`/`pickReviewMistakes`）、奖品定价与迁移（`prizeBase`/`prizeCost`/`shopPrices` 老存档×10）、`load()` 启动与异常回落行为、`rollDate()`。本功能对这些**只读或复用，不修改**。

### 10.2 最高风险点

| 风险 | 影响 | 缓解 |
|---|---|---|
| `normalizeState` 抽取改变 `load()` 行为 | 全部老存档、试用页、演示页数据错乱 | 逐字复制 1188-1253 行迁移逻辑；A5 用老存档样本做 jsdom 逐字段对比；保留 `rollDate` 在 load |
| 生成脚本精确锚点被改 | 四产物生成脚本 `assert` 失败、发版卡住 | D4 禁改锚点；T02/T05 双重校验字符串原样 |
| checksum 顺序/算法错 | 合法备份误报损坏（R9） | Q-D1 顺序、Q-D2 `Math.imul`；A12 覆盖篡改/缺失两分支 |
| CI 插件原生同步失败 | APK 构建失败 | §1.2 不改 workflow；T05 CI 触发验证；失败按 §1.2 回退到复制文本分支 |
| `toast`/modal 注入 | DOM XSS（ malicious 备份） | 固定文案 + `esc()`；A11/A14 覆盖 |
| Native 文件选择 `content://` 受限 | APK 内无法读导入文件 | P1-22 粘贴兜底（Native 默认显示）；真机回归 Q-D6 |

### 10.3 回归验证方法

1. **纯函数单测（QA/jsdom）**：`window.__dataIO` 直接调；R1~R10、FNV-1a 向量、normalizeState 老存档对比、sanitize 计数。
2. **四产物核对**：三命令后 grep 四文件均含「💾 数据」与 `validateImport`，两份 sw.js 为 v11。
3. **端到端（Web）**：A1~A18 在浏览器/PWA 走通；A14 每步后刷新页面比对昵称/记录/存储。
4. **端到端（Native/CI）**：T05 CI 触发 + 真机装 APK 验证导出落盘/分享、导入文件选择/粘贴兜底、PIN 门禁（Q-D6 重点）。
5. **既有链路抽查**：播放一局、计分、星星、世界旅行点亮、自定义出题、错题复习开关、奖品兑换各走一遍，确认零回归。

### 10.4 P1/P2 首版取舍（对齐主理人拍板）

- 首版实现：P0 全部 + P1-18(checksum) + P1-20(摘要) + P1-21(复制兜底，Native 降级必需) + P1-22(粘贴兜底，Native 默认显示)。
- 首版不做：P1-19(PIN 复验，Q4 列 P1)、P2-23(裸 S 兼容，Q-D4)、P2-24(差异预览)、P2-25(拖拽上传)——可后续增量，不影响首版闭环。
