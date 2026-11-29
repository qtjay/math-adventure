# -*- coding: utf-8 -*-
"""第10期补丁：答案范围改为硬约束（不受 relax 放宽）+ 构造性兜底"""
import io

p = "index.html"
s = io.open(p, encoding="utf-8").read()

def rep(old, new, label):
    global s
    assert old in s, "未匹配: " + label
    s = s.replace(old, new, 1)
    print("  ok:", label)

rep('''  /* 第10期：最终答案超出指定范围时重抽（relax 后放宽，保证一定能出题） */
  if(!relax&&!ansInRange(ans,cond))return genOne(cond,attempt+1);''',
'''  /* 第10期：最终答案范围是硬约束，不受 relax（进位/借位等旧规则）放宽影响 */
  if(!ansInRange(ans,cond)){
    if(attempt<80)return genOne(cond,attempt+1);
    return genAnsFallback(cond);
  }''', "genOne 答案范围硬约束")

rep('''/* 第10期：按「每个运算数的范围」生成第 i 个运算数，保留 digits / 可选上下限约束 */''',
'''/* 第10期：答案范围实在无法满足时（如范围与运算数范围冲突），构造一道答案必定合法的加法题 */
function genAnsFallback(cond){
  var lo=cond.ansMin||0,hi=cond.ansMax||0;
  var v=hi>0?clamp(Math.max(1,lo),1,hi):Math.max(1,lo);
  if(lo>0&&v<lo)v=lo;
  if(hi>0&&v>hi)v=hi;
  var a=v>1?v-1:v,b=v>1?1:0;
  return {op:"+",a:a,b:b,ans:v,remainder:0,hasCarry:false,hasBorrow:false,
    difficulty:cond.difficulty,qtype:cond.qtype||"input",kp:"答案范围练习"};
}
/* 第10期：按「每个运算数的范围」生成第 i 个运算数，保留 digits / 可选上下限约束 */''', "genAnsFallback 兜底函数")

old3 = '''  var t=[],o=[];
  for(var k=0;k<n;k++)t.push(k===0?1:2);
  for(var j=0;j<n-1;j++)o.push("+");
  if(focus>0){t[rnd(0,n-1)]=focus}
  var v=t[0];for(var m=0;m<o.length;m++)v+=t[m+1];
'''
new3 = '''  var t=[],o=[];
  for(var k=0;k<n;k++)t.push(k===0?1:2);
  for(var j=0;j<n-1;j++)o.push("+");
  if(focus>0){t[rnd(0,n-1)]=focus}
  var v=t[0];for(var m=0;m<o.length;m++)v+=t[m+1];
  /* 第10期：兜底链若仍超出答案范围，构造一个合法答案（保住专项数字） */
  if(!ansInRange(v,cond)){
    var lo=cond.ansMin||0,hi=cond.ansMax||0;
    var target=hi>0?clamp(Math.max(1,lo),1,hi):Math.max(1,lo);
    t=[];for(var z=0;z<n;z++)t.push(0);
    o=[];for(var z3=0;z3<n-1;z3++)o.push("+");
    if(focus>0){
      var fp=rnd(0,n-1);
      t[fp]=focus;
      var rest=Math.max(0,target-focus);
      var other=(fp===0?1:0);t[other]=rest;
    }else{
      t[0]=Math.max(0,target-1);t[1]=target-t[0];
    }
    v=t[0];for(var m2=0;m2<o.length;m2++)v+=t[m2+1];
  }
'''
rep(old3, new3, "genChain 兜底保证答案范围")

io.open(p, "w", encoding="utf-8").write(s)
print("写入完成")
