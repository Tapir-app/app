/* Tragfroh standalone runtime: local storage, photo store, optional AI key, file sharing. Internal storage keys keep the old name "schrankblick" on purpose, so testers keep their data. */
(() => {
"use strict";
const LS_KEY = "schrankblick:v1";
const KEY_AI = "schrankblick:ai-key";
const clone = v => v == null ? v : JSON.parse(JSON.stringify(v));

/* ---------- photos in IndexedDB ---------- */
let idbP = null;
function idb() {
  if (idbP) return idbP;
  idbP = new Promise((res, rej) => {
    const r = indexedDB.open("schrankblick", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("blobs");
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });
  return idbP;
}
async function tx(mode, fn) {
  const d = await idb();
  return new Promise((res, rej) => {
    const t = d.transaction("blobs", mode), s = t.objectStore("blobs");
    const out = fn(s);
    t.oncomplete = () => res(out && "result" in out ? out.result : undefined);
    t.onerror = () => rej(t.error);
  });
}
const urls = new Map();
const blobs = {
  async put(id, blob) { await tx("readwrite", s => s.put(blob, id)); if (urls.has(id)) URL.revokeObjectURL(urls.get(id)); urls.set(id, URL.createObjectURL(blob)); },
  async get(id) { return tx("readonly", s => s.get(id)); },
  async del(id) { await tx("readwrite", s => s.delete(id)); if (urls.has(id)) { URL.revokeObjectURL(urls.get(id)); urls.delete(id); } },
  async keys() { return tx("readonly", s => s.getAllKeys()); },
  async clear() { await tx("readwrite", s => s.clear()); urls.forEach(u => URL.revokeObjectURL(u)); urls.clear(); },
  async preload() { try { for (const k of await this.keys()) { const b = await this.get(k); if (b) urls.set(k, URL.createObjectURL(b)); } } catch {} },
  url(id) { return urls.get(id) || ""; }
};

/* ---------- documents in localStorage ---------- */
let store = { items: {}, listings: {}, plan: null };
try { const raw = localStorage.getItem(LS_KEY); if (raw) store = Object.assign(store, JSON.parse(raw)); } catch {}
const listeners = { items: new Set(), listings: new Set(), plan: new Set() };
function persist() {
  try { localStorage.setItem(LS_KEY, JSON.stringify(store)); }
  catch (e) { throw { code: "quota_exceeded" }; }
}
function snapOf(name) {
  if (name === "plan") return { exists: !!store.plan, data: () => clone(store.plan) };
  const docs = Object.entries(store[name]).map(([id, v]) => ({ id, data: () => clone(v) }));
  return { empty: !docs.length, docs };
}
function emit(name) { const s = snapOf(name); listeners[name].forEach(cb => { try { cb(s); } catch (e) { console.error(e); } }); }
function coll(name) {
  return {
    doc: id => ({
      async set(body) { store[name][id] = clone(body); persist(); emit(name); },
      async update(patch) { store[name][id] = Object.assign(store[name][id] || {}, clone(patch)); persist(); emit(name); },
      async delete() { delete store[name][id]; persist(); emit(name); }
    }),
    onSnapshot(cb) { listeners[name].add(cb); setTimeout(() => cb(snapOf(name)), 0); return () => listeners[name].delete(cb); }
  };
}
const planDoc = {
  async set(v) { store.plan = clone(v); persist(); emit("plan"); },
  onSnapshot(cb) { listeners.plan.add(cb); setTimeout(() => cb(snapOf("plan")), 0); return () => listeners.plan.delete(cb); }
};

const assets = {
  async upload(blob) { const id = "ph" + Date.now().toString(36) + Math.random().toString(36).slice(2, 8); await blobs.put(id, blob); return { id }; },
  async delete(id) { await blobs.del(id); }
};

/* ---------- optional AI with the owner's own key ---------- */
function aiKey() { if (window.Capacitor?.isNativePlatform?.()) return ""; try { return localStorage.getItem(KEY_AI) || ""; } catch { return ""; } } // Store-App: keine versteckte Cloud-KI (Apple-Regel 2.3.1)
const b64 = blob => new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(",")[1]); r.onerror = rej; r.readAsDataURL(blob); });
function makeSample() {
  const key = aiKey();
  if (!key) return null;
  const call = async (prompt, opts = {}) => {
    const content = [];
    for (const img of (opts.images || []).slice(0, 5)) content.push({ type: "image", source: { type: "base64", media_type: img.type || "image/jpeg", data: await b64(img) } });
    content.push({ type: "text", text: prompt });
    let r;
    try {
      r = await fetch("https://api.anthropic.com/v1/messages", {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "x-api-key": key,
          "anthropic-version": "2026-10-21",
          "anthropic-beta": "server-side-fallback-2026-07-01",
          "anthropic-dangerous-direct-browser-access": "true"
        },
        body: JSON.stringify({
          model: "claude-opus-5-5",
          max_tokens: 16000,
          output_config: { effort: opts.modelTier === "quick" ? "low" : "medium" },
          fallbacks: "default",
          messages: [{ role: "user", content }]
        })
      });
    } catch { throw { code: "network" }; }
    if (r.status === 401 || r.status === 403) throw { code: "bad_key" };
    if (r.status === 429) throw { code: "rate_limited" };
    if (!r.ok) throw { code: "api_error", status: r.status };
    const m = await r.json();
    if (m.stop_reason === "refusal") throw { code: "refused" };
    return (m.content || []).filter(b => b.type === "text").map(b => b.text).join("");
  };
  const fn = async (prompt, opts) => ({ text: await call(prompt, opts), truncated: false });
  fn.json = async (prompt, opts) => {
    const t = await call(prompt + "\nGib nur das JSON aus, ohne Erklärung und ohne Codeblock.", opts);
    const s = t.indexOf("{"), e = t.lastIndexOf("}");
    if (s < 0 || e < s) throw { code: "invalid_json" };
    try { return JSON.parse(t.slice(s, e + 1)); } catch { throw { code: "invalid_json" }; }
  };
  fn.limits = async () => ({ images: { maxCount: 5 } });
  return fn;
}

