# 算术大冒险 · 数据导入导出（增量 PRD）

> **增量文档**：仅描述相对基线的变更部分，不重写整份 PRD。
> 基线：正式版本 v1.5.3 / HEAD `b62c2f9` / Service Worker `math-adventure-v10`（sw v10）。
> 唯一手改源 `index.html`（原生 JS 单页，零依赖，无构建）；四份产物由它生成，改动后必须同步。

| 项 | 内容 |
|---|---|
| 文档名 | 数据导入导出增量 PRD |
| 文档版本 | v1.0（增量，待主理人确认） |
| 产品经理 | 许清楚（Xu） |
| Language | 简体中文 |
| Programming Language | 沿用现状：原生 HTML + 内联 JS；**不引入框架、不引入第三方依赖** |
| Project Name | `math_adventure_data_io` |
| 原始需求复述 | 「做一个数据导入导出功能。」 |

---

## 0. 三项已拍板前提（不可推翻）

1. **导入策略：完全覆盖**。导入文件整体替换当前全部数据；不做合并（不按 id 合并错题、不合并奖品设置等）。导入前自动下载一份当前数据备份，并二次确认。
2. **入口：家长后台新增「💾 数据」tab**，与出题 / 统计 / 奖品等并列。位于家长后台内，受现有 4 位 PIN（`profile.parentPin`）门禁保护，防孩子误操作。
3. **格式：JSON 文件下载 / 文件选择器读取**。导出自动下载 `.json` 文件；导入从文件选择器读取；不做剪贴板粘贴作为主方案（仅作为 WebView 受限时的降级方案，见 §7）。

### 0.1 非目标（明确不做）

- 不做云同步 / 账号体系 / 跨设备自动同步；数据仍仅存本机 `localStorage`。
- 不做合并导入（**覆盖是唯一语义**），不做选择性导入（如只导错题）。
- 不做自动备份定时任务；备份只在「导入覆盖前」触发一次。
- 不改数据模型本身（不新增业务字段到 `S`），不改计分 / 星星 / 语音 / 出题口径。
- 不引入 Capacitor 插件或任何第三方依赖（除非主理人另行批准，见 §7-Q1）。
- 不做多语言、不做导入文件加密、不做「忽略校验强制导入」。

---

## 1. 产品目标与用户故事

**产品目标（正交三条）**

| # | 目标 | 可度量 |
|---|---|---|
| G1 | 家长能把全部学习数据与设置完整搬到另一台设备 | 一台设备导出 → 另一台全新安装导入 → 昵称 / 出题方案 / 错题 / 星星奖品设置逐字段一致 |
| G2 | 家长能在覆盖前拿到当前数据备份，且误操作不会瞬间毁掉数据 | 每次成功导入前必有一次备份动作 + 一次显式二次确认；导入失败时当前数据零改动 |
| G3 | 恶意 / 损坏文件无法进入本地存储、无法破坏 App | 各类非法文件（解析失败 / 结构错误 / 超大 / 版本不符）全部在写盘前被拒绝并给出可读文案 |

**用户故事**

| # | 视角 | 故事 |
|---|---|---|
| U1 | 家长 | 作为家长，我想把旧手机上的学习进度导成一个文件，在新手机上导入，这样孩子换设备后星星、错题和出题方案都还在 |
| U2 | 家长 | 作为家长，我想在导入前自动留一份当前数据的备份，这样万一导入了错文件还能再导回来 |
| U3 | 家长 | 作为家长，我想在导入前看到清楚的「会清空现有数据」警告并再次确认，避免孩子误点导致进度丢失 |
| U4 | 家长 | 作为家长，我想在导入了损坏或别人的文件时被明确告知原因，而不是让 App 卡住或数据变乱 |
| U5 | 家长 | 作为家长，我希望这个功能藏在家长 PIN 后面，孩子平时玩的时候碰不到 |

---

## 2. 需求池（P0 必做 / P1 应做 / P2 可做）

### P0（Must have）

