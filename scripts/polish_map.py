# -*- coding: utf-8 -*-
"""4 处改动：
1) CITIES 加 country 字段（210 城国家映射）+ tooltip 显示「国家 · 城市 · 景点」
2) （已移除布达佩斯特别标记）
3) 去掉相邻可点亮区域的 regpulse 闪烁动画
4) 已点亮区域用马卡龙配色（按城市 hash 分配柔和色）
"""
import re, io

h = open("index.html", encoding="utf-8").read()

# ---------- 1) 国家映射 ----------
COUNTRY = {
# 亚洲
"beijing":"中国","shanghai":"中国","guangzhou":"中国","shenzhen":"中国","chengdu":"中国","chongqing":"中国","xian":"中国","wuhan":"中国","hangzhou":"中国","nanjing":"中国","qingdao":"中国","dalian":"中国","kunming":"中国","urumqi":"中国","lhasa":"中国","harbin":"中国","hongkong":"中国","taipei":"中国",
"tokyo":"日本","osaka":"日本","kyoto":"日本","seoul":"韩国","busan":"韩国","pyongyang":"朝鲜","ulaanbaatar":"蒙古",
"singapore":"新加坡","kualalumpur":"马来西亚","bangkok":"泰国","jakarta":"印度尼西亚","manila":"菲律宾","hanoi":"越南","hochiminh":"越南","yangon":"缅甸","phnompenh":"柬埔寨","vientiane":"老挝",
"newdelhi":"印度","mumbai":"印度","bangalore":"印度","kolkata":"印度","chennai":"印度","hyderabad":"印度","karachi":"巴基斯坦","lahore":"巴基斯坦","islamabad":"巴基斯坦","dhaka":"孟加拉国","colombo":"斯里兰卡","kathmandu":"尼泊尔",
"tehran":"伊朗","baghdad":"伊拉克","riyadh":"沙特阿拉伯","dubai":"阿联酋","doha":"卡塔尔","muscat":"阿曼","istanbul":"土耳其","ankara":"土耳其","telaviv":"以色列","beirut":"黎巴嫩","jerusalem":"以色列",
"astana":"哈萨克斯坦","almaty":"哈萨克斯坦","tashkent":"乌兹别克斯坦",
# 欧洲
"reykjavik":"冰岛","london":"英国","manchester":"英国","edinburgh":"英国","dublin":"爱尔兰",
"paris":"法国","lyon":"法国","marseille":"法国","amsterdam":"荷兰","brussels":"比利时","luxembourg":"卢森堡",
"frankfurt":"德国","berlin":"德国","hamburg":"德国","munich":"德国","zurich":"瑞士","geneva":"瑞士",
"vienna":"奥地利","prague":"捷克","budapest":"匈牙利","warsaw":"波兰","krakow":"波兰",
"copenhagen":"丹麦","stockholm":"瑞典","oslo":"挪威","helsinki":"芬兰",
"moscow":"俄罗斯","stpetersburg":"俄罗斯","kyiv":"乌克兰","minsk":"白俄罗斯","bucharest":"罗马尼亚","sofia":"保加利亚","belgrade":"塞尔维亚","zagreb":"克罗地亚","athens":"希腊",
"rome":"意大利","milan":"意大利","venice":"意大利","naples":"意大利","madrid":"西班牙","barcelona":"西班牙","seville":"西班牙","lisbon":"葡萄牙","porto":"葡萄牙",
# 非洲
"cairo":"埃及","alexandria":"埃及","casablanca":"摩洛哥","marrakech":"摩洛哥","tunis":"突尼斯","algiers":"阿尔及利亚","tripoli":"利比亚",
"dakar":"塞内加尔","bamako":"马里","ouagadougou":"布基纳法索","niamey":"尼日尔","ndjamena":"乍得","khartoum":"苏丹",
"addisababa":"埃塞俄比亚","asmara":"厄立特里亚","djibouti":"吉布提","mogadishu":"索马里","nairobi":"肯尼亚","mombasa":"肯尼亚","daressalaam":"坦桑尼亚","kampala":"乌干达",
"kano":"尼日利亚","abuja":"尼日利亚","lagos":"尼日利亚","accra":"加纳","abidjan":"科特迪瓦","yaounde":"喀麦隆","libreville":"加蓬","brazzaville":"刚果（布）","kinshasa":"刚果（金）","luanda":"安哥拉",
"lusaka":"赞比亚","harare":"津巴布韦","maputo":"莫桑比克","antananarivo":"马达加斯加","windhoek":"纳米比亚","gaborone":"博茨瓦纳","johannesburg":"南非","durban":"南非","capetown":"南非",
# 北美洲
"newyork":"美国","boston":"美国","philadelphia":"美国","washington":"美国","atlanta":"美国","miami":"美国","chicago":"美国","detroit":"美国","minneapolis":"美国","seattle":"美国","sanfrancisco":"美国","losangeles":"美国","sandiego":"美国","phoenix":"美国","lasvegas":"美国","denver":"美国","dallas":"美国","houston":"美国","sanantonio":"美国",
"toronto":"加拿大","montreal":"加拿大","ottawa":"加拿大","winnipeg":"加拿大","edmonton":"加拿大","calgary":"加拿大","vancouver":"加拿大",
"mexicocity":"墨西哥","guadalajara":"墨西哥","monterrey":"墨西哥","cancun":"墨西哥","havana":"古巴",
# 南美洲
"bogota":"哥伦比亚","medellin":"哥伦比亚","cali":"哥伦比亚","quito":"厄瓜多尔","caracas":"委内瑞拉","lima":"秘鲁","cusco":"秘鲁","lapaz":"玻利维亚","santiago":"智利","buenosaires":"阿根廷","montevideo":"乌拉圭","asuncion":"巴拉圭",
"saopaulo":"巴西","rio":"巴西","brasilia":"巴西","salvador":"巴西","recife":"巴西","fortaleza":"巴西","belem":"巴西","manaus":"巴西",
# 大洋洲
"sydney":"澳大利亚","melbourne":"澳大利亚","brisbane":"澳大利亚","perth":"澳大利亚","adelaide":"澳大利亚","darwin":"澳大利亚","cairns":"澳大利亚","hobart":"澳大利亚",
"auckland":"新西兰","wellington":"新西兰","christchurch":"新西兰","suva":"斐济","noumea":"新喀里多尼亚","papeete":"法属波利尼西亚",
}

