# -*- coding: utf-8 -*-
"""生成「已学习数据」试用页 trial.html（每次改动后重新运行本脚本即可）。

特点：
1) 与正式版完全隔离：存档 KEY 改成 math_adventure_trial_v1，
   试用页的答题/购买/存档不会覆盖 index.html 的正式进度。
2) 注入一整套「已经学过」的数据：7 天练习记录、错题、成就、藏品、
   实物奖品进度、家长定价、点亮城市、食物、星星等，打开即可体验所有功能状态。
3) **每次打开自动恢复「可试用」状态**：今日达标、汽油/机票充足、今日可点亮，
   并抑制启动时的达标弹窗（全屏遮罩会挡住首页点击），达标横幅仍保留。
   已点亮的城市、已购买的藏品会保留，可反复试用世界旅行/兑换。
   另外包装 lightCity：点亮后自动复位 pickedToday 并补足燃料，
   同一次打开也能连续点亮多处（仅试用页，正式版仍遵守每日 1 处）。
4) 顶部「试用页」提示条 + 一键重置演示数据。
5) 只生成 trial.html，不改 index.html / apk/www / map-preview.html。
"""
import io

SRC = "index.html"
OUT = "trial.html"
TRIAL_KEY = "math_adventure_trial_v1"

h = io.open(SRC, encoding="utf-8").read()

# 1) 独立存档 KEY
old_key = 'var KEY = "math_adventure_v1";'
assert old_key in h, "KEY 定义未找到"
h = h.replace(old_key, 'var KEY = "%s";' % TRIAL_KEY, 1)

# 2) 注入演示数据 + 提示条（替换启动行）
old_start = 'load();applySkin();rollDate();updateHeader();go("home");_warmVoice();'
assert old_start in h, "启动行未找到"