| # | 需求 | 要点 |
|---|---|---|
| P0-1 | 新增「💾 数据」tab | `PARENT_TABS` 末尾追加 `["data","💾 数据"]`；位于家长后台内，沿用 `enterParent()` 的 PIN 门禁；非家长不可见、不可达 |
| P0-2 | tab 分发与绑定 | `parentBody()` 增加 `data` 分支；`bindParentBody()` 增加 `data` 分支；切 tab 复用现有 `#pBody` 重绘 + 重绑定机制 |
| P0-3 | 导出完整状态 | 序列化**完整 `S`**（`profile / records / mistakes / plans / defaultPlanId / lastCondition / createdAt`），包一层元数据信封（§3）；不裁剪字段，保证 round-trip |
| P0-4 | 导出文件名 | `math-adventure-backup-YYYYMMDD-HHmm.json`（本地时间，两位月日时分），`Blob` + `URL.createObjectURL` + `<a download>`（Web 主方案，见 §7） |
| P0-5 | 导入入口 | `<input type="file" accept=".json,application/json">` 文件选择器；读取用 `FileReader.readAsText`（UTF-8） |
| P0-6 | 文件大小上限 | 读文件前查 `file.size > 10MB` 直接拒绝；读入后再查字符串长度，双保险（§4-R5） |
| P0-7 | JSON 安全解析 | 仅用 `JSON.parse`，禁止 `eval` / `Function`；解析失败给可读文案（§4-R1） |
| P0-8 | 信封顶层校验 | 顶层必须是非数组 plain object；`format`、`version` 必检（§4-R2/R3/R4） |
| P0-9 | 关键字段结构校验 | `profile` 必须是 plain object；`records` / `mistakes` / `plans` 必须是数组（§4-R6/R7） |
| P0-10 | 字段净化 | 剔除 `__proto__`/`constructor`/`prototype` 等危险键；字符串字段长度上限；数字字段交迁移逻辑清洗（§4-R8） |
| P0-11 | 复用现有迁移逻辑 | 从 `load()` 抽出纯函数 `normalizeState(o)`（不写盘），导入时用它生成候选状态，保证老存档 / 自定义方案（`cond.type="custom"` / `expressions`）/ 错题开关（`reviewInPractice`）往返一致 |
| P0-12 | 失败零破坏 | 全流程在内存中校验 + 构造候选对象；**只有全部校验通过才写 `localStorage`**；任何失败路径都不触碰当前 `S` 与存储 |
| P0-13 | 覆盖前自动备份 | 覆盖前先用当前 `S` 走一次导出（同 P0-3/P0-4），best effort；Web 环境失败须在确认弹窗中显式提示「备份未成功，请谨慎」（§5.2） |
| P0-14 | 二次确认 | 独立 modal，明确告知「将清空并替换现有全部数据、不可撤销」，显示文件名与文件内导出时间，必须显式点「确认覆盖」（§5.3） |
| P0-15 | 覆盖与刷新 | 确认后写 `localStorage.setItem(KEY, ...)` → 重置内存 `S` → 重绘当前视图与头部 → `toast("导入成功，数据已恢复 ✅")` |
| P0-16 | UI 三卡 | 导出卡（说明 + 导出按钮）、导入卡（说明 + 选择文件 + 校验反馈区）、风险提示卡（§6） |
| P0-17 | 同步四产物 | 手改 `index.html` 后依次跑 `python scripts/make_trial.py`、`python scripts/make_preview.py`、`node apk/scripts/sync-web.js`，产物 `trial.html` / `map-preview.html` / `apk/www/index.html` 保持一致 |

### P1（Should have）

| # | 需求 | 要点 |
|---|---|---|
| P1-18 | `checksum` 生成与校验 | 导出时对 `data` 序列化串算简单哈希（如 FNV-1a 32 位 hex）；导入时若字段存在则比对，不符判为文件损坏（§3.2 / §4-R9） |
| P1-19 | 导入确认时 PIN 复验 | 点「确认覆盖」后再走一次 `pinModal`，防止已解锁设备上被孩子误触（见 §5.5 / Q4） |
| P1-20 | 确认弹窗数据摘要 | 显示文件内的昵称 / 出题方案数 / 错题数 / 练习记录数，帮助家长确认选对了文件 |
| P1-21 | 导出「复制当前数据」按钮 | 导出卡提供文本复制兜底入口（Web 也有用，Native 为必需，见 §7） |
| P1-22 | 导入粘贴兜底入口 | 导入卡提供「粘贴文本导入」，与文件选择器共用同一校验管线（仅降级时显示，见 §7） |

