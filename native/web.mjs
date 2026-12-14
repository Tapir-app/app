// Holt die Web-App in den Ordner www/, aus dem die iPhone-App gebaut wird.
// Nutzt denselben Build wie die Website (werkzeuge/build.mjs, verdichteter Code).
import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const run = cmd => execSync(cmd, { cwd: root, stdio: "inherit" });
run("npm install --no-save --no-package-lock html-minifier-terser@7.2.0 terser@5.36.0");
run("node werkzeuge/build.mjs");
const www = path.join(import.meta.dirname, "www");
fs.rmSync(www, { recursive: true, force: true });
fs.cpSync(path.join(root, "dist"), www, { recursive: true });
// Im iPhone-Rahmen braucht es weder Service Worker noch .htaccess
for (const f of ["sw.js", ".htaccess"]) fs.rmSync(path.join(www, f), { force: true });
console.log("www/ ist bereit.");
