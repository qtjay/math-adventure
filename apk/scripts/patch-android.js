/* 为 Capacitor 生成的 android/ 工程打补丁（纯 Node，零依赖）：
   1. 生成各密度启动图标（含 adaptive icon foreground/background）
   2. 应用名改中文
   3. 移除 INTERNET 权限（纯离线儿童应用）
   4. 允许横竖屏自由切换（平板横屏 / 手机竖屏两套界面）
   5. 屏幕旋转不重建 Activity（避免答题状态丢失）
   6. 关闭明文流量、允许备份等细节
   7. 底部导航内缩策略（默认停用）：实测根因在 CSS 层 fixed 锚定，已由 index.html 修复
   可重复运行，幂等。 */
"use strict";
const fs = require("fs");
const path = require("path");
const zlib = require("zlib");

const APK_DIR = path.resolve(__dirname, "..");
const ANDROID = path.join(APK_DIR, "android");
const RES = path.join(ANDROID, "app", "src", "main", "res");
const MANIFEST = path.join(ANDROID, "app", "src", "main", "AndroidManifest.xml");

/* 底部导航内缩策略（构建时切换）—— 默认 off（停用）
   实测根因（CDP 真机诊断 22101316C）：Android WebView 的 layout viewport(899)
   与可视 viewport(823.27) 脱节 76px，.bottomnav{position:fixed;bottom:0} 锚定到
   错误的 899 而被推出可视区；原生层 Window insets / padding 改不动 CSS fixed 的
   包含块，故 v1.0.4 方案A 与 v1.0.5 方案B 均无效。
   真正修复已在 index.html：#app 加 position:relative、.bottomnav 改 position:absolute，
   使包含块变成实测高度等于可视区的 #app(823.27)，bottomnav 回到 759.27~823.27。
   off        —— 默认：不注入任何 Java 代码、不补 import（推荐）。
   decorFits  —— 保留：WindowCompat.setDecorFitsSystemWindows(true)（历史方案A，实测无效）。
   insets     —— 保留：EdgeToEdge.enable + insets listener（历史方案B，实测无效，且会改变
                 WebView 窗口行为引入新变量，非必要勿启用）。
   切换方式：构建时设置环境变量 MATH_NAV_INSET_MODE=decorFits|insets（默认 off）。 */
const NAV_INSET_MODE = process.env.MATH_NAV_INSET_MODE || "off";

/* ---------- 极简 PNG 编码器 ---------- */
function crc32(buf) {
  const table = [];
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  let crc = 0xFFFFFFFF;
  for (let i = 0; i < buf.length; i++) crc = table[(crc ^ buf[i]) & 0xFF] ^ (crc >>> 8);
  return (crc ^ 0xFFFFFFFF) >>> 0;
}
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length, 0);
  const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(body), 0);
  return Buffer.concat([len, body, crc]);
}
function encodePNG(w, h, pixels) {
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; ihdr[9] = 6; // RGBA
  const raw = Buffer.alloc(h * (1 + w * 4));
  for (let y = 0; y < h; y++) {
    raw[y * (1 + w * 4)] = 0;
    pixels.copy(raw, y * (1 + w * 4) + 1, y * w * 4, (y + 1) * w * 4);
  }
  return Buffer.concat([sig, chunk("IHDR", ihdr),
    chunk("IDAT", zlib.deflateSync(raw, { level: 9 })), chunk("IEND", Buffer.alloc(0))]);
}

