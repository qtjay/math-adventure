# -*- coding: utf-8 -*-
"""第15期：出题设置页改版 + 默认出题方案。

1) 「👨‍👩‍👧 家长设置」（每日目标 + 保存出题方案）整张卡移到页面最顶部、全宽。
2) 移除年级预设 UI（GRADES / condFromGrade 仍作为内部默认条件保留，不再暴露给孩子/家长点选）。
3) 方案可「存为默认」：保存时勾选，或在方案列表里设/取消默认。
   首页「🚀 开始练习」直接套用默认方案的出题配置；设置页底部按钮仍按当前界面设置出题。
   默认方案 id 存 S.defaultPlanId（老存档兼容补 null），删除方案时自动清理指向。
"""
import io

SRC = "index.html"
h = io.open(SRC, encoding="utf-8").read()


def rep(old, new, tag):
    global h
    n = h.count(old)
    assert n == 1, "%s：期望 1 处，实际 %d 处" % (tag, n)
    h = h.replace(old, new, 1)


# ---------- 1. 存档字段 ----------
rep('''    records:[],mistakes:[],plans:[],lastCondition:null,createdAt:Date.now()''',
    '''    records:[],mistakes:[],plans:[],defaultPlanId:null,lastCondition:null,createdAt:Date.now()''',
    "defaults 增加 defaultPlanId")

rep('''    S={profile:Object.assign({},d.profile,o.profile||{}),
       records:o.records||[],mistakes:o.mistakes||[],plans:o.plans||[],
       lastCondition:o.lastCondition||null,createdAt:o.createdAt||Date.now()};''',
    '''    S={profile:Object.assign({},d.profile,o.profile||{}),
       records:o.records||[],mistakes:o.mistakes||[],plans:o.plans||[],
       defaultPlanId:o.defaultPlanId||null,
       lastCondition:o.lastCondition||null,createdAt:o.createdAt||Date.now()};''',
    "load 兼容老存档 defaultPlanId")


# ---------- 2. 默认方案 helper + 方案列表 ----------
OLD_PLAN_LIST = '''function planListHtml(){
  if(!S.plans.length)return '<div class="tiny muted">还没有保存的方案，设定好条件后可以保存复用</div>';
  return S.plans.map(function(p){
    var pc=normalizeCond(p.cond);
    return '<div class="item"><div class="ic-box" style="background:var(--brand-l)">📐</div><div class="grow"><div class="t1">'+esc(p.name)+'</div><div class="t2">'+pc.count+"题 · "+(pc.termCount===3?"三数":"两数")+" · "+pc.ops.join(" ")+(pc.focusNum?" · 专项 "+pc.focusNum+"（含结果）":"")+(pc.ansMin||pc.ansMax?" · 答案 "+(pc.ansMin||0)+"~"+(pc.ansMax||"不限"):"")+" · "+pc.min+"~"+pc.max+"</div></div>"
      +'<button class="btn sm ghost" data-use="'+p.id+'">使用</button><button class="btn sm ghost" data-del="'+p.id+'">✕</button></div>';
  }).join("");
}'''