### P2（Nice to have）

| # | 需求 | 要点 |
|---|---|---|
| P2-23 | 兼容裸 `S` 文件 | 若文件顶层无 `format` 但像 `S`（含 `profile` + `records`），提示「这可能是旧格式备份，是否按兼容模式导入？」后按 version 1 处理 |
| P2-24 | 差异预览 | 校验通过后对比当前与文件内的条目数，提示「将新增 X / 移除 Y 条记录」 |
| P2-25 | 拖拽上传 | Web 端支持把 `.json` 拖入导入卡（Native 不显示） |

**需求条数合计：25 条（P0 17 / P1 5 / P2 3）。**

---

## 3. 数据与文件格式

### 3.1 顶层结构（信封 envelope）

导出**完整 `S`**，外包一层信封。理由：全部数据本就集中在单个 key（`KEY = "math_adventure_v1"`），整包导出可复用 `load()` 的迁移逻辑，天然兼容自定义方案与错题开关等新字段，无需逐个字段重写序列化。

```json
{
  "format": "math-adventure-backup",
  "version": 1,
  "exportedAt": "2026-11-26T09:22:11.000Z",
  "appVersion": "1.5.3",
  "checksum": "a1b2c3d4",
  "data": {
    "profile": { "...": "完整 profile，含 parentPin / travel / reviewInPractice / 奖品等" },
    "records": [],
    "mistakes": [],
    "plans": [],
    "defaultPlanId": null,
    "lastCondition": null,
    "createdAt": 1760000000000
  }
}
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `format` | string | ✅ | 固定 `math-adventure-backup`，用于识别文件归属 |
| `version` | number | ✅ | **备份格式版本**，初版 `1`；与 App 版本解耦 |
| `exportedAt` | string | ✅ | ISO 8601 UTC 时间，仅展示与人工核对，不参与校验 |
| `appVersion` | string | ✅ | 取 `appVersionLabel()`；源码占位符构建时注入，本地预览显示「本地预览」 |
| `checksum` | string | P1 | `data` 序列化串的 FNV-1a 32 位 hex；**仅完整性校验，非安全签名** |
| `data` | object | ✅ | 完整 `S`，字段与 §3.3 一致 |

> **不加密、不压缩**：家长可直接查看；文件小（通常几十 KB），无需 gzip。

### 3.2 checksum 算法（P1）

对 `JSON.stringify(data)` 的 UTF-16 码元逐个计算 FNV-1a 32 位，输出 8 位小写 hex：
`h = 0x811c9dc5; for each code unit c: h = ((h ^ c) * 0x01000193) >>> 0`。
导入时重新对**解析后的 `data` 再序列化**计算；若 `checksum` 字段存在且不符 → 判为损坏（R9）。**字段缺失则跳过校验**（兼容手工删改 / 未来扩展），不要硬失败。

### 3.3 `data` 字段（= 当前 `S`）

必须与 `defaults()`（index.html ~1156 行）顶层一致：`profile`（对象）、`records`（数组）、`mistakes`（数组）、`plans`（数组）、`defaultPlanId`（string|null）、`lastCondition`（object|null）、`createdAt`（number）。`profile` 内含 `travel`、`opCorrect`、`prizes`、`dailyPrizes`、`shopPrices`、`reviewInPractice`、`parentPin` 等既有字段，**一律原样导出**。

**必须往返一致的重点字段**（验收 §8）：`plans[].type==="custom"` 与 `plans[].expressions`、`profile.reviewInPractice`、`profile.travel.visited/currentCity`、`profile.parentPin`、`profile.points/stars` 系列、`createdAt`。

### 3.4 文件名

`math-adventure-backup-YYYYMMDD-HHmm.json`
例：`math-adventure-backup-20261126-0922.json`。同一分钟内重复导出允许覆盖同名文件（浏览器自行处理）。

---

## 4. 导入校验规则（重点 · 防恶意 / 损坏文件）

**总原则：先校验全部、后写盘。** 下列每条失败都 `return` 并在导入卡反馈区显示对应文案；当前 `S` 与 `localStorage` 全程未被写入。校验顺序即表格顺序（R1 → R10），遇到第一条失败即停止。

| # | 触发条件 | 用户可见文案 | 处理 |
|---|---|---|---|
| R1 | `JSON.parse` 抛异常 | `文件不是有效的 JSON，无法读取（可能损坏或不是备份文件）` | 中止，不写盘 |
| R2 | 解析结果非对象 / 为数组 / 为 `null` | `备份文件格式不正确：顶层应为一个对象` | 中止 |
| R3 | `format !== "math-adventure-backup"` | `这不是「算术大冒险」的备份文件` | 中止（P2-23 兼容模式除外） |
| R4 | `version` 缺失或非正整数 / `> 1` | 缺失：`备份文件缺少版本号，无法确认兼容性`；过大：`备份文件版本（N）高于当前应用支持的版本（1），请升级应用后再导入` | 中止 |
| R5 | `file.size > 10MB` 或读入字符串 > 10MB | `文件过大（X MB），备份文件不能超过 10 MB` | 读前 / 读后双拦截，中止 |
| R6 | 缺 `data` 或 `data` 非 plain object | `备份文件缺少数据内容（data），无法导入` | 中止 |
| R7 | `data.profile` 非 plain object；`data.records` / `mistakes` / `plans` 非数组 | `备份文件数据结构错误：缺少 profile / records / mistakes / plans 或类型不对` | 中止；文案可指出具体字段名 |
| R8 | 出现 `__proto__` / `constructor` / `prototype` 键；单字符串 > 2000 字符；数字字段为 `NaN`/`Infinity` | 危险键：`已移除文件中的不安全字段，其余内容可正常导入`；超长：`已截断过长文本` | **净化后继续**（不中止），净化计数写入确认弹窗摘要；数字脏值交 `normalizeState` 清洗 |
| R9 | `checksum` 存在但不匹配（P1） | `文件校验失败：内容可能已损坏或被修改` | 中止 |
| R10 | `normalizeState(data)` 抛异常或产出 `S` 为空 | `备份文件内容无法被识别，导入已取消` | 中止 |

**补充规则**

- **`parentPin`**：必须是 `""` 或 4 位数字字符串；否则净化为 `""` 并提示「家长密码格式异常，已重置，请重新设置」。这是安全字段，不因它中止导入。
- **`defaultPlanId` / `lastCondition` / `createdAt`**：类型不符时分别回退为 `null` / `null` / `Date.now()`，提示「已修复 N 处异常字段」；不中止。
- **数组元素脏数据**：`records/mistakes/plans` 中非对象元素由 `normalizeState` 过滤；提示「已跳过 N 条无效记录」，不中止。
- **渲染安全**：导入的任何字符串在 UI 展示时必须走现有 `esc()`；错误文案**不得回显文件原始内容**；禁止把导入字符串直接塞进 `innerHTML` / `toast()` 的可变位置。
- **禁止 `eval` / `Function` / `with`**；只使用 `JSON.parse`。

---

## 5. 覆盖流程与安全

### 5.1 完整时序

```
[家长 PIN 门禁已进入后台] → 「💾 数据」tab → 点「选择文件」
  → 文件选择器 → FileReader 读取 → R1~R10 校验（全程内存）
  → 通过后【自动备份当前数据（导出下载，best effort）】
  → 二次确认 modal（显示文件名 / exportedAt / 摘要 / 备份状态 / 风险）
  → （P1）PIN 复验
  → 写 localStorage → 重置 S → 刷新 → toast「导入成功，数据已恢复 ✅」
