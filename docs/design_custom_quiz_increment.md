# 算术大冒险 · 自定义出题（增量）—— 系统架构设计与任务分解

| 项 | 内容 |
|---|---|
| 文档名 | 自定义出题增量架构设计（增量，不重写基线架构） |
| 文档版本 | v1.0-design |
| 需求基线 | PM 许清楚《自定义出题增量 PRD v1.0》（17 项：P0×11 / P1×3 / P2×3），全文为权威输入 |
| 主理人拍板 | §7 八问按建议默认值执行：Q1 固定 `with` / Q2 支持全角数字不支持中文数字 / Q3 中间结果 ≤99999 / Q4 difficulty 固定 1 / Q5 cond 存规范化字符串数组、运行时纯函数重建题对象 / Q6 kp 统一「自定义算式」/ Q7 多步错题 key=`custom|expr` / Q8 题量上限 50 |
| 代码基线 | 唯一手改源 `index.html`（4593 行，原生 JS 单页、无框架、无构建）；四份产物由它生成；v1.4.0 已发布；SW 现为 `math-adventure-v6` |
| 设计范围 | **只写增量**；不改播放链路、计分口径、世界旅行、普通出题、已有方案；不引入依赖；不发版、不打 tag |
| 交付物 | 本文档 + `docs/custom-quiz-class-diagram.mermaid` + `docs/custom-quiz-sequence-diagram.mermaid`（均为增量专属命名，**不覆盖**基线 `class-diagram.mermaid` / `sequence-diagram.mermaid`） |

> **给工程师的一句话**：本功能是「在现有单页 App 里加一组纯解析函数 + 在 6 个既有函数上做最小分支」，**唯一需要新增的产品代码都在 `index.html` 一个文件里**；解析纯函数挂到 `window.__customQuiz` 供 QA 用 jsdom 直接单测；`cloneCond` 必须深拷贝 `expressions`，`addMistake` 的 key 必须让自定义多步题走 `custom|expr`；改完 bump 两份 SW 到 v7 并跑三条同步命令 + 两个 verify。

---

# Part A：系统设计

## 1. 实现方案与技术选型

### 1.1 核心技术难点与结论

| # | 难点 | 结论 |
|---|---|---|
| D1 | 家长只录算式、系统自动且确定地算答案，口径须与普通出题一致 | 用**纯函数解析器**：归一化 → 词法切分（严格 `num(op num)+` 交替）→ 严格从左到右累算（无优先级、无括号）。输入确定则输出唯一，天然可单测、无副作用 |
| D2 | 自定义题必须复用全部下游（题卡/判分/语音/错题/结算/旅行） | 运行时把 `expressions` 字符串**重建为题对象**，形状严格对齐 `genChain()` 返回值（2298-2304 行），下游函数零改动 |
| D3 | 多步题错题 key 冲突：`12+8×3` 与 `12+8-3` 都会算成 `op|a|b = +|12|8` 被合并 | 题对象加 `_mistakeKey = "custom|"+expr`，`addMistake()` 一处优先读取（2485 行），错题本/复习页按 key 查找全链路自动对齐 |
| D4 | 编辑自定义方案时改表达式不能污染已存方案 | `cloneCond()`（2970 行）把 `expressions` 加入深拷贝 `.slice()`——这是本功能**最易踩的坑**，列为 P0 验收 |
| D5 | 无构建、无模块环境如何暴露解析器给 QA 单测 | 纯函数挂 `window.__customQuiz` 命名空间；QA 用 jsdom（`runScripts:'dangerously'`）加载 `index.html` 后直接 `dom.window.__customQuiz.parseCustomExpression(...)`，无需抽源码、无需改产物结构 |
| D6 | 自定义题量 = 有效行数，不受 `cond.count` 影响；固定顺序、不掺错题、不洗牌 | `startSession()` 非 review 分支按 `cond.type` 分流到新函数 `genCustomQuestions(cond)`，普通分支逐字不动 |
| D7 | 老方案/老存档零影响 | `normalizeCond()` 惰性补 `type:"normal"` / `expressions:[]`；无 `type` 即走原 `genQuestions`；custom 方案 expressions 缺失/空则降级 normal 兜底 |

### 1.2 选型与架构模式

| 层 | 选型 | 理由 |
|---|---|---|
| 运行时 | 原生 HTML + 内联 JS（现状） | 单文件 SPA，无框架、无构建；新增代码就地追加，四产物生成链路不变 |
| 解析求值 | 纯函数组（`normalizeExprLine` / `tokenizeExpr` / `evalLeftToRight` / `parseCustomExpression` / `validateCustomLines`） | 无 DOM 依赖、无全局状态依赖（仅读参数），确定性、可独立单测；复刻到 Python/Node oracle 做交叉验证成本低 |
| 规范化表达式 | **复用现有 `chainExpr(terms,ops)`**（2126 行） | 已产出 `12 + 8 × 3` 形式（运算符两侧各一空格），与 PRD §3.1 规范表达式定义完全一致，不重复实现 |
| 存储 | `localStorage` 中的 `S.plans`（cond 增 `type`/`expressions`），无新增存储 | 与现有方案体系共用；存档结构不变，迁移靠 `normalizeCond` 惰性补齐 |
| 测试暴露 | `window.__customQuiz` 命名空间（挂纯函数） | 零生产开销、不改产物；QA 现有 jsdom selftest 机制已验证可行（见 `debug/eng_selftest_20261206_1212.js`） |
| 依赖 | **零新增第三方包** | 全离线、APK 体积不膨胀 |

