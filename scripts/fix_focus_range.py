# -*- coding: utf-8 -*-
"""第11期补丁：专项数字只在「逐位范围容得下」的位置出现；否则强制答案模式。
并把「满足专项」设为硬约束，避免出既不含数字、答案也不等于它的题。
"""
import io

p = "index.html"
s = io.open(p, encoding="utf-8").read()

def rep(old, new, label):
    global s
    assert old in s, "未匹配: " + label
    s = s.replace(old, new, 1)
    print("  ok:", label)

# 1) 计算可容纳专项数字的运算数位置；决定答案模式概率
rep('''  var lastTry=60,guard=0;
  /* 第11期：专项数字也可以是运算结果（答案）；约一半题目走答案模式。
     若用户设了答案范围且不含该数字，则答案模式不可用，退回「运算数含该数字」。 */
  if(focus>0&&Math.random()<0.5){''',
'''  var lastTry=60,guard=0;
  /* 第11期：专项数字只在「该位范围容得下」的位置出现，避免越界 */
  var focusPosList=[],fi;
  if(focus>0){
    for(fi=0;fi<n;fi++){
      var fr=ranges[fi]||{min:1,max:10};
      var fl=Math.max(1,parseInt(fr.min,10)||1),fh=Math.max(fl,parseInt(fr.max,10)||fl);
      if(focus>=fl&&focus<=fh)focusPosList.push(fi);
    }
  }
  /* 没有任何位置容得下专项数字时，必须走「答案=专项数字」模式 */
  var mustAnsMode=focus>0&&focusPosList.length===0;
  /* 专项数字也可以是运算结果（答案）；约一半题目走答案模式。
     若用户设了答案范围且不含该数字，则答案模式不可用，退回「运算数含该数字」。 */
  if(focus>0&&(mustAnsMode||Math.random()<0.5)){''', "计算合法位置 + 强制答案模式")

# 2) 主循环：focusPos 只在合法位置中选
rep('''    /* 专项练习：至少一个运算数等于目标数字 */
    var focusPos=-1;
    if(focus>0){
      focusPos=rnd(0,n-1);
      terms[focusPos]=focus;
    }''',
'''    /* 专项练习：至少一个运算数等于目标数字（只放在范围容得下的位置） */
    var focusPos=-1;
    if(focus>0&&focusPosList.length){
      focusPos=focusPosList[rnd(0,focusPosList.length-1)];
      terms[focusPos]=focus;
    }''', "focusPos 限定合法位置")

# 3) 求值后：把「满足专项」设为硬约束（不受 relax 放宽）
rep('''    if(!ok)continue;
    if(!relax&&val>Math.max(cond.max||100,hi)*10)continue;
    if(!relax&&!ansInRange(val,cond))continue;   /* 第10期：最终答案范围 */
    var expr=chainExpr(terms,ops);''',
'''    if(!ok)continue;
    if(!relax&&val>Math.max(cond.max||100,hi)*10)continue;
    if(!relax&&!ansInRange(val,cond))continue;   /* 第10期：最终答案范围 */
    /* 第11期：专项是硬约束——运算数含该数字，或答案正好等于它 */
    if(focus>0){
      var hasFocusTerm=false;
      for(var ti=0;ti<n;ti++){if(terms[ti]===focus){hasFocusTerm=true;break}}
      if(!hasFocusTerm&&val!==focus)continue;
    }
    var expr=chainExpr(terms,ops);''', "专项硬约束")

# 4) kp 标注：按实际是哪一种模式
rep('''      kp:focus>0?("专项练习 · 数字 "+focus):(n===3?"三步连算":"两步计算"),
      terms:terms,ops:ops,expr:expr,focusNum:focus,termCount:n''',
'''      kp:focus>0?((val===focus&&!focusPosList.length)?"专项练习 · 答案 "+focus:"专项练习 · 数字 "+focus):(n===3?"三步连算":"两步计算"),
      terms:terms,ops:ops,expr:expr,focusNum:focus,termCount:n''', "主循环 kp 标注")

io.open(p, "w", encoding="utf-8").write(s)
print("写入完成")
