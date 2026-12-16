# 算术大冒险 · 首页重排 / 排行榜 / 统计精简（增量）—— 架构设计与任务分解

> **增量文档**：仅描述相对基线的变更，不重写 `docs/system_design.md`（基线 v1.8.0 / `f392604` / sw v11）。
> 唯一手改源 `index.html`（原生 JS 单页 App，无框架、无构建）；四产物由三条命令生成并同步。
> 输入：`docs/prd_home_rank_increment.md`（15 需求 / 19 验收 / 7 待确认）；主理人对 Q1~Q7 全部按建议拍板（见 §0）。
> 本文所有行号均**已对照 `f392604` 真实代码复核**（与 PRD 草稿行号略有出入，以本文「实际行」为准）。

## 0. 拍板结论与范围锁定

| # | 拍板（主理人） | 落实位置 |
|---|---|---|
| Q1 | 老记录兑现时间显示 `—` + `title` 提示，不伪造、不用 `r.ts` 冒充 | §3.5 / T04 |
| Q2 | 时间格式 `YYYY-MM-DD HH:mm`，复用 `formatExportTime`（4498），**不用** `fmtDate`（1351） | §3.5 / T04 |
| Q3 | 名称 1–12 字、积分 0–999999、对手上限 8 | §3.2 / §8 |
| Q4 | 新增对手 emoji 默认 ⭐，家长不可编辑 emoji | §3.1 / §3.2 |
| Q5 | 新 tab 置于 stats 之后（quiz→stats→**rank**→reward→prize→review→display→account→data） | §2.1 |
| Q6 | 首页「查看完整榜单 →」列 P2，成本低则做 → **本设计纳入实现**（1 个 `data-act` 分支 + 1 个 `rewardTab` 赋值，成本约 2 行） | §3.4 / T02 |
| Q7 | 家长后台统一「💾 保存排行榜」按钮（一次校验、一次落盘） | §3.2 / T04 |

**七条用户需求口径**逐条映射：①首页重排=R1/R2；②复用虚拟对手榜=R3/R4；③统计 tab 只留学习概览=R5；④独立统计页不动=R6；⑤排行榜 tab 改名称数值=R8/R11/R13；⑥奖励页世界旅行入口=R9；⑦兑现时间=R7。

---

# Part A：系统设计

## 1. 实现方案与技术选型

### 1.1 核心技术难点与结论

| 难点 | 结论 / 做法 |
|---|---|
| **D-1 两份榜单会漂移** | 奖励页 `rank` 分支（4037-4045）当前内联拼 `.rank` HTML，首页再抄一份必然出现排序/样式/字段不一致（违反 A4）。**必须抽 `rankBoardHtml(opts)` 公共函数**（纯渲染，读 `S.profile.rankRivals` + `p.totalPoints`），首页与奖励页都调用它；HTML 只保留**一份**（4043 的模板）。奖励页原卡片标题「🏆 本地排行榜」通过 `opts.title` 保留，两处**行**完全一致。 |
| **D-2 `RIVALS` 是常量，家长要能改** | 运行时只读 `S.profile.rankRivals`；`RIVALS` 降级为**默认值来源**（深拷贝，避免运行时编辑污染常量）。迁移必须放在 `normalizeState()`：`load()`（1313）与 `validateImport()`（4557）**共用同一函数**，老 localStorage 与导入老备份口径才一致；`window.__dataIO.normalizeState`（4569）已暴露，QA 可直接单测。 |
| **D-3 首页模块整块搬移** | 公共指标（2941-2952）已在 hero 前统一计算；各卡 HTML 片段无跨块变量依赖（块内 `var dps/foodN/miles/bagSum/bagPct` 均为函数作用域且互不重名）。**事件绑定与 DOM 顺序无关**：`BIND.home=bindCommon()`（5012），`bindCommon()`（5304-5308）在 `innerHTML` 赋值后对 `document` 全量 `querySelectorAll('[data-nav]/[data-act]/[data-redeem]')` 重绑；`checkPrizeNotify()`（2838）也在渲染后执行 → 搬移安全。`keepScroll` 只在家长后台 `showParentPanel`（4330）使用，首页重排不触及。 |
| **D-4 兑现时间老记录兼容** | 只在 `fulfillRedeem()`（4429）写 `r.fulfilledAt=Date.now()`；展示层容错：`typeof === "number" && isFinite && >0` 才格式化，否则 `—`+`title`。**不在 `normalizeState()` 回填**（会给所有老 fulfilled 记录打上导入时刻的假时间，违反 Q1）。 |
| **D-5 PWA 缓存导致改了不生效** | `sw.js` 第 2 行 `math-adventure-v11` → `v12`；`sync-web.js` 会把根 `sw.js` 复制到 `apk/www/sw.js`，改根再跑同步即可两份一致。 |

### 1.2 技术选型与架构模式

- **沿用现状**：原生 HTML + 内联 JS；不引入框架、不新增构建步骤、不新增依赖。
- **架构模式**：`S` 全局状态 + `VIEWS_*()` 纯拼串 + `BIND.*` 事件绑定 + `showParentPanel()` 局部重绘；新增逻辑同样遵循此模式。
- **纯函数层复用**：`normalizeState` / `sanitizeDeep` / `formatExportTime` / `window.__dataIO` 已存在，本次**复用而非另造**。
- **新增函数全部为具名顶层 `function` 声明**（函数提升），因此 `rankBoardHtml()` 可在 `VIEWS_home`（2936，定义在前）中调用而实现放在 `rewardBody()` 之后。

### 1.3 明确否决项（本次绝不引入）

- ❌ 联网/云排行榜、任何网络请求；❌ 框架、打包器、新 npm 包；❌ 修改计分口径（我的排名仍 `p.totalPoints`，对手仍各自 `points`）；❌ 改 `VIEWS_stats()` 独立统计页一个字符；❌ 改 NAV 底部导航；❌ 编辑 emoji / 改奖牌规则；❌ 信封 `version` 从 1 升到 2。

---

## 2. 文件列表及改动范围

### 2.1 `index.html`（唯一手改源 · 逐函数增删改锚点）

> 「实际行」为 `f392604` 复核结果；新增函数建议位置给出，均用 `function` 声明（提升）。

