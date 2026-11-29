# -*- coding: utf-8 -*-
"""第10期：答案范围 + 去掉重复控件 + 两数题逐位范围生效

1) 条件新增 ansMin / ansMax（0 或留空 = 不限），genOne 与 genChain 都校验最终答案，超范围重抽。
2) 删除出题设置页重复的「默认运算类型 + 最小数/最大数」卡（已有「每个运算数的范围」「每个运算符可选的运算」）。
3) 两数题（+ - × ÷）改用逐位范围 ranges[0]/ranges[1] 生成 a/b，保留 digits、carry、borrow、exactDivision 规则。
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

# ---------- 1) condFromGrade / normalizeCond 补答案范围 ----------
rep('''    termCount:2,ranges:[{min:g.min,max:g.max},{min:g.min,max:g.max},{min:g.min,max:g.max}],
    opSlots:[g.ops.slice(),g.ops.slice()],focusNum:0};''',
'''    termCount:2,ranges:[{min:g.min,max:g.max},{min:g.min,max:g.max},{min:g.min,max:g.max}],
    opSlots:[g.ops.slice(),g.ops.slice()],focusNum:0,ansMin:0,ansMax:0};''', "condFromGrade 补 ansMin/ansMax")

rep('''  c.focusNum=Math.max(0,parseInt(c.focusNum,10)||0);
  return c;
}''',
'''  c.focusNum=Math.max(0,parseInt(c.focusNum,10)||0);
  /* 第10期：最终答案范围，0/留空 = 不限 */
  c.ansMin=Math.max(0,parseInt(c.ansMin,10)||0);
  c.ansMax=Math.max(0,parseInt(c.ansMax,10)||0);
  if(c.ansMax>0&&c.ansMax<c.ansMin)c.ansMax=c.ansMin;
  return c;
}''', "normalizeCond 补答案范围")

# ---------- 2) 辅助函数：答案范围判定 + 逐位取数 ----------
rep('''function makeNumber(cond){
  var min=Math.max(1,cond.min),max=Math.max(min+1,cond.max);
  var digits=cond.digits||1;
  var lo=Math.max(min,Math.pow(10,digits-1)),hi=Math.min(max,Math.pow(10,digits)-1);
  if(lo>hi){lo=min;hi=max}
  return rnd(lo,hi);
}''',
'''function makeNumber(cond){
  var min=Math.max(1,cond.min),max=Math.max(min+1,cond.max);
  var digits=cond.digits||1;
  var lo=Math.max(min,Math.pow(10,digits-1)),hi=Math.min(max,Math.pow(10,digits)-1);
  if(lo>hi){lo=min;hi=max}
  return rnd(lo,hi);
}
/* 第10期：最终答案范围判定（0 = 不限） */
function ansInRange(ans,cond){
  if(!cond)return true;
  var lo=cond.ansMin||0,hi=cond.ansMax||0;
  if(lo>0&&ans<lo)return false;
  if(hi>0&&ans>hi)return false;
  return true;
}
/* 第10期：按「每个运算数的范围」生成第 i 个运算数，保留 digits / 可选上下限约束 */
function termNum(cond,i,opt){
  opt=opt||{};
  var r=(cond.ranges&&cond.ranges[i])||{min:cond.min||1,max:cond.max||10};
  var lo=Math.max(1,parseInt(r.min,10)||1),hi=Math.max(lo,parseInt(r.max,10)||lo);
  if(opt.min!=null)lo=Math.max(lo,opt.min);
  if(opt.max!=null)hi=Math.min(hi,opt.max);
  if(lo>hi){lo=Math.max(1,opt.min||1);hi=Math.max(lo,opt.max||9)}
  var digits=opt.digits||cond.digits||1;
  if(opt.keepDigits && digits>1){
    var dlo=Math.max(lo,Math.pow(10,digits-1)),dhi=Math.min(hi,Math.pow(10,digits)-1);
    if(dlo<=dhi){lo=dlo;hi=dhi}
  }
  return rnd(lo,hi);
}''', "ansInRange + termNum")

# ---------- 3) genOne 两数题：逐位范围 + 答案范围校验 ----------
rep('''  if(op==="+"){
    a=makeNumber(cond);b=makeNumber(cond);
    if(!relax&&!cond.carry&&hasCarry(a,b)){return genOne(cond,attempt+1)}
    if(a+b>cond.max*2&&!relax)return genOne(cond,attempt+1);
    ans=a+b;extra.hasCarry=hasCarry(a,b);
  }else if(op==="-"){
    a=makeNumber(cond);b=makeNumber(cond);if(b>a){var t=a;a=b;b=t}
    if(!relax&&!cond.borrow&&hasBorrow(a,b))return genOne(cond,attempt+1);
    ans=a-b;extra.hasBorrow=hasBorrow(a,b);
  }else if(op==="×"){
    var d2=cond.digits>2?2:cond.digits;
    a=makeNumber({min:cond.min,max:Math.min(cond.max,Math.pow(10,d2)-1),digits:d2>1?rnd(1,d2):1});
    b=makeNumber({min:1,max:Math.min(cond.max,Math.pow(10,Math.min(d2,2))-1),digits:1});
    if(a*b>cond.max*10&&!relax)return genOne(cond,attempt+1);
    ans=a*b;
  }else{
    b=makeNumber({min:2,max:Math.min(cond.max,99),digits:1});
    var q=makeNumber({min:2,max:Math.min(cond.max,Math.pow(10,Math.max(1,cond.digits-1))-1),digits:Math.max(1,cond.digits-1)});
    if(q<2)q=2;
    a=b*q;ans=q;''',
'''  if(op==="+"){
    /* 第10期：a/b 分别按逐位范围取数 */
    a=termNum(cond,0,{keepDigits:true});b=termNum(cond,1,{keepDigits:true});
    if(!relax&&!cond.carry&&hasCarry(a,b)){return genOne(cond,attempt+1)}
    if(a+b>cond.max*2&&!relax)return genOne(cond,attempt+1);
    ans=a+b;extra.hasCarry=hasCarry(a,b);
  }else if(op==="-"){
    a=termNum(cond,0,{keepDigits:true});b=termNum(cond,1,{keepDigits:true});
    /* 保证非负：优先在「第 2 数」范围内重取一个不大于 a 的数，避免交换破坏逐位范围 */
    if(b>a){
      var r1=cond.ranges[1]||{min:1,max:cond.max||10};
      var l1=Math.max(1,parseInt(r1.min,10)||1),h1=Math.min(parseInt(r1.max,10)||a,a);
      if(l1>h1){if(!relax)return genOne(cond,attempt+1);b=a;l1=h1=a}
      else b=rnd(l1,h1);
    }
    if(!relax&&!cond.borrow&&hasBorrow(a,b))return genOne(cond,attempt+1);
    ans=a-b;extra.hasBorrow=hasBorrow(a,b);
  }else if(op==="×"){
    var d2=cond.digits>2?2:cond.digits;
    a=termNum(cond,0,{max:Math.min(cond.max,Math.pow(10,d2)-1),digits:d2>1?rnd(1,d2):1,keepDigits:true});
    b=termNum(cond,1,{min:1,max:Math.min(cond.max,Math.pow(10,Math.min(d2,2))-1),digits:1});
    if(a*b>cond.max*10&&!relax)return genOne(cond,attempt+1);
    ans=a*b;
  }else{
    b=termNum(cond,1,{min:2,max:Math.min(cond.max,99),digits:1});
    var q=termNum(cond,0,{min:2,max:Math.min(cond.max,Math.pow(10,Math.max(1,cond.digits-1))-1),digits:Math.max(1,cond.digits-1),keepDigits:true});
    if(q<2)q=2;
    a=b*q;ans=q;''', "genOne 两数逐位范围")

rep('''  return {
    op:op,a:a,b:b,ans:ans,remainder:extra.remainder||0,
    hasCarry:!!extra.hasCarry,hasBorrow:!!extra.hasBorrow,
    difficulty:cond.difficulty,qtype:cond.qtype||"input",
    kp:knowledgePoint(op,extra,cond)
  };
}''',
'''  /* 第10期：最终答案超出指定范围时重抽（relax 后放宽，保证一定能出题） */
  if(!relax&&!ansInRange(ans,cond))return genOne(cond,attempt+1);
  return {
    op:op,a:a,b:b,ans:ans,remainder:extra.remainder||0,
    hasCarry:!!extra.hasCarry,hasBorrow:!!extra.hasBorrow,
    difficulty:cond.difficulty,qtype:cond.qtype||"input",
    kp:knowledgePoint(op,extra,cond)
  };
}''', "genOne 答案范围校验")

# ---------- 4) genChain 答案范围校验 ----------
rep('''    if(!ok)continue;
    if(!relax&&val>Math.max(cond.max||100,hi)*10)continue;
    var expr=chainExpr(terms,ops);''',
'''    if(!ok)continue;
    if(!relax&&val>Math.max(cond.max||100,hi)*10)continue;
    if(!relax&&!ansInRange(val,cond))continue;   /* 第10期：最终答案范围 */
    var expr=chainExpr(terms,ops);''', "genChain 答案范围校验")

# ---------- 5) UI：删重复卡，加答案范围卡 ----------
old_card = '''  h+='<div class="card"><div class="label">默认运算类型 <span class="hint">可多选 · 三数题请用上方逐位设置</span></div><div class="opts" id="opOpts">';
  OPS.forEach(function(o){
    var on=c.ops.indexOf(o.id)>=0;
    h+='<button class="opt'+(on?" on":"")+'" data-op="'+o.id+'">'+o.icon+" "+o.name+"</button>";
  });
  h+="</div>";
  h+='<div class="divider"></div><div class="row"><div class="grow"><div class="label">最小数</div><input type="number" id="cMin" value="'+c.min+'" min="1"></div>'
    +'<div class="grow"><div class="label">最大数</div><input type="number" id="cMax" value="'+c.max+'" min="2"></div></div>';
'''
new_card = '''  /* 第10期：删掉重复的「默认运算类型 + 最小数/最大数」卡，
     运算类型统一由「每个运算符可选的运算」控制，数字范围统一由「每个运算数的范围」控制 */
  h+='<div class="card"><div class="label">🎯 答案范围（和 / 差 / 积 / 商） <span class="hint">可选</span></div>'
    +'<div class="row" style="gap:8px"><div class="grow"><div class="label">最小</div><input type="number" id="cAnsMin" value="'+(c.ansMin||"")+'" placeholder="不限" min="0" style="width:100%"></div>'
    +'<div class="grow"><div class="label">最大</div><input type="number" id="cAnsMax" value="'+(c.ansMax||"")+'" placeholder="不限" min="0" style="width:100%"></div></div>'
    +'<div class="tiny muted" style="margin-top:8px">留空表示不限；设定后题目答案会落在这个区间内，两数与三数题都生效</div></div>';
'''
rep(old_card, new_card, "删重复卡 + 答案范围卡")

# ---------- 6) readCond：去掉 cMin/cMax 读取，加答案范围 ----------
rep('''  var mi=parseInt($("#cMin").value,10),ma=parseInt($("#cMax").value,10);
  c.min=clamp(isNaN(mi)?1:mi,1,999999);c.max=clamp(isNaN(ma)?100:ma,c.min+1,9999999);
  c.count=parseInt($("#cCount").value,10)||10;''',
'''  /* 第10期：全局最小/最大数控件已删除，min/max 由下方「每个运算数的范围」第 1 项派生 */
  c.count=parseInt($("#cCount").value,10)||10;''', "readCond 去掉 cMin/cMax")

rep('''  var fEl=$("#cFocus");
  c.focusNum=fEl?clamp(parseInt(fEl.value,10)||0,0,999999):0;
  return c;
}''',
'''  var fEl=$("#cFocus");
  c.focusNum=fEl?clamp(parseInt(fEl.value,10)||0,0,999999):0;
  /* 第10期：最终答案范围 */
  var aMinEl=$("#cAnsMin"),aMaxEl=$("#cAnsMax");
  c.ansMin=aMinEl?clamp(parseInt(aMinEl.value,10)||0,0,9999999):0;
  c.ansMax=aMaxEl?clamp(parseInt(aMaxEl.value,10)||0,0,9999999):0;
  if(c.ansMax>0&&c.ansMax<c.ansMin)c.ansMax=c.ansMin;
  return c;
}''', "readCond 读答案范围")

# ---------- 7) BIND.setup：删除已无 UI 的 [data-op] 绑定 ----------
old_bind = '''  document.querySelectorAll("[data-op]").forEach(function(b){b.onclick=function(){
    var o=b.getAttribute("data-op"),i=window._cOps.indexOf(o);
    if(i>=0){if(window._cOps.length<=1){toast("至少选择一种运算哦");return}window._cOps.splice(i,1)}else window._cOps.push(o);
    b.classList.toggle("on");SFX.click();
  }});
'''
assert old_bind in s, "未匹配: BIND.setup data-op 绑定"
s = s.replace(old_bind, "  /* 第10期：全局「默认运算类型」控件已删，运算类型由逐位 [data-slot] 控制 */\n", 1)
print("  ok: BIND.setup 删除 data-op 绑定")

# ---------- 8) 方案摘要显示答案范围 ----------
rep('''+(pc.focusNum?" · 专项 "+pc.focusNum:"")+" · "+pc.min+"~"+pc.max+"</div></div>"''',
'''+(pc.focusNum?" · 专项 "+pc.focusNum:"")+(pc.ansMin||pc.ansMax?" · 答案 "+(pc.ansMin||0)+"~"+(pc.ansMax||"不限"):"")+" · "+pc.min+"~"+pc.max+"</div></div>"''', "方案摘要显示答案范围")

io.open(p, "w", encoding="utf-8").write(s)
print("\n写入完成，长度 %d -> %d" % (len(orig), len(s)))