NEW_PLAN_LIST = '''/* 第15期：默认出题方案。首页「开始练习」直接套用；设置页仍按当前界面设置出题 */
function defaultPlan(){
  if(!S||!S.defaultPlanId||!Array.isArray(S.plans))return null;
  for(var i=0;i<S.plans.length;i++){if(S.plans[i]&&S.plans[i].id===S.defaultPlanId)return S.plans[i]}
  return null;
}
function defaultCond(){
  var p=defaultPlan();
  return p?normalizeCond(Object.assign({},p.cond)):normalizeCond(S.lastCondition||condFromGrade(GRADES[0],10));
}
function defaultPlanTipHtml(){
  var p=defaultPlan();
  return p?'⭐ 当前默认方案「<b>'+esc(p.name)+'</b>」：首页「开始练习」直接套用；这里按上面当前设置出题'
         :'把常用配置「设为默认」，首页点「开始练习」就会直接套用';
}
function refreshPlanUI(){
  var pl=$("#planList");if(pl)pl.innerHTML=planListHtml();
  document.querySelectorAll("[data-default-tip]").forEach(function(el){el.innerHTML=defaultPlanTipHtml()});
  bindPlanList();
}
function bindPlanList(){
  document.querySelectorAll("[data-use]").forEach(function(b){b.onclick=function(){
    var p=S.plans.filter(function(x){return x.id===b.getAttribute("data-use")})[0];
    if(p){S.lastCondition=Object.assign({},p.cond);save();go("setup");toast("已载入方案「"+p.name+"」")}
  }});
  document.querySelectorAll("[data-default]").forEach(function(b){b.onclick=function(){
    var id=b.getAttribute("data-default");
    if(S.defaultPlanId===id){S.defaultPlanId=null;toast("已取消默认方案")}
    else{
      var p=S.plans.filter(function(x){return x.id===id})[0];if(!p)return;
      S.defaultPlanId=id;S.lastCondition=Object.assign({},p.cond);
      toast("⭐ 已设为默认方案「"+p.name+"」，首页「开始练习」将直接套用");
    }
    save();refreshPlanUI();
  }});
  document.querySelectorAll("[data-del]").forEach(function(b){b.onclick=function(){
    var id=b.getAttribute("data-del");
    S.plans=S.plans.filter(function(x){return x.id!==id});
    if(S.defaultPlanId===id)S.defaultPlanId=null;
    save();refreshPlanUI();toast("方案已删除");
  }});
}
function planListHtml(){
  if(!S.plans.length)return '<div class="tiny muted">还没有保存的方案，设定好条件后可以保存复用</div>';
  return S.plans.map(function(p){
    var pc=normalizeCond(p.cond);
    var isDef=S.defaultPlanId===p.id;
    return '<div class="item"><div class="ic-box" style="background:var(--brand-l)">'+(isDef?"⭐":"📐")+'</div><div class="grow"><div class="t1">'+esc(p.name)+(isDef?' <span class="hint">默认</span>':'')+'</div><div class="t2">'+pc.count+"题 · "+(pc.termCount===3?"三数":"两数")+" · "+pc.ops.join(" ")+(pc.focusNum?" · 专项 "+pc.focusNum+"（含结果）":"")+(pc.ansMin||pc.ansMax?" · 答案 "+(pc.ansMin||0)+"~"+(pc.ansMax||"不限"):"")+" · "+pc.min+"~"+pc.max+"</div></div>"
      +'<button class="btn sm ghost" data-use="'+p.id+'">使用</button>'
      +'<button class="btn sm ghost" data-default="'+p.id+'">'+(isDef?"取消默认":"设为默认")+'</button>'
      +'<button class="btn sm ghost" data-del="'+p.id+'">✕</button></div>';
  }).join("");
}'''
rep(OLD_PLAN_LIST, NEW_PLAN_LIST, "默认方案 helper + 方案列表")


# ---------- 3. 出题设置页：家长设置置顶 + 移除年级预设 ----------
rep('''  h+='<input type="hidden" id="cTermCount" value="'+n+'">';
  h+='<div class="cols"><div>';''',
    '''  h+='<input type="hidden" id="cTermCount" value="'+n+'">';
  /* ===== 第15期：家长设置 + 保存方案 全宽置顶 ===== */
  h+='<div class="card"><div class="label">👨‍👩‍👧 家长设置 · 保存方案</div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">每日目标</div>'
    +'<div class="row" style="gap:10px"><input type="number" id="dailyGoalInput" value="'+((S.profile&&S.profile.dailyGoal)||100)+'" min="20" max="200" style="width:100px;flex:none"><span class="muted small">题/天（20-200）</span>'
    +'<button class="btn sm primary" data-act="saveGoal">保存</button></div>'
    +'<div class="tiny muted" style="margin-top:6px">达标可领汽油、食物，并解锁虚拟奖品兑换</div>';
  h+='<div class="divider"></div><div class="label">保存出题方案</div>'
    +'<div class="row" style="gap:8px;margin-bottom:8px"><input type="text" id="planName" placeholder="给这套条件起个名字" maxlength="16"><button class="btn sm blue" data-act="savePlan">保存方案</button></div>'
    +'<label class="tiny muted" style="display:flex;align-items:center;gap:6px;margin-bottom:8px"><input type="checkbox" id="planDefault" style="width:auto"> ⭐ 同时设为默认方案</label>'
    +'<div class="tiny muted" data-default-tip style="margin-bottom:8px">'+defaultPlanTipHtml()+'</div>'
    +'<div id="planList">'+planListHtml()+"</div></div>";
  h+='<div class="cols"><div>';''',
    "家长设置卡全宽置顶")

