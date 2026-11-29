# -*- coding: utf-8 -*-
"""首页顺序重排 + 导航精简（只改 index.html）

用户要求：
1. 每日目标进度并入「今日任务」卡（删除独立 3.1 卡）
2. 实物奖品进度提到第 2 位、世界旅行进度排第 3、今日做题情况放最后
3. 左侧导航删「旅行」标签；「出题」「统计」标签移入家长模块（家长后台加跳转入口）
"""
import io, re

p = "index.html"
s = io.open(p, encoding="utf-8").read()
orig = s

# ---------- 1) NAV：删 world / setup / stats ----------
old_nav = '''var NAV=[
  {id:"home",name:"首页",icon:"🏠"},
  {id:"world",name:"旅行",icon:"🗺️"},
  {id:"setup",name:"出题",icon:"⚙️"},
  {id:"mistakes",name:"错题",icon:"📕"},
  {id:"stats",name:"统计",icon:"📊"},
  {id:"rewards",name:"奖励",icon:"🎁"},
  {id:"parent",name:"家长",icon:"🔒"}
];'''
new_nav = '''var NAV=[
  {id:"home",name:"首页",icon:"🏠"},
  {id:"mistakes",name:"错题",icon:"📕"},
  {id:"rewards",name:"奖励",icon:"🎁"},
  {id:"parent",name:"家长",icon:"🔒"}
];
/* 说明：「旅行」标签已删除（从首页「世界旅行进度」卡进入）；
   「出题」「统计」标签已移入家长后台（PIN 保护后可见）。页面本身仍保留在 VIEWS 映射里。 */'''
assert old_nav in s, "NAV 定义未匹配"
s = s.replace(old_nav, new_nav, 1)
print("1) NAV 7 项 -> 4 项（删 world/setup/stats）")

# ---------- 2) renderNav：高亮回退覆盖所有非 NAV 页面 ----------
old_rn = '''  /* 仓库是首页的独立子页面，不进主导航；高亮回退到上一个主导航项（通常是首页） */
  if(curPage==="bag"){
    active="home";
    for(var i=navHistory.length-2;i>=0;i--){
      if(NAV.some(function(n){return n.id===navHistory[i]})){active=navHistory[i];break}
    }
  }'''
new_rn = '''  /* 不在主导航里的页面（bag / world / setup / stats / practice / result）：
     高亮回退到上一个主导航项（通常是首页），避免所有导航项都不高亮 */
  if(!NAV.some(function(n){return n.id===curPage})){
    active="home";
    for(var i=navHistory.length-2;i>=0;i--){
      if(NAV.some(function(n){return n.id===navHistory[i]})){active=navHistory[i];break}
    }
  }'''
assert old_rn in s, "renderNav 回退段未匹配"
s = s.replace(old_rn, new_rn, 1)
print("2) renderNav 高亮回退覆盖 world/setup/stats")

# ---------- 3) 家长后台：加「出题设置 / 详细统计」跳转入口 ----------
old_rep = '''  h+='<div class="tiny muted" style="margin-top:8px">等级经验积分：'+p.totalPoints+' · 等级：Lv.'+p.level+'</div>';
  h+='</div>';
  /* 修改密码 */'''
new_rep = '''  h+='<div class="tiny muted" style="margin-top:8px">等级经验积分：'+p.totalPoints+' · 等级：Lv.'+p.level+'</div>';
  h+='<div class="row wrap" style="gap:8px;margin-top:10px">'
    +'<button class="btn sm ghost" data-nav="setup">⚙️ 出题设置</button>'
    +'<button class="btn sm ghost" data-nav="stats">📊 详细统计</button></div>';
  h+='</div>';
  /* 修改密码 */'''
assert old_rep in s, "家长报告卡未匹配"
s = s.replace(old_rep, new_rep, 1)
print("3) 家长后台「学习报告」卡加入出题设置/详细统计入口")

# ---------- 4) BIND.parent：单独绑定 [data-nav]（不能调 bindCommon，会覆盖已有 data-act onclick） ----------
old_bind = '''  var cpBtn=document.querySelector('[data-act="changePin"]');
  if(cpBtn)cpBtn.onclick=function(){changePin()};
};'''
new_bind = '''  var cpBtn=document.querySelector('[data-act="changePin"]');
  if(cpBtn)cpBtn.onclick=function(){changePin()};
  /* 家长后台的页面跳转入口（出题设置 / 详细统计）；
     只绑定 data-nav，不调用 bindCommon（它会覆盖上面 saveGoal / addPrize 等自定义 onclick） */
  document.querySelectorAll("[data-nav]").forEach(function(b){
    if(!b.onclick)b.onclick=function(){go(b.getAttribute("data-nav"))};
  });
};'''
assert old_bind in s, "BIND.parent 尾部未匹配"
s = s.replace(old_bind, new_bind, 1)
print("4) BIND.parent 绑定家长后台 data-nav 跳转")

