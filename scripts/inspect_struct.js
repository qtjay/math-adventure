const fs = require("fs");
const h = fs.readFileSync("index.html", "utf8");
console.log("=== records 写入 ===");
h.split("\n").forEach((l, i) => { if (/S\.records\.push|S\.mistakes\.push|S\.plans\.push/.test(l)) console.log((i + 1) + ": " + l.trim()); });
console.log("\n=== 成就 id（前 12）===");
console.log([...h.matchAll(/\{id:"([^"]+)",icon:/g)].map(m => m[1]).slice(0, 12).join(", "));
console.log("\n=== 收藏品 id（按 cat）===");
const shop = h.match(/var SHOP=\[([\s\S]*?)\n\];/)[1];
["vehicle", "toy", "curio"].forEach(c => {
  const items = [...shop.matchAll(new RegExp('\\{id:"([^"]+)"[^}]*cat:"' + c + '"', "g"))].map(m => m[1]);
  console.log(c + ": " + items.join(", "));
});
console.log("\n=== KEY / today() ===");
h.split("\n").forEach((l, i) => { if (/var KEY\s*=|function today\(\)/.test(l)) console.log((i + 1) + ": " + l.trim()); });
console.log("\n=== 启动行 ===");
h.split("\n").forEach((l, i) => { if (/^load\(\);applySkin/.test(l)) console.log((i + 1) + ": " + l.trim()); });
