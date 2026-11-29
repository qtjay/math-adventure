# -*- coding: utf-8 -*-
"""第12期：出题设置去掉「难度系数」「数字位数」+ 排版整理

- 「数字位数」原本控制乘除题乘数/商的位数上限；已有「每个运算数的范围」后重复。
  删除 UI，改由 ranges[0].max 自动推导 c.digits（内部字段保留供乘法/除法出题）。
- 「难度系数」删除 UI；c.difficulty 保留（来自年级预设/老方案）继续影响积分，补默认 1。
- 排版：8 张零散卡片归并为 6 张分组卡，左右两列平衡；「开始练习」按钮移到最底部全宽。
  所有 id / data-* 属性保持不变，不影响 BIND.setup / readCond / 测试。
只改 index.html。
"""
import io

p = "index.html"
s = io.open(p, encoding="utf-8").read()
orig = s

def rep(old, new, label, cnt=1):
    global s
    assert old in s, "未匹配: " + label
    s = s.replace(old, new, cnt)
    print("  ok:", label)

# ---------- 1) 重写 VIEWS_setup（整段替换） ----------
start = s.index("VIEWS_setup=function(){")
end = s.index("\nfunction sw(id,label,on)", start)

new_view = r'''VIEWS_setup=function(){
  var c=normalizeCond(S.lastCondition||condFromGrade(GRADES[0],10));
  var n=c.termCount===3?3:2;
  var h="";
  h+='<div class="sec-title">🎯 出题设置 <span class="st-sub">设定题目范围与规则</span></div>';
  h+='<input type="hidden" id="cTermCount" value="'+n+'">';
  h+='<div class="cols"><div>';
  /* ===== 左列 1：题目结构（年级预设 + 运算数个数） ===== */
  h+='<div class="card"><div class="label">📚 题目结构</div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">快速选择年级预设</div><div class="opts">';
  GRADES.forEach(function(g){h+='<button class="opt" data-grade="'+g.id+'" style="font-size:13px">'+g.name+"</button>"});
  h+='</div><div class="divider"></div><div class="label">运算数个数</div><div class="opts" id="termOpts">'
    +'<button class="opt'+(n===2?" on":"")+'" data-term="2">2 个数（a ± b）</button>'
    +'<button class="opt'+(n===3?" on":"")+'" data-term="3">3 个数（a ± b ± c）</button></div>'
    +'<div class="tiny muted" style="margin-top:8px">三个数时严格从左到右计算，如 2 + 4 - 6 = 0；点击预设会自动填充数值范围</div></div>';
  /* ===== 左列 2：数值与运算（逐位范围 + 逐位运算符） ===== */
  h+='<div class="card"><div class="label">🔢 数值与运算</div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">每个运算数的范围</div>';
  for(var ri=0;ri<n;ri++){
    var r=c.ranges[ri]||{min:1,max:10};
    h+='<div class="row" style="gap:8px;margin-bottom:6px"><span class="small" style="width:52px;flex:none">第 '+(ri+1)+' 数</span>'
      +'<input type="number" id="cRange'+ri+'Min" value="'+r.min+'" min="1" style="flex:1" aria-label="第'+(ri+1)+'数最小">'
      +'<span class="muted small">~</span>'
      +'<input type="number" id="cRange'+ri+'Max" value="'+r.max+'" min="2" style="flex:1" aria-label="第'+(ri+1)+'数最大"></div>';
  }
  h+='<div class="divider"></div><div class="label">每个运算符可选的运算</div>';
  for(var si=0;si<n-1;si++){
    var pool=c.opSlots[si]||c.ops;
    h+='<div class="tiny muted" style="margin:6px 0 4px">第 '+(si+1)+' 个运算符</div><div class="opts">';
    OPS.forEach(function(o){
      h+='<button class="opt'+(pool.indexOf(o.id)>=0?" on":"")+'" data-slot="'+si+'" data-sop="'+o.id+'" style="font-size:12px">'+o.icon+" "+o.name+"</button>";
    });
    h+="</div>";
  }
  h+='<div class="tiny muted" style="margin-top:8px">每个位置至少保留一种运算；加减保证结果不为负，除法自动整除</div></div>';
  /* ===== 左列 3：练习目标（专项数字 + 答案范围） ===== */
  h+='<div class="card"><div class="label">🎯 练习目标 <span class="hint">可选</span></div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">专项练习数字</div>'
    +'<div class="row" style="gap:8px"><input type="number" id="cFocus" value="'+(c.focusNum||"")+'" placeholder="留空=关闭，如填 6" min="0" style="flex:1"><span class="muted small">指定数字</span></div>'
    +'<div class="tiny muted" style="margin-top:6px">题目里会出现它（如 2 + 4 - 6、6 - 5），或答案正好等于它（如 2 + 4 = 6）</div>';
  h+='<div class="divider"></div><div class="label">答案范围（和 / 差 / 积 / 商）</div>'
    +'<div class="row" style="gap:8px"><div class="grow"><div class="label">最小</div><input type="number" id="cAnsMin" value="'+(c.ansMin||"")+'" placeholder="不限" min="0" style="width:100%"></div>'
    +'<div class="grow"><div class="label">最大</div><input type="number" id="cAnsMax" value="'+(c.ansMax||"")+'" placeholder="不限" min="0" style="width:100%"></div></div>'
    +'<div class="tiny muted" style="margin-top:6px">留空表示不限；设定后答案落在区间内，两数与三数题都生效</div></div>';
  h+='</div><div>';
  /* ===== 右列 1：答题设置（规则 + 方式 + 题量 + 限时） ===== */
  h+='<div class="card"><div class="label">⚙️ 答题设置</div>';
  h+='<div class="tiny muted" style="margin-bottom:4px">题目规则</div>'
    +sw("carry","允许进位加法",c.carry)+sw("borrow","允许退位减法",c.borrow)+sw("exactDivision","除法整除（不带余数）",c.exactDivision!==false);
  h+='<div class="divider"></div><div class="label">答题方式</div><div class="opts" id="qtOpts">'
    +'<button class="opt'+(c.qtype==="input"?" on":"")+'" data-qt="input">⌨️ 输入答案</button>'
    +'<button class="opt'+(c.qtype==="choice"?" on":"")+'" data-qt="choice">🔘 四选一</button></div>';
  h+='<div class="divider"></div><div class="label">题量：<b id="cntLabel">'+c.count+"</b> 题</div>"
    +'<input type="range" id="cCount" min="5" max="40" step="5" value="'+c.count+'">';
  h+='<div class="divider"></div><div class="label">限时</div><div class="opts" id="timeOpts">'
    +[[0,"不限时"],[60,"1 分钟"],[180,"3 分钟"],[300,"5 分钟"],[600,"10 分钟"]].map(function(t){return '<button class="opt'+(c.timeLimit===t[0]?" on":"")+'" data-time="'+t[0]+'" style="font-size:12px">'+t[1]+"</button>"}).join("")+"</div></div>";
  /* ===== 右列 2：家长设置（每日目标 + 方案） ===== */
  h+='<div class="card"><div class="label">👨‍👩‍👧 家长设置</div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">每日目标</div>'
    +'<div class="row" style="gap:10px"><input type="number" id="dailyGoalInput" value="'+((S.profile&&S.profile.dailyGoal)||100)+'" min="20" max="200" style="width:100px;flex:none"><span class="muted small">题/天（20-200）</span>'
    +'<button class="btn sm primary" data-act="saveGoal">保存</button></div>'
    +'<div class="tiny muted" style="margin-top:6px">达标可领汽油、食物，并解锁虚拟奖品兑换</div>';
  h+='<div class="divider"></div><div class="label">保存出题方案</div>'
    +'<div class="row" style="gap:8px;margin-bottom:10px"><input type="text" id="planName" placeholder="给这套条件起个名字" maxlength="16"><button class="btn sm blue" data-act="savePlan">保存方案</button></div>'
    +'<div id="planList">'+planListHtml()+"</div></div>";
  /* ===== 右列 3：趣味与鼓励 ===== */
  h+='<div class="card"><div class="label">🎨 趣味与鼓励</div>'
    +prefSw("voice","🗣️ 语音鼓励",S.profile.voice)
    +prefSw("vehAnim","🚗 交通工具动画",S.profile.vehAnim)
    +'<div class="tiny muted" style="margin-top:8px">语音鼓励用朗读方式表扬小朋友；交通工具动画会在答对、连击等时刻出现</div></div>';
  h+='</div></div>';
  /* ===== 全宽开始按钮（移到最底部，更醒目） ===== */
  h+='<button class="btn primary block" data-act="start" style="min-height:58px;font-size:17px;margin-top:14px">🚀 开始练习</button>';
  h+='<div class="tiny muted center" style="margin-top:10px">所有数据仅保存在本机，不联网、不上传</div>';
  return h;
};
'''
s = s[:start] + new_view + s[end:]
print("  ok: VIEWS_setup 重写（6 张分组卡 + 全宽开始按钮）")