```
任意一步失败 / 取消 → 停在导入卡反馈区，**当前数据不变**。

### 5.2 自动备份时机与失败处理

- 在**全部校验通过之后、二次确认之前**触发一次导出（用当前 `S`，文件名同 §3.4）。
- Web 环境：直接触发 `.json` 下载。
- WebView 环境：按 §7 走兜底——仍尝试触发下载，同时准备「复制当前数据」入口。
- **必须把备份结果传给确认弹窗**：成功显示「✅ 已自动下载当前数据备份：`文件名`」；失败 / 不确定显示「⚠️ 未能自动下载备份，建议先取消并手动导出当前数据」。**绝不静默跳过备份**。

### 5.3 二次确认文案（P0-14）

> **⚠️ 即将覆盖全部数据**
> 导入将**清空并替换**当前设备上的全部数据：
> · 孩子昵称、星星 / 积分 / 奖品设置
> · 全部出题方案（含自定义算式）
> · 错题本与练习记录、世界旅行进度
> · 家长密码等设置
> **此操作不可撤销。** 请确认已备份当前数据。
>
> 文件：`math-adventure-backup-20261126-0922.json`
> 文件内导出时间：2026-11-26 09:22
> （P1 摘要）昵称：小学霸 · 出题方案 3 套 · 错题 12 条 · 练习记录 8 条
> 备份状态：✅ 已自动下载 / ⚠️ 未能自动下载
>
> `[取消]` `[确认覆盖]`

按钮默认焦点 / 更醒目位置给「取消」；「确认覆盖」需显式点击，不做倒计时自动确认。

### 5.4 导入成功后

`localStorage.setItem(KEY, JSON.stringify(candidate))` → `S = candidate` → 视需要 `save()` → 重绘当前视图（建议回首页并刷新头部，避免家长后台残留旧数据引用）→ `toast("导入成功，数据已恢复 ✅")`。

### 5.5 PIN 保护范围

- **tab 本身**：位于家长后台内，`enterParent()` 已强制 4 位 PIN，孩子无法进入。
- **导出**：沿用后台门禁即可（只读、不破坏数据）。
- **导入覆盖**：除后台门禁外，P1-19 在「确认覆盖」后再验一次 PIN；若主理人认为摩擦过大，可只保留 P0 的显式二次确认（见 Q4）。
- 导入 / 导出按钮**不得**出现在儿童可见页面；`profile.parentPin` 随备份一起导出（见 Q2）。

---

## 6. UI 设计（文字描述）

家长后台顶部 tabbar 末尾新增第 8 项 `💾 数据`（7 项 → 8 项；tabbar 已支持横向，无需改布局）。点击进入后 `#pBody` 自上而下三张卡：

