const fs = require("fs");
const h = fs.readFileSync("index.html", "utf8");
const m = h.match(/var CITIES=\[([\s\S]*?)\n\];/);
const items = [...m[1].matchAll(/\{id:"([^"]+)",name:"([^"]+)",continent:"([^"]+)"/g)];
console.log("城市数:", items.length);
const byCont = {};
items.forEach(r => { (byCont[r[3]] = byCont[r[3]] || []).push(r[1] + "=" + r[2]); });
Object.keys(byCont).forEach(c => console.log("\n[" + c + "] " + byCont[c].length + ":\n" + byCont[c].join(" ")));
// 存 id->name/continent 供国家映射脚本用
fs.writeFileSync("scripts/cities_meta.json", JSON.stringify(items.map(r => ({ id: r[1], name: r[2], continent: r[3] }))));