| # | 区域 / 函数 | 实际行 | 动作 | 说明（可执行细则） |
|---|---|---|---|---|
| A | `.rank` 系列 CSS | 224-227 | **不动** | 共享函数复用既有 `.rank / .rk / .rank.me`，不新增样式 |
| B | `var RIVALS` | 827-832 | **保留原值不改**，其后新增 `defaultRankRivals()` | 作为深拷贝默认值源 |
| C | `defaults()` → `profile` | 1209-1230（profile 1211-1227） | **增** | 在 `dailyPrizes:[],dailyPrizeGranted:{},`（1224）之后加 `rankRivals: defaultRankRivals(),` |
| D | `normalizeState(o)` | 1235-1308 | **增（迁移）** | 在 `dailyPrizes` 清洗块之后、`streakShield`（1304）之前插入 §3.3 代码；写回 `s.profile.rankRivals`。`return s`（1307）保持 |
| E | `load()` | 1309-1316 | **不动** | 已走 `normalizeState`，老存档自动补默认榜 |
| F | `VIEWS_home()` | 2936-3091 | **改（搬移+插入）** | ①更新 2930-2935 头注释为新顺序；②按 §2.2 搬移 6 个块；③位次 5 插入 `h+=rankBoardHtml({viewAll:true,style:"margin-bottom:14px"})`；④公共指标 2941-2952、hero 2961-2965、横幅 2953-2960、页脚 3087-3089 **原位不动** |
| G | `VIEWS_rewards()` | 3926-3934 | **增（入口）** | 在 3928 `sec-title` 之后、3929 tabbar 之前插入 `h+='<button class="btn ghost block" data-nav="world" style="margin-bottom:10px">🗺️ 去世界旅行 →</button>';`；5 个子 tab 与 `rewardTab` 逻辑全不动 |
| H | `rewardBody()` `rank` 分支 | 4037-4045 | **改（替换）** | 整段替换为 `if(rewardTab==="rank")return rankBoardHtml({title:"🏆 本地排行榜",sub:"虚拟对手 · 不联网"});`；原 4043 内联拼串迁到 `rankBoardHtml()` |
| I | **新增** `rankBoardHtml(opts)` | 建议紧接 `rewardBody()` 之后（4047 附近） | **增** | §3.4；首页/奖励页唯一榜单渲染源 |
| J | `fulfillRedeem(id)` | 4429-4438 | **增（写字段）** | 在 4433 `r.status="fulfilled";` 同句后加 `r.fulfilledAt=Date.now();`；`save()` 落盘（4437）不变 |
| K | `buildEnvelope` / `validateImport` / `window.__dataIO` | 4471-4474 / 4506-4567 / 4569-4571 | **不动** | `rankRivals` 随 `S` 自动进信封；version 保持 1；`normalizeState` 已在 4557 被调用 |
| L | `PARENT_TABS` | 4753-4757 | **增（tab）** | `["stats","📊 统计"]` 之后插入 `["rank","🏆 排行榜"]` |
| M | `parentReviewCard()` | 4843-4875 | **改（展示）** | 替换 4866 `<span class="tiny muted">'+r.status+'</span>`；`fulfilled` 走 §3.5 分支；`rejected` 保留原样 |
| N | `parentReportCard()` | 4876-4891 | **不动** | 字段清单与 PRD §5 完全一致，逐字保留 |
| O | **新增** `parentRankCard()` + `addRankRival()` + `removeRankRival()` + `saveRankRivals()` | 建议紧接 `parentReportCard()` 之后（4891 附近） | **增** | §3.2；遵循 `parentPrizeCard` 系列写法（`esc()` 输出、`toast()`、`showParentPanel({keepScroll:true})`） |
| P | `parentBody()` | 4974-4994 | **改（精简+分发）** | 4975-4980 `stats` 分支 → `if(parentTab==="stats")return parentReportCard();`（删 `VIEWS_stats()` 拼接）；新增 `if(parentTab==="rank")return parentRankCard();`（建议置于 stats 分支之后，与 PARENT_TABS 顺序一致）。其余分支不动 |
| Q | `BIND.home` / `BIND.rewards` / `bindCommon` / `bindRewardBody` | 5012 / 5032-5044 / 5304-5308 | **不动** | 奖励页新 `data-nav="world"` 由 `bindCommon()` 自动绑定，无需改奖励页绑定代码 |
| R | `bindParentBody()` | 5133-5146 | **改（分发）** | 新增 `else if(parentTab==="rank"){bindRankForm()}`；5142 `if(parentTab==="stats")bindDayDetail();` **删除**（stats 已无「每日统计」行，保留亦是空操作，删除更清晰）。**不要**在本函数调用 `bindCommon()`（5047-5048 注释） |
| S | `handleAct()` | 5309-5419 | **增（P2）** | 在 5411 `case "goPrizeCenter"` 附近加 `case "goRankBoard":rewardTab="rank";go("rewards");break;` |
| T | **新增** `bindRankForm()` | 建议紧接 `bindPrizeForm()` 之前（5078 附近） | **增** | 绑 `data-act=addRival/saveRankRivals`、`data-delrank`；参照 `bindPrizeForm()`（5078-5092） |

**新增纯函数归属（便于 QA 单测）**：`defaultRankRivals / normalizeRankName / normalizeRankPoints / normalizeRankRivals / validateRankInput` 建议集中在 `defaults()` 之前（1208 附近）；`rankBoardHtml` 单独放 I 处。**不新增** `window.__dataIO` 导出（QA 可用现有 `normalizeState` 直接验证迁移；渲染函数用 DOM 断言验证）。

### 2.2 首页新顺序（位次 → 模块 → 实际行 → 操作）

> 达标横幅（2953-2960）仍在 hero 之前原位保留；hero（2961-2965）为首个内容模块；版本号页脚（3087-3089）仍在最底部。

| 位次 | 模块 | 原实际行 | 操作 |
|---|---|---|---|
| 1 | 🚀 hero 开始练习 | 2961-2965 | **不动** |
| 2 | 🗺️ 世界旅行进度 | 3020-3029 | **上移**（原第 3） |
| 3 | 🎁 我的奖品 | 2966-3019 | **下移**（原第 2） |
| 4 | 📦 我的仓库 | 3069-3078 | **上移**（原第 6） |
| 5 | 🏆 排行榜 | — | **新增**（`rankBoardHtml({viewAll:true})`） |
| 6 | ✅ 今日任务 + 🐾 我的伙伴（`.cols` 整块） | 3030-3059 | **下移**（原第 4） |
| 7 | 🏆 里程碑 | 3060-3068 | **下移**（原第 5） |
| 8 | 📊 今日做题情况 | 3079-3086 | **不动**（原第 7，仍在最后） |