1. **📤 导出数据卡**
   - 标题：`📤 导出数据`
   - 说明：「把当前设备的全部学习数据（出题方案、错题、星星奖品、设置等）下载为一个 JSON 文件。建议定期导出并妥善保存。」
   - 主按钮：`下载备份文件`（绿色 primary），点击后 toast「备份已开始下载 ✅」；下载失败按 §7 兜底。
   - 副按钮（P1-21）：`复制当前数据`（ghost），弹出只读 `<textarea>` + 「全选复制」。

2. **📥 导入数据卡**
   - 标题：`📥 导入数据`
   - 说明：「从备份文件恢复数据。导入会**覆盖**当前全部数据，不可撤销。请先导出当前数据作为备份。」
   - 主按钮：`选择 JSON 文件`（触发隐藏的 `<input type=file>`）。
   - 文件选中后：显示文件名 + 大小，下方「校验反馈区」用红/绿文案实时反馈 R1~R10 结果（绿：✅ 校验通过，可以导入；红：❌ + 文案）。
   - 降级入口（P1-22，Native 或检测不支持时显示）：`粘贴文本导入`，展开 `<textarea>` + 「校验并导入」。

3. **⚠️ 风险提示卡**（置底，醒目边框）
   - 「🔒 本功能受家长密码保护。导入会清空现有数据，请勿在孩子使用时操作。文件仅保存在本机，应用不联网、不上传。」