/* ---------- 图标绘制 ---------- */
/* mode: "square" 普通图标 | "round" 圆形图标 | "foreground" adaptive 前景(透明底) */
function drawIcon(S, mode) {
  const buf = Buffer.alloc(S * S * 4);
  const set = (x, y, r, g, b, a) => {
    x = Math.round(x); y = Math.round(y);
    if (x < 0 || y < 0 || x >= S || y >= S) return;
    const i = (y * S + x) * 4;
    const na = (a === undefined ? 255 : a) / 255, na0 = buf[i + 3] / 255;
    const out = na + na0 * (1 - na);
    if (out <= 0) return;
    buf[i] = Math.round((r * na + buf[i] * na0 * (1 - na)) / out);
    buf[i + 1] = Math.round((g * na + buf[i + 1] * na0 * (1 - na)) / out);
    buf[i + 2] = Math.round((b * na + buf[i + 2] * na0 * (1 - na)) / out);
    buf[i + 3] = Math.round(out * 255);
  };
  const rect = (x0, y0, x1, y1, fn) => {
    for (let y = Math.floor(y0); y <= Math.ceil(y1); y++)
      for (let x = Math.floor(x0); x <= Math.ceil(x1); x++) fn(x, y);
  };
  const disc = (cx, cy, r, fn) => {
    cx = Math.round(cx); cy = Math.round(cy); r = Math.round(r);
    for (let y = cy - r; y <= cy + r; y++) for (let x = cx - r; x <= cx + r; x++)
      if ((x - cx) ** 2 + (y - cy) ** 2 <= r * r) fn(x, y);
  };
  const line = (x0, y0, x1, y1, fn) => {
    const steps = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)) * 2 || 1;
    for (let i = 0; i <= steps; i++) {
      const x = Math.round(x0 + (x1 - x0) * i / steps), y = Math.round(y0 + (y1 - y0) * i / steps);
      rect(x - W, y - W, x + W, y + W, fn);
    }
  };

  const isFg = mode === "foreground";
  // adaptive 前景的可见安全区约为中央 66%；内容按 95% 画布绘制并居中，落在安全区内
  const k = isFg ? 0.95 : 1;
  const V = S * k;
  const ox = (S - V) / 2, oy = (S - V) / 2;
  const white = (x, y) => set(x, y, 255, 255, 255);
  const W = Math.max(1, Math.round(V * 0.030));
  const arm = V * 0.088;
  const gx = ox + V * 0.30;
  const h1 = oy + V * 0.33, h2 = oy + V * 0.67;
  const gxR = ox + V * 0.70;

  // 背景（foreground 模式保持透明）
  if (!isFg) {
    const R = mode === "round" ? S / 2 : S * 0.23;
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      const dx = Math.max(R - x, 0, x - (S - 1 - R));
      const dy = Math.max(R - y, 0, y - (S - 1 - R));
      if (dx * dx + dy * dy > R * R) continue;
      const t = (x + y) / (2 * S);
      set(x, y, Math.round(255 - 20 * t), Math.round(159 - 60 * t), Math.round(90 - 45 * t));
    }
    // 内部浅色面板
    const p = S * 0.16, pr = S * 0.12;
    for (let y = p; y < S - p; y++) for (let x = p; x < S - p; x++) {
      const dx = Math.max(pr - (x - p), 0, (x - p) - (S - 2 * p - 1 - pr));
      const dy = Math.max(pr - (y - p), 0, (y - p) - (S - 2 * p - 1 - pr));
      if (dx * dx + dy * dy > pr * pr) continue;
      set(x, y, 255, 255, 255, 38);
    }
    disc(S * 0.82, S * 0.18, S * 0.075, (x, y) => set(x, y, 255, 209, 102));
  }

  const bar = (cx, cy, hw, hh) => rect(cx - hw, cy - hh, cx + hw, cy + hh, white);
  // 加
  bar(gx, h1, arm, W / 2); bar(gx, h1, W / 2, arm);
  // 减
  bar(gxR, h1, arm, W / 2);
  // 乘
  line(gx - arm * 0.7, h2 - arm * 0.7, gx + arm * 0.7, h2 + arm * 0.7, white);
  line(gx + arm * 0.7, h2 - arm * 0.7, gx - arm * 0.7, h2 + arm * 0.7, white);
  // 除
  bar(gxR, h2, arm, W / 2);
  disc(gxR, h2 - arm * 0.9, W * 0.85, white);
  disc(gxR, h2 + arm * 0.9, W * 0.85, white);

  return encodePNG(S, S, buf);
}

