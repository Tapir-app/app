// Schnelltest vor jedem Livegang: prüft den fertig gebauten Ordner dist/.
// Aufruf: node werkzeuge/build.mjs && node werkzeuge/schnelltest.mjs
// Teil 1 (immer): Dateien da, Versionen passen zusammen, Skripte lassen sich lesen.
// Teil 2 (wenn Playwright installiert ist): App im Handy-Format öffnen, Beispielschrank laden,
// Wochenplan, Schrank und Verkaufen anklicken. Jeder Fehler im Browser bricht den Livegang ab.
import fs from "node:fs";
import path from "node:path";
import http from "node:http";

const DIST = "dist";
const TABS = ["woche", "schrank", "waesche", "verkaufen"];
const fails = [];
const check = (ok, msg) => { if (!ok) fails.push(msg); };

/* ---------- Teil 1: Dateien ---------- */
const read = f => fs.readFileSync(path.join(DIST, f), "utf8");
check(fs.existsSync(path.join(DIST, "index.html")), "dist/index.html fehlt");
const html = read("index.html"), sw = read("sw.js");
// Versionen aus den Quelldateien (in dist/ sind die Namen verkürzt)
const appV = fs.readFileSync("index.html", "utf8").match(/APP_VERSION\s*=\s*"([\d.]+)"/)?.[1];
const swV = sw.match(/"sb-([\d.]+)"/)?.[1];
check(appV && appV === swV, `Version passt nicht: index.html ${appV}, sw.js ${swV}`);
const shell = JSON.parse(sw.match(/\[("\.\/".*?)\]/s)?.[0] || "[]");
check(shell.length > 5, "Liste der Offline-Dateien in sw.js nicht gefunden");
for (const f of shell) if (f !== "./") check(fs.existsSync(path.join(DIST, f)), `Offline-Datei fehlt: ${f}`);
for (const [i, m] of [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].entries()) {
  try { new Function(m[1]); } catch (e) { fails.push(`Skript ${i + 1} in index.html: ${e.message}`); }
}
for (const f of ["shim.js", "sw.js"]) { try { new Function(read(f)); } catch (e) { fails.push(`${f}: ${e.message}`); } }
// jedes Outfit-Foto, das der Baukasten nennt (H02, D47, SH01 …), muss mit Maske da sein
const src = fs.readFileSync("index.html", "utf8");
for (const id of new Set([...src.matchAll(/"(S?[HD]\d\d)"/g)].map(m => m[1])))
  for (const f of [`${id}.webp`, `${id}-maske.png`]) check(fs.existsSync(path.join(DIST, "baukasten", f)), `Bild fehlt: baukasten/${f}`);

/* ---------- Teil 2: im Browser ---------- */
let pw = null;
try { pw = await import("playwright"); } catch {
  // auch eine global installierte Version nehmen
  try { const { createRequire } = await import("node:module"); pw = createRequire(path.resolve("x.js"))("playwright"); } catch {}
}
if (pw) {
  const TYPES = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".css": "text/css", ".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json" };
  const srv = http.createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, "http://x").pathname);
    if (p.endsWith("/")) p += "index.html";
    const f = path.join(DIST, p);
    if (!f.startsWith(DIST) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream" });
    fs.createReadStream(f).pipe(res);
  }).listen(0);
  const base = `http://127.0.0.1:${srv.address().port}/`;
  const browser = await pw.chromium.launch();
  try {
    for (const who of ["damen", "herren"]) {
      const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, locale: "de-DE", timezoneId: "Europe/Berlin" });
      // kein echtes Wetter im Test: feste Antwort
      await ctx.route(/brightsky|met\.no/, r => r.fulfill({ status: 503, body: "" }));
      const page = await ctx.newPage();
      const errs = [];
      page.on("pageerror", e => errs.push(e.message));
      page.on("console", m => { if (m.type() === "error" && !/Failed to load resource|503/.test(m.text())) errs.push(m.text()); });
      await page.goto(base, { waitUntil: "load" });
      await page.click(`[data-onb="pick"][data-v="${who}"]`, { timeout: 15000 });
      for (let i = 0; i < 6 && !(await page.$('[data-onb="examples"]')); i++) {
        // Locator statt festem Element: die Einführung zeichnet die Seite beim Blättern neu (sonst "not attached to the DOM")
        const nx = page.locator('[data-onb="next"]').first(); if (await nx.count()) await nx.click({ timeout: 5000 }).catch(() => {}); await page.waitForTimeout(200);
      }
      await page.click('[data-onb="examples"]', { timeout: 10000 });
      await page.waitForTimeout(1500);
      const n = await page.evaluate(() => document.querySelectorAll(".bkfig, svg.fig, .pfig").length);
      check(n > 0, `${who}: kein Outfit-Bild auf der Startseite`);
      for (const tab of TABS) {
        const b = await page.$(`nav [data-act="tab"][data-v="${tab}"]`);
        check(!!b, `${who}: Knopf für ${tab} fehlt`);
        if (b) { await b.click(); await page.waitForTimeout(500); }
      }
      await page.waitForTimeout(2500);
      for (const e of errs) fails.push(`${who}: Fehler im Browser: ${e}`);
      await ctx.close();
    }
  } finally { await browser.close(); srv.close(); }
} else console.log("Playwright fehlt: nur Teil 1 geprüft");

if (fails.length) { console.error("Schnelltest NICHT bestanden:\n- " + fails.join("\n- ")); process.exit(1); }
console.log(`Schnelltest bestanden (Version ${appV}${pw ? ", Damen und Herren im Browser" : ""})`);
