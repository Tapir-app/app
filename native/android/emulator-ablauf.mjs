// Ablauf im Emulator über die Web-Entwicklerschnittstelle der Test-APK (nur Debug-Bau):
// Einführung → Beispielschrank → Woche → "Foto aufnehmen oder wählen" (Auswahl mit Kamera muss erscheinen).
// Aufruf: node emulator-ablauf.mjs <Ordner für Bilder>
import { execSync } from "node:child_process";
import fs from "node:fs";
import { chromium } from "playwright";

const OUT = process.argv[2] || "bilder", PKG = "de.tragfroh.app";
const sh = c => execSync(c, { encoding: "utf8" }).trim();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const shot = n => { fs.writeFileSync(`${OUT}/${n}.png`, execSync("adb exec-out screencap -p")); console.log("Bild:", n); };
fs.mkdirSync(OUT, { recursive: true });

sh(`adb shell pm clear ${PKG}`);
sh(`adb shell am start -W -n ${PKG}/.MainActivity`);
await sleep(15000);
const pid = sh(`adb shell pidof ${PKG}`);
sh(`adb forward tcp:9333 localabstract:webview_devtools_remote_${pid}`);
const browser = await chromium.connectOverCDP("http://127.0.0.1:9333");
const page = browser.contexts()[0].pages()[0];
const errs = [];
page.on("pageerror", e => errs.push(e.message));

await page.click('[data-onb="pick"][data-v="damen"]', { timeout: 15000 });
for (let i = 0; i < 6 && !(await page.$('[data-onb="examples"]')); i++) {
  const nx = page.locator('[data-onb="next"]').first(); if (await nx.count()) await nx.click({ timeout: 5000 }).catch(() => {}); await sleep(400);
}
await page.click('[data-onb="examples"]', { timeout: 10000 });
await sleep(6000); shot("5-schrank");
await page.click('[data-act="tab"][data-v="woche"]'); await sleep(4000); shot("6-woche");
const n = await page.evaluate(() => document.querySelectorAll(".bkfig, svg.fig, .pfig").length);
console.log("Outfit-Bilder in der Woche:", n);
await page.click('[data-act="tab"][data-v="schrank"]'); await sleep(1000);
await page.evaluate(() => document.querySelector('[data-act="open-add"]')?.click()); await sleep(1500);
await page.click("#photoInput", { timeout: 5000 }); await sleep(4000); shot("7-foto-auswahl");
const ui = sh("adb shell uiautomator dump /sdcard/ui.xml >/dev/null && adb shell cat /sdcard/ui.xml");
const camera = /Kamera|Camera/i.test(ui);
console.log("Kamera im Auswahlmenü:", camera);
sh("adb shell input keyevent 4"); await sleep(1500);
console.log("JS-Fehler:", errs.length ? errs : "keine");
await browser.close();
if (errs.length || !n || !camera) process.exit(1);