> 实现建议：先整体替换 2930-3091 为按上表重排后的代码（整块 `h+=` 顺序调整），再抽查 2941-2952 公共指标计算仍在 hero 之前。`var` 函数作用域保证块内变量搬移后仍可用。

### 2.3 `sw.js` 与四产物同步

| 文件 | 动作 |
|---|---|
| `sw.js` | 第 2 行 `var CACHE = "math-adventure-v11";` → `"math-adventure-v12"`（使 PWA 用户拿到新版 index；已含 `skipWaiting`+`clients.claim`） |
| `apk/www/sw.js` | 由 `sync-web.js` 从根 `sw.js` 复制（FILES 含 `sw.js`）；改根后跑同步自动一致，QA 验两份均 v12 |
| `trial.html` / `map-preview.html` | `python scripts/make_trial.py` / `python scripts/make_preview.py` 重新生成 |
| `apk/www/index.html` | `node apk/scripts/sync-web.js` 重新生成（CI `release-apk.yml` 112 行同样跑它） |

**四产物同步三命令（仓库根目录依次执行）**：
```
python scripts/make_trial.py
python scripts/make_preview.py
node apk/scripts/sync-web.js
```
> ⚠️ 生成脚本对启动行 `load();applySkin();rollDate();updateHeader();go("home");_warmVoice();` 与 `var KEY = "math_adventure_v1";` 做**精确字符串替换**——这两行（本次不涉及）**一字不改**，否则脚本 `assert` 失败。

### 2.4 明确不改的文件 / 区域（红线）

**文件**：`.github/workflows/*.yml`、`apk/scripts/*`、三份生成脚本、`scripts/*`、`audio/*`、图标、`manifest.webmanifest`、基线 `docs/system_design.md` / `docs/sequence-diagram.mermaid` / `docs/class-diagram.mermaid`。

| 不改区域 | 实际行 | 原因 |
|---|---|---|
| `VIEWS_stats()` 全文（含「最近练习」/趋势/分运算/薄弱点/每日统计） | `VIEWS_stats=function()` 起于 3757（止于 `VIEWS_rewards` 3926 之前） | R6/A8：底部导航独立统计页逐字不动；家长 tab 只是**不调用**它 |
| 计分 / 星星 / 经验 / 成就 / 世界旅行 / 每日目标 | `startSession`/`finishSession` 等 | A18 红线；排行榜只读 `totalPoints` |
| 普通出题 / 错题 / 自定义出题 | `VIEWS_setup`/`BIND.setup` 等 | 无关本次 |
| 语音 / 音效 / 动画开关 | `SFX`/pref 系列 | 无关本次 |
| 数据导入导出校验管线 | 4471-4571 | 仅靠 `normalizeState` 新增迁移即可覆盖，**不改** `validateImport`/`sanitizeDeep`/`buildEnvelop`/version |
| `NAV` 底部导航 | `renderNav()` 2800-2817 | D4：不为排行榜加导航项 |
| `parentReportCard()` / 奖励页 5 个子 tab / `rewardTab` 切换逻辑 | 4876-4891 / 3929-3931 / 5032-5039 | D3/D6：只保留/增入口，不改内容 |

---

## 3. 数据结构与接口

### 3.1 `rankRivals` 数据结构

```js
// 存放：S.profile.rankRivals（与 prizes / dailyPrizes 同级）
// 单项：
{ id: "rv1", name: "小算盘", points: 860, emoji: "🧮" }
// 字段约束：
//   id    —— 稳定标识，默认 rv1..rv4；新增 rv_<Date.now()>；导入清洗后 rv_fix_<i>；唯一
//   name  —— 字符串，trim 后 1-12 个字符（按 Unicode 码点计，避免 emoji 截断半截）；esc() 输出
//   points—— 整数，0..999999
//   emoji —— 字符串，家长不可编辑；新增默认 "⭐"；导入非法值回退 "⭐"
```

- 默认值（与 `RIVALS` 827-832 一致）：小算盘 860 🧮 / 闪电兔 1420 🐰 / 智慧猫 2380 🐱 / 数学龙 3650 🐲。
- `RIVALS` 常量**保留原样**，仅作深拷贝源：`defaultRankRivals()` 返回 `RIVALS.map((r,i)=>({id:"rv"+(i+1),name:r.name,points:r.points,emoji:r.emoji}))`，杜绝运行时编辑污染常量。
- 我的排名：不存入数组，渲染时由 `rankBoardHtml()` 追加 `{name:p.nickname+"（我）",points:p.totalPoints,emoji:"🙂",me:true}`（沿用 4039 逻辑，口径不变）。

### 3.2 新增函数签名与校验

```js
const RANK_NAME_MAX = 12, RANK_POINTS_MAX = 999999, RIVAL_MAX = 8;

// 默认榜（深拷贝 RIVALS）
function defaultRankRivals(){ ... }                  // → Rival[]

// 迁移/导入清洗用（宽松修复，永不抛错）
function normalizeRankName(v){                        // → string 1-12
  var s=String(v==null?"":v).trim();
  return s ? Array.from(s).slice(0,RANK_NAME_MAX).join("") : "新对手";
}
function normalizeRankPoints(v){                      // → int 0..999999
  var n=parseInt(v,10);
  return (isFinite(n)&&n>=0)?Math.min(n,RANK_POINTS_MAX):0;
}
function normalizeRankRivals(arr){                    // → Rival[]（1..8）
  var src=Array.isArray(arr)?arr:[], used={}, out=[];
  for(var i=0;i<src.length&&out.length<RIVAL_MAX;i++){
    var r=src[i]; if(!r||typeof r!=="object"||Array.isArray(r))continue;
    var id=String(r.id||"");
    if(!/^[A-Za-z0-9_-]+$/.test(id)||used[id]){ id="rv_fix_"+(i+1); while(used[id])id+="_"; }
    used[id]=1;
    out.push({id:id, name:normalizeRankName(r.name),
              points:normalizeRankPoints(r.points),
              emoji:(typeof r.emoji==="string"&&r.emoji)?r.emoji:"⭐"});
  }
  return out.length ? out : defaultRankRivals();       // 非数组/空/全非法 → 默认榜
}

// 保存用（严格校验，任一非法整体拒绝，不写盘）
function validateRankInput(name,points){               // → ValidationResult
  var nm=String(name==null?"":name).trim();
  if(!nm||Array.from(nm).length>RANK_NAME_MAX)
    return {ok:false,reason:"名称需 1-12 个字符"};
  var raw=String(points==null?"":points).trim();
  if(!/^\d+$/.test(raw))
    return {ok:false,reason:"积分需为 0-999999 的整数"};
  var pt=parseInt(raw,10);
  if(!isFinite(pt)||pt<0||pt>RANK_POINTS_MAX)
    return {ok:false,reason:"积分需为 0-999999 的整数"};
  return {ok:true,name:nm,points:pt};
}
```