**架构模式**：单文件内按「**配置（归一化映射表）→ 纯函数（解析/求值/校验）→ 集成层（genCustomQuestions / startSession 分流）→ UI 层（VIEWS_setup / BIND.setup / readCond / handleAct）→ 迁移层（normalizeCond / cloneCond / defaultCond / addMistake）**」组织，纯函数与副作用严格分离。

### 1.3 明确否决项（本功能绝不引入）

- ❌ **后端 / 联网 / 云同步**：答案在本地算，数据仍只存 `localStorage`（PRD §0.1）。
- ❌ **任何第三方解析库 / 表达式引擎**（如 math.js）：词法+从左到右求值仅数十行纯函数，引入库违背零依赖与 APK 体积约束。
- ❌ **改语音播放链路**：`speakSequence` / `speak` / `answerVoiceFiles` / `numberToProsodyUnits` / `resultVoiceFiles` 一行不改，仅复用（`answerVoiceFiles` 天然读 ans+余数）。
- ❌ **改计分口径**：`calcPoints`（用 `q.difficulty`，固定 1）/ `grantPoints` / `finishSession`（acc 百分制、星星 90/70/50、`correctStars=答对数`）全部不动。
- ❌ **改世界旅行 / 成就 / 每日目标**：`checkTravelGoalReached` / `checkAchievements` / `checkDailyTasks` 不动。
- ❌ **改普通出题**：`genQuestions` / `genOne` / `genChain` 一行不改；custom 走新函数。
- ❌ **改错题混入**：`pickReviewMistakes` / `mistakeMatchesCond` 不动；custom 练习天然不掺错题。
- ❌ **运算符优先级 / 括号 / 家长填答案 / 四选一 / 分数小数负数**：PRD §0.1 非目标，首版一律不做。
- ❌ **发版 / 打 tag / 触发 release**：用户未要求。

---

## 2. 文件列表及改动范围

> 只列必要文件。`index.html` 是唯一手改源；其余为派生产物或需 bump 的 SW。行号为当前基线锚点，实现时以函数名为准（行号可能微调）。

### 2.1 `index.html`（主源 · 全部产品代码改动集中于此）

**A. 新增纯函数（建议插在的出题引擎区，`genQuestions` 之后 / `answerText` 之前，约 2403 行锚点）**

| 新函数 | 作用 | 关键契约 |
|---|---|---|
| `normalizeExprLine(raw)` | 去空白 → 运算符归一化 → 全角数字归一化（Q2） | 返回规范化字符串（无空格），如 `12+8×3`；不做合法性判断 |
| `tokenizeExpr(norm)` | 词法切分为数字/运算符严格交替序列 | 返回 `{ok, terms:[num], ops:[op], error}`；连续运算符/缺运算数/非法字符在此拦截 |
| `evalLeftToRight(terms, ops)` | 严格从左到右累算（无优先级） | 返回 `{ok, ans, remainder, error}`；负数中间结果/除数为 0/中间除不尽/超范围在此拦截（Q3） |
| `parseCustomExpression(line, lineNo)` | 单行完整解析：normalize → tokenize → eval → 用 `chainExpr` 生成 expr → 组装题对象 | 返回 `{ok, expr, q, error}`；`q` 形状对齐 §3.2；错误文案含 `第N行：` |
| `validateCustomLines(text)` | 批量：按行拆 → 忽略空行 → 逐行 parse → 汇总错误 + 题量校验 | 返回 `{ok, questions, expressions, errors:[], count}`；一次性返回全部错误行 |
| `genCustomQuestions(cond)` | 按 `cond.expressions` 顺序重建题对象 | 返回 `questions[]`；固定顺序、无洗牌、无错题；对每条调 `parseCustomExpression` |
| `window.__customQuiz = {...}` | 暴露上述纯函数供 QA 单测 | 挂载点在函数定义之后；仅导出纯函数，不导出 UI/状态 |

**B. 修改的既有函数（逐函数列锚点）**

