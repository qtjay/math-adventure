# -*- coding: utf-8 -*-
"""第13期：专项练习定义调整 + 答案范围控件移位。

1) 专项练习「答案 = 指定数字」的题目豁免答案范围（其余题仍遵守答案范围）。
   例：练习 6，答案范围设 1~5，依然可出 2 + 4 = 6；6 - 5 = 1 仍在范围内。
2) 「答案范围（和 / 差 / 积 / 商）」从「🎯 练习目标」卡移到「🔢 数值与运算」卡内、
   紧跟「每个运算数的范围」下方（在逐位运算符之前）。
3) 专项练习说明文案改成用户给的定义示例。
只改 index.html，不改副本；副本由 make_preview.py / make_trial.py / sync-web.js 重建。
"""
import io

SRC = "index.html"
h = io.open(SRC, encoding="utf-8").read()


def rep(old, new, tag, cnt=1):
    global h
    n = h.count(old)
    assert n == cnt, "%s：期望 %d 处，实际 %d 处" % (tag, cnt, n)
    h = h.replace(old, new, cnt)


# ---------- 1. 出题设置 UI：答案范围移位 + 专项定义文案 ----------
OLD_GOAL = '''  /* ===== 左列 3：练习目标（专项数字 + 答案范围） ===== */
  h+='<div class="card"><div class="label">🎯 练习目标 <span class="hint">可选</span></div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">专项练习数字</div>'
    +'<div class="row" style="gap:8px"><input type="number" id="cFocus" value="'+(c.focusNum||"")+'" placeholder="留空=关闭，如填 6" min="0" style="flex:1"><span class="muted small">指定数字</span></div>'
    +'<div class="tiny muted" style="margin-top:6px">题目里会出现它（如 2 + 4 - 6、6 - 5），或答案正好等于它（如 2 + 4 = 6）</div>';
  h+='<div class="divider"></div><div class="label">答案范围（和 / 差 / 积 / 商）</div>'
    +'<div class="row" style="gap:8px"><div class="grow"><div class="label">最小</div><input type="number" id="cAnsMin" value="'+(c.ansMin||"")+'" placeholder="不限" min="0" style="width:100%"></div>'
    +'<div class="grow"><div class="label">最大</div><input type="number" id="cAnsMax" value="'+(c.ansMax||"")+'" placeholder="不限" min="0" style="width:100%"></div></div>'
    +'<div class="tiny muted" style="margin-top:6px">留空表示不限；设定后答案落在区间内，两数与三数题都生效</div></div>';
'''

NEW_GOAL = '''  /* ===== 左列 3：练习目标（专项练习数字；答案范围已移到数值与运算卡） ===== */
  h+='<div class="card"><div class="label">🎯 练习目标 <span class="hint">可选</span></div>';
  h+='<div class="tiny muted" style="margin-bottom:6px">专项练习数字</div>'
    +'<div class="row" style="gap:8px"><input type="number" id="cFocus" value="'+(c.focusNum||"")+'" placeholder="留空=关闭，如填 6" min="0" style="flex:1"><span class="muted small">指定数字</span></div>'
    +'<div class="tiny muted" style="margin-top:6px">题目里出现它（如 6 - 5 = 1），或答案正好等于它（如 2 + 4 = 6）；答案为指定数字时不受答案范围限制</div></div>';
'''
rep(OLD_GOAL, NEW_GOAL, "练习目标卡改为只放专项数字")

OP_LABEL = '''  h+='<div class="divider"></div><div class="label">每个运算符可选的运算</div>';
'''
NEW_ANS = '''  /* ===== 第13期：答案范围移到「每个运算数的范围」正下方 ===== */
  h+='<div class="divider"></div><div class="label">答案范围（和 / 差 / 积 / 商）</div>'
    +'<div class="row" style="gap:8px"><div class="grow"><div class="label">最小</div><input type="number" id="cAnsMin" value="'+(c.ansMin||"")+'" placeholder="不限" min="0" style="width:100%"></div>'
    +'<div class="grow"><div class="label">最大</div><input type="number" id="cAnsMax" value="'+(c.ansMax||"")+'" placeholder="不限" min="0" style="width:100%"></div></div>'
    +'<div class="tiny muted" style="margin-top:6px">留空表示不限；设定后答案落在区间内，两数与三数题都生效（专项练习答案等于指定数字时不受此限制）</div>';
'''
rep(OP_LABEL, NEW_ANS + OP_LABEL, "数值与运算卡插入答案范围")


# ---------- 2. genChain：专项答案豁免答案范围 ----------
OLD_ANS_MODE = '''  /* 专项数字也可以是运算结果（答案）；约一半题目走答案模式。
     若用户设了答案范围且不含该数字，则答案模式不可用，退回「运算数含该数字」。 */
  if(focus>0&&(mustAnsMode||Math.random()<0.5)){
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
'''
NEW_ANS_MODE = '''  /* 第13期：专项数字也可以是运算结果（答案）；约一半题目走答案模式。
     「答案 = 指定数字」不受答案范围限制（专项优先）；其余题目仍遵守答案范围。 */
  if(focus>0&&(mustAnsMode||Math.random()<0.5)){
    var built=buildFocusAns(cond,n,focus,ranges,slots);
    if(built){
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
'''
rep(OLD_ANS_MODE, NEW_ANS_MODE, "答案模式不再被答案范围挡住")

OLD_LOOP = '''    if(!relax&&val>Math.max(cond.max||100,hi)*10)continue;
    if(!relax&&!ansInRange(val,cond))continue;   /* 第10期：最终答案范围 */
'''
NEW_LOOP = '''    var focusAns=(focus>0&&val===focus);   /* 第13期：答案正好等于专项数字 → 豁免答案范围 */
    if(!relax&&!focusAns&&val>Math.max(cond.max||100,hi)*10)continue;
    if(!relax&&!focusAns&&!ansInRange(val,cond))continue;   /* 第10期：最终答案范围（专项答案豁免） */
'''
rep(OLD_LOOP, NEW_LOOP, "主循环答案范围豁免")

OLD_FALLBACK = '''  /* 第10期：兜底链若仍超出答案范围，构造一个合法答案（保住专项数字） */
  if(!ansInRange(v,cond)){
'''
NEW_FALLBACK = '''  /* 第10期：兜底链若仍超出答案范围，构造一个合法答案（保住专项数字）；
     第13期：答案正好等于专项数字时豁免答案范围，不再重构 */
  if(!ansInRange(v,cond)&&!(focus>0&&v===focus)){
'''
rep(OLD_FALLBACK, NEW_FALLBACK, "兜底判断豁免")

rep('''      var fb=ansInRange(focus,cond)?buildFocusAns(cond,n,focus,ranges,slots):null;''',
    '''      var fb=buildFocusAns(cond,n,focus,ranges,slots);   /* 第13期：专项答案不受答案范围限制 */''',
    "兜底构造不再校验答案范围")

rep('''    kp:focus>0?("专项练习 · 数字 "+focus):(n===3?"三步连算":"两步计算"),''',
    '''    kp:focus>0?((v===focus)?"专项练习 · 答案 "+focus:"专项练习 · 数字 "+focus):(n===3?"三步连算":"两步计算"),''',
    "兜底知识点标注专项答案")

io.open(SRC, "w", encoding="utf-8").write(h)
print("已更新 index.html：专项答案豁免答案范围 + 答案范围移至运算数下方 + 专项定义文案")
