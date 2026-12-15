/* Tragfroh: Kleidung auf dem Foto freistellen (Hintergrund weg). Kein Foto verlässt das Gerät.
   Modell: U²-Net klein (u2netp, Apache 2.0, 4,6 MB), Laufzeit: ONNX Runtime Web aus ../ki/. */
import * as ort from "../ki/ort.wasm.min.mjs";

ort.env.wasm.wasmPaths = new URL("../ki/", import.meta.url).href;
ort.env.wasm.numThreads = 1;
ort.env.logLevel = "error";

const S = 320;
const MEAN = [0.485, 0.456, 0.406], STD = [0.229, 0.224, 0.225];
let session = null;

export async function laden() {
  if (!session) session = ort.InferenceSession.create(new URL("./u2netp.onnx", import.meta.url).href, { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
  return session;
}

/* Kleine Flecken entfernen: nur zusammenhängende Flächen behalten, die mind. 8 % der größten Fläche haben. */
function aufraeumen(m) {
  const lab = new Int32Array(S * S), sizes = [0];
  const stack = [];
  for (let i = 0; i < S * S; i++) {
    if (m[i] < 0.35 || lab[i]) continue;
    const id = sizes.length; let n = 0; stack.push(i); lab[i] = id;
    while (stack.length) {
      const p = stack.pop(); n++;
      const x = p % S, y = (p / S) | 0;
      const nb = [x > 0 ? p - 1 : -1, x < S - 1 ? p + 1 : -1, y > 0 ? p - S : -1, y < S - 1 ? p + S : -1];
      for (const q of nb) if (q >= 0 && !lab[q] && m[q] >= 0.35) { lab[q] = id; stack.push(q); }
    }
    sizes.push(n);
  }
  const max = Math.max(0, ...sizes);
  for (let i = 0; i < S * S; i++) {
    if (m[i] < 0.35) { m[i] = m[i] < 0.15 ? 0 : (m[i] - 0.15) / 0.2 * 0.5; continue; }
    if (sizes[lab[i]] < max * 0.08) m[i] = 0;
  }
  return m;
}

/* Liefert ein Canvas: nur das Kleidungsstück, transparenter Hintergrund, eng zugeschnitten. */
export async function freistellen(bild) {
  const s = await laden();
  const w = bild.naturalWidth || bild.width, h = bild.naturalHeight || bild.height;
  const c = document.createElement("canvas"); c.width = S; c.height = S;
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

  // Maske als Bild, weich auf Originalgröße hochgezogen
  const mc = document.createElement("canvas"); mc.width = S; mc.height = S;
  const mx = mc.getContext("2d"); const md = mx.createImageData(S, S);
  let x0 = S, y0 = S, x1 = 0, y1 = 0;
  for (let i = 0; i < S * S; i++) {
    md.data[i * 4 + 3] = Math.round(m[i] * 255);
    if (m[i] > 0.4) { const x = i % S, y = (i / S) | 0; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  }
  mx.putImageData(md, 0, 0);
  const scale = Math.min(1, 900 / Math.max(w, h));
  const W = Math.round(w * scale), H = Math.round(h * scale);
  const f = document.createElement("canvas"); f.width = W; f.height = H;
  const fx = f.getContext("2d");
  fx.drawImage(bild, 0, 0, W, H);
  fx.globalCompositeOperation = "destination-in";
  fx.imageSmoothingQuality = "high";
  fx.filter = "blur(0.6px)";
  fx.drawImage(mc, 0, 0, W, H);
  fx.filter = "none"; fx.globalCompositeOperation = "source-over";
  if (x1 <= x0) return f;
  const pad = 4, sx = W / S, sy = H / S;
  const bx = Math.max(0, (x0 - pad) * sx), by = Math.max(0, (y0 - pad) * sy);
  const bw = Math.min(W, (x1 + pad + 1) * sx) - bx, bh = Math.min(H, (y1 + pad + 1) * sy) - by;
  const o = document.createElement("canvas"); o.width = Math.round(bw); o.height = Math.round(bh);
  const ox = o.getContext("2d");
  ox.filter = "brightness(1.05) contrast(1.06) saturate(1.04)"; // leicht wie im Katalog
  ox.drawImage(f, bx, by, bw, bh, 0, 0, o.width, o.height);
  return o;
}
