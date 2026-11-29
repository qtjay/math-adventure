// 从 index.html 提取 CITIES 的 id/x/y，供 Voronoi 计算用
const fs = require("fs");
const h = fs.readFileSync("index.html", "utf8");
const m = h.match(/var CITIES=\[([\s\S]*?)\];/);
if (!m) { console.error("CITIES not found"); process.exit(1); }
const raw = m[1];
const items = [...raw.matchAll(/\{id:"([^"]+)"[^}]*?x:([0-9.]+)[^}]*?y:([0-9.]+)[^}]*?\}/g)];
const out = items.map(r => ({ id: r[1], x: +r[2], y: +r[3] }));
fs.writeFileSync("scripts/cities_coords.json", JSON.stringify(out));
console.log("提取城市数:", out.length);
console.log("前3:", JSON.stringify(out.slice(0, 3)));
console.log("x范围:", Math.min(...out.map(c => c.x)), "-", Math.max(...out.map(c => c.x)));
console.log("y范围:", Math.min(...out.map(c => c.y)), "-", Math.max(...out.map(c => c.y)));
