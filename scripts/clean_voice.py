# -*- coding: utf-8 -*-
"""语音清理：
1) 移除 speechSynthesis 机械 TTS 兜底（改为静默），只播预生成神经语音 mp3
2) speak() 加防叠加守卫（900ms）+ 避免连续抽到同一句
3) 调用点去重：答对时 correct/combo 二选一；去掉兑换申请/盲盒未中奖的错配语音
4) AUDIO_MAP / VOICES 精简到实际使用场景
"""
import io, re

p = "index.html"
s = io.open(p, encoding="utf-8").read()
orig = s

# ---------- 1) AUDIO_MAP 精简（删 signin / travel_next / travel_done / city） ----------
old_am = '''var AUDIO_MAP={
  correct:["correct_1.mp3","correct_2.mp3","correct_3.mp3","correct_4.mp3"],
  combo:["combo_1.mp3","combo_2.mp3","combo_3.mp3"],
  perfect:["perfect_1.mp3","perfect_2.mp3","perfect_3.mp3"],
  levelup:["levelup_1.mp3","levelup_2.mp3"],
  achieve:["achieve_1.mp3","achieve_2.mp3"],
  signin:["signin_1.mp3","signin_2.mp3"],
  lucky:["lucky_1.mp3","lucky_2.mp3"],
  wrong:["wrong_1.mp3","wrong_2.mp3","wrong_3.mp3"],
  end:["end_1.mp3","end_2.mp3"],
  travel_next:["travel_next_1.mp3","travel_next_2.mp3","travel_next_3.mp3","travel_next_4.mp3"],
  travel_arrive:["travel_arrive_1.mp3","travel_arrive_2.mp3","travel_arrive_3.mp3"],
  travel_done:["travel_done_1.mp3","travel_done_2.mp3"],
  city:{} /* 世界城市无专属语音，speak() 找不到时回退 travel_arrive 通用到站语音 */
};'''
new_am = '''var AUDIO_MAP={
  correct:["correct_1.mp3","correct_2.mp3","correct_3.mp3","correct_4.mp3"],
  combo:["combo_1.mp3","combo_2.mp3","combo_3.mp3"],
  perfect:["perfect_1.mp3","perfect_2.mp3","perfect_3.mp3"],
  levelup:["levelup_1.mp3","levelup_2.mp3"],
  achieve:["achieve_1.mp3","achieve_2.mp3"],
  lucky:["lucky_1.mp3","lucky_2.mp3"],
  wrong:["wrong_1.mp3","wrong_2.mp3","wrong_3.mp3"],
  end:["end_1.mp3","end_2.mp3"],
  travel_arrive:["travel_arrive_1.mp3","travel_arrive_2.mp3","travel_arrive_3.mp3"]
};
/* 说明：只保留实际被调用的场景。signin（签到功能已删）、travel_next/travel_done（无调用点）、
   city（世界城市无专属 mp3，speak("city") 统一回退 travel_arrive）均已移除。 */'''
assert old_am in s, "AUDIO_MAP 未精确匹配"
s = s.replace(old_am, new_am, 1)
print("1) AUDIO_MAP 精简：12 场景 -> 9 场景（删 signin/travel_next/travel_done/city）")

# ---------- 2) VOICES 精简（删 signin/travel_next/travel_done；保留的作为兜底文案，但不再用 TTS 朗读） ----------
s = s.replace('  signin:["签到成功，坚持就是胜利！","又签到啦，连续第{n}天，继续保持！","签到完成，继续加油哦！"],\n', "", 1)
s = re.sub(r'  travel_next:\[[^\n]*\],\n', '', s, count=1)
s = re.sub(r'  travel_done:\[[^\n]*\]\n', '', s, count=1)
print("2) VOICES 删 signin/travel_next/travel_done")

# ---------- 3) 移除 _zhVoice/_loadZhVoice 系统 TTS 声音选择 ----------
old_zh = '''var _zhVoice=null;
function _loadZhVoice(){
  if(!window.speechSynthesis)return;
  try{
    var vs=window.speechSynthesis.getVoices();
    if(vs&&vs.length){
      _zhVoice=null;
      for(var i=0;i<vs.length;i++){
        if(vs[i].lang&&vs[i].lang.indexOf("zh")===0){_zhVoice=vs[i];break}
      }
    }
  }catch(e){}
}
if(window.speechSynthesis){
  _loadZhVoice();
  try{window.speechSynthesis.onvoiceschanged=_loadZhVoice}catch(e){}
}
'''
assert old_zh in s, "_zhVoice 块未匹配"
s = s.replace(old_zh, "/* 机械式系统 TTS 已移除：只使用预生成的神经语音 mp3 */\n", 1)
print("3) 移除 _zhVoice/_loadZhVoice/onvoiceschanged")

