# -*- coding: utf-8 -*-
"""第16期：星星文案加「总 / 今」+ 错题掺入普通练习 + 薄弱知识点中文标签。

1) 顶栏两个星星 chip 直接显示「总 数字」「今 +数字」；侧边栏与首页统计卡统一为
   「总星星 / 今日星星」。
2) 普通练习出题时，从错题本挑出**符合当前出题条件**的未掌握错题，按最多 20%（1~4 道）
   掺入本轮题目并打散；答对/答错都走 reviewMistake 更新掌握度，实现边练边复习。
3) 薄弱知识点 / 错题本 / 最近练习里可能露出老存档或演示数据的英文 kp，
   统一经 kpLabel() 转成中文，未知英文键兜底为「综合练习」。
"""
import io

SRC = "index.html"
h = io.open(SRC, encoding="utf-8").read()


def rep(old, new, tag):
    global h
    n = h.count(old)
    assert n == 1, "%s：期望 1 处，实际 %d 处" % (tag, n)
    h = h.replace(old, new, 1)


# ---------- 1. 星星文案 ----------
rep('''      <div class="row between tiny muted"><span id="sbLevel">Lv.1</span><span id="sbToday">今日 +0⭐</span></div>''',
    '''      <div class="row between tiny muted"><span id="sbLevel">Lv.1</span><span id="sbToday">今日星星 +0⭐</span></div>''',
    "侧边栏今日星星")
rep('''      <div class="row between tiny muted" style="margin-top:7px"><span>⭐ 累计星星</span><span id="sbStars">0</span></div>''',
    '''      <div class="row between tiny muted" style="margin-top:7px"><span>⭐ 总星星</span><span id="sbStars">0</span></div>''',
    "侧边栏总星星")
rep('''      <div class="tb-chip" style="background:var(--brand-l);color:var(--brand-d)" title="累计星星"><span>⭐</span><span id="tbStars">0</span></div>
      <div class="tb-chip" title="今日所得星星"><span>🌟</span><span id="tbToday">+0</span></div>''',
    '''      <div class="tb-chip" style="background:var(--brand-l);color:var(--brand-d)" title="总星星（累计）"><span>⭐</span><span id="tbStars">总 0</span></div>
      <div class="tb-chip" title="今日星星"><span>🌟</span><span id="tbToday">今 +0</span></div>''',
    "顶栏总/今字")
rep('''  var tbStars=$("#tbStars");if(tbStars)tbStars.textContent=totalStars.toLocaleString();
  var tbToday=$("#tbToday");if(tbToday)tbToday.textContent="+"+todayStars;''',
    '''  var tbStars=$("#tbStars");if(tbStars)tbStars.textContent="总 "+totalStars.toLocaleString();
  var tbToday=$("#tbToday");if(tbToday)tbToday.textContent="今 +"+todayStars;''',
    "updateHeader 顶栏")
rep('''  var sbToday=$("#sbToday");if(sbToday)sbToday.textContent="今日 +"+todayStars+"⭐";''',
    '''  var sbToday=$("#sbToday");if(sbToday)sbToday.textContent="今日星星 +"+todayStars+"⭐";''',
    "updateHeader 侧栏")
rep('''  h+='<div class="sec-title">📊 今日做题情况 <span class="st-sub">今日 +'+tStars+'⭐</span></div>';''',
    '''  h+='<div class="sec-title">📊 今日做题情况 <span class="st-sub">今日星星 +'+tStars+'⭐</span></div>';''',
    "首页做题情况副标题")
rep('''    +stat(tAcc+"%","正确率","--blue")+stat(tStars,"今日所得星","--purple")+"</div>";''',
    '''    +stat(tAcc+"%","正确率","--blue")+stat(tStars,"今日星星","--purple")+"</div>";''',
    "首页统计卡标签")


# ---------- 2. 错题掺入复习 ----------
OLD_GEN = '''function genQuestions(cond,count){
  var list=[],seen={},guard=0;
  while(list.length<count&&guard<count*40){
    guard++;
    var q=genOne(cond,0);
    var k=q.expr||(q.op+"|"+q.a+"|"+q.b);   /* 三运算数必须用完整表达式去重 */
    if(seen[k])continue;
    seen[k]=1;
    if(q.qtype==="choice")q.options=makeOptions(q);
    list.push(q);
  }
  while(list.length<count){var q2=genOne(cond,99);if(q2.qtype==="choice")q2.options=makeOptions(q2);list.push(q2)}
  return list;
}'''

