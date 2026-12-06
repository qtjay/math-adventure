/* 把根目录的 Web 成品同步到 apk/www（Capacitor 的 webDir）。
   只做纯文件复制，不依赖任何第三方包，可单独运行。 */
"use strict";
const fs = require("fs");
const path = require("path");

const APK_DIR = path.resolve(__dirname, "..");
const WEB_DIR = path.resolve(APK_DIR, "..");
const WWW_DIR = path.join(APK_DIR, "www");

const FILES = [
  "index.html",
  "sw.js",
  "manifest.webmanifest",
  "icon.svg",
  "icon-192.png",
  "icon-512.png"
];

function main() {
  const missing = FILES.filter(f => !fs.existsSync(path.join(WEB_DIR, f)));
  if (missing.length) {
    console.error("[sync-web] 根目录缺少文件: " + missing.join(", "));
    console.error("           根目录应为: " + WEB_DIR);
    process.exit(1);
  }
  fs.mkdirSync(WWW_DIR, { recursive: true });

  // 清空 www，避免残留旧文件被打进 APK
  for (const name of fs.readdirSync(WWW_DIR)) {
    fs.rmSync(path.join(WWW_DIR, name), { recursive: true, force: true });
  }

  let total = 0;
  for (const f of FILES) {
    const src = path.join(WEB_DIR, f);
    const dst = path.join(WWW_DIR, f);
    fs.copyFileSync(src, dst);
    const size = fs.statSync(dst).size;
    total += size;
    console.log("  + " + f.padEnd(22) + (size / 1024).toFixed(1) + " KB");
  }

  // 复制 audio/ 目录（高质量神经语音素材，edge-tts 生成）
  const AUDIO_SRC = path.join(WEB_DIR, "audio");
  const AUDIO_DST = path.join(WWW_DIR, "audio");
  if (fs.existsSync(AUDIO_SRC)) {
    fs.mkdirSync(AUDIO_DST, { recursive: true });
    const audios = fs.readdirSync(AUDIO_SRC).filter(f => /\.(mp3|wav|json)$/i.test(f));
    let audioBytes = 0;
    for (const f of audios) {
      fs.copyFileSync(path.join(AUDIO_SRC, f), path.join(AUDIO_DST, f));
      audioBytes += fs.statSync(path.join(AUDIO_DST, f)).size;
    }
    total += audioBytes;
    console.log("  + audio/            " + audios.length + " 个文件 / " + (audioBytes / 1024).toFixed(1) + " KB");
  }

  // 检查主程序是否已包含原生返回键适配
  const html = fs.readFileSync(path.join(WWW_DIR, "index.html"), "utf8");
  console.log("  返回键适配: " + (html.includes("IS_NATIVE") ? "已包含" : "未包含(将以默认行为运行)"));
  console.log("[sync-web] 完成，共 " + FILES.length + " 个文件 / " + (total / 1024).toFixed(1) + " KB");
}
main();