| 函数 / 位置 | 改动 | 说明 |
|---|---|---|
| `addMistake`（2484-2497，key 在 2485） | `var k = q._mistakeKey \|\| (q.op+"\|"+q.a+"\|"+q.b);` | **一处改动**让多步题错题按 `custom|expr` 去重；普通题 `!q._mistakeKey` 行为逐字不变 |
| `startSession`（2639，非 review 分支 2646） | `var qs = cond.type==="custom" ? genCustomQuestions(cond) : genQuestions(cond, cond.count\|\|20);` | 只加三元分支；review 分支（2643-2644）不动；`S.lastCondition=cond`（2641）自然存 custom cond |
| `cloneCond`（2970-2979） | 在深拷贝白名单加入 `expressions`：`copy.expressions = Array.isArray(src.expressions) ? src.expressions.slice() : null;`（并对普通字段遍历时排除 `expressions`） | **P0 深拷贝**，否则编辑污染原方案 |
| `defaultCond`（2992-2995） | 把 `Object.assign({},p.cond)` 换成 `cloneCond(p.cond)`（浅拷贝改深拷贝） | 默认自定义方案的 expressions 不外泄引用；对 normal 方案行为等价（normalizeCond 幂等） |
| `normalizeCond`（3086-3112，`return c` 前） | 补 `if(!c.type)c.type="normal"; if(c.type==="custom"){ if(!Array.isArray(c.expressions)\|\|!c.expressions.length){c.type="normal";c.expressions=[]} } else { delete/忽略 expressions }` | 老方案零影响；custom 空数组降级 normal 兜底，避免出 0 题 |
| `readCond`（3113-3140+，函数开头） | 开头新增分支：若当前为自定义模式（`window._cType==="custom"`），读 `#customExprs` 的 value → 调 `validateCustomLines` → 写 `c.type="custom"; c.expressions=...; c.qtype="input"; c.qStartText=原文本` 后 `return c`；普通模式逐字不变 | 自定义模式隐藏普通控件，不能走 cCount/cRange 读取；校验失败时由调用方（save/start）拦截 |
| `VIEWS_setup`（2850-2928） | 顶部加模式切换分段控件（`data-mode="normal\|custom"`，初始由 `c.type` 决定）；custom 时隐藏「题目结构/数值与运算/练习目标/答题设置」卡与题量滑杆，显示新增「✏️ 自定义算式」卡（textarea `#customExprs`、示例行、🔍 校验按钮 `#btnValidateCustom`、反馈区 `#customFeedback`、题量显示）；保存方案卡与底部开始按钮两模式都保留 | 独立 setup 路由与家长后台「📝 出题」tab 共用此函数，改一处即可；编辑态回填：`c.type==="custom"` 时 `textarea.value = c.expressions.join("\n")`，标题显示「✎ 编辑方案：X」 |
| `BIND.setup`（4344-4381） | 增量追加：模式切换按钮 onclick → 设 `window._cType` 并 `rerenderSetupPage()`；`#btnValidateCustom` onclick → `validateCustomLines(textarea.value)` → 渲染反馈；`#customExprs` 输入事件 → P1 实时校验（可选）；初始化 `window._cType = c.type` | 不复制第二份表单代码；`bindCommon()` 仍在末尾保证 data-act 生效 |
| `handleAct`（4431） | `savePlan`(4453)/`updatePlan`(4465)/`start`(4439) 三个 case：custom 模式下先 `validateCustomLines`，`ok=false` 则 toast 首条错误并 return，不保存/不开始；`readCond()` 已带 expressions，直接写入方案即可；`quickstart`(4434) 不改（走 defaultCond→startSession 分流） | 校验拦截只在三个写操作入口；如需编辑态同步 `S.lastCondition`，沿用现有 4478 行逻辑（改为 cloneCond 更安全） |
| `planListHtml`（3061-3077，副标题 t2 在 3069） | 副标题分支：`pc.type==="custom"` → 图标 `🧮`、副标题 `自定义 N 题 · 前两行表达式预览（过长省略）`；normal 分支逐字不变 | 默认方案仍带 ⭐/「默认」标记；四个操作按钮不变；P1-13 |

**C. 状态字段**：`defaults()`（1156-1177）与 `load()`（1179+）**无需改动**——`plans` 整体读入，`lastCondition` 原样保存 custom cond，迁移由 `normalizeCond` 惰性完成。

### 2.2 `sw.js` 与 `apk/www/sw.js`

- 两处 `var CACHE = "math-adventure-v6";` → `"math-adventure-v7";`（各 1 行）。
- 根 `sw.js` 改后，`sync-web.js` 的 `FILES` 含 `sw.js`，会把它同步到 `apk/www/sw.js`；仍**双份都确认**为 v7（避免漏同步导致缓存不刷新）。

### 2.3 四份产物同步（改完 `index.html` 后依次执行）

```
python C:/Users/ESXI/WorkBuddy/spaces/2026_11_26_09-22-11/math-adventure/scripts/make_trial.py
python C:/Users/ESXI/WorkBuddy/spaces/2026_11_26_09-22-11/math-adventure/scripts/make_preview.py
node   apk/scripts/sync-web.js
```
产出 `trial.html` / `map-preview.html` / `apk/www/index.html`（+ `apk/www/sw.js`）。Python 用 Windows 原生 `C:/...` 路径（MSYS 的 `/c/` 路径 Windows python 不认）。

### 2.4 测试脚本（放 `debug/`，已被 `.gitignore` 忽略，不进产物）

- 新增 `debug/qa_custom_quiz_selftest.js`：jsdom 加载 `index.html`，通过 `window.__customQuiz` 单测解析/求值/校验/题对象组装；复用现有 jsdom 路径 `C:/Users/ESXI/.workbuddy/binaries/node/workspace/node_modules/jsdom` 与 boot/stub 范式。
- **不新增产品侧独立 .js 文件**：`index.html` 是唯一手改源，挂 `window` 命名空间即可被测试，避免破坏单页产物一致性。

