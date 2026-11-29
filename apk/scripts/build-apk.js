/* 一键构建 debug APK（纯 Node + 系统命令，零第三方依赖）
   流程：同步 Web 资源 → 检查/安装 npm 依赖 → 生成 android 工程 → 打补丁 → cap sync → gradlew assembleDebug → 复制 APK
   前置条件（脚本会自动检测并给出指引）：JDK 17、Android SDK（platform 34 + build-tools）、Gradle 由 wrapper 自带
*/
"use strict";
const fs = require("fs");
const path = require("path");
const cp = require("child_process");

const APK_DIR = path.resolve(__dirname, "..");
const ANDROID = path.join(APK_DIR, "android");
const OUT_DIR = path.join(APK_DIR, "output");
const IS_WIN = process.platform === "win32";

function q(s) { return /[\s"]/.test(s) ? '"' + String(s).replace(/"/g, '\\"') + '"' : s; }

/* 统一的命令执行：Windows 下通过 cmd.exe 调用，自动处理含空格的路径与 .cmd 文件 */
function run(cmd, args, opts) {
  opts = opts || {};
  let file = cmd, argv = args;
  if (IS_WIN && !/^[a-zA-Z]:[\\/].*\.exe$/i.test(cmd)) {
    file = process.env.ComSpec || "cmd.exe";
    argv = ["/d", "/s", "/c", [cmd].concat(args).map(q).join(" ")];
  }
  console.log("\n$ " + cmd + " " + args.join(" "));
  const r = cp.spawnSync(file, argv, {
    cwd: opts.cwd || APK_DIR,
    stdio: "inherit",
    env: Object.assign({}, process.env, opts.env || {})
  });
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error("命令失败(" + r.status + "): " + cmd + " " + args.join(" "));
}
function has(cmd, args) {
  const file = IS_WIN ? (process.env.ComSpec || "cmd.exe") : cmd;
  const argv = IS_WIN ? ["/d", "/s", "/c", [cmd].concat(args || ["--version"]).map(q).join(" ")]
                      : (args || ["--version"]);
  const r = cp.spawnSync(file, argv, { stdio: "ignore" });
  return !r.error && r.status === 0;
}
/* 直接调用 Capacitor CLI 的 JS 入口，避免 npx / .cmd 在不同环境的差异 */
function capCli(args, opts) {
  const cli = path.join(APK_DIR, "node_modules", "@capacitor", "cli", "bin", "capacitor");
  if (fs.existsSync(cli)) return run(process.execPath, [cli].concat(args), opts);
  return run("npx", ["cap"].concat(args), opts);
}
function findSdk() {
  const candidates = [
    process.env.ANDROID_HOME,
    process.env.ANDROID_SDK_ROOT,
    process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, "Android", "Sdk"),
    process.env.HOME && path.join(process.env.HOME, "Android", "Sdk"),
    "C:\\Android\\Sdk", "/opt/android-sdk", "/usr/local/android-sdk"
  ].filter(Boolean);
  for (const p of candidates) if (fs.existsSync(path.join(p, "platforms")) && fs.existsSync(path.join(p, "build-tools"))) return p;
  return null;
}
function report(label, ok, hint) {
  console.log("  " + (ok ? "[OK]  " : "[缺失]") + label + (ok ? "" : "  ← " + hint));
  return ok;
}

function main() {
  console.log("==========================================");
  console.log(" 算术大冒险 · Android debug APK 构建");
  console.log("==========================================");

  /* 0. 环境自检（只提示，不中断，方便先生成工程骨架） */
  console.log("\n[0/6] 构建环境检查");
  const javaOK = has("java", ["-version"]) || (process.env.JAVA_HOME && fs.existsSync(process.env.JAVA_HOME));
  const sdk = findSdk();
  const nodeOK = has("node", ["-v"]);
  const npmOK = has("npm", ["-v"]);
  report("Node.js", nodeOK, "https://nodejs.org");
  report("npm", npmOK, "随 Node.js 安装");
  report("JDK 17", javaOK, "安装 JDK 17 并设置 JAVA_HOME");
  report("Android SDK (platform 34 / build-tools)", !!sdk,
    "安装 Android Studio → SDK Manager 勾选 Android 14 (API 34) + SDK Build-Tools；或设置 ANDROID_HOME");
  if (sdk) console.log("       SDK: " + sdk);
  const canBuild = javaOK && !!sdk;
  if (!canBuild) console.log("\n  ⚠ 缺少构建工具链：仍会继续生成完整 Android 工程骨架，但不会执行 Gradle 编译。");
  console.log("       装好上述工具后重新运行本脚本即可直接出包。");

  if (process.argv.indexOf("--check") >= 0) {
    console.log("\n[--check] 仅做环境检查，未执行任何构建步骤。");
    console.log("  SDK 要求：platforms;android-34 与 build-tools;34.0.0（Capacitor 6）");
    console.log("  安装命令示例：sdkmanager \"platforms;android-34\" \"build-tools;34.0.0\" \"platform-tools\"");
    return;
  }

  /* 1. 同步 Web 资源 */
  console.log("\n[1/6] 同步 Web 资源到 www/");
  run("node", [path.join("scripts", "sync-web.js")]);

  /* 2. npm 依赖 */
  console.log("\n[2/6] 检查 npm 依赖");
  if (!fs.existsSync(path.join(APK_DIR, "node_modules", "@capacitor", "cli"))) {
    run("npm", ["install", "--no-audit", "--no-fund"]);
  } else console.log("  已安装，跳过 npm install");

  /* 3. 生成 android 工程 */
  console.log("\n[3/6] 生成 Android 工程");
  if (!fs.existsSync(path.join(ANDROID, "app", "build.gradle"))) {
    capCli(["add", "android"]);
  } else console.log("  android/ 已存在，跳过 cap add android");

  /* 4. 打补丁（图标 / 应用名 / 权限 / 旋转） */
  console.log("\n[4/6] 应用 Android 工程补丁");
  run("node", [path.join("scripts", "patch-android.js")]);

  /* 5. cap sync：把 www 复制进 assets/public */
  console.log("\n[5/6] 同步资源到 Android assets");
  capCli(["sync", "android"]);

  /* 6. Gradle 构建 */
  console.log("\n[6/6] 编译 debug APK");
  if (!canBuild) {
    console.log("  跳过编译（缺少 JDK / Android SDK）。");
    printNextSteps(false, null);
    return;
  }
  const env = {};
  if (sdk) { env.ANDROID_HOME = sdk; env.ANDROID_SDK_ROOT = sdk; }
  const gradle = IS_WIN ? "gradlew.bat" : "./gradlew";
  run(gradle, ["assembleDebug", "--no-daemon"], { cwd: ANDROID, env });

  const built = path.join(ANDROID, "app", "build", "outputs", "apk", "debug", "app-debug.apk");
  if (!fs.existsSync(built)) throw new Error("未找到构建产物: " + built);
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const out = path.join(OUT_DIR, "算术大冒险-debug.apk");
  fs.copyFileSync(built, out);
  console.log("\n  APK 大小: " + (fs.statSync(out).size / 1024 / 1024).toFixed(2) + " MB");
  printNextSteps(true, out);
}

function printNextSteps(built, apk) {
  console.log("\n==========================================");
  if (built) {
    console.log(" 构建成功：");
    console.log("   " + apk);
    console.log("\n 安装到手机（数据线 + USB 调试）：");
    console.log("   adb install -r \"" + apk + "\"");
    console.log("\n 本机已有 adb: C:\\Users\\ESXI\\AppData\\Local\\AndroidTools\\platform-tools\\adb.exe");
    console.log("\n 正式发布需自行生成 keystore 并打签名 release 包（本脚本产出的是 debug 包，仅用于自测）。");
  } else {
    console.log(" Android 工程骨架已就绪：");
    console.log("   " + ANDROID);
    console.log("\n 补齐工具后重新运行即可出包：");
    console.log("   Windows: 双击 build-apk.bat");
    console.log("   命令行:  npm run build:apk");
    console.log("\n 也可以直接用 Android Studio 打开 android/ 目录，点 Run 运行到手机。");
    console.log("\n 需要注意：Capacitor 6 需要 JDK 17 与 Android SDK API 34。");
  }
  console.log("==========================================");
}

try { main(); }
catch (e) {
  console.error("\n[构建中断] " + (e && e.message ? e.message : String(e)));
  console.error("常见原因：SDK 未装对应 platform / build-tools，或 Gradle 首次下载依赖需要联网。");
  process.exit(1);
}