const DENSITIES = [
  { dir: "mipmap-mdpi",    scale: 1 },
  { dir: "mipmap-hdpi",    scale: 1.5 },
  { dir: "mipmap-xhdpi",   scale: 2 },
  { dir: "mipmap-xxhdpi",  scale: 3 },
  { dir: "mipmap-xxxhdpi", scale: 4 }
];

function genIcons() {
  console.log("[patch-android] 生成启动图标...");
  for (const d of DENSITIES) {
    const dir = path.join(RES, d.dir);
    fs.mkdirSync(dir, { recursive: true });
    const launcher = Math.round(48 * d.scale);
    const fg = Math.round(108 * d.scale); // adaptive foreground 画布 108dp
    fs.writeFileSync(path.join(dir, "ic_launcher.png"), drawIcon(launcher, "square"));
    fs.writeFileSync(path.join(dir, "ic_launcher_round.png"), drawIcon(launcher, "round"));
    fs.writeFileSync(path.join(dir, "ic_launcher_foreground.png"), drawIcon(fg, "foreground"));
    console.log("  + " + d.dir + "  launcher=" + launcher + "  foreground=" + fg);
  }
  // adaptive icon 定义（Android 8+）
  const anydpi = path.join(RES, "mipmap-anydpi-v26");
  fs.mkdirSync(anydpi, { recursive: true });
  const xml =
    '<?xml version="1.0" encoding="utf-8"?>\n' +
    '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n' +
    '    <background android:drawable="@color/ic_launcher_background"/>\n' +
    '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n' +
    '</adaptive-icon>\n';
  fs.writeFileSync(path.join(anydpi, "ic_launcher.xml"), xml);
  fs.writeFileSync(path.join(anydpi, "ic_launcher_round.xml"), xml);

  const values = path.join(RES, "values");
  fs.mkdirSync(values, { recursive: true });
  fs.writeFileSync(path.join(values, "ic_launcher_background.xml"),
    '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n' +
    '    <color name="ic_launcher_background">#FF8A4C</color>\n</resources>\n');
}

/* ---------- 文本补丁 ---------- */
function patchStrings() {
  const f = path.join(RES, "values", "strings.xml");
  if (!fs.existsSync(f)) { console.log("  ! 未找到 strings.xml，跳过"); return; }
  let s = fs.readFileSync(f, "utf8");
  const set = (name, value) => {
    const re = new RegExp('(<string\\s+name="' + name + '"[^>]*>)[^<]*(</string>)');
    if (re.test(s)) s = s.replace(re, "$1" + value + "$2");
    else s = s.replace("</resources>", '    <string name="' + name + '">' + value + "</string>\n</resources>");
  };
  set("app_name", "算术大冒险");
  set("title_activity_main", "算术大冒险");
  set("package_name", "cn.workbuddy.mathadventure");
  set("custom_url_scheme", "cn.workbuddy.mathadventure");
  fs.writeFileSync(f, s);
  console.log("  + strings.xml 应用名已改为「算术大冒险」");
}

function patchManifest() {
  if (!fs.existsSync(MANIFEST)) { console.log("  ! 未找到 AndroidManifest.xml，跳过"); return; }
  let s = fs.readFileSync(MANIFEST, "utf8");

  // 1) 移除 INTERNET 权限：应用所有资源都已打包进 assets，纯离线
  const permRe = /\s*<uses-permission\s+android:name="android\.permission\.INTERNET"\s*\/>/g;
  if (permRe.test(s)) {
    s = s.replace(permRe, "");
    console.log("  + 已移除 INTERNET 权限（纯离线）");
    console.log("    若之后要接云端/联网排行榜，需在 AndroidManifest.xml 中加回该权限");
  }

  // 2) 不锁定屏幕方向：手机竖屏 / 平板横屏
  if (/android:screenOrientation=/.test(s)) {
    s = s.replace(/\s*android:screenOrientation="[^"]*"/g, "");
    console.log("  + 已解除屏幕方向锁定");
  }
  // 3) 旋转/尺寸变化不重建 Activity（Capacitor 模板通常已含，这里补齐）
  const actRe = /(<activity\b[^>]*?)(>)/s;
  if (actRe.test(s)) {
    s = s.replace(actRe, function (m, head, tail) {
      const cc = /android:configChanges="([^"]*)"/.exec(head);
      const need = ["orientation", "screenSize", "keyboardHidden", "smallestScreenSize", "screenLayout"];
      if (cc) {
        const parts = cc[1].split("|");
        need.forEach(n => { if (parts.indexOf(n) < 0) parts.push(n); });
        return head.replace(cc[0], 'android:configChanges="' + parts.join("|") + '"') + tail;
      }
      return head + ' android:configChanges="' + need.join("|") + '"' + tail;
    });
    console.log("  + Activity 已配置 configChanges（旋转不丢答题状态）");
  }
  // 4) 关闭明文流量（web 资源走 WebViewAssetLoader，不经网络）
  if (/android:usesCleartextTraffic="true"/.test(s)) {
    s = s.replace(/android:usesCleartextTraffic="true"/, 'android:usesCleartextTraffic="false"');
    console.log("  + 已关闭明文流量");
  }
  fs.writeFileSync(MANIFEST, s);
}