交互细节：沿用现有 `card` / `sec-title` / `btn` / `tiny muted` 样式类与 `modal()` / `toast()`；切 tab 走 `bindParentTabs()` 现有重绘 + 回顶部，无需新增机制。

---

## 7. WebView 可行性结论与降级方案（关键）

### 7.1 调研结论

| 能力 | 浏览器 / PWA（trial.html、map-preview.html、localhost） | APK 内 Capacitor 6 WebView（当前工程） |
|---|---|---|
| `Blob` + `URL.createObjectURL` + `<a download>` 下载 | ✅ 正常，自动下载 `.json` | ❌ **不可靠**：Capacitor WebView 默认未设置 `DownloadListener`；系统 `DownloadManager` 只接受 HTTP/HTTPS URI，`blob:` URI 会被拒绝（报 `Can only download HTTP/HTTPS URIs`），多数情况是点击后**静默无反应**。`showSaveFilePicker()` 在 Android WebView 无实现。 |
| `<input type="file">` 选择本地文件 | ✅ 正常 | ✅ **基本可行**：Capacitor Android WebView 实现了 `WebChromeClient.onShowFileChooser`，可拉起系统文件选择器；`FileReader.readAsText` 读取返回的 `content://` URI 通常可用。仍建议真机回归（部分 WebView 配置 / 权限可能拦截）。 |
| 剪贴板复制（`navigator.clipboard.writeText`） | ✅（安全上下文） | ✅ Capacitor 以 `https://localhost` 加载，属安全上下文，Clipboard API 可用；备底 `document.execCommand("copy")` |

**根因**：本工程 `apk/package.json` 仅含 `@capacitor/core` / `@capacitor/android` / `@capacitor/app`，**无 `@capacitor/filesystem`、无 `@capacitor/share`**；无原生 `DownloadListener`。纯 Web 能力无法把字节写入设备下载目录。

### 7.2 主方案（严格遵守三项拍板）

- **导出**：Web 环境用 `Blob` + `<a download="math-adventure-backup-YYYYMMDD-HHmm.json">` 自动下载（P0-3/P0-4）。
- **导入**：统一用 `<input type="file" accept=".json,application/json">` 读取（P0-5）。
- 不做合并、不做云同步、主入口不做粘贴。

### 7.3 降级方案（仅当主方案在 WebView 受限时启用）

- **导出降级（Native 必配）**：点「下载备份文件」同时做两件事——① 仍尝试 `<a download>`；② 弹出 modal 展示**完整 JSON 全文的可只读 `<textarea>`（自动全选）+「复制到剪贴板」按钮**，文案：「若未收到下载文件，请复制下方内容，粘贴到备忘录 / 文件中保存，文件名建议 `math-adventure-backup-…json`」。**绝不允许出现「点了导出但什么都没发生」**。
- **导入降级（检测失败 / 用户选择时显示）**：导入卡显示「粘贴文本导入」`<textarea>`，用户粘贴 JSON 文本后走**与文件选择器完全相同的 R1~R10 校验管线**（对字符串走解析分支，跳过 `file.size` 检查但保留长度检查）。
- **能力检测**：用现有 `IS_NATIVE`（index.html ~2647 行）区分环境：Native 默认展示兜底入口；Web 默认隐藏、仅在下载/读取异常时显示。
- **不引入依赖前提下的结论**：**导入（文件选择）在 APK 内可行；导出（自动落盘 .json）在 APK 内不可行，必须走「复制文本」兜底**。若主理人批准引入 `@capacitor/filesystem` + `@capacitor/share`（写入应用沙箱后系统分享/保存到文件），可升级为真正的文件下载，但需原生重建，超出本增量范围（Q1）。

---

## 8. 验收 Checklist（可测）