# 给每个 CITIES 条目插入 country 字段（在 continent 后）
def add_country(m):
    cid, name, cont = m.group(1), m.group(2), m.group(3)
    country = COUNTRY.get(cid, "")
    if not country:
        print("  !! 缺国家映射:", cid, name)
    return '{id:"%s",name:"%s",continent:"%s",country:"%s"' % (cid, name, cont, country)

h2, n = re.subn(r'\{id:"([^"]+)",name:"([^"]+)",continent:"([^"]+)"', add_country, h)
assert n == 210, f"插入 country 次数 {n} != 210"
h = h2
print(f"1) 已给 {n} 城加 country 字段")

# tooltip 改为「国家 · 城市 · 景点」
old_tip = "tip.innerHTML='<b>'+c.emoji+' '+c.name+'</b><span style=\"opacity:.78\"> · '+c.spot+'</span>';"
new_tip = "tip.innerHTML='<b>'+c.emoji+' '+c.name+'</b><span style=\"opacity:.78\"> · '+(c.country?c.country+' · ':'')+c.spot+'</span>';"
assert old_tip in h, "tooltip 未找到"
h = h.replace(old_tip, new_tip, 1)
print("2) tooltip 显示「国家 · 城市 · 景点」")

# 3) 去闪烁：删 regpulse 动画与 drop-shadow，改为静态黄边
h = h.replace(".cityregion.pickable{filter:drop-shadow(0 0 4px rgba(255,197,66,.6))}\n", "", 1)
h = h.replace(".cityregion.pickable path{animation:regpulse 1.6s ease-out infinite}\n", "", 1)
# @keyframes regpulse 含嵌套 { }，需完整删除整段（含内部 0%/50%/100% 规则）
h = re.sub(r"@keyframes regpulse\{(?:[^{}]|\{[^{}]*\})*\}\n?", "", h, count=1)
print("3) 已删除 regpulse 闪烁动画与 drop-shadow 光晕")

# 4) 马卡龙配色：按城市 hash 分配柔和色
MACARON = ["#FFB3BA","#FFDFBA","#FFFFBA","#BAFFC9","#BAE1FF","#E8BAFF","#FFBAE8","#B9F3E4","#FFC9B9","#D4BAFF"]
old_color = '''    fill=cur?"#22C1D6":"#17A2B8";
    stroke=cur?"#117A8B":"#0E7C8A";
    sw=cur?2:1.5;'''
new_color = '''    var mk=MACARON[hashStr(city.id)%MACARON.length];
    fill=mk;
    stroke=shade(mk,-18);
    sw=cur?2:1.5;'''
assert old_color in h, "配色行未找到"
h = h.replace(old_color, new_color, 1)

# 加 MACARON 常量、hashStr、shade 工具函数（放在 cityRegion 之前）
helpers = '''var MACARON=["#FFB3BA","#FFDFBA","#FFFFBA","#BAFFC9","#BAE1FF","#E8BAFF","#FFBAE8","#B9F3E4","#FFC9B9","#D4BAFF"];
function hashStr(s){var h=0;for(var i=0;i<s.length;i++){h=(h*31+s.charCodeAt(i))|0}return Math.abs(h)}
function shade(hex,d){var n=parseInt(hex.slice(1),16);var r=clamp((n>>16)+d,0,255),g=clamp(((n>>8)&255)+d,0,255),b=clamp((n&255)+d,0,255);return "#"+((1<<24)+(r<<16)+(g<<8)+b).toString(16).slice(1)}
'''
h = h.replace("function cityRegion(city,t){", helpers + "function cityRegion(city,t){", 1)
# 图例已点亮颜色改中性（马卡龙示意）
h = h.replace(".world-legend .dot.visited{background:#17A2B8}", ".world-legend .dot.visited{background:linear-gradient(135deg,#FFB3BA,#BAE1FF,#BAFFC9)}", 1)
print("4) 已点亮区域改马卡龙配色（10 色 hash 分配）+ 图例渐变")

open("index.html", "w", encoding="utf-8").write(h)
print("写入完成")