# ---------- 5) 重写 VIEWS_home：新顺序 + 3.1 并入今日任务 ----------
start = s.index("VIEWS_home=function(){")
end = s.index("\nfunction stat(v,l,c)", start)
new_home = r'''VIEWS_home=function(){
  var p=S.profile,st=petStage(),pet=PET_STAGES[st];
  var lvPct=Math.round(xpInLevel(p.xp)/300*100);
  var streakVal=p.streak||0;
  var h="";
  /* 公共指标前置，供各卡片复用（顺序调整后不产生依赖问题） */
  var tAns=p.todayAnswered||0,tCor=p.todayCorrect||0,tWrong=Math.max(0,tAns-tCor);
  var tAcc=tAns?Math.round(tCor/tAns*100):0,tStars=p.todayStars||0;
  var goal=p.dailyGoal||100;
  var goalPct=clamp(Math.round(tAns/goal*100),0,100);
  var goalLeft=Math.max(0,goal-tAns);
  var goalReached=!!p.dailyGoalReached||goalPct>=100;
  var tT=p.travel||travelDefaults(),tVisited=Object.keys(tT.visited||{}).length;
  var canTravel=!!p.dailyGoalReached&&!tT.pickedToday;
  var travelPct=(p.dailyGoalReached||tT.pickedToday)?100:goalPct;
  /* [顶部] 达标横幅：只提示尚未提交申请 / 未兑现的奖品，提交后横幅自动消失（原样保留，置于 hero 之前） */
  var readyPrizes=redeemReadyPrizes(p).filter(function(pr){return !prizeHasPending(p,pr)});
  if(readyPrizes.length){
    var readyNames=readyPrizes.map(function(pr){return "「"+esc(pr.name)+"」"}).join("、");
    h+='<div class="redeem-banner"><div class="rb-title">🎉 可以兑换'+readyNames+'啦！</div>'
      +'<div class="rb-sub">这些实物奖品的星星已经攒够，快去奖励中心找家长兑换吧～</div>'
      +'<button class="btn primary block" data-act="goPrizeCenter">去兑换 →</button></div>';
  }
  /* 【1】开始练习 */
  h+='<div class="hero" style="margin-bottom:14px"><h2>你好，'+esc(p.nickname)+'！👋</h2><p>今天也来一场算术冒险吧～</p><button class="btn" data-act="quickstart">🚀 开始练习</button></div>';
  /* 【2】实物奖品进度（原 3.3 橱窗，提到第二位）：逐件独立起算，内容不变 */
  if(p.prizes&&p.prizes.length){
    h+='<div class="card" style="margin-bottom:14px">';
    h+='<div class="sec-title">🎁 实物奖品进度 <span class="st-sub">奖品橱窗 · 每件奖品自设置日起单独计算</span></div>';
    p.prizes.forEach(function(pr){
      var hasPending=prizeHasPending(p,pr);
      var prCost=prizeCost(pr),prProg=prizeProgress(pr,p),prBase=prizeBase(pr);
      var pct=clamp(Math.round(prProg/prCost*100),0,100);
      h+='<div class="item"><div class="ic-box" style="background:var(--brand-l);font-size:26px">'+esc(pr.icon)+'</div>';
      h+='<div class="grow"><div class="t1">'+esc(pr.name)+'</div><div class="t2">'+esc(pr.desc||"")+' · 需 '+prCost+'⭐ · 起算基准 '+prBase+'⭐</div>';
      h+='<div class="mastery"><div class="bar"><i style="width:'+pct+'%;background:var(--brand)"></i></div><span class="tiny muted" style="width:54px;text-align:right">'+prProg+'/'+prCost+'⭐</span></div></div>';
      if(hasPending)h+='<span class="tag gray">申请中</span>';
      else if(prProg>=prCost)h+='<button class="btn sm primary" data-redeem="'+esc(pr.id)+'">兑换</button>';
      else h+='<span class="tag gray">还差'+(prCost-prProg)+'⭐</span>';
      h+='</div>';
    });
    h+='</div>';
  }else{
    h+='<div class="card" style="margin-bottom:14px"><div class="sec-title">🎁 实物奖品进度</div>'
      +'<div class="tiny muted">请家长在后台设置实物奖品 🎁</div></div>';
  }
  /* 【3】世界旅行进度（原 3.2，排第三）：达标领到汽油且今日未点亮 = 进度满、可去旅行；点亮后显示已完成 */
  h+='<div class="card" style="margin-bottom:14px"><div class="sec-title">🗺️ 世界旅行进度 <span class="st-sub">已点亮 '+tVisited+'/'+CITIES.length+' 地点</span></div>';
  h+='<div class="row" style="gap:10px;margin:8px 0">'
    +'<div class="stat" style="flex:1"><div class="sv" style="color:var(--brand-d)">'+(tT.gas||0)+'</div><div class="sl">⛽ 汽油</div></div>'
    +'<div class="stat" style="flex:1"><div class="sv" style="color:var(--blue)">'+(tT.tickets||0)+'</div><div class="sl">✈️ 机票</div></div>'
    +'<div class="stat" style="flex:1"><div class="sv" style="color:var(--green)">'+tVisited+'</div><div class="sl">📍 已点亮</div></div></div>';
  h+='<div class="row between" style="margin-bottom:6px"><span class="small">'+(tT.pickedToday?"✅ 今日已点亮，明天继续":(canTravel?"⛽ 已领汽油，今日可点亮 1 处":"还差 "+goalLeft+" 题达标领汽油"))+'</span><b style="font-size:18px;color:var(--brand-d)">'+travelPct+'%</b></div>';
  h+='<div class="big-progress"><i style="width:'+travelPct+'%"></i></div>';
  h+='<div class="tiny muted" style="margin:8px 0 10px">'+(tT.pickedToday?"今日足迹已记下啦，明天再来点亮新地点 🌍":(canTravel?"进度已满，出发去点亮新地点吧！":"完成每日目标领 1 桶汽油，就能去世界地图点亮新地点"))+'</div>';
  h+='<button class="btn '+(canTravel?"primary":"ghost")+' block" data-nav="world">'+(canTravel?"🗺️ 去旅行 →":"🗺️ 查看世界地图")+'</button></div>';
  /* 【4】两列并排：今日任务（并入每日目标进度）| 我的伙伴（食物 + 首页喂食） */
  h+='<div class="cols">';
  h+='<div>';
  h+='<div class="card"><div class="sec-title">✅ 今日任务 <span class="st-sub">含每日目标进度 · 每天 0 点重置</span></div>';
  /* 每日目标进度已并入本卡（原独立 3.1 卡删除）：满后链接去星星商城兑换虚拟奖品 */
  h+='<div class="row between" style="margin-bottom:6px"><span class="small">🎯 每日目标 '+tAns+' / '+goal+' 题'+(goalReached?" · ✅ 已达标":" · 还差 "+goalLeft+" 题")+'</span><b style="font-size:14px;color:var(--brand-d)">'+goalPct+'%</b></div>';
  h+='<div class="big-progress"><i style="width:'+goalPct+'%"></i></div>';
  if(goalReached){
    h+='<div class="tiny muted" style="margin:8px 0 0">✅ 今日已达标，去星星商城挑一件喜欢的虚拟奖品吧！</div>';
    h+='<button class="btn sm primary block" style="margin:8px 0 12px" data-act="goShop">🛒 去兑换虚拟奖品 →</button>';
  }else{
    h+='<div class="tiny muted" style="margin:8px 0 12px">完成今日目标即可兑换虚拟奖品 🛒</div>';
  }
  DAILY_TASKS.forEach(function(t){
    var v=p[t.key]||0,done=!!p.taskClaimed[t.id],pct=clamp(v/t.target*100,0,100);
    h+='<div style="margin-bottom:11px"><div class="row between small"><span>'+(done?"✅ ":"")+t.name+"</span><span class='muted'>"+Math.min(v,t.target)+"/"+t.target+"</span></div>"
      +'<div class="progress" style="height:7px;margin-top:6px"><i style="width:'+pct+'%"></i></div></div>';
  });
  h+='</div></div>';
  h+='<div>';
  var foodN=(typeof p.food==="number"&&isFinite(p.food)&&p.food>0)?Math.floor(p.food):0;
  h+='<div class="card"><div class="sec-title">🐾 我的伙伴 <span class="st-sub">Lv.'+p.level+" · "+lvPct+"%</span></div>"
    +'<div class="petbox"><div class="pet">'+petSvg(st)+"</div><div class='grow'><b>"+pet.name+"</b><div class='tiny muted' style='margin:3px 0 8px'>"+pet.desc+"</div>"
    +'<div class="progress"><i style="width:'+clamp((p.petXp%60)/60*100,4,100)+'%"></i></div>'
    +'<div class="tiny muted" style="margin-top:5px">成长值 '+(p.petXp%60)+"/60</div></div></div>"
    +'<div class="divider"></div>'
    +'<div class="row between" style="margin-bottom:8px"><span class="small">🍖 食物 ×'+foodN+'</span><span class="tiny muted">'+(foodN>0?"点喂食陪伴它长大":"完成每日目标可领食物")+'</span></div>'
    +'<button class="btn '+(foodN>0?"primary":"ghost")+' block" data-act="feed">🍖 喂食（消耗 1 份食物，+15 成长值）</button>'
    +'<div class="divider"></div><div class="progress"><i style="width:'+lvPct+'%"></i></div>'
    +'<div class="row between tiny muted" style="margin-top:6px"><span>等级进度</span><span>'+p.xp+" XP</span></div></div>";
  h+='</div></div>';
  /* 【5】里程碑（成就墙，保留） */
  var miles=[{icon:"🎖️",name:"百题勇士",cur:p.totalAnswered,tgt:100},{icon:"🏅",name:"五百题",cur:p.totalAnswered,tgt:500},{icon:"🥇",name:"千题英雄",cur:p.totalAnswered,tgt:1000},{icon:"📅",name:"坚持一周",cur:streakVal,tgt:7},{icon:"🗓️",name:"月度坚持",cur:streakVal,tgt:30},{icon:"💎",name:"百日传奇",cur:streakVal,tgt:100}];
  h+='<div class="card" style="margin-bottom:14px"><div class="sec-title">🏆 里程碑</div>';
  h+='<div class="ach-grid">';
  miles.forEach(function(m){
    var done=m.cur>=m.tgt;
    h+='<div class="ach'+(done?"":" locked")+'">'+(done?"":'<span class="lock">🔒</span>')+'<div class="ai">'+m.icon+'</div><div class="an">'+m.name+'</div><div class="ad">'+m.cur+'/'+m.tgt+'</div></div>';
  });
  h+='</div></div>';
  /* 【6】我的仓库（入口卡，保留） */
  var bagSum=bagSummary();
  var bagPct=clamp(Math.round(bagSum.kinds/(bagSum.total||1)*100),0,100);
  h+='<div class="card" style="margin-bottom:14px"><div class="sec-title">📦 我的仓库 <span class="st-sub">已收藏 '+bagSum.pieces+' 件 · '+bagSum.kinds+' 种</span></div>';
  h+='<div class="row" style="gap:10px;margin-bottom:10px">'
    +'<div class="stat" style="flex:1"><div class="sv" style="color:var(--brand-d)">'+bagSum.pieces+'</div><div class="sl">📦 藏品件数</div></div>'
    +'<div class="stat" style="flex:1"><div class="sv" style="color:var(--purple)">'+bagSum.kinds+'</div><div class="sl">✨ 收集种类</div></div>'
    +'<div class="stat" style="flex:1"><div class="sv" style="color:var(--green)">'+bagPct+'%</div><div class="sl">🗂️ 收集进度</div></div></div>';
  h+='<div class="tiny muted" style="margin-bottom:10px">交通工具、玩具、奇趣收藏……用星星换来的宝贝都住在这里 🚗🧸✨</div>';
  h+='<button class="btn primary block" data-nav="bag">📦 打开我的仓库</button></div>';
  /* 【7】今日做题情况（放最后）：今日总数 / 正确 / 错题 / 正确率 / 今日所得星 */
  h+='<div class="card" style="margin-bottom:14px">';
  h+='<div class="sec-title">📊 今日做题情况 <span class="st-sub">今日 +'+tStars+'⭐</span></div>';
  h+='<div class="statgrid five" style="margin-bottom:10px">'
    +stat(tAns,"今日总数","--brand-d")+stat(tCor,"正确","--green")+stat(tWrong,"错题","--red")
    +stat(tAcc+"%","正确率","--blue")+stat(tStars,"今日所得星","--purple")+"</div>";
  h+='<div class="tiny muted">今日目标完成度：已完成 '+Math.min(tAns,goal)+'/'+goal+' 题'+(p.dailyGoalReached?" · ✅ 已达标":"")+'</div>';
  h+='</div>';
  return h;
};
'''
s = s[:start] + new_home + s[end:]
print("5) VIEWS_home 重排：横幅 → 开始练习 → 实物奖品(2) → 世界旅行(3) → 今日任务(含每日目标)+伙伴 → 里程碑 → 仓库 → 今日做题情况(最后)")

io.open(p, "w", encoding="utf-8").write(s)
print("\n写入完成，长度 %d -> %d" % (len(orig), len(s)))