| # | 用例 | 通过标准 |
|---|---|---|
| A1 | Web 导出 | 点导出 → 浏览器下载 `math-adventure-backup-YYYYMMDD-HHmm.json`；内容含 `format/version/exportedAt/appVersion/data` 且 `data` 含完整 `S` |
| A2 | 文件名格式 | 文件名严格匹配正则 `^math-adventure-backup-\d{8}-\d{4}\.json$` |
| A3 | 导入成功覆盖 | 修改昵称/星星/方案后导入另一份合法文件 → 全部字段变为文件内值，无旧数据残留（无合并） |
| A4 | 往返一致 | 导出 → 全新状态导入 → 自定义方案（`type=custom` + `expressions`）、`reviewInPractice`、`travel`、`parentPin`、`createdAt` 逐字段一致 |
| A5 | 老存档兼容 | 手动构造缺 `shopPricesScaled`/`baseStars` 的老式 `profile` 文件导入 → 经 `normalizeState` 迁移后字段齐全，App 正常 |
| A6 | R1 解析失败 | 导入 `{bad` → 显示 R1 文案，数据不变 |
| A7 | R2 顶层非对象 | 导入 `[]` / `"x"` / `null` → 显示 R2 文案，数据不变 |
| A8 | R3/R4 格式与版本 | 改 `format` 或设 `version:2` / 删 `version` → 对应文案，数据不变 |
| A9 | R5 超大文件 | 构造 >10MB 文件 → 读前拒绝，数据不变，App 不卡死 |
| A10 | R6/R7 字段结构 | 删 `data` / 把 `records` 改成对象 → 对应文案，数据不变 |
| A11 | R8 脏字段净化 | 注入 `__proto__` / 2000+ 字符昵称 → 导入成功且危险键被剔除、文本截断，提示计数 |
| A12 | R9 checksum（P1） | 篡改 `data` 但保留 `checksum` → 显示 R9 文案；删掉 `checksum` → 正常导入 |
| A13 | R10 迁移异常 | 构造 `data` 使 `normalizeState` 抛错 → 显示 R10 文案，数据不变 |
| A14 | 失败零破坏 | A6~A13 每一步后刷新页面 → 昵称/记录/存储内容均与操作前完全一致 |
| A15 | 二次确认 | 校验通过后弹确认；点「取消」→ 不写入；点「确认覆盖」→ 才写入 |
| A16 | 备份触发 | 每次进入确认弹窗前有一次导出动作；失败时确认弹窗显示 ⚠️ 提示 |
| A17 | PIN 保护 | 未输 PIN 无法进入家长后台 / 看不到「💾 数据」tab；错误 PIN 被拒（P1-19：覆盖时复验） |
| A18 | 成功后反馈 | 导入成功 toast 出现，页面数据已刷新，家长后台无旧数据引用 |
| A19 | WebView 降级 | APK 内点导出 → 除尝试下载外必弹出可复制全文的 modal；粘贴文本导入走同一校验并通过/拒绝 |
| A20 | 四产物同步 | 三命令执行后 `trial.html` / `map-preview.html` / `apk/www/index.html` 均含「💾 数据」与导入导出实现，sw 版本号按需更新 |

---

## 9. Open Questions（待主理人确认）

| # | 问题 | 建议 |
|---|---|---|
| Q1 | 是否批准引入 `@capacitor/filesystem` + `@capacitor/share` 以在 APK 内真正落盘下载 `.json`？ | 首版**不引入**，按 §7.3 走复制文本兜底；若要求 APK 与 Web 体验一致，需批准后再排期原生改造 |
| Q2 | 备份文件是否包含 `parentPin`？ | **包含**（保持设置一致，且组件已受 PIN 门禁）；若担心明文密码泄露可改为脱敏重置见 §4 补充规则 |
| Q3 | 导入成功后停留在「💾 数据」tab 还是跳回首页？ | 建议**跳回首页并刷新头部**，避免旧数据引用；验收 A18 按此 |
| Q4 | 二次确认是否叠加 PIN 复验（P1-19）？ | 建议做成 P1 可开关；若主理人认为摩擦大则只保留显式确认 |
| Q5 | 校验失败是否允许用户「强制导入」？ | **不允许**（非目标），避免损坏数据进入本地存储 |
| Q6 | 数组内脏元素策略：过滤 vs 拒绝？ | 建议**过滤 + 提示计数**（§4 补充规则），容忍轻微损坏 |