NEW_GEN = r'''/* 第16期：把符合当前出题条件的错题掺进普通练习，边练边复习 */
function mistakeMatchesCond(m,cond){
  if(!m||m.mastered)return false;
  if(cond.termCount===3)return false;   /* 错题以两数原题复习，三数练习不混进不同题型 */
  var e=m.expr||(m.a+" "+m.op+" "+m.b);
  if((String(e).match(/[+\-×÷]/g)||[]).length!==1)return false;
  var slots=(cond.opSlots&&cond.opSlots[0]&&cond.opSlots[0].length)?cond.opSlots[0]:cond.ops;
  if(slots.indexOf(m.op)<0)return false;
  var r0=cond.ranges[0]||{min:1,max:10},r1=cond.ranges[1]||r0;
  if(m.a<r0.min||m.a>r0.max||m.b<r1.min||m.b>r1.max)return false;
  if(!ansInRange(m.ans,cond))return false;
  var f=cond.focusNum||0;
  if(f>0&&m.a!==f&&m.b!==f&&m.ans!==f)return false;
  return true;
}
function pickReviewMistakes(cond,limit){
  if(!limit||!S||!Array.isArray(S.mistakes)||!S.mistakes.length)return [];
  var now=Date.now();
  var pool=S.mistakes.filter(function(m){return mistakeMatchesCond(m,cond)});
  pool.sort(function(a,b){
    var da=(a.nextReviewAt||0)<=now?0:1,db=(b.nextReviewAt||0)<=now?0:1;
    return da-db||((b.wrongCount||0)-(a.wrongCount||0));
  });
  return pool.slice(0,limit).map(function(m){
    return {op:m.op,a:m.a,b:m.b,ans:m.ans,remainder:m.remainder||0,
      difficulty:m.difficulty||1,qtype:cond.qtype||"input",kp:m.kp,
      expr:m.expr||(m.a+" "+m.op+" "+m.b),
      terms:[m.a,m.b],ops:[m.op],termCount:2,focusNum:cond.focusNum||0,
      _m:m,_review:true};
  });
}
function genQuestions(cond,count){
  count=count||10;
  var rev=pickReviewMistakes(cond,Math.min(4,Math.max(1,Math.round(count*0.2))));
  var list=[],seen={},guard=0;
  rev.forEach(function(q){seen[q.expr||(q.op+"|"+q.a+"|"+q.b)]=1;if(q.qtype==="choice")q.options=makeOptions(q)});
  var need=Math.max(0,count-rev.length);
  while(list.length<need&&guard<need*40){
    guard++;
    var q=genOne(cond,0);
    var k=q.expr||(q.op+"|"+q.a+"|"+q.b);   /* 三运算数必须用完整表达式去重 */
    if(seen[k])continue;
    seen[k]=1;
    if(q.qtype==="choice")q.options=makeOptions(q);
    list.push(q);
  }
  while(list.length<need){var q2=genOne(cond,99);if(q2.qtype==="choice")q2.options=makeOptions(q2);list.push(q2)}
  var all=rev.concat(list);
  /* 洗牌：错题分散在整轮题目中，不集中在开头 */
  for(var i=all.length-1;i>0;i--){var j=rnd(0,i),t=all[i];all[i]=all[j];all[j]=t}
  return all;
}'''
rep(OLD_GEN, NEW_GEN, "genQuestions 掺入错题复习")

rep('''  if(s.mode==="review"&&q._m)reviewMistake(q._m,correct);''',
    '''  if(q._m)reviewMistake(q._m,correct);   /* 第16期：掺入的错题在普通练习里也算复习 */''',
    "判题时更新错题掌握度")


# ---------- 3. 知识点中文标签 ----------
NEW_KP = '''/* 第16期：老存档 / 演示数据里可能存着英文 kp（mul_table、borrow、+_2digit…），
   统一显示成中文，避免「薄弱知识点」出现英文条目。已是中文的标签原样保留。 */
var KP_LABELS={
  "mul_table":"表内乘法","div_table":"表内除法","table_div":"表内除法",
  "carry":"进位加法","no_carry":"不进位加法","borrow":"退位减法","no_borrow":"不退位减法",
  "remainder":"有余数除法","exact_division":"整除","multi_mul":"多位数乘法",
  "add_2digit":"两位数加法","sub_2digit":"两位数减法","mul_2digit":"两位数乘法","div_2digit":"两位数除法",
  "+_2digit":"两位数加法","-_2digit":"两位数减法","×_2digit":"两位数乘法","÷_2digit":"两位数除法",
  "add_carry":"进位加法","sub_borrow":"退位减法","mul_carry":"乘法进位","div_exact":"整除"
};
function kpLabel(k){
  k=String(k==null?"":k).trim();
  if(!k)return "综合练习";
  if(KP_LABELS[k])return KP_LABELS[k];
  if(/^[A-Za-z0-9_+\\-×÷ ]+$/.test(k))return "综合练习";   /* 未知英文键不再直接露出 */
  return k;
}
'''
rep('''function weakList(){
  var map={};''', NEW_KP + '''function weakList(){
  var map={};''', "kpLabel 定义")

rep('''  S.mistakes.forEach(function(m){map[m.kp]=(map[m.kp]||0)+m.wrongCount});''',
    '''  S.mistakes.forEach(function(m){var k=kpLabel(m.kp);map[k]=(map[k]||0)+m.wrongCount});''',
    "薄弱知识点按中文标签聚合")

rep('''      +'<div class="grow"><div class="t1">'+esc(r.expr)+" "+r.ans+"</div><div class='t2'>"+esc(r.kp||"")+" · "+fmtDate(r.ts)+"</div></div>"''',
    '''      +'<div class="grow"><div class="t1">'+esc(r.expr)+" "+r.ans+"</div><div class='t2'>"+esc(kpLabel(r.kp))+" · "+fmtDate(r.ts)+"</div></div>"''',
    "最近练习知识点中文")

rep('''      +'<div class="t2">'+esc(m.kp)+" · 错过 "+m.wrongCount+" 次 · 上次填 "+esc(m.lastAnswer||"—")+"</div>"''',
    '''      +'<div class="t2">'+esc(kpLabel(m.kp))+" · 错过 "+m.wrongCount+" 次 · 上次填 "+esc(m.lastAnswer||"—")+"</div>"''',
    "错题本知识点中文")

io.open(SRC, "w", encoding="utf-8").write(h)
print("已更新 index.html：星星总/今字 + 错题掺入复习 + 知识点中文标签")