rep('''  /* ===== 左列 1：题目结构（年级预设 + 运算数个数） ===== */
  h+='<div class="card"><div class="label">📚 题目结构</div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">快速选择年级预设</div><div class="opts">';
  GRADES.forEach(function(g){h+='<button class="opt" data-grade="'+g.id+'" style="font-size:13px">'+g.name+"</button>"});
  h+='</div><div class="divider"></div><div class="label">运算数个数</div><div class="opts" id="termOpts">'
    +'<button class="opt'+(n===2?" on":"")+'" data-term="2">2 个数（a ± b）</button>'
    +'<button class="opt'+(n===3?" on":"")+'" data-term="3">3 个数（a ± b ± c）</button></div>'
    +'<div class="tiny muted" style="margin-top:8px">三个数时严格从左到右计算，如 2 + 4 - 6 = 0；点击预设会自动填充数值范围</div></div>';''',
    '''  /* ===== 左列 1：题目结构（第15期：年级预设已移除，只保留运算数个数） ===== */
  h+='<div class="card"><div class="label">📚 题目结构</div>';
  h+='<div class="label">运算数个数</div><div class="opts" id="termOpts">'
    +'<button class="opt'+(n===2?" on":"")+'" data-term="2">2 个数（a ± b）</button>'
    +'<button class="opt'+(n===3?" on":"")+'" data-term="3">3 个数（a ± b ± c）</button></div>'
    +'<div class="tiny muted" style="margin-top:8px">三个数时严格从左到右计算，如 2 + 4 - 6 = 0</div></div>';''',
    "移除年级预设 UI")

rep('''  /* ===== 右列 2：家长设置（每日目标 + 方案） ===== */
  h+='<div class="card"><div class="label">👨‍👩‍👧 家长设置</div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">每日目标</div>'
    +'<div class="row" style="gap:10px"><input type="number" id="dailyGoalInput" value="'+((S.profile&&S.profile.dailyGoal)||100)+'" min="20" max="200" style="width:100px;flex:none"><span class="muted small">题/天（20-200）</span>'
    +'<button class="btn sm primary" data-act="saveGoal">保存</button></div>'
    +'<div class="tiny muted" style="margin-top:6px">达标可领汽油、食物，并解锁虚拟奖品兑换</div>';
  h+='<div class="divider"></div><div class="label">保存出题方案</div>'
    +'<div class="row" style="gap:8px;margin-bottom:10px"><input type="text" id="planName" placeholder="给这套条件起个名字" maxlength="16"><button class="btn sm blue" data-act="savePlan">保存方案</button></div>'
    +'<div id="planList">'+planListHtml()+"</div></div>";''',
    '''  /* 第15期：家长设置 + 保存方案已移到页面最顶部（全宽），此处不再重复 */''',
    "删掉右列旧家长卡")

rep('''  h+='<button class="btn primary block" data-act="start" style="min-height:58px;font-size:17px;margin-top:14px">🚀 开始练习</button>';
  h+='<div class="tiny muted center" style="margin-top:10px">所有数据仅保存在本机，不联网、不上传</div>';''',
    '''  h+='<button class="btn primary block" data-act="start" style="min-height:58px;font-size:17px;margin-top:14px">🚀 开始练习</button>';
  h+='<div class="tiny muted center" data-default-tip style="margin-top:6px">'+defaultPlanTipHtml()+'</div>';
  h+='<div class="tiny muted center" style="margin-top:10px">所有数据仅保存在本机，不联网、不上传</div>';''',
    "底部默认方案提示")