# ---------- 4) 重写 speak()：防叠加 + 避免连续重复 + 静默兜底 ----------
old_speak_start = s.index("/* speak：优先播放预生成 mp3（高质量神经语音）；失败回退 speechSynthesis（浏览器 TTS） */")
old_fallback_end = s.index("\n/* ---------- 出题引擎", old_speak_start)
new_block = '''/* speak：只播放预生成的高质量神经语音 mp3。
   - 防叠加：任意两句语音间隔 >= 900ms，避免答对/连击/达标语音互相打断
   - 避免重复：随机选句时避开上一次播放的文件
   - 静默兜底：mp3 加载/播放失败时不再回退机械式系统 TTS，直接静默 */
var _lastVoiceFn="",_lastVoiceTs=0,_voiceGap=900;
function speak(scene,extra){
  if(!S.profile.voice)return;
  var fn=null;
  if(scene==="city"){ /* 世界城市无专属语音，统一用到站通用语音 */
    var af=AUDIO_MAP.travel_arrive;
    if(af&&af.length)fn=af[rnd(0,af.length-1)];
  }else{
    var files=AUDIO_MAP[scene];
    if(files&&files.length){
      fn=files[rnd(0,files.length-1)];
      if(files.length>1&&fn===_lastVoiceFn){ /* 避开上一句，防止连续重复 */
        var ix=files.indexOf(fn);fn=files[(ix+1)%files.length];
      }
    }
  }
  if(!fn)return; /* 无对应音频：静默，不再用机械 TTS */
  var now=Date.now();
  if(now-_lastVoiceTs<_voiceGap)return; /* 防叠加：短时间内不重复触发 */
  _lastVoiceFn=fn;_lastVoiceTs=now;
  var el=_voiceEl();
  if(!el)return;
  try{el.pause()}catch(e){}
  el.src="audio/"+fn;
  try{el.currentTime=0}catch(e){}
  el.muted=false;el.volume=1;
  var pr=null;
  try{pr=el.play()}catch(e){pr=null}
  if(pr&&typeof pr.then==="function")pr.then(function(){}).catch(function(){}); /* 播放失败静默 */
}
/* 保留空壳函数兼容旧调用；系统 TTS 已彻底移除 */
function _speakFallback(){}
'''
s = s[:old_speak_start] + new_block + s[old_fallback_end:]
print("4) speak() 重写：防叠加(900ms)+避开连续重复+静默兜底；_speakFallback 置空")

# ---------- 5) 调用点去重 ----------
# 5a) 答对：连击>=3 只播 combo，否则播 correct（去掉 @70ms/@90ms 双触发）
old_ans = '''    setTimeout(function(){speak("correct")},70);
    if(Math.random()<0.5)launchVehicle("correct");
    if(s.combo>=3){SFX.combo(s.combo);setTimeout(function(){speak("combo",s.combo)},90);if(Math.random()<0.6)launchVehicle("combo3")}'''
new_ans = '''    if(s.combo>=3){SFX.combo(s.combo);speak("combo",s.combo);if(Math.random()<0.6)launchVehicle("combo3")}
    else{speak("correct")}
    if(Math.random()<0.5)launchVehicle("correct");'''
assert old_ans in s, "答对语音区未匹配"
s = s.replace(old_ans, new_ans, 1)
print("5a) 答对语音：correct/combo 二选一，去掉 70/90ms 双触发")

# 5b) 答错语音去掉 setTimeout（避免与下一题叠加，直接播）
s = s.replace('SFX.wrong();setTimeout(function(){speak("wrong")},120);', 'SFX.wrong();speak("wrong");', 1)
print("5b) 答错语音：去掉 120ms 延迟")

# 5c) 兑换申请去掉错配的成就音
s = s.replace('        speak("achieve","兑换申请");\n', '', 1)
print("5c) 兑换申请：去掉错配的成就语音")

# 5d) 盲盒未中奖去掉错配的"练习完成"音
s = s.replace('else{speak("end");toast("🎁 盲盒开出："+result.name+"，明天再来试试运气~")}',
              'else{toast("🎁 盲盒开出："+result.name+"，明天再来试试运气~")}', 1)
print("5d) 盲盒未中奖：去掉错配的 end 语音")

# 5e) 注释更新（顶部说明）
s = s.replace('   speak() 优先播放这些 mp3；加载/播放失败时回退到 speechSynthesis。 */',
              '   speak() 只播放这些 mp3；失败时静默（已移除机械式系统 TTS）。 */', 1)
s = s.replace('/* ---------- 语音鼓励（优先播放预生成神经语音 mp3，失败回退浏览器 TTS） ---------- */',
              '/* ---------- 语音鼓励（只播放预生成神经语音 mp3） ---------- */', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("\n写入完成，文件长度 %d -> %d" % (len(orig), len(s)))