inject = r'''/* ===== 试用页：注入「已学习」演示数据 + 每次恢复可试用状态（独立存档，不影响正式版） ===== */
(function(){
  var SEED="math_adventure_trial_seeded_v2";
  function reset(){
    try{localStorage.removeItem(KEY);localStorage.removeItem(SEED)}catch(e){}
    location.reload();
  }
  window.resetTrial=reset;
  function buildDemo(){
    var now=Date.now(),DAY=86400000;
    var p={
      nickname:"小学霸",spendablePoints:0,level:7,xp:1840,maxCombo:18,
      totalAnswered:1280,totalCorrect:1152,totalPoints:9640,perfectRounds:6,threeStars:9,
      reviewCorrect:34,masteredCount:12,
      opCorrect:{"+":420,"-":380,"\u00d7":312,"\u00f7":240},
      achievements:{first:now-30*DAY,c10:now-28*DAY,c50:now-20*DAY,c100:now-12*DAY,
        combo5:now-25*DAY,combo10:now-15*DAY,perfect:now-10*DAY,star3:now-9*DAY,
        review:now-8*DAY,p500:now-5*DAY},
      inventory:{veh_bike:2,veh_train:1,veh_plane:1,toy_bear:3,toy_robot:1,toy_puzzle:2,
        curio_jar:1,curio_rainbow:2,curio_music:1,food:2,skin_sky:1,sticker:1},
      activeSkin:"default",petXp:215,
      muted:false,focusMode:false,voice:true,vehAnim:true,
      /* 已达标状态：世界旅行进度 100%、今日任务出现兑换按钮 */
      todayDate:"",todayAnswered:100,todayCorrect:92,todayMaxCombo:12,todayReview:3,
      taskClaimed:{t20:1,t15:1},
      stars:86,starsEarnedTotal:642,todayStars:96,streak:6,streakShield:2,
      dailyGoal:100,dailyGoalReached:true,food:4,parentPin:"",
      prizes:[
        {id:"trial_prize_1",icon:"\ud83c\udfae",name:"游戏机",cost:60,desc:"周末玩 1 小时",baseStars:560},
        {id:"trial_prize_2",icon:"\ud83d\udcda",name:"课外书",cost:30,desc:"挑一本喜欢的书",baseStars:600},
        {id:"trial_prize_3",icon:"\ud83c\udf81",name:"乐高套装",cost:120,desc:"大颗粒积木",baseStars:610}
      ],
      pendingRedeems:[],
      /* 第27期：默认价 ×10，预置自定义价同步 ×10；带迁移标记，避免 load() 再乘一次 */
      shopPrices:{veh_bike:80,toy_bear:60,curio_jar:90},shopPricesScaled:true,
      redeemNotified:{},
      dailyBoxDate:"",dailyBoxUsed:false,
      travel:{gas:2,tickets:1,todayDate:"",pickedToday:false,currentCity:"beijing",
        visited:{beijing:true,shanghai:true,guangzhou:true,shenzhen:true,chengdu:true,
          chongqing:true,xian:true,wuhan:true,hangzhou:true,nanjing:true,qingdao:true,harbin:true,
          kunming:true,hongkong:true,taipei:true,tokyo:true,osaka:true,seoul:true,busan:true,
          singapore:true,bangkok:true,hanoi:true,vienna:true,budapest:true,paris:true,london:true}}
    };
    p.todayDate=today();p.dailyBoxDate=today();p.travel.todayDate=today();
    /* 累计星 642：奖品1 进度 82/60 已达标、奖品2 42/30 已达标、奖品3 32/120 未达标 */
    var recs=[],ops=["+","-","\u00d7","\u00f7"];
    for(var d=6;d>=0;d--){
      for(var i=0;i<12;i++){
        var a=10+((d*7+i*13)%80),b=1+((d*5+i*7)%9),op=ops[(d+i)%4];
        var ok=(i%10!==0);
        recs.push({ts:now-d*DAY-i*60000,op:op,a:a,b:b,
          expr:a+" "+op+" "+b,ans:ok,correct:ok,points:ok?10:0,
          elapsed:1200+(i*137)%4000,kp:({"+":"两位数加法","-":"两位数减法","×":"两位数乘法","÷":"两位数除法"})[op]});
      }
    }
    var mistakes=[
      {key:"\u00d7|7|8",op:"\u00d7",a:7,b:8,ans:56,remainder:0,kp:"表内乘法",difficulty:1,
       wrongCount:3,mastery:20,lastWrongAt:now-2*DAY,nextReviewAt:now-1*DAY,mastered:false,lastAnswer:"54",reason:"口诀记错"},
      {key:"-|52|19",op:"-",a:52,b:19,ans:33,remainder:0,kp:"退位减法",difficulty:1.2,
       wrongCount:2,mastery:40,lastWrongAt:now-3*DAY,nextReviewAt:now-2*DAY,mastered:false,lastAnswer:"43",reason:"退位错"},
      {key:"+|6|7",op:"+",a:6,b:7,ans:13,remainder:0,kp:"进位加法",difficulty:1,
       wrongCount:1,mastery:70,lastWrongAt:now-5*DAY,nextReviewAt:now-1*DAY,mastered:false,lastAnswer:"12",reason:"进位漏了"}
    ];
    return {profile:p,records:recs,mistakes:mistakes,plans:[
      {id:"trial_plan_1",name:"两位数加减",cond:{ops:["+","-"],count:20,digits:2,difficulty:1,qtype:"input",timeLimit:0,carry:true,borrow:true,exactDivision:true},createdAt:now-4*DAY}
    ],defaultPlanId:"trial_plan_1",lastCondition:null,createdAt:now-30*DAY};
  }
  try{
    var raw=localStorage.getItem(KEY),data;
    if(!raw||!localStorage.getItem(SEED)){
      data=buildDemo();
      localStorage.setItem(SEED,"1");
    }else{
      data=JSON.parse(raw);
    }
    /* 每次打开都恢复可试用状态（保留已点亮城市与已购藏品） */
    var p=data.profile||{};
    p.todayDate=today();p.dailyBoxDate=today();
    p.dailyGoalReached=true;
    p.todayAnswered=Math.max(p.todayAnswered||0,p.dailyGoal||100);
    p.todayCorrect=Math.max(p.todayCorrect||0,Math.round((p.dailyGoal||100)*0.92));
    p.todayStars=Math.max(p.todayStars||0,96);
    p.travel=p.travel||{};
    p.travel.todayDate=today();
    p.travel.pickedToday=false;                 /* 允许每天反复点亮试用 */
    p.travel.gas=Math.max(p.travel.gas||0,2);
    p.travel.tickets=Math.max(p.travel.tickets||0,1);
    data.profile=p;
    localStorage.setItem(KEY,JSON.stringify(data));
  }catch(e){}
})();
function trialBanner(){
  var b=document.createElement("div");
  b.id="trialBanner";
  b.style.cssText="position:sticky;top:0;z-index:60;background:#FFF4D6;color:#7A5200;"+
    "border-bottom:1px solid #F0D69A;font-size:12px;font-weight:700;padding:7px 12px;"+
    "display:flex;align-items:center;gap:10px;flex-wrap:wrap";
  b.innerHTML='<span>\ud83e\uddea 试用页 · 已预置「已学习」数据（独立存档，不影响正式版）· 每次打开自动恢复今日达标与旅行燃料</span>'+
    '<button onclick="resetTrial()" style="margin-left:auto;border:1px solid #D9AE55;background:#fff;'+
    'color:#7A5200;border-radius:6px;padding:3px 9px;font-size:11px;cursor:pointer">\ud83d\udd04 重置演示数据</button>';
  document.body.insertBefore(b,document.body.firstChild);
}
try{trialBanner()}catch(e){}
load();
/* 抑制启动达标弹窗：全屏遮罩会挡住首页点击，导致「世界旅行无法进行」；
   达标横幅（首页 .redeem-banner）仍正常展示，可点「去兑换」进奖励中心 */
(function(){
  try{
    var p=S.profile;
    p.redeemNotified=p.redeemNotified||{};
    redeemReadyPrizes(p).forEach(function(pr){p.redeemNotified[prizeNotifyKey(pr)]=true});
    save();
  }catch(e){}
})();
/* 试用页：允许连续点亮（包装 lightCity，仅 trial.html；正式版逻辑不变）。
   点亮后复位 pickedToday 并补足燃料，一次打开就能把世界旅行试个够。 */
(function(){
  var orig=window.lightCity;
  window.lightCity=function(id,byTicket){
    orig(id,byTicket);
    try{
      var t=S.profile.travel;
      if(t.visited[id]){
        t.pickedToday=false;
        t.gas=Math.max(t.gas||0,2);
        t.tickets=Math.max(t.tickets||0,1);
        save();
        if(curPage==="world")worldRefresh();
      }
    }catch(e){}
  };
})();
applySkin();rollDate();updateHeader();go("home");_warmVoice();'''

h = h.replace(old_start, inject, 1)

# 3) 标题标注
h = h.replace("<title>", "<title>[试用] ", 1) if "<title>" in h else h

io.open(OUT, "w", encoding="utf-8").write(h)
print("已生成 %s（独立存档 %s）" % (OUT, TRIAL_KEY))
print("数据：7 天练习记录 / 3 条错题 / 12 项成就 / 12 类藏品 / 3 个实物奖品 / 3 项家长定价 / 25 座点亮城市 / 食物 4 份 / 累计星 642")
print("修复：抑制启动达标弹窗遮罩、设为已达标（旅行进度 100%）、每次打开恢复汽油/机票/pickedToday")