# ---------- 2) normalizeCond：digits 由范围推导，difficulty 补默认 ----------
rep('''  c.ansMax=Math.max(0,parseInt(c.ansMax,10)||0);
  if(c.ansMax>0&&c.ansMax<c.ansMin)c.ansMax=c.ansMin;
  return c;
}''',
'''  c.ansMax=Math.max(0,parseInt(c.ansMax,10)||0);
  if(c.ansMax>0&&c.ansMax<c.ansMin)c.ansMax=c.ansMin;
  /* 第12期：「数字位数」设置项已删，位数由第 1 个运算数的范围自动推导（乘除法出题仍需此字段） */
  var r0=(c.ranges&&c.ranges[0])||{min:1,max:10};
  var mx=Math.max(1,parseInt(r0.max,10)||10);
  c.digits=clamp(String(mx).length,1,4);
  /* 「难度系数」设置项已删；保留字段（来自年级预设/老方案）继续影响积分 */
  if(!c.difficulty||!isFinite(c.difficulty)||c.difficulty<=0)c.difficulty=1;
  return c;
}''', "normalizeCond 自动推导 digits / difficulty 默认")

# ---------- 3) readCond：不再读 _cDig/_cDiff，位数随范围更新 ----------
rep('''  c.ops=window._cOps?window._cOps.slice():c.ops.slice();
  c.digits=window._cDig||c.digits;c.difficulty=window._cDiff||c.difficulty;
  c.qtype=window._cQt||c.qtype;''',
'''  c.ops=window._cOps?window._cOps.slice():c.ops.slice();
  /* 第12期：数字位数 / 难度系数设置项已删，不再从 UI 读取 */
  c.qtype=window._cQt||c.qtype;''', "readCond 去掉 _cDig/_cDiff")