> 两套校验的语义区分：`normalizeRankRivals` 是**迁移/导入清洗**（尽量修复、保证不崩）；`validateRankInput` 是**家长保存**（严格拒绝、保留旧值）。二者不可互换。

### 3.3 `normalizeState()` 迁移片段（插入位置：`normalizeState` 内 1303 之后、1304 之前）

```js
  /* 本地排行榜：老存档补默认榜；脏数据逐项清洗；不合法 id 重排；上限 8 */
  s.profile.rankRivals = normalizeRankRivals(s.profile.rankRivals);
```

- 因为 1237 `Object.assign({}, d.profile, o.profile||{})` 已把 `defaults().rankRivals` 带入，无字段的老存档此处拿到的是**默认榜**再过一遍清洗（幂等）。
- `fulfilledAt` **不在此迁移**（Q1：绝不回填假时间）；`pendingRedeems` 原样保留（1252 已保证数组）。

### 3.4 `rankBoardHtml(opts)` —— 唯一榜单渲染源

```js
/**
 * @param {object} opts
 *   title   : 卡片标题，默认 "🏆 排行榜"（奖励页传 "🏆 本地排行榜"）
 *   sub     : 副标题，默认 "本地虚拟对手 · 不联网"
 *   style   : 卡片 inline style，首页传 "margin-bottom:14px" 以贴合卡片间距
 *   viewAll : true 时尾部追加「查看完整榜单 →」(data-act="goRankBoard")（P2 / R14）
 * @returns {string} 整卡 HTML（含 sec-title + 若干 .rank 行）
 */
function rankBoardHtml(opts){
  opts=opts||{};
  var p=S.profile;
  var rivals=Array.isArray(p.rankRivals)?p.rankRivals:defaultRankRivals();
  var arr=rivals.map(function(r){return {name:r.name,points:r.points,emoji:r.emoji,me:false}});
  arr.push({name:String(p.nickname||"")+"（我）",points:p.totalPoints||0,emoji:"🙂",me:true});
  arr.sort(function(a,b){return b.points-a.points});
  var h='<div class="card"'+(opts.style?' style="'+opts.style+'"':'')+'>'
       +'<div class="sec-title">'+(opts.title||"🏆 排行榜")+' <span class="st-sub">'
       +(opts.sub||"本地虚拟对手 · 不联网")+'</span></div>';
  h+=arr.map(function(r,i){
    return '<div class="rank'+(r.me?" me":"")+'"><div class="rk">'
      +(i===0?"🥇":i===1?"🥈":i===2?"🥉":i+1)+'</div>'
      +'<div style="font-size:22px">'+esc(r.emoji)+'</div>'
      +'<div class="grow"><b class="small">'+esc(r.name)+'</b></div>'
      +'<b style="color:var(--brand-d)">'+r.points+'</b></div>';
  }).join("");
  if(opts.viewAll)h+='<button class="btn ghost block" style="margin-top:10px" data-act="goRankBoard">查看完整榜单 →</button>';
  return h+"</div>";
}
```
- 与 4043 原模板逐字等价，唯一增强：`esc(r.emoji)`（导入脏 emoji 不破坏 DOM）。
- 首页调用点：`VIEWS_home()` 位次 5；奖励页调用点：`rewardBody()` 的 `rank` 分支。**代码中不得再出现第二份 `.rank` 拼串**（R3）。
- `viewAll` 按钮的 `data-act="goRankBoard"` 由 `bindCommon()` 自动绑定 → `handleAct` 的 `case "goRankBoard":rewardTab="rank";go("rewards");`。

### 3.5 `fulfilledAt` 字段与兑现时间展示

- 写入：`fulfillRedeem()` 4433 → `r.status="fulfilled";r.fulfilledAt=Date.now();`（毫秒时间戳，随 4437 `save()` 落盘）。
- 展示：`parentReviewCard()` 第二个分支链（4860-4867），把末尾 `else` 拆开：

```js
      }else if(r.status==="fulfilled"){
        var ft=(typeof r.fulfilledAt==="number"&&isFinite(r.fulfilledAt)&&r.fulfilledAt>0)
          ?formatExportTime(r.fulfilledAt):"";
        h+='<span class="tiny muted"'+(ft?' title="兑现时间"':' title="老记录未记录兑现时间"')+'>'
          +(ft||"—")+'</span>';
      }else{
        h+='<span class="tiny muted">'+esc(r.status)+'</span>';
      }
```
- `fulfilled` 状态标签（4857 `<span class="tag g">已兑现</span>`）**保持不动**。
- 兼容矩阵（Q1/Q2）：合法时间戳→`YYYY-MM-DD HH:mm`；无字段/NaN/≤0→`—`+title「老记录未记录兑现时间」；不伪造、不用 `r.ts`。

### 3.6 家长排行榜 tab 的接口与交互

- 渲染 `parentRankCard()`：每行 `emoji`(只读) + `<input id="rankName_<id>" maxlength="12">` + `<input id="rankPts_<id>" type="number" min="0" max="999999" step="1">` + `data-delrank="<id>"` 删除按钮；底部 `data-act="addRival"`（达 8 名时 `disabled`）与 `data-act="saveRankRivals"`；末尾只读展示「我的排名 = `p.nickname`（我）· `p.totalPoints` 分」。
- 增 `addRankRival()`：`rankRivals.push({id:"rv_"+Date.now(),name:"新对手",points:0,emoji:"⭐"})` → `save()` → toast → `showParentPanel({keepScroll:true})`。
- 删 `removeRankRival(id)`：按 `id` 过滤 → `save()` → toast → `showParentPanel({keepScroll:true})`。
- 存 `saveRankRivals()`：**先全量**逐行 `validateRankInput()`，任一失败即 `toast(原因+"（第 N 行）")` 并 `return`（不写盘、不重绘，输入框保留以便修正）；全通过才按 `id` 写回 `{name,points}`（保留 `id`/`emoji`）→ `save()` → `toast("排行榜已保存 ✅")` → `showParentPanel({keepScroll:true})`。
- 绑定 `bindRankForm()`：绑 `data-act=addRival/saveRankRivals` 与 `data-delrank`；**不调用 `bindCommon()`**（5047-5048 会覆盖自定义 onclick）。
- PIN：`rank` 在 `PARENT_TABS` 内，随整个后台受 `enterParent()`（4278-4291）保护，无单独鉴权（D8）。

