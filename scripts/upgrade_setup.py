# -*- coding: utf-8 -*-
"""出题设置升级（第9期）：置顶入口 / 每日目标移入 / 三运算数 / 逐位范围 / 逐位运算符 / 专项练习

只改 index.html。设计要点：
- 题目对象新增 terms[] / ops[] / expr（完整表达式），保留 a/op/b/ans 兼容错题本、记录、复习。
- genOne 两运算数老逻辑完全不动；仅当 termCount===3 或 focusNum>0 时走新的 genChain。
- genChain 严格从左到右计算；减法保证中间非负、除法保证整除、结果非负且不超范围。
- 专项练习：至少一个运算数等于指定数字（如练习 6 → 2+4-6、6-5）。
- 每日目标从家长后台移到出题设置页；家长后台置顶「出题设置/详细统计」入口并显示当前目标（只读）。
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

# ============ 1) condFromGrade：补新字段默认 ============
rep('''function condFromGrade(g,count){
  return {grade:g.id,ops:g.ops.slice(),min:g.min,max:g.max,digits:g.id<=1?1:(g.id<=2?2:(g.id<=4?3:4)),
    carry:g.carry,borrow:g.borrow,exactDivision:true,difficulty:g.difficulty,count:count||10,qtype:"input",timeLimit:0};
}''',
'''function condFromGrade(g,count){
  return {grade:g.id,ops:g.ops.slice(),min:g.min,max:g.max,digits:g.id<=1?1:(g.id<=2?2:(g.id<=4?3:4)),
    carry:g.carry,borrow:g.borrow,exactDivision:true,difficulty:g.difficulty,count:count||10,qtype:"input",timeLimit:0,
    /* 第9期新增：运算数个数 / 逐位范围 / 逐位运算符 / 专项数字 */
    termCount:2,ranges:[{min:g.min,max:g.max},{min:g.min,max:g.max},{min:g.min,max:g.max}],
    opSlots:[g.ops.slice(),g.ops.slice()],focusNum:0};
}
/* 兼容旧方案/老存档：补齐第9期新条件字段 */
function normalizeCond(c){
  c=c||{};
  if(!Array.isArray(c.ops)||!c.ops.length)c.ops=["+","-"];
  if(!c.termCount||c.termCount!==3)c.termCount=2;
  if(!Array.isArray(c.ranges)||!c.ranges.length)c.ranges=[{min:c.min||1,max:c.max||10},{min:c.min||1,max:c.max||10},{min:c.min||1,max:c.max||10}];
  while(c.ranges.length<3)c.ranges.push({min:c.min||1,max:c.max||10});
  if(!Array.isArray(c.opSlots)||!c.opSlots.length)c.opSlots=[c.ops.slice(),c.ops.slice()];
  while(c.opSlots.length<2)c.opSlots.push(c.ops.slice());
  c.opSlots=c.opSlots.map(function(x){return (Array.isArray(x)&&x.length)?x:c.ops.slice()});
  if(c.focusNum==null||c.focusNum==="")c.focusNum=0;
  c.focusNum=Math.max(0,parseInt(c.focusNum,10)||0);
  return c;
}''', "condFromGrade + normalizeCond")

# ============ 2) genOne 前置分流 + genChain ============
rep('''function genOne(cond,attempt){
  attempt=attempt||0;
  var op=cond.ops[rnd(0,cond.ops.length-1)];''',
'''function genOne(cond,attempt){
  attempt=attempt||0;
  cond=normalizeCond(cond);
  /* 第9期：三运算数或专项练习走链式出题；两数普通题保持原逻辑不变 */
  if(cond.termCount===3||cond.focusNum>0)return genChain(cond,attempt);
  var op=(cond.opSlots&&cond.opSlots[0]&&cond.opSlots[0].length)?cond.opSlots[0]:cond.ops;
  op=op[rnd(0,op.length-1)];''', "genOne 分流")

# 在 knowledgePoint 之前插入 genChain
rep('''function knowledgePoint(op,e,cond){''',
'''/* ---------- 第9期：多运算数链式出题（严格从左到右） ---------- */
function pickNum(r,focus){
  var lo=Math.max(1,parseInt(r.min,10)||1),hi=Math.max(lo,parseInt(r.max,10)||lo);
  return rnd(lo,hi);
}
function chainExpr(terms,ops){
  var e=String(terms[0]);
  for(var i=0;i<ops.length;i++)e+=" "+ops[i]+" "+terms[i+1];
  return e;
}
function genChain(cond,attempt){
  attempt=attempt||0;
  var relax=attempt>25;
  var n=cond.termCount===3?3:2;
  var focus=cond.focusNum>0?cond.focusNum:0;
  var ranges=cond.ranges,slots=cond.opSlots;
  var lastTry=60,guard=0;
  while(guard++<lastTry){
    var terms=[],ops=[],i;
    for(i=0;i<n;i++)terms.push(pickNum(ranges[i]||{min:1,max:10}));
    /* 专项练习：至少一个运算数等于目标数字 */
    var focusPos=-1;
    if(focus>0){
      focusPos=rnd(0,n-1);
      terms[focusPos]=focus;
    }
    for(i=0;i<n-1;i++){
      var pool=slots[i]&&slots[i].length?slots[i]:cond.ops;
      ops.push(pool[rnd(0,pool.length-1)]);
    }
    /* 从左到右求值；修正减法负数与除法不整除 */
    var val=terms[0],ok=true;
    for(i=0;i<ops.length;i++){
      var o=ops[i],b=terms[i+1],r=ranges[i+1]||{min:1,max:10};
      var lo=Math.max(1,parseInt(r.min,10)||1),hi=Math.max(lo,parseInt(r.max,10)||lo);
      if(o==="-"&&b>val){
        if(i+1===focusPos){ops[i]="+";val=val+b;continue}  /* 保住专项数字 */
        b=rnd(lo,Math.max(lo,Math.min(hi,val)));terms[i+1]=b;
      }
      if(o==="÷"){
        if(b<1)b=1;
        if(val<1||!isFinite(val)||val%b!==0){
          var divs=[];
          for(var d=Math.max(2,lo);d<=Math.min(hi,Math.max(2,val));d++){if(val%d===0)divs.push(d)}
          if(divs.length&&i+1!==focusPos){b=divs[rnd(0,divs.length-1)];terms[i+1]=b}
          else if(i+1!==focusPos){b=1;terms[i+1]=1}
          else{ops[i]="+";val=val+b;continue}  /* 专项数字不能被改，换成加法 */
        }
        val=val/b;
      }else if(o==="+"){val=val+b}
      else if(o==="-"){val=val-b}
      else if(o==="×"){val=val*b}
      if(!isFinite(val)||val!==Math.floor(val)||val<0){ok=false;break}
    }
    if(!ok)continue;
    if(!relax&&val>Math.max(cond.max||100,hi)*10)continue;
    var expr=chainExpr(terms,ops);
    return {
      op:ops[0],a:terms[0],b:terms[1],ans:val,remainder:0,
      hasCarry:false,hasBorrow:false,
      difficulty:cond.difficulty,qtype:cond.qtype||"input",
      kp:focus>0?("专项练习 · 数字 "+focus):(n===3?"三步连算":"两步计算"),
      terms:terms,ops:ops,expr:expr,focusNum:focus,termCount:n
    };
  }
  /* 兜底：构造一个必定合法的加法链（仍满足专项数字） */
  var t=[],o=[];
  for(var k=0;k<n;k++)t.push(k===0?1:2);
  for(var j=0;j<n-1;j++)o.push("+");
  if(focus>0){t[rnd(0,n-1)]=focus}
  var v=t[0];for(var m=0;m<o.length;m++)v+=t[m+1];
  return {op:o[0],a:t[0],b:t[1],ans:v,remainder:0,hasCarry:false,hasBorrow:false,
    difficulty:cond.difficulty,qtype:cond.qtype||"input",
    kp:focus>0?("专项练习 · 数字 "+focus):(n===3?"三步连算":"两步计算"),
    terms:t,ops:o,expr:chainExpr(t,o),focusNum:focus,termCount:n};
}
function knowledgePoint(op,e,cond){''', "genChain 出题引擎")

# ============ 3) genQuestions 去重 key 用 expr ============
rep('''    var q=genOne(cond,0);
    var k=q.op+"|"+q.a+"|"+q.b;
    if(seen[k])continue;''',
'''    var q=genOne(cond,0);
    var k=q.expr||(q.op+"|"+q.a+"|"+q.b);   /* 三运算数必须用完整表达式去重 */
    if(seen[k])continue;''', "genQuestions 去重")

# ============ 4) 渲染 / 记录 / 错题 / 复习 用 expr ============
rep('''    +'<div class="q-expr">'+q.a+" "+q.op+" "+q.b+" = "+'<span class="blank">?</span>'+"</div>";''',
'''    +'<div class="q-expr">'+(q.expr||(q.a+" "+q.op+" "+q.b))+" = "+'<span class="blank">?</span>'+"</div>";''', "renderQuestion 表达式")

rep('''  addRecord({ts:Date.now(),op:q.op,a:q.a,b:q.b,expr:q.a+" "+q.op+" "+q.b,ans:q.ans,correct:correct,points:gained,elapsed:elapsed,kp:q.kp});''',
'''  addRecord({ts:Date.now(),op:q.op,a:q.a,b:q.b,expr:q.expr||(q.a+" "+q.op+" "+q.b),ans:q.ans,correct:correct,points:gained,elapsed:elapsed,kp:q.kp});''', "addRecord expr")

rep('''    m={key:k,op:q.op,a:q.a,b:q.b,ans:q.ans,remainder:q.remainder,kp:q.kp,difficulty:q.difficulty,''',
'''    m={key:k,op:q.op,a:q.a,b:q.b,ans:q.ans,remainder:q.remainder,kp:q.kp,difficulty:q.difficulty,expr:q.expr||(q.a+" "+q.op+" "+q.b),''', "addMistake expr")

rep('''    qs=mistakes.map(function(m){return {op:m.op,a:m.a,b:m.b,ans:m.ans,remainder:m.remainder,difficulty:m.difficulty,qtype:"input",kp:m.kp,_m:m}});''',
'''    qs=mistakes.map(function(m){return {op:m.op,a:m.a,b:m.b,ans:m.ans,remainder:m.remainder,difficulty:m.difficulty,qtype:"input",kp:m.kp,expr:m.expr||(m.a+" "+m.op+" "+m.b),_m:m}});''', "复习题 expr")

rep('''      +'<div class="grow"><div class="t1">'+m.a+" "+m.op+" "+m.b+" = <span style='color:var(--green)'>"+answerText(m)+"</span></div>"''',
'''      +'<div class="grow"><div class="t1">'+(m.expr||(m.a+" "+m.op+" "+m.b))+" = <span style='color:var(--green)'>"+answerText(m)+"</span></div>"''', "错题本 expr")

# ============ 5) readCond：读新控件 ============
rep('''  c.count=parseInt($("#cCount").value,10)||10;
  return c;
}''',
'''  c.count=parseInt($("#cCount").value,10)||10;
  /* 第9期：运算数个数 / 逐位范围 / 逐位运算符 / 专项数字 */
  var tc=$("#cTermCount")?parseInt($("#cTermCount").value,10):(window._cTerm||2);
  c.termCount=(tc===3)?3:2;
  var ranges=[];
  for(var ri=0;ri<3;ri++){
    var elMin=$("#cRange"+ri+"Min"),elMax=$("#cRange"+ri+"Max");
    var rMin=elMin?clamp(parseInt(elMin.value,10)||1,1,999999):(c.min||1);
    var rMax=elMax?clamp(parseInt(elMax.value,10)||rMin,Math.min(9999999,rMin+1),9999999):(c.max||10);
    if(rMax<=rMin)rMax=rMin+1;
    ranges.push({min:rMin,max:rMax});
    if(ri===0){c.min=rMin;c.max=rMax} /* 兼容旧字段（两数题仍用） */
  }
  c.ranges=ranges;
  c.opSlots=(window._cSlots&&window._cSlots.length)?window._cSlots.map(function(x){return x.slice()}):[c.ops.slice(),c.ops.slice()];
  c.ops=c.opSlots[0].slice();
  var fEl=$("#cFocus");
  c.focusNum=fEl?clamp(parseInt(fEl.value,10)||0,0,999999):0;
  return c;
}''', "readCond 新字段")

# ============ 6) VIEWS_setup：新增 UI 卡片 ============
old_ui = '''  h+='<div class="card"><div class="label">快速选择年级预设</div><div class="opts">';
  GRADES.forEach(function(g){h+='<button class="opt" data-grade="'+g.id+'" style="font-size:13px">'+g.name+"</button>"});
  h+="</div><div class='tiny muted' style='margin-top:8px'>点击预设会自动填充下方条件，仍可继续调整</div></div>";'''
new_ui = '''  c=normalizeCond(c);
  h+='<div class="card"><div class="label">快速选择年级预设</div><div class="opts">';
  GRADES.forEach(function(g){h+='<button class="opt" data-grade="'+g.id+'" style="font-size:13px">'+g.name+"</button>"});
  h+="</div><div class='tiny muted' style='margin-top:8px'>点击预设会自动填充下方条件，仍可继续调整</div></div>";
  /* 第9期：运算数个数 + 逐位范围 + 逐位运算符 + 专项练习 */
  var n=c.termCount===3?3:2;
  h+='<input type="hidden" id="cTermCount" value="'+n+'">';
  h+='<div class="card"><div class="label">运算数个数</div><div class="opts" id="termOpts">'
    +'<button class="opt'+(n===2?" on":"")+'" data-term="2">2 个数（a ± b）</button>'
    +'<button class="opt'+(n===3?" on":"")+'" data-term="3">3 个数（a ± b ± c）</button></div>'
    +'<div class="tiny muted" style="margin-top:8px">三个数时严格从左到右计算，如 2 + 4 - 6 = 0</div></div>';
  h+='<div class="card"><div class="label">每个运算数的范围</div>';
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
  h+='<div class="card"><div class="label">🎯 专项练习 <span class="hint">可选</span></div>'
    +'<div class="row" style="gap:8px"><input type="number" id="cFocus" value="'+(c.focusNum||"")+'" placeholder="留空=关闭，如填 6" min="0" style="flex:1"><span class="muted small">指定数字</span></div>'
    +'<div class="tiny muted" style="margin-top:8px">填写数字后，题目里至少有一个运算数是它（如练习 6 会出 2 + 4 - 6、6 - 5）</div></div>';'''
rep(old_ui, new_ui, "VIEWS_setup 新控件")

# 全局运算类型卡改为「默认运算符（两数题 / 预设用）」提示，保留兼容
rep('''  h+='<div class="card"><div class="label">运算类型 <span class="hint">可多选</span></div><div class="opts" id="opOpts">''',
'''  h+='<div class="card"><div class="label">默认运算类型 <span class="hint">可多选 · 三数题请用上方逐位设置</span></div><div class="opts" id="opOpts">''', "运算类型卡说明")

# 出题设置页加「每日目标」（从家长后台移入）
rep('''  h+='<div class="card"><div class="row" style="gap:8px;margin-bottom:10px"><input type="text" id="planName"''',
'''  h+='<div class="card"><div class="sec-title">🎯 每日目标</div>'
    +'<div class="row" style="gap:10px"><input type="number" id="dailyGoalInput" value="'+((S.profile&&S.profile.dailyGoal)||100)+'" min="20" max="200" style="width:100px;flex:none"><span class="muted small">题/天（20-200）</span>'
    +'<button class="btn sm primary" data-act="saveGoal">保存</button></div>'
    +'<div class="tiny muted" style="margin-top:8px">完成每日目标可领汽油、食物，并解锁虚拟奖品兑换</div></div>';
  h+='<div class="card"><div class="row" style="gap:8px;margin-bottom:10px"><input type="text" id="planName"''', "出题设置页每日目标")

# ============ 7) 家长后台：置顶入口 + 删每日目标卡 ============
old_parent = '''  var h='<div class="sec-title">🔒 家长后台 <span class="st-sub">仅家长可操作</span></div>';
  /* 每日目标 */
  h+='<div class="card"><div class="sec-title">🎯 每日目标</div>'
    +'<div class="row" style="gap:10px"><input type="number" id="dailyGoalInput" value="'+(p.dailyGoal||100)+'" min="20" max="200" style="width:100px;flex:none"><span class="muted small">题/天（20-200）</span>'
    +'<button class="btn sm primary" data-act="saveGoal">保存</button></div></div>';'''
new_parent = '''  var h='<div class="sec-title">🔒 家长后台 <span class="st-sub">仅家长可操作</span></div>';
  /* 第9期：出题设置 / 详细统计入口置顶；每日目标已移入出题设置页 */
  h+='<div class="card"><div class="sec-title">🔧 快捷设置 <span class="st-sub">置顶入口</span></div>'
    +'<div class="row wrap" style="gap:8px">'
    +'<button class="btn sm primary" data-nav="setup">⚙️ 出题设置</button>'
    +'<button class="btn sm ghost" data-nav="stats">📊 详细统计</button></div>'
    +'<div class="tiny muted" style="margin-top:8px">当前每日目标：'+(p.dailyGoal||100)+' 题（在「出题设置」里修改）</div></div>';'''
rep(old_parent, new_parent, "家长后台置顶入口")

# 删掉原「学习报告」卡里的两个入口（避免重复）
rep('''  h+='<div class="row wrap" style="gap:8px;margin-top:10px">'
    +'<button class="btn sm ghost" data-nav="setup">⚙️ 出题设置</button>'
    +'<button class="btn sm ghost" data-nav="stats">📊 详细统计</button></div>';
''', '', "删除报告卡重复入口")

# ============ 8) BIND.setup：新控件绑定 + saveGoal ============
rep('''BIND.setup=function(){
  var c=S.lastCondition||condFromGrade(GRADES[0],10);
  window._cOps=c.ops.slice();window._cDig=c.digits;window._cDiff=c.difficulty;window._cQt=c.qtype;
  window._cTime=c.timeLimit;window._cSw={carry:c.carry,borrow:c.borrow,exactDivision:c.exactDivision!==false};''',
'''BIND.setup=function(){
  var c=normalizeCond(S.lastCondition||condFromGrade(GRADES[0],10));
  S.lastCondition=c;
  window._cOps=c.ops.slice();window._cDig=c.digits;window._cDiff=c.difficulty;window._cQt=c.qtype;
  window._cTime=c.timeLimit;window._cSw={carry:c.carry,borrow:c.borrow,exactDivision:c.exactDivision!==false};
  window._cTerm=c.termCount;
  window._cSlots=c.opSlots.map(function(x){return x.slice()});''', "BIND.setup 初始化")

rep('''  selectOne("[data-dig]","dig",function(v){window._cDig=parseInt(v,10)});''',
'''  /* 第9期：运算数个数切换（先保存当前所有输入，再重渲染） */
  document.querySelectorAll("[data-term]").forEach(function(b){b.onclick=function(){
    var cur=readCond();
    cur.termCount=parseInt(b.getAttribute("data-term"),10)===3?3:2;
    while(cur.ranges.length<3)cur.ranges.push({min:cur.ranges[0].min,max:cur.ranges[0].max});
    while(cur.opSlots.length<2)cur.opSlots.push(cur.opSlots[0].slice());
    S.lastCondition=cur;save();go("setup");
  }});
  /* 每个运算符位置单独选运算 */
  document.querySelectorAll("[data-slot]").forEach(function(b){b.onclick=function(){
    var slot=parseInt(b.getAttribute("data-slot"),10),o=b.getAttribute("data-sop");
    var arr=window._cSlots[slot]||[];
    var ix=arr.indexOf(o);
    if(ix>=0){if(arr.length<=1){toast("每个位置至少保留一种运算哦");return}arr.splice(ix,1)}
    else arr.push(o);
    window._cSlots[slot]=arr;b.classList.toggle("on");SFX.click();
  }});
  /* 每日目标（已移入出题设置页）：统一走 handleAct 的 case "saveGoal"，
     不在这里绑定 onclick —— BIND.setup 末尾的 bindCommon() 会覆盖所有 [data-act] */
  selectOne("[data-dig]","dig",function(v){window._cDig=parseInt(v,10)});''', "BIND.setup 新控件绑定")

# BIND.parent 里的 saveGoal 绑定保留（现在找不到按钮，无害），但改成条件绑定更清晰（不改动也行）

rep('''    case "savePlan":
      var name=$("#planName").value.trim();''',
'''    case "saveGoal":
      var gEl=$("#dailyGoalInput");
      if(!gEl){toast("请在出题设置里修改每日目标");return}
      var gv=parseInt(gEl.value,10);
      if(isNaN(gv)||gv<20||gv>200){toast("请输入 20-200 之间的数字");return}
      S.profile.dailyGoal=gv;save();toast("每日目标已设为 "+gv+" 题 ✅");
      break;
    case "savePlan":
      var name=$("#planName").value.trim();''', "handleAct saveGoal")

# ============ 9) handleAct start 校验 ============
rep('''    case "start":
      var c2=readCond();
      if(!c2.ops.length){toast("请先选择至少一种运算");return}
      startSession(c2,"normal");break;''',
'''    case "start":
      var c2=readCond();
      var slotsOk=c2.opSlots.slice(0,c2.termCount-1).every(function(x){return x&&x.length});
      if(!c2.ops.length||!slotsOk){toast("请先选择至少一种运算");return}
      startSession(c2,"normal");break;''', "start 校验逐位运算符")

# ============ 10) planListHtml 显示新条件 ============
rep('''    return '<div class="item"><div class="ic-box" style="background:var(--brand-l)">📐</div><div class="grow"><div class="t1">'+esc(p.name)+'</div><div class="t2">'+p.cond.count+"题 · "+p.cond.ops.join(" ")+" · "+p.cond.min+"~"+p.cond.max+"</div></div>"''',
'''    var pc=normalizeCond(p.cond);
    return '<div class="item"><div class="ic-box" style="background:var(--brand-l)">📐</div><div class="grow"><div class="t1">'+esc(p.name)+'</div><div class="t2">'+pc.count+"题 · "+(pc.termCount===3?"三数":"两数")+" · "+pc.ops.join(" ")+(pc.focusNum?" · 专项 "+pc.focusNum:"")+" · "+pc.min+"~"+pc.max+"</div></div>"''', "方案列表显示新条件")

# ============ 11) quickstart / again 兼容 normalizeCond ============
s = s.replace('startSession(c,"normal");break;', 'startSession(normalizeCond(c),"normal");break;', 1)
s = s.replace('startSession(last,"normal");break;', 'startSession(normalizeCond(last),"normal");break;', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("\n写入完成，长度 %d -> %d" % (len(orig), len(s)))