rep('''  c.ranges=ranges;
  c.opSlots=(window._cSlots&&window._cSlots.length)?window._cSlots.map(function(x){return x.slice()}):[c.ops.slice(),c.ops.slice()];''',
'''  c.ranges=ranges;
  /* 位数由第 1 个运算数的范围自动推导 */
  c.digits=clamp(String(Math.max(1,ranges[0].max)).length,1,4);
  if(!c.difficulty||!isFinite(c.difficulty)||c.difficulty<=0)c.difficulty=1;
  c.opSlots=(window._cSlots&&window._cSlots.length)?window._cSlots.map(function(x){return x.slice()}):[c.ops.slice(),c.ops.slice()];''', "readCond 自动推导 digits")

# ---------- 4) BIND.setup：删除已无 UI 的初始化与 selectOne ----------
rep('''  window._cOps=c.ops.slice();window._cDig=c.digits;window._cDiff=c.difficulty;window._cQt=c.qtype;''',
'''  window._cOps=c.ops.slice();window._cQt=c.qtype;   /* 第12期：不再有 _cDig/_cDiff */''', "BIND.setup 初始化清理")

rep('''  selectOne("[data-dig]","dig",function(v){window._cDig=parseInt(v,10)});
  selectOne("[data-diff]","diff",function(v){window._cDiff=parseFloat(v)});
''', '', "BIND.setup 删除 dig/diff 绑定")

# ---------- 5) 方案摘要：不再显示已删的位数/难度（原本也没显示，保持） ----------

io.open(p, "w", encoding="utf-8").write(s)
print("\n写入完成，长度 %d -> %d" % (len(orig), len(s)))
