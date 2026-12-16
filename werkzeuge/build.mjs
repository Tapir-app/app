// Baut den Ordner dist/: dieselbe App, aber verdichtet (ohne Kommentare, kurze Namen).
// Aufruf: node werkzeuge/build.mjs   (braucht html-minifier-terser und terser, siehe Workflow)
import { minify as minHtml } from "html-minifier-terser";
import { minify as minJs } from "terser";
import fs from "node:fs";
import path from "node:path";

const OUT = "dist";
const COPY = ["manifest.webmanifest", "impressum.html", "datenschutz.html", "recht.css", "orte.json", "icons", "fonts", "ki", "katalog", "baukasten", "tapir"];
const JS = ["shim.js", "sw.js"];
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT);
for (const f of COPY) fs.cpSync(f, path.join(OUT, f), { recursive: true });
fs.copyFileSync("werkzeuge/htaccess.txt", path.join(OUT, ".htaccess"));

const terserOpts = { compress: { passes: 2 }, mangle: true, format: { comments: false } };
for (const f of JS) {
  const r = await minJs(fs.readFileSync(f, "utf8"), terserOpts);
  fs.writeFileSync(path.join(OUT, f), r.code);
}
const er = await minJs(fs.readFileSync("ki/erkennen.js", "utf8"), { ...terserOpts, module: true });
fs.writeFileSync(path.join(OUT, "ki/erkennen.js"), er.code);

const html = await minHtml(fs.readFileSync("index.html", "utf8"), {
  collapseWhitespace: true, conservativeCollapse: true, removeComments: true,
  minifyCSS: true, minifyJS: terserOpts,
});
fs.writeFileSync(path.join(OUT, "index.html"), html);
const kb = f => Math.round(fs.statSync(f).size / 1024);
console.log(`index.html ${kb("index.html")} KB -> ${kb(path.join(OUT, "index.html"))} KB`);
