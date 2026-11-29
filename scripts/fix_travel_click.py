# -*- coding: utf-8 -*-
"""第14期：修复真实浏览器里「世界旅行点不亮新区域」。

根因（真实 Chrome CDP 复现，jsdom 复现不出）：
  bindWorld() 在 pointerdown 里调用 svg.setPointerCapture(e.pointerId)，
  指针捕获会把随后生成的 click 事件 target 改成 <svg>，
  而点击处理原本绑在 <g data-city> 的 onclick 上 → 色块永远收不到 click，
  表现为「点地图没有任何反应」（无弹窗、无提示、无点亮）。
  jsdom 不实现 setPointerCapture，所以此前所有回归测试都误判为通过。

修复：
  1) 去掉 setPointerCapture；拖拽改带 6px 阈值，轻微抖动仍算点击。
  2) 点击处理改为 #worldWrap 上的事件委托（onclick 属性，不新增 addEventListener），
     从 e.target 向上找 [data-city]，SVG 重建后也不会丢绑定。
  3) 拖拽结束后 350ms 内抑制一次误点击。
  4) lightCity 点亮后立即 worldRefresh()，不必等「继续旅行」按钮才看到新色块。
"""
import io

SRC = "index.html"
h = io.open(SRC, encoding="utf-8").read()


def rep(old, new, tag):
    global h
    n = h.count(old)
    assert n == 1, "%s：期望 1 处，实际 %d 处" % (tag, n)
    h = h.replace(old, new, 1)


OLD_BIND = '''function bindWorld(){
  var wrap=$("#worldWrap");if(!wrap)return;
  document.querySelectorAll("[data-wzoom]").forEach(function(b){b.onclick=function(){worldZoom(b.getAttribute("data-wzoom"))}});
  document.querySelectorAll("[data-city]").forEach(function(p){
    p.onclick=function(){hidePinTip();worldPick(p.getAttribute("data-city"))};
    p.addEventListener("mouseenter",function(){showPinTip(p.getAttribute("data-city"),p)});
    p.addEventListener("mouseleave",hidePinTip);
    p.addEventListener("touchstart",function(){showPinTip(p.getAttribute("data-city"),p)},{passive:true});
  });
  var svg=$("#worldSvg");
  if(svg&&!svg._bound){
    svg._bound=true;
    svg.addEventListener("wheel",function(e){e.preventDefault();hidePinTip();worldZoom(e.deltaY<0?"in":"out")});
    var dragging=false,sx=0,sy=0;
    svg.addEventListener("pointerdown",function(e){dragging=true;sx=e.clientX;sy=e.clientY;hidePinTip();if(svg.setPointerCapture){try{svg.setPointerCapture(e.pointerId)}catch(err){}}});
    svg.addEventListener("pointermove",function(e){if(!dragging)return;worldView.x+=e.clientX-sx;worldView.y+=e.clientY-sy;sx=e.clientX;sy=e.clientY;worldApply()});
    svg.addEventListener("pointerup",function(){dragging=false});
    svg.addEventListener("pointercancel",function(){dragging=false});
  }
  worldApply();
}
'''

NEW_BIND = '''function bindWorld(){
  var wrap=$("#worldWrap");if(!wrap)return;
  document.querySelectorAll("[data-wzoom]").forEach(function(b){b.onclick=function(){worldZoom(b.getAttribute("data-wzoom"))}});
  var dragUntil=0;   /* 第14期：拖拽结束后的误点击抑制窗口，闭包内共享 */
  /* 第14期：点击改为在 #worldWrap 上做事件委托。
     旧实现把 onclick 绑在 <g data-city> 上，而 pointerdown 里的 svg.setPointerCapture()
     会把 click 的 target 改成 <svg>，真实浏览器里色块永远点不亮（jsdom 无指针捕获，测不出来）。 */
  wrap.onclick=function(e){
    if(dragUntil&&Date.now()<dragUntil)return;   /* 拖拽后的误点击 */
    var el=e.target;
    while(el&&el!==wrap){
      if(el.getAttribute&&el.getAttribute("data-city")){
        hidePinTip();worldPick(el.getAttribute("data-city"));return;
      }
      el=el.parentNode;
    }
  };
  document.querySelectorAll("[data-city]").forEach(function(p){
    p.addEventListener("mouseenter",function(){showPinTip(p.getAttribute("data-city"),p)});
    p.addEventListener("mouseleave",hidePinTip);
    p.addEventListener("touchstart",function(){showPinTip(p.getAttribute("data-city"),p)},{passive:true});
  });
  var svg=$("#worldSvg");
  if(svg&&!svg._bound){
    svg._bound=true;
    svg.addEventListener("wheel",function(e){e.preventDefault();hidePinTip();worldZoom(e.deltaY<0?"in":"out")});
    var dragging=false,moved=false,sx=0,sy=0;
    /* 不再 setPointerCapture：指针捕获会吃掉色块的 click */
    svg.addEventListener("pointerdown",function(e){dragging=true;moved=false;sx=e.clientX;sy=e.clientY;hidePinTip()});
    svg.addEventListener("pointermove",function(e){
      if(!dragging)return;
      var dx=e.clientX-sx,dy=e.clientY-sy;
      if(!moved&&Math.abs(dx)+Math.abs(dy)<6)return;   /* 轻微抖动仍算点击 */
      moved=true;
      worldView.x+=dx;worldView.y+=dy;sx=e.clientX;sy=e.clientY;worldApply();
    });
    svg.addEventListener("pointerup",function(){dragging=false;if(moved)dragUntil=Date.now()+350});
    svg.addEventListener("pointercancel",function(){dragging=false;if(moved)dragUntil=Date.now()+350});
  }
  worldApply();
}
'''
rep(OLD_BIND, NEW_BIND, "bindWorld 去指针捕获 + 点击委托")

rep('''  t.visited[city.id]=true;t.currentCity=city.id;t.pickedToday=true;
  save();updateHeader();
  arriveCity(city,byTicket);''',
    '''  t.visited[city.id]=true;t.currentCity=city.id;t.pickedToday=true;
  save();updateHeader();
  if(curPage==="world")worldRefresh();   /* 第14期：点亮后立刻重绘地图，不必等「继续旅行」按钮 */
  arriveCity(city,byTicket);''',
    "点亮后立即重绘地图")

io.open(SRC, "w", encoding="utf-8").write(h)
print("已更新 index.html：去掉 setPointerCapture + 点击委托 + 拖拽阈值 + 点亮后即时重绘")