# ---------- 4. BIND.setup：删年级绑定、方案列表统一绑定 ----------
rep('''  document.querySelectorAll("[data-grade]").forEach(function(b){b.onclick=function(){
    var g=GRADES.filter(function(x){return x.id==parseInt(b.getAttribute("data-grade"),10)})[0];
    var nc=condFromGrade(g,parseInt($("#cCount").value,10)||10);
    S.lastCondition=nc;save();go("setup");toast("已载入「"+g.name+"」预设：" +g.desc);
  }});
  /* 第10期：全局「默认运算类型」控件已删，运算类型由逐位 [data-slot] 控制 */''',
    '''  /* 第15期：年级预设已移除，不再有 [data-grade] 绑定 */
  /* 第10期：全局「默认运算类型」控件已删，运算类型由逐位 [data-slot] 控制 */''',
    "删年级预设绑定")

rep('''  document.querySelectorAll("[data-use]").forEach(function(b){b.onclick=function(){
    var p=S.plans.filter(function(x){return x.id===b.getAttribute("data-use")})[0];
    if(p){S.lastCondition=Object.assign({},p.cond);save();go("setup");toast("已载入方案「"+p.name+"」")}
  }});
  document.querySelectorAll("[data-del]").forEach(function(b){b.onclick=function(){
    S.plans=S.plans.filter(function(x){return x.id!==b.getAttribute("data-del")});save();$("#planList").innerHTML=planListHtml();BIND.setupPlanDel();toast("方案已删除");
  }});
  bindCommon();
};
BIND.setupPlanDel=function(){
  document.querySelectorAll("[data-use]").forEach(function(b){b.onclick=function(){
    var p=S.plans.filter(function(x){return x.id===b.getAttribute("data-use")})[0];
    if(p){S.lastCondition=Object.assign({},p.cond);save();go("setup")}
  }});
  document.querySelectorAll("[data-del]").forEach(function(b){b.onclick=function(){
    S.plans=S.plans.filter(function(x){return x.id!==b.getAttribute("data-del")});save();$("#planList").innerHTML=planListHtml();BIND.setupPlanDel();
  }});
};''',
    '''  bindPlanList();   /* 第15期：使用 / 设为默认 / 删除统一绑定 */
  bindCommon();
};
BIND.setupPlanDel=function(){bindPlanList()};''',
    "方案列表绑定统一到 bindPlanList")


# ---------- 5. handleAct：quickstart 套默认方案；savePlan 支持设为默认 ----------
rep('''    case "quickstart":
      rollDate();
      var c=S.lastCondition||condFromGrade(GRADES[0],10);
      startSession(normalizeCond(c),"normal");break;''',
    '''    case "quickstart":
      rollDate();
      startSession(defaultCond(),"normal");break;   /* 第15期：有默认方案就直接套用 */''',
    "首页开始练习套用默认方案")

rep('''    case "savePlan":
      var name=$("#planName").value.trim();
      if(!name){toast("先给方案起个名字吧");return}
      var c3=readCond();
      S.plans.push({id:"p"+Date.now(),name:name,cond:c3,createdAt:Date.now()});save();
      $("#planList").innerHTML=planListHtml();BIND.setupPlanDel();toast("✅ 方案「"+esc(name)+"」已保存");
      break;''',
    '''    case "savePlan":
      var name=$("#planName").value.trim();
      if(!name){toast("先给方案起个名字吧");return}
      var c3=readCond();
      var asDefault=!!($("#planDefault")&&$("#planDefault").checked);
      var pid="p"+Date.now();
      S.plans.push({id:pid,name:name,cond:c3,createdAt:Date.now()});
      if(asDefault){S.defaultPlanId=pid;S.lastCondition=Object.assign({},c3)}
      save();refreshPlanUI();
      toast(asDefault?"✅ 已保存并设为默认方案「"+esc(name)+"」":"✅ 方案「"+esc(name)+"」已保存");
      break;''',
    "保存方案支持设为默认")

io.open(SRC, "w", encoding="utf-8").write(h)
print("已更新 index.html：家长设置置顶 / 年级预设移除 / 方案可设为默认并供首页直接套用")
