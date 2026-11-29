# -*- coding: utf-8 -*-
"""第11期：专项练习数字既可以是运算数，也可以是运算结果（答案）

- 练习 6 时两种题都会出：2 + 4 - 6（运算数含 6）、2 + 4 = 6（答案=6）。
- 两种模式约各占一半；答案模式用构造性反推生成，保证结果精确等于专项数字。
- 答案模式仍需满足「答案范围」（若用户设的范围不含该数字，则退回运算数模式）。
- 尊重逐位运算符设置；中间步骤若该位置只允许 -/÷ 导致无法构造，退回运算数模式。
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

# ---------- 1) 新增答案模式构造函数（放在 chainExpr 之后） ----------
rep('''function genChain(cond,attempt){''',
'''/* 第11期：构造「最终答案 = 专项数字」的链式题（严格从左到右） */
function buildFocusAns(cond,n,focus,ranges,slots){
  var i,j;
  /* 中间位置必须允许 + 或 ×，否则无法保证中间结果合法 */
  for(i=0;i<n-2;i++){
    var mp=slots[i]&&slots[i].length?slots[i]:cond.ops;
    if(mp.indexOf("+")<0&&mp.indexOf("×")<0)return null;
  }
  for(var tryN=0;tryN<24;tryN++){
    var terms=[],ops=[];
    for(i=0;i<n-1;i++)terms.push(pickNum(ranges[i]||{min:1,max:10}));
    /* 中间步骤：只用该位置允许的 +/×，避免负数与不整除 */
    for(i=0;i<n-2;i++){
      var pool=slots[i]&&slots[i].length?slots[i]:cond.ops;
      var okOps=pool.filter(function(o){return o==="+"||o==="×"});
      if(!okOps.length)return null;
      ops.push(okOps[rnd(0,okOps.length-1)]);
    }
    var mid=terms[0],ok=true;
    for(i=0;i<n-2;i++){
      var b=terms[i+1];
      if(ops[i]==="+")mid+=b;else mid*=b;
      if(!isFinite(mid)||mid<0){ok=false;break}
    }
    if(!ok)continue;
    /* 最后一步：按该位置允许的运算反推最后一个运算数 */
    var lastPool=(slots[n-2]&&slots[n-2].length)?slots[n-2]:cond.ops;
    var cand=lastPool.slice();
    for(j=cand.length-1;j>0;j--){var k=rnd(0,j),tmp=cand[j];cand[j]=cand[k];cand[k]=tmp}
    var rr=ranges[n-1]||{min:1,max:10};
    var lo=Math.max(1,parseInt(rr.min,10)||1),hi=Math.max(lo,parseInt(rr.max,10)||lo);
    for(j=0;j<cand.length;j++){
      var o=cand[j],b2=-1;
      if(o==="+")b2=focus-mid;
      else if(o==="-")b2=mid-focus;
      else if(o==="×"){if(mid>0&&focus%mid===0)b2=focus/mid}
      else if(o==="÷"){if(focus>0&&mid%focus===0)b2=mid/focus}
      if(!Number.isInteger(b2)||b2<lo||b2>hi)continue;
      terms[n-1]=b2;ops[n-2]=o;
      /* 验证严格从左到右 */
      var v=terms[0],valid=true;
      for(i=0;i<ops.length;i++){
        var opx=ops[i],bx=terms[i+1];
        if(opx==="+")v+=bx;
        else if(opx==="-")v-=bx;
        else if(opx==="×")v*=bx;
        else if(opx==="÷"){if(bx<1||v%bx!==0){valid=false;break}v=v/bx}
        if(!isFinite(v)||v<0){valid=false;break}
      }
      if(valid&&v===focus)return {terms:terms,ops:ops,val:v};
    }
  }
  /* 兜底：把专项数字拆成 n 个正整数相加（各位尽量落在范围内） */
  if(focus>=n){
    var t=[],left=focus;
    for(i=0;i<n;i++)t.push(1);
    left-=n;
    for(i=0;i<n&&left>0;i++){
      var room=(ranges[i]&&parseInt(ranges[i].max,10))||focus;
      var add=rnd(0,Math.min(left,Math.max(0,room-1)));
      t[i]+=add;left-=add;
    }
    if(left>0)t[0]+=left;
    var o2=[];for(i=0;i<n-1;i++)o2.push("+");
    var v2=t[0];for(i=0;i<o2.length;i++)v2+=t[i+1];
    if(v2===focus)return {terms:t,ops:o2,val:v2};
  }
  return null;
}
function genChain(cond,attempt){''', "buildFocusAns 构造函数")

# ---------- 2) genChain 开头：约一半题目用答案模式 ----------
rep('''  var ranges=cond.ranges,slots=cond.opSlots;
  var lastTry=60,guard=0;
  while(guard++<lastTry){''',
'''  var ranges=cond.ranges,slots=cond.opSlots;
  var lastTry=60,guard=0;
  /* 第11期：专项数字也可以是运算结果（答案）；约一半题目走答案模式。
     若用户设了答案范围且不含该数字，则答案模式不可用，退回「运算数含该数字」。 */
  if(focus>0&&Math.random()<0.5){
    var ansMin=cond.ansMin||0,ansMax=cond.ansMax||0;
    var ansAllows=(ansMin<=focus)&&(ansMax===0||focus<=ansMax);
    if(ansAllows){
      var built=buildFocusAns(cond,n,focus,ranges,slots);
      if(built&&(!cond.ansMin&&!cond.ansMax||ansInRange(built.val,cond))){
        return {
          op:built.ops[0],a:built.terms[0],b:built.terms[1],ans:built.val,remainder:0,
          hasCarry:false,hasBorrow:false,
          difficulty:cond.difficulty,qtype:cond.qtype||"input",
          kp:"专项练习 · 答案 "+focus,
          terms:built.terms,ops:built.ops,expr:chainExpr(built.terms,built.ops),
          focusNum:focus,termCount:n,focusAsAns:true
        };
      }
    }
  }
  while(guard++<lastTry){''', "genChain 答案模式分流")

# ---------- 3) 兜底链：若仍超答案范围且专项开启，优先保证「答案=专项数字」 ----------
rep('''    if(focus>0){
      var fp=rnd(0,n-1);
      t[fp]=focus;
      var rest=Math.max(0,target-focus);
      var other=(fp===0?1:0);t[other]=rest;
    }else{''',
'''    if(focus>0){
      /* 第11期：兜底优先让答案正好等于专项数字（把数字拆成加法链） */
      if(focus>=n&&ansInRange(focus,cond)){
        t=[];for(var z4=0;z4<n;z4++)t.push(1);
        var left2=focus-n;
        if(left2>0)t[0]+=left2;
      }else{
        var fp=rnd(0,n-1);
        t[fp]=focus;
        var rest=Math.max(0,target-focus);
        var other=(fp===0?1:0);t[other]=rest;
      }
    }else{''', "兜底链优先答案模式")

# ---------- 4) UI 文案 ----------
rep('''    +'<div class="tiny muted" style="margin-top:8px">填写数字后，题目里至少有一个运算数是它（如练习 6 会出 2 + 4 - 6、6 - 5）</div></div>';''',
'''    +'<div class="tiny muted" style="margin-top:8px">填写数字后，题目里会出现它（如 2 + 4 - 6、6 - 5），或答案正好等于它（如 2 + 4 = 6）</div></div>';''', "专项练习 UI 文案")

# ---------- 5) 方案摘要：标注答案模式可用 ----------
rep('''+(pc.focusNum?" · 专项 "+pc.focusNum:"")''',
'''+(pc.focusNum?" · 专项 "+pc.focusNum+"（含结果）":"")''', "方案摘要文案")

io.open(p, "w", encoding="utf-8").write(s)
print("\n写入完成，长度 %d -> %d" % (len(orig), len(s)))