### 2.5 两个 verify（同步后必跑，须 PASS）

```
python scripts/gen_number_audio.py --verify
python scripts/trim_audio_silence.py --verify
```

---

## 3. 数据结构与接口

### 3.1 cond 增量字段

```js
cond = {
  /* 现有字段全部保留（count/qtype/timeLimit/ops/ranges/opSlots/termCount/
     focusNum/ansMin/ansMax/min/max/digits/difficulty ...） */
  type: "custom",        // 新增：'normal'（缺省/老方案） | 'custom'
  expressions: [         // 新增：仅 custom 有效，规范化表达式字符串数组（一行一题）
    "35 + 48", "12 + 8 × 3", "100 ÷ 8"
  ]
  // remainderMode: "with"  // P1-12 预留；本版固定 with，不落字段（见 §7-D2）
}
```
- 方案对象不变：`{ id, name, cond, createdAt, updatedAt? }`，存于 `S.plans`；`S.defaultPlanId` 指默认方案；`S.lastCondition` 存当前编辑态 cond（custom 时含 expressions）。
- 题量 `cond.count` 对 custom 无意义（题量=有效行数）；保存时保留旧值即可，不影响出题。

### 3.2 运行时题对象（严格对齐 `genChain` 返回，2298-2304 行）

```js
{
  op: ops[0], a: terms[0], b: terms[1],   // 供错题记录 / opCorrect 统计
  ans: 最终商, remainder: 余数 || 0,
  terms: [...], ops: [...], termCount: n,
  expr: "12 + 8 × 3",                    // 由 chainExpr 生成：显示 + 去重 + 错题 key
  qtype: "input", kp: "自定义算式", difficulty: 1,   // Q4/Q6
  hasCarry: false, hasBorrow: false,
  _mistakeKey: "custom|12 + 8 × 3"       // Q7：仅自定义题带，addMistake 优先读
}
```
- `qtype` 固定 `input`（P2-15 四选一首版不做）；即使从 `choice` 普通方案切到 custom 也强制 `input`。
- `expr` 用现有 `chainExpr(terms, ops)`（2126 行）生成，运算符两侧各一空格。
- 余数题孩子只填商即判对（复用 `submitAnswer` 的 `userVal===q.ans`，3218 行）；反馈 `answerText(q)`（2423 行）与语音 `answerVoiceFiles(q)`（1132 行）自动读「商 余 余数」。

### 3.3 解析纯函数签名

| 函数 | 签名 | 返回 |
|---|---|---|
| `normalizeExprLine` | `(raw: string) => string` | 规范化无空格字符串（如 `12+8×3`） |
| `tokenizeExpr` | `(norm: string) => {ok, terms:number[], ops:string[], error}` | 严格交替的词法结果 |
| `evalLeftToRight` | `(terms: number[], ops: string[]) => {ok, ans:number, remainder:number, error}` | 从左到右累算结果 |
| `parseCustomExpression` | `(line: string, lineNo: number) => {ok, expr:string, q:object, error}` | 单行题对象或 `第N行：` 错误 |
| `validateCustomLines` | `(text: string) => {ok:boolean, questions:object[], expressions:string[], errors:string[], count:number}` | 批量校验汇总 |
| `genCustomQuestions` | `(cond: object) => object[]` | 按 expressions 顺序的题对象数组 |

### 3.4 与既有函数的衔接点

| 衔接点 | 既有函数 | 方式 |
|---|---|---|
| 出题分流 | `startSession`（2646） | `cond.type==="custom" ? genCustomQuestions(cond) : genQuestions(cond,...)` |
| 错题 key | `addMistake`（2485） | `q._mistakeKey \|\| 原 key` |
| 方案迁移 | `normalizeCond`（3111 前）/ `cloneCond`（2978） | 补字段 + 深拷贝 expressions |
| 默认套用 | `defaultCond`（2994）/ `handleAct.quickstart`（4438） | 改 defaultCond 为 cloneCond；quickstart 调用点不动 |
| 反馈/语音 | `answerText`（2423）/ `answerVoiceFiles`（1132） | 题对象字段对齐后自动复用，零改动 |
| 判分/结算 | `submitAnswer`（3218）/ `calcPoints`（2427）/ `finishSession`（3277-3290） | 题对象字段对齐后自动复用，零改动 |

### 3.5 类图（Mermaid）

