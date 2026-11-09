// Одноразово переносить реєстр thesis/_build/bib.js у monograph/build/sources.yaml (далі вести лише sources.yaml).
const fs = require("fs"); const path = require("path");
const bib = require(path.resolve(__dirname, "../../thesis/_build/bib.js"));
const esc = s => s.replace(/\r?\n\s*/g, " ").replace(/'/g, "''");
let out = "# Список джерел монографії (ДСТУ 8302:2015). Ключ → опис. Статус перевірки — у lit/registry.md.\n";
for (const [k, v] of Object.entries(bib)) out += `${k}: '${esc(v.text)}'\n`;
fs.writeFileSync(path.join(__dirname, "sources.yaml"), out, "utf8");
console.log(Object.keys(bib).length);