---

## 4. 程序调用流程（Mermaid 时序图）

### 4.1 链路 A：首页排行榜渲染（R1/R2/R3/A1-A4）

```mermaid
sequenceDiagram
    autonumber
    actor U as 儿童/访客
    participant G as go(page)
    participant R as renderNav()
    participant H as VIEWS_home()
    participant B as rankBoardHtml(opts)
    participant S as S.profile
    participant D as #view DOM
    participant BH as BIND.home / bindCommon()

    U->>G: 打开首页 go("home")
    G->>R: renderNav()
    R->>D: 渲染侧栏/底栏并绑定 data-nav（视口外导航）
    R-->>G: 完成
    G->>H: VIEWS[home]() 拼首页 HTML
    H->>S: 读公共指标 todayAnswered/todayCorrect/travel/dailyGoal
    S-->>H: 公共指标（2941-2952 前置计算，搬移无依赖）
    Note over H: 按新顺序拼装：hero→世界旅行→我的奖品→<br/>我的仓库→[排行榜]→今日任务+伙伴→<br/>里程碑→今日做题情况→版本号页脚
    H->>B: rankBoardHtml({viewAll:true, style:"margin-bottom:14px"})
    B->>S: 读 rankRivals / nickname / totalPoints
    S-->>B: 4 名对手(默认或已编辑) + 我的积分
    B->>B: map 对手(me:false) + push 我(me:true)<br/>按 points 降序 sort；前三名 🥇🥈🥉
    B->>B: 每行 .rank / .rank.me；名称与 emoji 走 esc()<br/>可选追加「查看完整榜单 →」data-act
    B-->>H: 排行榜整卡 HTML
    H-->>G: 完整首页 HTML（排行榜位于位次 5）
    G->>D: #view.innerHTML = '<div class="page">'+html+'</div>'
    G->>BH: BIND.home() = bindCommon()
    BH->>D: querySelectorAll(data-nav/data-act/data-redeem)<br/>全局重绑 onclick（与 DOM 顺序无关）
    Note over BH,D: 世界旅行 data-nav / 兑换 data-redeem /<br/>快速开始 data-act 均在此统一重绑，模块搬移后依旧生效
    G->>D: #main.scrollTop = 0
    G->>G: checkPrizeNotify()（渲染后，顺序无关）
    G-->>U: 首页可见位次 5 的排行榜，与奖励页同源同形
```
> 同图存于 `docs/home-rank-sequence-home.mermaid`。

### 4.2 链路 B：家长编辑保存 → 重绘 / 回首页（R8/R11/R13/A11-A14）

```mermaid
sequenceDiagram
    autonumber
    actor P as 家长
    participant GP as go("parent") / enterParent()
    participant SP as showParentPanel(opts)
    participant PV as VIEWS_parent / parentBody()
    participant PRC as parentRankCard()
    participant BP as bindParentBody() / bindRankForm()
    participant S as S.profile.rankRivals
    participant SV as saveRankRivals() / validateRankInput()
    participant LS as save() → localStorage
    participant RB as rankBoardHtml()（首页/奖励页）

    P->>GP: 点击家长后台 → PIN 校验
    GP->>SP: PIN 通过 → showParentPanel()
    SP->>PV: VIEWS_parent() → parentBody()
    PV->>PV: parentTab 默认 quiz；点 tab 切到 rank
    PV->>PRC: parentBody() 命中 rank 分支 → parentRankCard()
    PRC->>S: 读 rankRivals
    S-->>PRC: 对手数组（默认 4 名）
    PRC-->>PV: 每行 emoji(只读)+名称输入框+积分输入框+删除按钮<br/>+「➕新增对手」「💾保存排行榜」+ 我的只读行
    PV-->>SP: 后台 HTML
    SP->>BP: BIND.parent() → bindParentBody() 命中 rank → bindRankForm()
    BP->>BP: 绑定 data-act=addRival/saveRankRivals、data-delrank
    Note over BP: 家长后台不调用 bindCommon()（会覆盖自定义 onclick）

    P->>BP: 改名称/数值 → 点「💾 保存排行榜」
    BP->>SV: saveRankRivals()
    loop 逐行校验（先全量校验，任一失败即整体拒绝）
        SV->>SV: validateRankInput(name, points)<br/>name trim 后 1-12 字；points 整数 0-999999
        alt 存在非法项
            SV-->>P: toast(原因 + 行号)，不写盘、不重绘（输入框保留原值）
        else 全部合法
            SV->>S: 按 id 写回 name/points（保留 id/emoji）
            SV->>LS: save()
            SV-->>P: toast("排行榜已保存 ✅")
            SV->>SP: showParentPanel({keepScroll:true})
            SP->>PV: 重绘 rank tab（读取新值）
            SP->>SP: #main.scrollTop 还原并 clamp
        end
    end

    P->>GP: 返回首页 go("home") / 进入奖励页 rank 子 tab
    GP->>RB: 首页 VIEWS_home / 奖励页 rewardBody 调用 rankBoardHtml()
    RB->>S: 读回已落盘的 rankRivals
    S-->>RB: 新名称/数值
    RB-->>P: 两处榜单同步显示编辑后结果
```
> 同图存于 `docs/home-rank-sequence-parent.mermaid`。

### 4.3 链路 C：导入导出往返与老存档迁移（R4/R10/R12/A15-A17）

