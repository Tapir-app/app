/* Tragfroh: Kleidung auf dem Foto freistellen (Hintergrund weg). Kein Foto verlässt das Gerät.
   Modell: U²-Net klein (u2netp, Apache 2.0, 4,6 MB), Laufzeit: ONNX Runtime Web aus ../ki/.
   Danach wird die grobe Maske (320 × 320) an den Kanten des echten Fotos ausgerichtet (Guided Filter),
   Bügelhaken oben abgeschnitten, schiefe Teile gerade gedreht und Falten auf Wunsch etwas gemildert. */
import * as ort from "../ki/ort.wasm.min.mjs";

ort.env.wasm.wasmPaths = new URL("../ki/", import.meta.url).href;
ort.env.wasm.numThreads = 1;
ort.env.logLevel = "error";

const S = 320;
const MEAN = [0.485, 0.456, 0.406], STD = [0.229, 0.224, 0.225];
const MAXSEITE = 1000;
let session = null;

export async function laden() {
  if (!session) session = ort.InferenceSession.create(new URL("./u2netp.onnx", import.meta.url).href, { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
  return session;
}

/* Kleine Flecken weg (nur Flächen ab 8 % der größten bleiben), kleine Löcher im Teil zu. */
function aufraeumen(m) {
  const N = S * S, lab = new Int32Array(N), sizes = [0], stack = [];
  const nb = (p, f) => { const x = p % S; if (x > 0) f(p - 1); if (x < S - 1) f(p + 1); if (p >= S) f(p - S); if (p < N - S) f(p + S); };
  for (let i = 0; i < N; i++) {
    if (m[i] < 0.35 || lab[i]) continue;
    const id = sizes.length; let n = 0; stack.push(i); lab[i] = id;
    while (stack.length) { const p = stack.pop(); n++; nb(p, q => { if (!lab[q] && m[q] >= 0.35) { lab[q] = id; stack.push(q); } }); }
    sizes.push(n);
  }
  const max = Math.max(0, ...sizes);
  let flaeche = 0;
  for (let i = 0; i < N; i++) {
    if (m[i] < 0.35) { m[i] = m[i] < 0.15 ? 0 : (m[i] - 0.15) / 0.2 * 0.5; continue; }
    if (sizes[lab[i]] < max * 0.08) m[i] = 0; else flaeche++;
  }
  // Löcher: Hintergrund vom Rand aus füllen; was nicht erreicht wird und klein ist, gehört zum Teil
  const aussen = new Uint8Array(N);
  for (let i = 0; i < N; i++) {
    const x = i % S, y = (i / S) | 0;
    if ((x === 0 || y === 0 || x === S - 1 || y === S - 1) && m[i] < 0.5 && !aussen[i]) {
      aussen[i] = 1; stack.push(i);
      while (stack.length) { const p = stack.pop(); nb(p, q => { if (!aussen[q] && m[q] < 0.5) { aussen[q] = 1; stack.push(q); } }); }
    }
  }
  const loch = new Uint8Array(N);
  for (let i = 0; i < N; i++) {
    if (aussen[i] || m[i] >= 0.5 || loch[i]) continue;
    const teil = []; loch[i] = 1; stack.push(i);
    while (stack.length) { const p = stack.pop(); teil.push(p); nb(p, q => { if (!aussen[q] && !loch[q] && m[q] < 0.5) { loch[q] = 1; stack.push(q); } }); }
    if (teil.length < flaeche * 0.03) for (const p of teil) m[p] = 1;
  }
  return m;
}

/* Kastenfilter (Mittelwert über (2r+1)²) per Summentabelle. */
function box(src, W, H, r) {
  const I = new Float64Array((W + 1) * (H + 1));
  for (let y = 0; y < H; y++) {
    let row = 0;
    for (let x = 0; x < W; x++) { row += src[y * W + x]; I[(y + 1) * (W + 1) + x + 1] = I[y * (W + 1) + x + 1] + row; }
  }
  const out = new Float32Array(W * H);
  for (let y = 0; y < H; y++) {
    const y0 = Math.max(0, y - r), y1 = Math.min(H, y + r + 1);
    for (let x = 0; x < W; x++) {
      const x0 = Math.max(0, x - r), x1 = Math.min(W, x + r + 1);
      out[y * W + x] = (I[y1 * (W + 1) + x1] - I[y0 * (W + 1) + x1] - I[y1 * (W + 1) + x0] + I[y0 * (W + 1) + x0]) / ((x1 - x0) * (y1 - y0));
    }
  }
  return out;
}

/* Guided Filter (He u. a.): glättet p, folgt dabei den Kanten von g. */
function guided(g, p, W, H, r, eps) {
  const n = W * H, gp = new Float32Array(n), gg = new Float32Array(n);
  for (let i = 0; i < n; i++) { gp[i] = g[i] * p[i]; gg[i] = g[i] * g[i]; }
  const mg = box(g, W, H, r), mp = box(p, W, H, r), mgp = box(gp, W, H, r), mgg = box(gg, W, H, r);
  const a = new Float32Array(n), b = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const v = mgg[i] - mg[i] * mg[i], c = mgp[i] - mg[i] * mp[i];
    a[i] = c / (v + eps); b[i] = mp[i] - a[i] * mg[i];
  }
  const ma = box(a, W, H, r), mb = box(b, W, H, r), q = new Float32Array(n);
  for (let i = 0; i < n; i++) q[i] = ma[i] * g[i] + mb[i];
  return q;
}

function leinwand(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }

/* Liefert ein Canvas: nur das Kleidungsstück, transparenter Hintergrund, eng zugeschnitten.
   opt.glaetten (Standard an): Falten und Knitter etwas weicher. */
export async function freistellen(bild, opt = {}) {
  const glaetten = opt.glaetten !== false;
  const s = await laden();
  const w0 = bild.naturalWidth || bild.width, h0 = bild.naturalHeight || bild.height;

  // 1) Grobe Maske mit dem Modell
  const c = leinwand(S, S);
  const cx = c.getContext("2d", { willReadFrequently: true }); cx.drawImage(bild, 0, 0, S, S);
  const px = cx.getImageData(0, 0, S, S).data;
  const inp = new Float32Array(3 * S * S);
  for (let i = 0; i < S * S; i++) for (let k = 0; k < 3; k++) inp[k * S * S + i] = (px[i * 4 + k] / 255 - MEAN[k]) / STD[k];
  const out = await s.run({ [s.inputNames[0]]: new ort.Tensor("float32", inp, [1, 3, S, S]) });
  const raw = out[s.outputNames[0]].data;
  let lo = Infinity, hi = -Infinity;
  for (const v of raw) { if (v < lo) lo = v; if (v > hi) hi = v; }
  const m = new Float32Array(S * S);
  for (let i = 0; i < S * S; i++) m[i] = (raw[i] - lo) / (hi - lo + 1e-6);
  aufraeumen(m);

  // 2) Foto in Arbeitsgröße, Maske weich hochziehen
  const sc = Math.min(1, MAXSEITE / Math.max(w0, h0));
  const W = Math.round(w0 * sc), H = Math.round(h0 * sc), n = W * H;
  const f = leinwand(W, H), fx = f.getContext("2d", { willReadFrequently: true });
  fx.drawImage(bild, 0, 0, W, H);
  const img = fx.getImageData(0, 0, W, H), d = img.data;
  const mc = leinwand(S, S), mx = mc.getContext("2d"), md = mx.createImageData(S, S);
  for (let i = 0; i < S * S; i++) { md.data[i * 4] = md.data[i * 4 + 1] = md.data[i * 4 + 2] = 255; md.data[i * 4 + 3] = Math.round(m[i] * 255); }
  mx.putImageData(md, 0, 0);
  const uc = leinwand(W, H), ux = uc.getContext("2d", { willReadFrequently: true });
  ux.imageSmoothingQuality = "high"; ux.drawImage(mc, 0, 0, W, H);
  const ud = ux.getImageData(0, 0, W, H).data;
  const p = new Float32Array(n), g = new Float32Array(n);
  for (let i = 0; i < n; i++) { p[i] = ud[i * 4 + 3] / 255; g[i] = (0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2]) / 255; }

  // 3) Kante an das Foto anpassen
  const r = Math.max(3, Math.round(Math.max(W, H) / 140));
  const q = guided(g, p, W, H, r, 1e-3);
  const a = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let v = (q[i] - 0.3) / 0.4; v = v < 0 ? 0 : v > 1 ? 1 : v;
    a[i] = p[i] < 0.02 ? 0 : v; // nichts dazuerfinden, wo das Modell sicher Hintergrund sah
  }

  untergrundWeg(d, a, W, H);

  // 4) Bügelhaken: schmale Zeilen ganz oben weg
  const breite = new Int32Array(H); let maxB = 0;
  for (let y = 0; y < H; y++) { let b = 0; for (let x = 0; x < W; x++) if (a[y * W + x] > 0.5) b++; breite[y] = b; if (b > maxB) maxB = b; }
  let y = 0; while (y < H && breite[y] === 0) y++;
  const start = y;
  while (y < H && breite[y] < maxB * 0.12) y++;
  if (y - start > 2 && y < H * 0.4) for (let yy = start; yy < y; yy++) a.fill(0, yy * W, yy * W + W);

  // 5) Falten mildern: Helligkeit kantenerhaltend glätten
  if (glaetten) {
    const rr = Math.max(2, Math.round(Math.max(W, H) / 220));
    const gs = guided(g, g, W, H, rr, 0.0025);
    for (let i = 0; i < n; i++) {
      if (a[i] === 0) continue;
      const dl = (gs[i] - g[i]) * 0.65 * 255;
      d[i * 4] += dl; d[i * 4 + 1] += dl; d[i * 4 + 2] += dl; // Uint8Clamped kappt selbst
    }
  }

  // Kantenfarbe säubern: halb durchsichtige Randpixel bekommen die Farbe des Teils statt des Untergrunds
  {
    const hart = new Float32Array(n), kan = [new Float32Array(n), new Float32Array(n), new Float32Array(n)];
    for (let i = 0; i < n; i++) if (a[i] > 0.95) { hart[i] = 1; for (let k = 0; k < 3; k++) kan[k][i] = d[i * 4 + k]; }
    const rk = Math.max(3, Math.round(Math.max(W, H) / 120)), mh = box(hart, W, H, rk);
    const mk = kan.map(c => box(c, W, H, rk));
    for (let i = 0; i < n; i++) {
      if (a[i] === 0 || a[i] > 0.95 || mh[i] < 0.02) continue;
      const t = Math.min(1, (1 - a[i]) * 1.6 + 0.3);
      for (let k = 0; k < 3; k++) d[i * 4 + k] = d[i * 4 + k] * (1 - t) + mk[k][i] / mh[i] * t;
    }
  }

  // 6) Lage bestimmen (Schwerpunkt, Hauptachse) und Rahmen
  let sw = 0, sx = 0, sy = 0, x0 = W, y0 = H, x1 = 0, y1 = 0;
  for (let yy = 0; yy < H; yy++) for (let xx = 0; xx < W; xx++) {
    const v = a[yy * W + xx]; d[(yy * W + xx) * 4 + 3] = Math.round(v * 255);
    if (v > 0.4) { sw += v; sx += v * xx; sy += v * yy; if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (yy < y0) y0 = yy; if (yy > y1) y1 = yy; }
  }
  fx.putImageData(img, 0, 0);
  if (x1 <= x0) return f;
  const mxv = sx / sw, myv = sy / sw;
  let cxx = 0, cyy = 0, cxy = 0;
  for (let yy = y0; yy <= y1; yy += 2) for (let xx = x0; xx <= x1; xx += 2) {
    const v = a[yy * W + xx]; if (v < 0.4) continue;
    const dx = xx - mxv, dy = yy - myv; cxx += v * dx * dx; cyy += v * dy * dy; cxy += v * dx * dy;
  }
  const theta = 0.5 * Math.atan2(2 * cxy, cxx - cyy); // Winkel der Hauptachse zur x-Achse
  const tr = (cxx + cyy) / 2, det = Math.sqrt(((cxx - cyy) / 2) ** 2 + cxy * cxy);
  const lang = (tr + det) / Math.max(1e-6, tr - det);
  let dreh = 0; // auf die nächste senkrechte oder waagrechte Achse drehen
  const zuSenk = theta - Math.sign(theta || 1) * Math.PI / 2, zuWaag = theta;
  const kl = Math.abs(zuSenk) < Math.abs(zuWaag) ? zuSenk : zuWaag;
  if (lang > 2.2 && Math.abs(kl) > 0.03 && Math.abs(kl) < 0.35) dreh = -kl;

  // 7) Zuschneiden (ggf. gedreht), leicht wie im Katalog
  const pad = 6;
  const bw = x1 - x0 + 1 + pad * 2, bh = y1 - y0 + 1 + pad * 2;
  const cs = Math.abs(Math.cos(dreh)), sn = Math.abs(Math.sin(dreh));
  const ow = Math.round(bw * cs + bh * sn), oh = Math.round(bw * sn + bh * cs);
  const o = leinwand(ow, oh), ox = o.getContext("2d");
  ox.filter = "brightness(1.04) contrast(1.05) saturate(1.04)";
  ox.translate(ow / 2, oh / 2); ox.rotate(dreh);
  ox.drawImage(f, x0 - pad, y0 - pad, bw, bh, -bw / 2, -bh / 2, bw, bh);
  o.gedreht = Math.round(dreh * 180 / Math.PI);
  return dreh ? zuschneiden(o) : o;
}