/* ---------- 底部导航内缩补丁（默认停用） ----------
   实测根因是 CSS 层 position:fixed 锚定到 899 的 layout viewport，而可视区只有 823.27，
   已在 index.html 用 #app{position:relative} + .bottomnav{position:absolute} 修复。
   off / none —— 默认：直接跳过，不注入任何 Java 代码、不补 import。
   decorFits / insets —— 历史方案，保留供将来回溯，均已实测无效；仍为幂等注入。 */
function findFile(dir, name) {
  if (!fs.existsSync(dir)) return null;
  let found = null;
  const walk = (d) => {
    for (const entry of fs.readdirSync(d)) {
      const p = path.join(d, entry);
      const st = fs.statSync(p);
      if (st.isDirectory()) walk(p);
      else if (entry === name) found = p;
    }
  };
  walk(dir);
  return found;
}

function patchMainActivity(androidRoot, mode) {
  const root = androidRoot || ANDROID;
  const useMode = mode || NAV_INSET_MODE;

  // 默认停用：根因已在 CSS 层修复，原生注入无效且会引入新变量，直接跳过、不碰 MainActivity.java
  if (useMode === "off" || useMode === "none") {
    console.log("  + 底部导航内缩补丁已停用（模式=" + useMode + "）：根因已由 index.html 的 CSS 定位修复解决");
    return;
  }
  if (useMode !== "decorFits" && useMode !== "insets") {
    console.error("  ! 非法底部导航内缩模式: " + useMode + "（仅支持 off | none | decorFits | insets），跳过");
    return;
  }

  const javaDir = path.join(root, "app", "src", "main", "java");
  const mainFile = findFile(javaDir, "MainActivity.java");
  if (!mainFile) { console.log("  ! 未找到 MainActivity.java，跳过底部导航内缩补丁"); return; }

  let s = fs.readFileSync(mainFile, "utf8");

  // 幂等：本模式已注入则跳过
  const marker = useMode === "decorFits" ? "setDecorFitsSystemWindows" : "setOnApplyWindowInsetsListener";
  if (s.indexOf(marker) >= 0) {
    console.log("  + MainActivity 已含「" + useMode + "」模式补丁，跳过");
    return;
  }

  // 提示另一种模式的历史注入（两种模式叠加会冲突，需重新生成 android/）
  const other = useMode === "decorFits" ? "setOnApplyWindowInsetsListener" : "setDecorFitsSystemWindows";
  if (s.indexOf(other) >= 0) {
    console.log("  ! 检测到「" + (useMode === "decorFits" ? "insets" : "decorFits") + "」模式的历史注入；建议删除 android/ 后重新 npx cap add android，避免两种内缩逻辑叠加");
  }

  // 补齐 import：先 Bundle，再补各模式所需 import（插到最后一个 import 之后，保证顺序整洁）
  if (!/import\s+android\.os\.Bundle\s*;/.test(s)) {
    s = s.replace(/(package\s+[\w.]+\s*;)/, "$1\n\nimport android.os.Bundle;");
  }
  const needImports = useMode === "decorFits"
    ? ["androidx.core.view.WindowCompat"]
    : ["androidx.activity.EdgeToEdge", "android.view.View", "androidx.core.graphics.Insets",
       "androidx.core.view.ViewCompat", "androidx.core.view.WindowInsetsCompat"];
  for (const imp of needImports) {
    const re = new RegExp("import\\s+" + imp.replace(/\./g, "\\.") + "\\s*;");
    if (re.test(s)) continue;
    const lines = s.match(/^import\s+[^;]+;[ \t]*$/gm);
    if (lines && lines.length) {
      const last = lines[lines.length - 1];
      const idx = s.lastIndexOf(last);
      s = s.slice(0, idx + last.length) + "\nimport " + imp + ";" + s.slice(idx + last.length);
    } else {
      s = s.replace(/(package\s+[\w.]+\s*;)/, "$1\n\nimport " + imp + ";");
    }
  }

  // 生成注入代码
  let FIX;
  if (useMode === "decorFits") {
    FIX = "    WindowCompat.setDecorFitsSystemWindows(getWindow(), true); // 内缩到系统导航栏上方，避免底部导航被三键栏遮挡";
  } else {
    FIX = "    EdgeToEdge.enable(this);\n" +
          "    View content = findViewById(android.R.id.content);\n" +
          "    ViewCompat.setOnApplyWindowInsetsListener(content, (v, windowInsets) -> {\n" +
          "        Insets insets = windowInsets.getInsets(WindowInsetsCompat.Type.systemBars());\n" +
          "        v.setPadding(insets.left, insets.top, insets.right, insets.bottom);\n" +
          "        return WindowInsetsCompat.CONSUMED;\n" +
          "    });";
  }

  if (/void\s+onCreate\s*\(/.test(s)) {
    if (/super\.onCreate\s*\(\s*savedInstanceState\s*\)\s*;/.test(s)) {
      s = s.replace(/(super\.onCreate\s*\(\s*savedInstanceState\s*\)\s*;)/, "$1\n" + FIX);
      console.log("  + 已在 MainActivity.onCreate 注入「" + useMode + "」模式内缩代码");
    } else {
      s = s.replace(/(void\s+onCreate\s*\(\s*Bundle\s+savedInstanceState\s*\)\s*\{)/, "$1\n" + FIX);
      console.log("  + 已在 MainActivity.onCreate 开头注入「" + useMode + "」模式内缩代码（未匹配到 super.onCreate）");
    }
  } else {
    const emptyCls = /(public\s+class\s+MainActivity\s+extends\s+BridgeActivity\s*\{\s*\})/;
    if (emptyCls.test(s)) {
      s = s.replace(emptyCls,
        "public class MainActivity extends BridgeActivity {\n  @Override\n  public void onCreate(Bundle savedInstanceState) {\n    super.onCreate(savedInstanceState);\n" + FIX + "\n  }\n}");
    } else {
      s = s.replace(/(public\s+class\s+MainActivity\s+extends\s+BridgeActivity\s*\{)/,
        "$1\n  @Override\n  public void onCreate(Bundle savedInstanceState) {\n    super.onCreate(savedInstanceState);\n" + FIX + "\n  }");
    }
    console.log("  + 已新增 MainActivity.onCreate 并注入「" + useMode + "」模式内缩代码");
  }

  fs.writeFileSync(mainFile, s);
  console.log("  + 底部导航内缩补丁完成（模式=" + useMode + "）: " + path.relative(root, mainFile));
}

function main() {
  if (!fs.existsSync(ANDROID)) {
    console.error("[patch-android] 未找到 android/ 工程，请先运行：npx cap add android");
    process.exit(1);
  }
  console.log("[patch-android] 目标工程: " + ANDROID);
  genIcons();
  console.log("[patch-android] 应用工程补丁...");
  patchStrings();
  patchManifest();
  patchMainActivity();
  console.log("[patch-android] 完成。");
}

module.exports = { patchMainActivity };

if (require.main === module) main();