```mermaid
classDiagram
    class Plan {
        +string id
        +string name
        +Cond cond
        +number createdAt
        +number updatedAt
    }
    class Cond {
        +string type "normal|custom"
        +string[] expressions
        +number count
        +string qtype
        +object[] ranges
        +object[] opSlots
        +number difficulty
    }
    class Question {
        +string op
        +number a
        +number b
        +number ans
        +number remainder
        +number[] terms
        +string[] ops
        +number termCount
        +string expr
        +string qtype
        +string kp
        +number difficulty
        +string _mistakeKey
    }
    class CustomQuizPure {
        <<module window.__customQuiz>>
        +normalizeExprLine(raw) string
        +tokenizeExpr(norm) ParseResult
        +evalLeftToRight(terms, ops) EvalResult
        +parseCustomExpression(line, lineNo) ParseResult
        +validateCustomLines(text) ValidateResult
        +genCustomQuestions(cond) Question[]
    }
    class ParseResult {
        +boolean ok
        +string expr
        +Question q
        +string error
        +number[] terms
        +string[] ops
    }
    class EvalResult {
        +boolean ok
        +number ans
        +number remainder
        +string error
    }
    class ValidateResult {
        +boolean ok
        +Question[] questions
        +string[] expressions
        +string[] errors
        +number count
    }
    class Session {
        +string mode
        +Cond cond
        +Question[] questions
        +number index
        +number correct
        +object result
    }
    Plan "1" *-- "1" Cond : 含
    Cond "1" --> "0..*" Question : genCustomQuestions 重建
    CustomQuizPure ..> ParseResult : 产出
    CustomQuizPure ..> EvalResult : 产出
    CustomQuizPure ..> ValidateResult : 产出
    CustomQuizPure ..> Question : 组装
    Session "1" *-- "0..*" Question : 按序持有
    Session "1" --> "1" Cond : startSession 输入
```

> 完整增量类图另存 `docs/custom-quiz-class-diagram.mermaid`。

---

## 4. 程序调用流程（Mermaid 时序图）

### 4.1 链路 A：家长录入 → 校验 → 保存为方案

```mermaid
sequenceDiagram
    actor Parent as 家长
    participant UI as VIEWS_setup / BIND.setup
    participant V as validateCustomLines
    participant H as handleAct(savePlan/updatePlan)
    participant S as S.plans / localStorage
    Parent->>UI: 切到「自定义算式」模式
    UI->>UI: window._cType="custom" → rerenderSetupPage()
    UI->>Parent: 显示 textarea + 示例 + 校验按钮
    Parent->>UI: 输入多行算式 / 点「🔍 校验算式」
    UI->>V: validateCustomLines(textarea.value)
    V->>V: 逐行 normalize→tokenize→eval→parse
    V-->>UI: {ok, questions, expressions, errors, count}
    UI->>Parent: 反馈「✅ N 题校验通过」或逐行错误(§3.5)
    Parent->>UI: 填方案名 → 点「保存方案/更新方案」
    UI->>H: data-act=savePlan/updatePlan
    H->>V: readCond() 内再次 validateCustomLines（拦截）
    alt 校验失败
        V-->>H: ok=false, errors[]
        H->>Parent: toast 首条错误，不保存
    else 校验通过
        V-->>H: ok=true, expressions[]
        H->>S: plans.push/update {cond:{type:"custom",expressions,...}}
        H->>S: 若设默认 → defaultPlanId=id, lastCondition=cloneCond(cond)
        H->>Parent: toast「已保存/更新 ✅」+ 刷新方案列表(🧮 标识)
    end
```

### 4.2 链路 B：设默认 → 首页开始 → 按序出题 → 答题 → 结算

```mermaid
sequenceDiagram
    actor Kid as 儿童
    participant HA as handleAct(quickstart)
    participant DC as defaultCond
    participant SS as startSession
    participant GC as genCustomQuestions
    participant RQ as renderQuestion
    participant SA as submitAnswer
    participant AM as addMistake
    participant AV as answerVoiceFiles
    participant FS as finishSession
    Kid->>HA: 首页点「🚀 开始练习」
    HA->>DC: defaultCond()
    DC->>DC: 默认方案 custom → cloneCond(p.cond)
    DC-->>HA: {type:"custom", expressions:[...]}
    HA->>SS: startSession(cond, "normal")
    SS->>SS: S.lastCondition=cond; save()
    SS->>GC: cond.type==="custom" → genCustomQuestions(cond)
    loop 每条 expressions 按录入顺序
        GC->>GC: parseCustomExpression(expr) 重建题对象
    end
    GC-->>SS: questions[]（固定序、无洗牌、无错题）
    SS->>RQ: renderQuestion() 第1题
    RQ->>Kid: 显示 expr + ?（余数题保留「填商」提示）
    Kid->>SA: 输入答案 → 确定
    SA->>SA: userVal===q.ans 判对（余数题只填商）
    alt 答对
        SA->>AV: answerVoiceFiles(q) 读 ans+余数
        SA->>SA: calcPoints(q,combo,elapsed) 计分 + grantPoints
    else 答错
        SA->>AM: addMistake(q, raw, reason)
        AM->>AM: key = q._mistakeKey = "custom|"+expr
        SA->>AV: 语音播正确答案（含余数）
    end
    SA->>RQ: advance → 下一题 / finishSession
    Note over GC,FS: 题全部答完
    SS->>FS: finishSession(false)
    FS->>FS: acc 百分制 / 星星 90·70·50 / correctStars=答对数
    FS->>FS: resultVoiceFiles(acc,correct) + 结算页（口径不变）
    FS-->>Kid: 结算页 + 语音（零新增口径）
```