```mermaid
sequenceDiagram
    autonumber
    actor P as 家长
    participant UI as data tab / go()
    participant L as load()
    participant IO as validateImport()
    participant NS as normalizeState()
    participant NR as normalizeRankRivals()
    participant S as S / S.profile.rankRivals
    participant EN as buildEnvelope() version=1

    P->>L: 打开 App（老 localStorage，无 rankRivals）
    L->>NS: normalizeState(JSON.parse(raw))
    NS->>NR: normalizeRankRivals(undefined)
    NR-->>NS: defaultRankRivals()（小算盘/闪电兔/智慧猫/数学龙）
    NS-->>L: S（含默认榜）→ 首页/奖励页正常显示

    P->>UI: 编辑对手后导出备份
    UI->>EN: buildEnvelope(S)
    EN-->>P: JSON（version:1，data.profile.rankRivals 随 S 序列化，checksum 覆盖）

    P->>UI: 清空数据 → 导入该备份
    UI->>IO: validateImport(text)
    IO->>IO: R1-R9 校验 + sanitizeDeep(clean)
    IO->>NS: normalizeState(clean)
    NS->>NR: normalizeRankRivals(clean.profile.rankRivals)
    NR-->>NS: 名称/数值/id 清洗结果（合法值原样保留）
    NS-->>IO: candidate S
    IO-->>UI: ok:true → 写盘 → 回首页
    UI->>S: 两处榜单显示与导出前一致（A15）
```
> 要点：`version` 不 bump（新增 profile 字段向后兼容；`validateImport` 4527 仍拒绝 >1）；checksum 对**净化前** `data` 计算（4536），备份自身一致即通过。

### 4.4 数据结构类图

```mermaid
classDiagram
    direction LR
    class RIVALS {
        <<const>>
        +array constants
    }
    class Rival {
        +string id
        +string name
        +number points
        +string emoji
    }
    class RedeemRecord {
        +string id
        +string status
        +number ts
        +number fulfilledAt
    }
    class Profile {
        +string nickname
        +number totalPoints
        +Rival[] rankRivals
        +RedeemRecord[] pendingRedeems
    }
    class State {
        +Profile profile
        +array records
        +array mistakes
        +array plans
    }
    class Envelope {
        +string format
        +number version
        +State data
        +string checksum
    }
    class BoardOpts {
        +string title
        +string sub
        +string style
        +boolean viewAll
    }
    class ValidationResult {
        +boolean ok
        +string reason
        +string name
        +number points
    }
    class RankDefaults {
        <<module>>
        +defaultRankRivals()
        +normalizeRankName(v)
        +normalizeRankPoints(v)
        +normalizeRankRivals(arr)
        +validateRankInput(name,points)
    }
    class DataIOService {
        <<module>>
        +defaults()
        +normalizeState(o)
        +buildEnvelope(data)
        +sanitizeDeep(v,stats)
        +validateImport(text,ctx)
        +formatExportTime(ts)
    }
    class RankBoardService {
        <<module>>
        +rankBoardHtml(opts)
    }
    class ParentRankService {
        <<module>>
        +parentRankCard()
        +addRankRival()
        +removeRankRival(id)
        +saveRankRivals()
        +bindRankForm()
    }
    class HomeView {
        <<view>>
        +VIEWS_home()
        +BIND_home()
    }
    class RewardsView {
        <<view>>
        +VIEWS_rewards()
        +rewardBody()
        +BIND_rewards()
    }
    class ParentView {
        <<view>>
        +array PARENT_TABS
        +string parentTab
        +parentBody()
        +bindParentBody()
        +showParentPanel(opts)
    }
    class ReviewService {
        <<module>>
        +fulfillRedeem(id)
        +parentReviewCard()
        +bindRedeemReview()
    }
    State *-- Profile
    Profile *-- Rival : rankRivals[0..8]
    Profile *-- RedeemRecord : pendingRedeems[]
    RankDefaults ..> RIVALS : deep copy
    DataIOService ..> State : constructs / migrates
    DataIOService ..> Envelope : version=1
    DataIOService ..> RankDefaults : normalizeRankRivals
    RankBoardService ..> BoardOpts
    RankBoardService ..> Profile : reads
    HomeView ..> RankBoardService : viewAll=true
    RewardsView ..> RankBoardService : custom title
    ParentView ..> ParentRankService : rank tab
    ParentRankService ..> Profile : CRUD by id
    ParentRankService ..> RankDefaults : default emoji
    ParentRankService ..> ValidationResult
    ParentRankService ..> ParentView : keepScroll redraw
    ParentView ..> ReviewService : review tab
    ReviewService ..> DataIOService : formatExportTime
```
> 独立类图存于 `docs/home-rank-class-diagram.mermaid`（基线 `class-diagram.mermaid` 未覆盖）。

---

## 5. 待明确事项（不改 PRD，仅列歧义与建议）

| # | 事项 | 建议（无异议按此执行） |
|---|---|---|
| U-1 | 新增/删除对手会 `showParentPanel` 重绘，**其他行尚未保存的输入会丢失** | 首版接受（与现有 `addPrize`/`removePrize` 行为一致，PRD 未要求草稿保持）；若 QA 提缺陷，再加模块级 `rankDraft` 缓存，不进本次 |
| U-2 | 「查看完整榜单 →」Q6 已拍板「成本低则做」 | 纳入实现（1 个 `data-act` + 1 个 `rewardTab` 赋值）；若工期压缩，删 `viewAll` 传参即可，不影响 P0 |
| U-3 | 对手达到 8 名时「新增」按钮禁用 vs toast | 二者都做（`disabled` + `addRankRival()` 内二次 `toast` 兜底），符合 A14「新增受限」 |
| U-4 | `bindParentBody()` 的 `bindDayDetail()`（5142）删还是留 | 删除（stats 分支已无 `data-day` 行，保留是空操作）；不触碰 `BIND.stats`（5031）独立页 |
| U-5 | 奖励页世界旅行按钮文案/样式 | 严格按 PRD §4：`btn ghost block` + `🗺️ 去世界旅行 →`，不新增 CSS，不随 `rewardTab` 切换消失 |
| U-6 | `fulfilledAt` 是否进 `sanitizeDeep` 白名单 | 不需特殊处理：它是有限数字，`sanitizeDeep`（4477-4497）原样保留；`normalizeState` 不动 `pendingRedeems` |

---

# Part B：任务分解

## 6. 依赖包（Required Packages）

**无新增依赖**。沿用：
- 原生 HTML + 内联 JS（无框架/无构建）；
- `python scripts/make_trial.py` / `python scripts/make_preview.py`（Python 3 标准库，已存在）；
- `node apk/scripts/sync-web.js`（Node 标准库，已存在）。

> 无 `package.json` 变更；无需 `npm install`。

## 7. 任务列表（按依赖顺序，交工程师逐条执行）

> **共 5 条**（团队约定上限 8；按功能层次分组、依赖最简：T02/T03/T04 只依赖 T01，T05 收口）。每条「验收」列映射到 PRD §8 的 A1-A19。