/* Untergrund, der im Teil hängen blieb (z. B. Sofa zwischen den Hosenbeinen), entfernen:
   Farbgruppen vom Bildrand (Untergrund) und aus der Mitte des Teils bilden. Wo ein Bereich klar
   näher am Untergrund liegt, fliegt er raus, aber nur als größere zusammenhängende Fläche. */
function kmeans(proben, k) {
  const dist = (p, q) => (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2;
  let z = Array.from({ length: k }, (_, j) => [...proben[Math.floor(proben.length * (j + 0.5) / k)]]);
  let anz = [];
  for (let it = 0; it < 10; it++) {
    const sum = z.map(() => [0, 0, 0]); anz = z.map(() => 0);
    for (const p of proben) {
      let b = 0; for (let j = 1; j < k; j++) if (dist(p, z[j]) < dist(p, z[b])) b = j;
      anz[b]++; sum[b][0] += p[0]; sum[b][1] += p[1]; sum[b][2] += p[2];
    }
    z = z.map((v, j) => anz[j] ? sum[j].map(s => s / anz[j]) : v);
  }
  return z.map((v, j) => Object.assign(v, { anteil: anz[j] / proben.length })).filter(v => v.anteil > 0.05);
}
function untergrundWeg(d, a, W, H) {
  const N = W * H, rand = Math.round(Math.min(W, H) * 0.04), bg = [], fg = [];
  let n = 0;
  for (let i = 0; i < N; i++) if (a[i] > 0.5) n++;
  for (let y = 0; y < H; y += 3) for (let x = 0; x < W; x += 3) {
    const i = y * W + x, p = [d[i * 4], d[i * 4 + 1], d[i * 4 + 2]];
    const amRand = x < rand || x >= W - rand || y < rand || y >= H - rand;
    if (amRand && a[i] < 0.05) bg.push(p); else if (a[i] > 0.98) fg.push(p);
  }
  if (bg.length < 50 || fg.length < 50 || !n) return;
  const nah = (p, Z) => { let m = Infinity; for (const z of Z) m = Math.min(m, Math.hypot(p[0] - z[0], p[1] - z[1], p[2] - z[2])); return m; };
  const B = kmeans(bg, 3);
  // Gruppen im Teil, die wie der Untergrund aussehen, sind vermutlich mitgeschnittener Untergrund
  let F = kmeans(fg, 5); const Fx = F.filter(z => nah(z, B) > 32);
  const aehnlich = F.filter(z => nah(z, B) <= 32).reduce((s, z) => s + z.anteil, 0);
  if (window.__fsDebug) console.log("untergrund", aehnlich.toFixed(2));
  if (!Fx.length || aehnlich > 0.2) return; // Teil sieht dem Untergrund ähnlich: lieber nichts anfassen
  F = Fx;
  const like = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    if (a[i] < 0.05) continue;
    const p = [d[i * 4], d[i * 4 + 1], d[i * 4 + 2]];
    const db = nah(p, B), df = nah(p, F);
    like[i] = db + 12 < df ? 1 : 0;
  }
  const glatt = box(like, W, H, Math.max(3, Math.round(Math.min(W, H) / 80)));
  const kand = new Uint8Array(N);
  for (let i = 0; i < N; i++) if (a[i] > 0.05 && glatt[i] > 0.6) kand[i] = 1;
  const lab = new Int32Array(N), stack = [], flaechen = [];
  for (let i = 0; i < N; i++) {
    if (!kand[i] || lab[i]) continue;
    const id = flaechen.length + 1, teil = []; lab[i] = id; stack.push(i);
    while (stack.length) {
      const p = stack.pop(); teil.push(p); const x = p % W;
      for (const q of [x > 0 ? p - 1 : -1, x < W - 1 ? p + 1 : -1, p - W, p + W]) if (q >= 0 && q < N && kand[q] && !lab[q]) { lab[q] = id; stack.push(q); }
    }
    flaechen.push(teil);
  }
  const gross = flaechen.filter(t => t.length > n * 0.004);
  const weg = gross.reduce((s, t) => s + t.length, 0);
  if (!weg || weg > n * 0.35) return;
  const m = new Float32Array(N);
  for (const t of gross) for (const p of t) m[p] = 1;
  const mw = box(m, W, H, 1);
  for (let i = 0; i < N; i++) if (mw[i] > 0) a[i] *= Math.max(0, 1 - mw[i] * 1.5);
}

/* Nach dem Drehen leere Ränder wegschneiden. */
function zuschneiden(c) {
  const x = c.getContext("2d", { willReadFrequently: true }), { width: W, height: H } = c;
  const d = x.getImageData(0, 0, W, H).data;
  let x0 = W, y0 = H, x1 = -1, y1 = -1;
  for (let y = 0; y < H; y++) for (let xx = 0; xx < W; xx++) if (d[(y * W + xx) * 4 + 3] > 20) { if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  if (x1 < 0) return c;
  const o = leinwand(x1 - x0 + 7, y1 - y0 + 7);
  o.getContext("2d").drawImage(c, x0 - 3, y0 - 3, o.width, o.height, 0, 0, o.width, o.height);
  o.gedreht = c.gedreht;
  return o;
}