> 完整增量时序图另存 `docs/custom-quiz-sequence-diagram.mermaid`。

---

## 5. Anything UNCLEAR（待明确事项与技术决定）

> 以下为设计中发现的技术歧义/决定，**均已给建议默认值，不改 PRD**；若主理人改判，仅影响对应小节。

| # | 事项 | 建议默认值 / 决定 | 影响 |
|---|---|---|---|
| D1 | 自定义模式的「当前模式」如何判定（`readCond`/`BIND.setup` 都要读） | 用模块级 `window._cType`（与 `_cOps`/`_cQt` 风格一致），模式切换按钮设置它，`readCond` 读取；编辑载入 custom 方案时也设为 `"custom"` | UI 层实现细节，不影响数据 |
| D2 | `remainderMode`（P1-12）本版是否落字段 | 本版固定 `with`，**不落字段、不做开关**； cond 结构预留兼容性（未来加字段不改解析） | Q1 已拍板；反馈/语音固定读余数 |
| D3 | `type==="custom"` 但 `expressions` 缺失/空（老存档破坏或误改）如何兜底 | `normalizeCond` 降级为 `normal` 并置 `expressions:[]`；`startSession` 再防御：`genCustomQuestions` 返回空则回退 `genQuestions`，绝不出 0 题 | 健壮性 |
| D4 | 自定义模式下 `cond.count` / `qtype` / `timeLimit` 等旧字段怎么办 | `count` 保留旧值但不参与出题；`qtype` 强制 `input`；`timeLimit` 沿用（自定义模式隐藏限时控件则取 cond 原值/0，建议固定沿用 0 以免隐藏控件读到脏值——**建议实现时把限时控件在 custom 模式也隐藏并固定 timeLimit=0**） | 需工程师与 PM 确认限时是否要留；建议隐藏 |
| D5 | 校验失败时，`readCond()` 返回的 custom cond 带什么 | 带原文本到 `c.qStartText`（仅编辑态回填用，不入表达式数组）；`expressions` 只放校验通过的行；任一错误由 save/start 入口拦截，不写入方案 | 避免半成品方案 |
| D6 | 全角数字 `０-９`（Q2）归一化后是否影响 expr 显示 | 归一化为半角数字，expr 用半角（如 `３５+４８` → `35 + 48`）；中文数字命中非法字符文案 | §3.1/§3.5 |
| D7 | 多步题 `opCorrect` 统计记到哪个 op | `op` 取 `ops[0]`（首运算符，与 genChain 一致），`addRecord`/`opCorrect` 自动按 `q.op` 统计；不新增口径 | 对齐 genChain |

---

# Part B：任务分解

## 6. Required Packages

**零新增第三方依赖**。沿用项目现状：
- 运行时：原生 HTML + 内联 JS（无 npm 构建、无前端框架）。
- 测试（已在 `debug/` 现有）：`jsdom`（路径 `C:/Users/ESXI/.workbuddy/binaries/node/workspace/node_modules/jsdom`）——**已安装，无需新增**。
- 同步脚本：Python 3 标准库（`make_trial.py` / `make_preview.py`）+ Node 标准库（`sync-web.js`）——**已存在**。

## 7. 任务列表（按依赖顺序，≤5 个）

> 粒度按「功能层/函数组」分组（本项目单文件，不适用"每任务多文件"模板）；每条写清改哪个函数/加哪个函数 + 验收点。

### T01 · 解析纯函数组 + 测试暴露（P0，无依赖）

- **加函数**（`index.html`，插在 `genQuestions` 之后约 2403 行）：`normalizeExprLine`、`tokenizeExpr`、`evalLeftToRight`、`parseCustomExpression`、`validateCustomLines`、`genCustomQuestions`，并挂 `window.__customQuiz`。
- **算子契约**：严格从左到右；运算符归一化表（§8）；余数仅末步；中间结果/答案 ≤99999；负数/除零/中间除不尽拦截（§3.5 文案）。
- **验收点**：
  - `parseCustomExpression("12+8×3",1).q.ans===60`、`".q.expr==='12 + 8 × 3'"`；
  - `9-3×2 → 12`、`100÷8 → {ans:12,remainder:4}`、`35+48 → 83`；
  - `100÷8×3` 报「除不尽的除法只能放在最后一步」；`5-8` 报负数文案；
  - `validateCustomLines` 多条错误一次性汇总、空行不计题量、>50 题报上限；
  - `genCustomQuestions` 固定顺序、题量=行数。
- **测试**：`debug/qa_custom_quiz_selftest.js` 用 jsdom 通过 `window.__customQuiz` 覆盖 PRD §8 全部算例。

### T02 · 数据迁移与错题 key（P0，依赖 T01）

- **改函数**：`normalizeCond`（补 `type`/`expressions`，custom 空则降级 normal）；`cloneCond`（**expressions 深拷贝 `.slice()`**）；`defaultCond`（改 `cloneCond`）；`addMistake`（`q._mistakeKey || 原 key`）。
- **验收点**：
  - 老方案（无 type）加载后 `type==="normal"`、走普通出题、不报错、不出 0 题；
  - 编辑 custom 方案改 expressions 后，`S.plans` 中原方案不被污染（深拷贝生效）；
  - `12+8×3` 与 `12+8-3` 答错后是两条独立错题（key 分别 `custom|12 + 8 × 3` / `custom|12 + 8 - 3`）；
  - custom 设为默认后 `defaultCond()` 返回 `{type:"custom",expressions:[...]}` 且引用独立。