### T01 · 数据层与公共渲染基础设施 〔P0〕
- **依赖**：无
- **源文件/锚点**：`index.html` — RIVALS(827-832) 后加 `defaultRankRivals`；`normalizeRankName/Points/Rivals/validateRankInput`（建议 1208 前）；`defaults()` 1224 后加 `rankRivals`；`normalizeState()` 1303 后加迁移；`rankBoardHtml()`（4047 附近）；`sw.js` 第 2 行 v11→v12。
- **要点**：§3.1-§3.4 全套；`rankBoardHtml` 一次成型（首页/奖励页共用）；`RIVALS` 深拷贝；`normalizeState` 一行迁移；**不动** `validateImport`/`buildEnvelope`/version/`window.__dataIO`。
- **验收**：A15/A16/A17（迁移与往返的地基）；A4（共享渲染函数存在，全代码仅一份 `.rank` 拼串）；A19（sw v12）；A13（校验 helper 行为）。
- **QA 钩子**：`window.__dataIO.normalizeState` 单测：无字段→默认 4 名；非数组/全非法→默认；脏 name/points/重复 id→清洗到合法范围且 ≤8；`buildEnvelope`→`validateImport` 往返 rankRivals 一致。

### T02 · 首页模块重排 + 排行榜卡（含 P2 入口） 〔P0〕
- **依赖**：T01
- **源文件/锚点**：`index.html` — `VIEWS_home()` 2930-3091（头注释 2930-2935、模块块 2966-3086）；`handleAct()` 5411 附近加 `case "goRankBoard"`。
- **要点**：按 §2.2 表重排 6 块；位次 5 插入 `rankBoardHtml({viewAll:true,style:"margin-bottom:14px"})`；hero/横幅/公共指标/页脚原位不动。
- **验收**：A1（DOM 顺序逐项匹配）、A2（hero 与横幅不变）、A3（位次 5 榜单行数=对手+1、降序、🥇🥈🥉、`.rank.me`、`p.totalPoints`）、A4（与奖励页一致）、A18（首页开始练习/兑换/喂食按钮仍可用——`bindCommon` 全局重绑验证）。

### T03 · 奖励页世界旅行入口 + rank 分支共用榜单 〔P0〕
- **依赖**：T01
- **源文件/锚点**：`index.html` — `VIEWS_rewards()` 3928 后插入入口按钮；`rewardBody()` 4037-4045 整段替换为调用 `rankBoardHtml({title:"🏆 本地排行榜",sub:"虚拟对手 · 不联网"})`。
- **要点**：不新增 CSS；5 个子 tab 与 `rewardTab` 切换逻辑一字不改；`data-nav="world"` 走既有 `bindCommon()`（5032-5044 无需改）。
- **验收**：A5（顶部常驻按钮、切 tab 均可见、点击 `curPage==="world"`）、A4（rank 子 tab 行内容与首页逐字一致）、A18（奖励页商城/兑换/喂食无回归）。

### T04 · 家长后台：统计精简 + 排行榜 tab + 兑现时间 〔P0〕
- **依赖**：T01
- **源文件/锚点**：`index.html` — `PARENT_TABS` 4753-4757；`fulfillRedeem()` 4433；新增 `parentRankCard`/`addRankRival`/`removeRankRival`/`saveRankRivals`（4891 附近）；新增 `bindRankForm()`（5078 前）；`parentReviewCard()` 4866；`parentBody()` 4975-4980 + 新 rank 分支；`bindParentBody()` 5133-5146（+rank、删 5142）。
- **要点**：统计分支只 `return parentReportCard();`；rank 分支走 §3.6 严格校验与统一保存；兑现时间走 §3.5 容错；**`VIEWS_stats()` 一字不动**。
- **验收**：A6（统计 tab 仅 1 张学习概览卡、无最近练习等字样）、A7（字段与 PRD §5 一致）、A8（独立统计页完整且逐字未改）、A9（新兑现记录显示 `YYYY-MM-DD HH:mm` 且已落盘）、A10（老记录 `—`+title、不崩）、A11（新 tab 可见、PIN 保护、默认 4 名）、A12（改→存→toast→两榜同步→刷新仍在）、A13（空/13 字/负数/小数/越界被拒、旧值保留）、A14（增删与上限 8）。

### T05 · 四产物同步与全量回归 〔P0〕
- **依赖**：T01、T02、T03、T04
- **源文件/锚点**：`python scripts/make_trial.py` → `python scripts/make_preview.py` → `node apk/scripts/sync-web.js`；核对 `sw.js` 与 `apk/www/sw.js` 均 v12；`trial.html` / `map-preview.html` / `apk/www/index.html` 含本次改动。
- **要点**：生成脚本精确锚点（KEY 行 436、启动行）未被改动；四产物 diff 一致性检查；跑 A1-A19 全表。
- **验收**：A19（四产物同步+sw 更新）、A15/A16/A17（在四产物上复验导入导出与老存档）、A18（计分/星星/经验/成就/世界旅行/错题本主链路无变化、无 JS 报错）、A8（独立统计页逐字一致）。

### 需求 → 任务映射速查

| 需求 | R1 R2 | R3 R4 | R5 | R6 | R7 | R8 R11 R13 | R9 | R10 R12 | R14 R15 | 产物 |
|---|---|---|---|---|---|---|---|---|---|---|
| 任务 | T02 | T01+T02+T03 | T04 | T04(不动) | T04 | T04 | T03 | T01+T05 | T02+T04 | T05 |

## 8. 共享知识 / 跨文件约定（工程师 & QA 必读）

- **数据源唯一**：运行时只读 `S.profile.rankRivals`；`RIVALS` 常量仅作默认源，**禁止**运行时直接读 `RIVALS` 渲染（4038 的 `RIVALS.map` 必须改掉）。
- **渲染唯一**：`.rank` 拼串只在 `rankBoardHtml()` 一处；首页与奖励页都调它；标题/副标题/style/`viewAll` 由 `opts` 控制。
- **校验双轨**：迁移/导入=`normalizeRankRivals`（宽松修复，永不抛错）；家长保存=`validateRankInput`（严格拒绝，整体回滚）。阈值：名称 1-12 字（按码点）、积分 0-999999 整数、对手 ≤8。
- **emoji**：新增对手固定 `⭐`；导入非法值回退 `⭐`；家长不可编辑 emoji；「我」固定 `🙂` 且 `me:true`。
- **排序与奖牌**：`arr.sort((a,b)=>b.points-a.points)`；前三名 🥇🥈🥉，其余数字；「我」行 class `rank me`。
- **时间**：格式统一 `YYYY-MM-DD HH:mm`，复用 `formatExportTime`（4498）；**不用** `fmtDate`（1351，输出 M/D）；老记录 `—`+`title="老记录未记录兑现时间"`；`fulfilledAt` 不回填。
- **导入导出**：信封 `version:1` **不 bump**；`checksum` 对净化前 data 计算（4536），`rankRivals` 随 `S` 自动序列化；`validateImport` 已调 `normalizeState`，本次不改校验管线。
- **家长后台绑定**：`BIND.parent` 不调用 `bindCommon()`（5047-5048）；rank 分支用 `bindRankForm()` 显式绑；重绘统一 `showParentPanel({keepScroll:true})`。
- **禁改锚点**：`var KEY = "math_adventure_v1";`（436）与 `load();applySkin();rollDate();updateHeader();go("home");_warmVoice();`（启动行）一字不改，否则三命令生成失败。
- **版本**：根 `sw.js` v12；`apk/www/sw.js` 由同步脚本复制；四产物均由 `index.html` 生成，不手改产物。

