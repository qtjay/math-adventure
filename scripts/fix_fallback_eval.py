# -*- coding: utf-8 -*-
"""第13期补丁：修正兜底链的求值 + 答案范围硬约束。

问题 1（本轮全量回归暴露）：兜底路径里若借用了 buildFocusAns 的运算符
（可能含 - / × / ÷），v 仍按「一律加法」累加，导致 ans 与 expr 不一致。
例：表达式 13 + 1 - 8 被算成 13+1+8=22。改为按实际运算符严格从左到右求值。
问题 2：genChain 主循环的答案范围原带 !relax，重试超过 25 次后会被放宽，
与第10期「答案范围是硬约束」不一致。改为不受 relax 影响，同时保留专项答案豁免。
"""
import io

SRC = "index.html"
h = io.open(SRC, encoding="utf-8").read()


def rep(old, new, tag):
    global h
    n = h.count(old)
    assert n == 1, "%s：期望 1 处，实际 %d 处" % (tag, n)
    h = h.replace(old, new, 1)


rep('''    if(!relax&&!focusAns&&!ansInRange(val,cond))continue;   /* 第10期：最终答案范围（专项答案豁免） */''',
    '''    if(!focusAns&&!ansInRange(val,cond))continue;   /* 第10期：答案范围硬约束（不受 relax 放宽）；第13期：专项答案豁免 */''',
    "答案范围改为硬约束")

rep('''    v=t[0];for(var m2=0;m2<o.length;m2++)v+=t[m2+1];''',
    '''    /* 第13期：运算符可能来自 buildFocusAns（含 - / × / ÷），必须按实际运算符求值 */
    v=t[0];for(var m2=0;m2<o.length;m2++){
      var oo=o[m2],bb=t[m2+1];
      if(oo==="-")v-=bb;else if(oo==="×")v*=bb;
      else if(oo==="÷")v=(bb>0&&v%bb===0)?v/bb:v;
      else v+=bb;
    }''',
    "兜底链按运算符求值")

io.open(SRC, "w", encoding="utf-8").write(h)
print("已更新 index.html：兜底链按运算符求值 + 答案范围不受 relax 放宽")