### T03 · 出题引擎集成（P0，依赖 T01）

- **改函数**：`startSession`（非 review 分支加 `cond.type` 三元分流到 `genCustomQuestions`）；review 分支与普通 `genQuestions` 不动。
- **验收点**：
  - 默认 custom 方案下首页「开始练习」直接进入该套题、按录入顺序（多次一致）；
  - 自定义练习混入错题数=0、题量严格=有效行数；
  - 余数题题卡保留「填商」提示（复用 `renderQuestion` 3175 行 `if(q.remainder)`）；
  - 普通方案/复习模式出题行为逐字不变（回归）。

### T04 · UI 与方案管理（P0，依赖 T01、T02）

- **改函数/视图**：`VIEWS_setup`（模式切换 + 自定义卡 + 编辑回填 + 隐藏普通卡）；`BIND.setup`（模式切换/校验按钮/实时校验 P1、初始化 `_cType`）；`readCond`（custom 分支读 textarea + 校验）；`handleAct` 的 `savePlan`/`updatePlan`/`start`（校验拦截）；`planListHtml`（🧮 自定义标识 + 预览）。
- **验收点**：
  - 两模式切换，普通模式完全保持原样；custom 模式显示 textarea/示例/校验反馈/题量显示；
  - §3.5 每张非法输入命中对应文案含行号、一次性列出；空行不计题量；51 行报上限；
  - 命名保存→列表显示 `🧮 自定义 N 题` + 前两行预览；
  - ✎ 编辑 custom 方案：textarea 正确回填；「更新方案」覆盖；默认方案更新后首页套用新题；默认/删除/取消编辑行为与普通方案一致。

### T05 · 产物同步 + 回归验证（P0，依赖 T03、T04）

- **改动**：`sw.js` + `apk/www/sw.js` bump 到 `math-adventure-v7`；跑三条同步命令生成四产物；跑两个 verify；跑 jsdom selftest + 人工验收 PRD §8。
- **验收点**：
  - 四份产物中自定义功能一致可用；两份 SW 均为 v7；
  - `python scripts/gen_number_audio.py --verify` PASS；
  - `python scripts/trim_audio_silence.py --verify` PASS；
  - 播放/计分/世界旅行/已有方案/普通出题回归全绿（§9）。

### 任务依赖图（Mermaid）

```mermaid
graph LR
    T01[T01 解析纯函数+测试暴露] --> T02[T02 数据迁移与错题key]
    T01 --> T03[T03 出题引擎集成]
    T01 --> T04[T04 UI与方案管理]
    T02 --> T04
    T03 --> T05[T05 产物同步+回归]
    T04 --> T05
```

## 8. Shared Knowledge（跨文件约定 · 工程师必读）

### 8.1 运算符归一化表（Q2：`normalizeExprLine`）

| 用户输入 | 归一化为 | 说明 |
|---|---|---|
| `*` `x` `X` `×` `＊` | `×` | 乘号（儿童场景无变量，x/X 视为乘号） |
| `/` `÷` `／` | `÷` | 除号 |
| `-` `－` `—` `–` | `-` | 减号（含全角与长横） |
| `+` `＋` | `+` | 加号 |
| 半角/全角空格、制表符 | 删除 | 整行空白忽略（`1 2 + 3` → `12+3`） |
| 全角数字 `０-９` | 半角 `0-9` | Q2 支持 |
| 括号 `()（）`、等号 `=`、小数点 `.`、字母（除 x/X）、中文数字、百分号 | **非法字符** | 命中 §3.5 非法字符文案 |

**归一化顺序**：删全部空白 → 全角数字→半角 → 逐字符映射运算符 → 词法切分。

### 8.2 严格从左到右（非标准优先级）

- `12+8×3 = 60`（非 36）；`9-3×2 = 12`（非 3）；`50-20-15 = 15`；`7×6÷2 = 21`。
- 解析规则：`num (op num)+`，至少 1 个运算符、数字与运算符严格交替、以数字开头结尾。
- 求值：`acc=terms[0]`；逐步 `+ - × ÷` 累算；`÷` 时 `b===0` 非法，`acc%b===0` 则整除，否则**仅末步**记 `remainder=acc%b, acc=floor(acc/b)`，非末步除不尽非法。
- 每步后校验 `0 ≤ acc ≤ 99999` 且为整数；负数中间结果非法（Q3）。

### 8.3 余数口径

- 末步除法除不尽：`ans=floor(acc/b)`、`remainder=acc%b`；孩子只填商即判对（复用 `submitAnswer` 的 `userVal===q.ans`）。
- 反馈：`answerText(q)` → `ans + " 余 " + remainder`（如 `12 余 4`）。
- 语音：`answerVoiceFiles(q)` → 读 ans + `NUMBER_VOICE.yu` + 余数读法（「十二余四」）。
- 题卡：余数题保留 `renderQuestion` 的「💡 填商」提示。
- 中间步骤除不尽（如 `100÷8×3`）判非法。

