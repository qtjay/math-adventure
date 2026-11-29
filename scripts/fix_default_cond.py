# -*- coding: utf-8 -*-
"""第15期补丁：默认方案可能来自老存档/演示数据，cond 里没有 count/qtype/timeLimit。

startSession 用 genQuestions(cond, cond.count)，count 为 undefined 会生成 0 道题。
这里在 normalizeCond 补齐通用默认值，并给 startSession 加 ||10 兜底。
"""
import io

SRC = "index.html"
h = io.open(SRC, encoding="utf-8").read()


def rep(old, new, tag):
    global h
    n = h.count(old)
    assert n == 1, "%s：期望 1 处，实际 %d 处" % (tag, n)
    h = h.replace(old, new, 1)


rep('''function normalizeCond(c){
  c=c||{};
  if(!Array.isArray(c.ops)||!c.ops.length)c.ops=["+","-"];''',
    '''function normalizeCond(c){
  c=c||{};
  /* 第15期：老方案/老存档/演示数据可能缺题量与答题方式，补齐避免默认方案出 0 题 */
  if(!c.count)c.count=10;
  if(!c.qtype)c.qtype="input";
  if(c.timeLimit==null)c.timeLimit=0;
  if(!Array.isArray(c.ops)||!c.ops.length)c.ops=["+","-"];''',
    "normalizeCond 补齐默认字段")

rep('''    qs=genQuestions(cond,cond.count);''',
    '''    qs=genQuestions(cond,cond.count||10);''',
    "startSession 题量兜底")

io.open(SRC, "w", encoding="utf-8").write(h)
print("已更新 index.html：默认方案缺 count 时自动按 10 题出题")