## 9. 任务依赖图

```mermaid
graph LR
    T01["T01 数据层+公共渲染<br/>rankRivals 迁移 / rankBoardHtml / sw v12"]
    T02["T02 首页重排+排行榜卡<br/>含 P2 查看完整榜单"]
    T03["T03 奖励页入口+rank 共用"]
    T04["T04 家长后台<br/>统计精简/rank tab/兑现时间"]
    T05["T05 四产物同步+全量回归"]
    T01 --> T02
    T01 --> T03
    T01 --> T04
    T02 --> T05
    T03 --> T05
    T04 --> T05
```
> T02/T03/T04 三者互不依赖，可并行实现；T05 必须最后收口。

## 10. 风险与回归面

### 10.1 绝不触碰的既有链路（改了即回归失败）

| 链路 | 锚点 | 保护动作 |
|---|---|---|
| 独立统计页 `VIEWS_stats()` 全文 | 起于 3757（止于 3926 `VIEWS_rewards` 之前） | 家长 stats 分支只**不调用**它；函数体一字不改（A8） |
| 计分/星星/经验/成就/世界旅行/每日目标 | `startSession`/`finishSession`/`travelDefaults` 等 | 排行榜只读 `totalPoints`，不写任何计分字段 |
| 普通/自定义出题、错题本、语音音效 | `VIEWS_setup`/`BIND.setup`/`SFX` | 无交叉；`quickstart` data-act 由 `bindCommon` 继续可用 |
| 数据导入导出校验管线 | 4471-4571 | 仅靠 `normalizeState` 新增一行覆盖；version/checksum/R1-R10 全不动 |
| 生成脚本精确锚点 | 436 KEY 行、启动行 | 不格式化、不改字符串 |

### 10.2 最高风险点（实现时逐条自检）

1. **模块搬移后按钮失效** → 已查清：`bindCommon()`（5304-5308）在 `innerHTML` 后对全 document 重绑 `data-nav/data-act/data-redeem`，**与 DOM 顺序无关**；`BIND.home`（5012）即 `bindCommon`；`checkPrizeNotify`（2838）在渲染后。搬移后验证「🚀 开始练习 / 兑换 / 喂食 / 去世界旅行 / 打开仓库」5 类按钮。
2. **`keepScroll` 回归** → 仅家长后台使用（4330-4348）；rank 的增/删/存统一 `showParentPanel({keepScroll:true})`，删除行后内容变矮由 4339-4344 clamp 处理；首页重排不涉及。
3. **两榜漂移** → 必须确认 4038 的 `RIVALS.map` 已删除、4043 拼串已迁出；全局搜索 `.rank` 只应在 CSS 与 `rankBoardHtml` 出现。
4. **兑现时间老记录崩/伪造** → `formatExportTime` 对非法值返回 `""`，展示层强制 `—`；绝不写 `normalizeState` 回填；`rejected` 行仍显示原 `r.status`（4866 的 else 分支保留）。
5. **导入往返丢 rankRivals** → `defaults()` 必须真的加 `rankRivals`（否则 `Object.assign` 无来源）；`normalizeRankRivals` 必须幂等（合法值原样返回）；checksum 覆盖整个 `data`，编辑后导出自带新 checksum。
6. **PWA 缓存旧版** → sw 未 bump 或 `apk/www/sw.js` 未同步会导致「本地好了、装上还是旧的」；T05 双验。
7. **家长 tab 绑定覆盖** → rank 分支若误调 `bindCommon()`，会把 `data-act=saveRankRivals` 覆盖成 `handleAct`（无对应 case）导致保存失效；严格按 §3.6 用 `bindRankForm()`。

### 10.3 回归验证方法（QA 可直接落地）

- **DOM 顺序**：jsdom 加载首页，`#view .card` / `.hero` 文本节点按 §2.2 表断言 8 项顺序。
- **榜单一致性**：分别取首页 `.rank` 与奖励页 rank 子 tab `.rank` 的 `outerHTML` 序列，断言相等（A4）。
- **迁移单测**：`window.__dataIO.normalizeState` 喂 4 类入参（无字段 / 非数组 / 全非法 / 重复 id+越界值），断言默认 4 名、合法范围、id 唯一、≤8。
- **往返单测**：`buildEnvelope(S)` → `validateImport(JSON.stringify(env))` → 断言 `result.ok===true` 且 `result.candidate.profile.rankRivals` 与编辑后逐字段相等。
- **兑现时间**：构造 `fulfilledAt` 缺失 / NaN / 合法三种记录，断言 `—`+title / `—`+title / `YYYY-MM-DD HH:mm`。
- **生成产物**：三命令后 `grep -c "rankRivals" trial.html map-preview.html apk/www/index.html` 均 >0；`grep "math-adventure-v12" sw.js apk/www/sw.js` 各 1 处。
- **红线**：`git diff f392604 -- index.html` 中 `VIEWS_stats()` 函数体 0 变更；计分相关函数 0 变更。

### 10.4 P1/P2 取舍（对齐主理人拍板）

- P0（R1-R10）全部进 T01-T05；P1（R11-R13）随 T01（校验/迁移）与 T04（增删改查）完成；R12 老存档兼容随 T01。
- P2：R14（查看完整榜单）已纳入 T02（成本低）；R15（时间格式 helper）复用 `formatExportTime` 已达成。
- 若工期压缩：唯一可裁剪项为 `viewAll` 传参 + `case "goRankBoard"`（删掉不影响任何 P0 验收）。