### 8.4 错误文案（统一前缀 `第N行：`，N 从 1 计，空行不报错/不计题量）

| 场景 | 文案 |
|---|---|
| 全部为空 | `请至少输入一行算式` |
| 超题量 | `最多 50 题，当前 {N} 题，请删减后再保存` |
| 非法字符 | `第{N}行：只能输入数字和 + - × ÷（也支持 * / x），答案由系统自动计算，不要填等号和结果` |
| 缺运算数 | `第{N}行：算式要以数字开头和结尾，如 12+8` |
| 连续运算符 | `第{N}行：不能连续写运算符，如 12++3` |
| 数字超范围 | `第{N}行：数字最大 99999，请改小` |
| 负数中间结果 | `第{N}行：从左到右算会出现负数（如 5-8），不适合小朋友，请调整顺序` |
| 除数为 0 | `第{N}行：除数不能为 0` |
| 除不尽非末步 | `第{N}行：除不尽的除法只能放在最后一步，如 100÷8` |
| 结果超范围 | `第{N}行：结果超过 99999，无法语音播报，请改小数字` |

### 8.5 其他固定约定

- **kp**：统一 `"自定义算式"`（Q6）。
- **difficulty**：固定 `1`（Q4，影响 `calcPoints` 的 `Math.round(10*q.difficulty)`）。
- **qtype**：固定 `"input"`（P2-15 四选一首版不做）。
- **错题 key**：自定义题 `_mistakeKey = "custom|" + expr`（Q7）；普通题仍 `op|a|b`。
- **数字范围**：运算数 0~99999 整数、中间结果 0~99999（Q3）、答案 0~99999、余数 <除数（保存前拦截超限）。
- **存档**：`S.plans` / `S.defaultPlanId` / `S.lastCondition` 原样存，迁移靠 `normalizeCond` 惰性补齐；`load()` 不改。
- **产物**：`index.html` 唯一手改源；bump SW v7；三命令同步；两 verify PASS。

## 9. 风险与回归面

### 9.1 绝不许触碰的既有链路（红线）

| 链路 | 保护方式 |
|---|---|
| 语音播放 `speakSequence`/`speak`/`answerVoiceFiles`/`numberToProsodyUnits`/`resultVoiceFiles` | 一行不改；自定义题只提供对齐字段，复用现有函数 |
| 判分 `submitAnswer` / 计分 `calcPoints`/`grantPoints` / 结算 `finishSession` | 一行不改；`userVal===q.ans` 与 acc/星星口径原样 |
| 世界旅行 `checkTravelGoalReached` / 成就 `checkAchievements` / 每日目标 | 一行不改；按答对数复用 |
| 普通出题 `genQuestions`/`genOne`/`genChain` / 错题混入 `pickReviewMistakes` | 一行不改；custom 走新函数、不掺错题 |
| 已有方案（保存/编辑/删除/默认/使用）与老存档 | `normalizeCond` 惰性补字段；普通方案分支逐字保留；`cloneCond`/`defaultCond` 改动对 normal 行为等价 |

### 9.2 回归验证清单

1. **纯函数单测**（T01）：PRD §8 全部算例 + §3.5 全部错误文案 + 归一化表全项。
2. **老存档回归**（T02/T04）：加载无 `type` 老方案 → 普通出题正常、列表显示原样、不出 0 题。
3. **深拷贝回归**（T02）：编辑 custom 方案改表达式不污染原方案；编辑 normal 方案行为不变。
4. **错题回归**（T02/T03）：多步题错题两条独立、复习页按 `custom|expr` 正确显示并重练；普通错题 key 不变、混入普通练习仍生效。
5. **出题回归**（T03）：custom 固定顺序无错题无洗牌；普通方案/复习模式出题逐字不变。
6. **口径回归**（T03/T05）：custom 练习的计分/星星/语音/世界旅行与普通出题一致；余数题反馈/语音读余数。
7. **UI 回归**（T04）：普通模式完全原样；两处入口（独立 setup + 家长后台 tab）都能用；方案四操作齐全。
8. **产物回归**（T05）：三命令同步后四产物功能一致；两 SW 均 v7；两 verify PASS。

---

## 10. 交付说明

- 主文档：本文档 `docs/design_custom_quiz_increment.md`。
- 增量图：`docs/custom-quiz-class-diagram.mermaid`（类图）、`docs/custom-quiz-sequence-diagram.mermaid`（链路A 录入→保存）、`docs/custom-quiz-sequence-B.mermaid`（链路B 开始→结算）（独立命名，未覆盖基线图）。
- 任务数：**5 条**（T01~T05），依赖见 §7 依赖图。
- 待明确事项：**7 条**（§5 D1~D7，均已给建议默认值，不阻塞开工；其中 D4「自定义模式是否保留限时」建议由 PM 确认，默认隐藏限时并固定 `timeLimit=0`）。