/* ---------- give the viewer a file ---------- */
const downloads = {
  async save({ filename, data }) {
    // In der iPhone-/Android-App: Datei kurz ablegen und über das Teilen-Menü des Systems weitergeben
    const P = window.Capacitor?.isNativePlatform?.() && window.Capacitor.Plugins;
    if (P && P.Filesystem && P.Share) {
      const b64 = await new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(",")[1]); r.onerror = rej; r.readAsDataURL(data); });
      const { uri } = await P.Filesystem.writeFile({ path: filename, data: b64, directory: "CACHE" });
      try { await P.Share.share({ title: filename, files: [uri] }); }
      catch (e) { if (/cancel/i.test(String(e?.message || e))) throw { code: "declined" }; throw e; }
      return;
    }
    const file = new File([data], filename, { type: data.type || "application/octet-stream" });
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      try { await navigator.share({ files: [file] }); return; }
      catch (e) { if (e && e.name === "AbortError") throw { code: "declined" }; }
    }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(file); a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }
};

/* ---------- backup ---------- */
const toDataUrl = blob => new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = rej; r.readAsDataURL(blob); });
async function exportAll(settings) {
  const photos = {};
  for (const k of await blobs.keys()) { const b = await blobs.get(k); if (b) photos[k] = await toDataUrl(b); }
  return new Blob([JSON.stringify({ app: "schrankblick", version: 1, exportedAt: new Date().toISOString(), settings: settings || null, data: store, photos })], { type: "application/json" });
}
async function importAll(file) {
  // Erst alles prüfen und einlesen, dann ersetzen: eine kaputte oder falsche Datei darf nichts löschen
  let j;
  try { j = JSON.parse(await file.text()); } catch { throw new Error("format"); }
  const obj = v => v && typeof v === "object" && !Array.isArray(v);
  if (j?.app !== "schrankblick" || !obj(j.data) || (j.data.items != null && !obj(j.data.items)) || (j.data.listings != null && !obj(j.data.listings))) throw new Error("format");
  const photos = [];
  for (const [k, u] of Object.entries(obj(j.photos) ? j.photos : {})) {
    if (typeof u !== "string" || !u.startsWith("data:")) throw new Error("format");
    photos.push([k, await (await fetch(u)).blob()]);
  }
  const next = { items: j.data.items || {}, listings: j.data.listings || {}, plan: j.data.plan || null };
  // passt die Sicherung in den Speicher? Sonst bleibt alles, wie es war
  const old = localStorage.getItem(LS_KEY);
  try { localStorage.setItem(LS_KEY, JSON.stringify(next)); } catch { throw { code: "quota_exceeded" }; }
  try {
    await blobs.clear();
    for (const [k, b] of photos) await blobs.put(k, b);
  } catch (e) { try { if (old != null) localStorage.setItem(LS_KEY, old); } catch {} throw e; }
  store = next;
  emit("items"); emit("listings"); emit("plan");
  return j.settings || null;
}
async function wipe() {
  store = { items: {}, listings: {}, plan: null };
  try { localStorage.removeItem(LS_KEY); } catch {}
  await blobs.clear();
  emit("items"); emit("listings"); emit("plan");
}

window.SB = {
  db: { items: coll("items"), listings: coll("listings"), plan: planDoc },
  hasData: () => Object.keys(store.items).length > 0,
  assets, blobs, downloads, makeSample, aiKey,
  setAiKey(k) { try { if (k) localStorage.setItem(KEY_AI, k); else localStorage.removeItem(KEY_AI); } catch {} },
  exportAll, importAll, wipe
};
})();
