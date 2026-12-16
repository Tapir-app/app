"""Baukasten-Bilder vorbereiten: Gemini-Outfit (Holzpuppe, Signalfarben) -> baukasten/<ID>.webp + <ID>-maske.png

Maske: R = Oberteil (rot), G = Hose/Rock (grün), B = Schuhe (gelb), 0..255 = Deckkraft.
Wird in voller Größe (832x1248) berechnet und dann flächig verkleinert, so werden die Kanten weich.
Aufruf: python3 -I werkzeuge/baukasten/masken.py <ordner-mit-jpgs> baukasten  ID=datei.jpg ...
"""
import os
import sys
import numpy as np
from PIL import Image, ImageFilter

OUT_W, OUT_H = 832, 1248


def grow_from(m, seed):
    """Nur die Teile von m, die mit seed zusammenhängen."""
    for _ in range(800):
        nxt = (np.asarray(Image.fromarray((seed * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 127) & m
        if (nxt == seed).all():
            break
        seed = nxt
    return seed


def keep_big(m, er=9):
    """Nur Flächen behalten, die mit einem großen Stück zusammenhängen (kleine Flecken auf der Puppe fallen weg)."""
    img = Image.fromarray((m * 255).astype(np.uint8))
    seed = np.asarray(img.filter(ImageFilter.MinFilter(er)).filter(ImageFilter.MinFilter(er))) > 127
    for _ in range(400):
        nxt = (np.asarray(Image.fromarray((seed * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 127) & m
        if (nxt == seed).all():
            break
        seed = nxt
    return seed


def masks(im):
    hsv = np.asarray(im.convert("HSV")).astype(np.float32)
    H, S, V = hsv[..., 0] / 255 * 360, hsv[..., 1] / 255, hsv[..., 2] / 255
    core = {
        "t": (S > .68) & (V > .2) & ((H < 6) | (H > (342 if TIGHTS else 335))),  # Holz-Schatten der Puppe: S .55-.69, H 7-20
        "b": (S > .3) & (H >= 78) & (H < 170),
        "s": (H < 75) & (((S > .35) & (H >= 44)) | ((S > .5) & (H >= 33))),
        "j": (S > .35) & (H >= 200) & (H < 290),  # Jacke blau
    }
    if TIGHTS:
        core["p"] = (S > .35) & (H >= 300) & (H <= 342)  # Strumpfhose magenta
    loose = {"p": (H >= 295) & (H < 345), "t": (H < 12) | (H > (345 if TIGHTS else 330)), "b": (H >= 70) & (H < 180), "s": (H >= 30) & (H < 80), "j": (H >= 190) & (H < 300)}
    out = {}
    for k, m in core.items():
        m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))) > 127
        if k == "t":  # dünne Schattenzipfel unter dem Ärmel abschneiden
            m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))) > 127
        m = keep_big(m, 3 if k == "s" else 9)  # Schuhe (Sandalenriemen) sind schmal
        if k == "s":  # Schuhe hängen mit dem Boden zusammen; gelbe Flecken an Hüfte/Hand fallen weg
            m = grow_from(m, m & (np.arange(m.shape[0])[:, None] > m.shape[0] * .8))
        if k == "j":  # Löcher in der Jacke (Reißverschluss-Taschen, Metall) schließen, Oberteil bleibt frei
            cl = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.MinFilter(21))
            m = m | ((np.asarray(cl) > 127) & ~core["t"] & ~core["b"] & (S < .35))
        ring = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 127
        soft = np.clip((S - .15) / .45, 0, 1) * (ring & ~m & loose[k])
        out[k] = np.maximum(m.astype(np.float32), soft)
    return out


REF = (42, 1207, 425.0)  # Kopf oben, Schuhsohle unten, Hosenmitte (Herren-Puppe, 832x1248)
REF_D = None  # Damen: aus D01 gemessen, Mitte = Schuhmitte (bei Rock/Kleid gibt es keine Hose)
TIGHTS = False
DAMEN = False
SHOE = False  # Schuhbild an nackten Holzbeinen (S-H.., S-D..): Mitte = Schuhmitte, auch bei Herren


def landmarks(im):
    hsv = np.asarray(im.convert("HSV")).astype(np.float32)
    H, S = hsv[..., 0] / 255 * 360, hsv[..., 1] / 255
    wood = (S > .12) & (S < .5) & (H > 18) & (H < 45)
    ys, _ = np.nonzero(wood[:, 330:500])
    shoe = (S > .35) & (H >= 44) & (H < 75)
    y2, _ = np.nonzero(shoe)
    pants = (S > .3) & (H >= 78) & (H < 170)
    if DAMEN or SHOE:
        _, xs = np.nonzero(shoe[1100:])
        return ys.min(), y2.max(), (xs.min() + xs.max()) / 2
    _, xb = np.nonzero(pants[900:1100])
    if not len(xb):  # Shorts: keine Hose unten, dann Schuhmitte
        _, xb = np.nonzero(shoe[1100:])
    return ys.min(), y2.max(), (xb.min() + xb.max()) / 2


def align(im):
    """Bilder aus anderem Werkzeug (z. B. AI Studio, 848x1264) auf die Puppe der übrigen Bilder ausrichten."""
    im = im.resize((832, 1248), Image.LANCZOS)
    if os.environ.get("NOALIGN"):  # alte Bilder, die ohne Ausrichtung entstanden sind
        return im
    try:
        top, bot, cx = landmarks(im)
    except ValueError:  # Merkmale nicht gefunden: Bild unverändert lassen
        print("  ohne Ausrichtung")
        return im
    R = REF_D if DAMEN else REF
    if abs(top - R[0]) <= 2 and abs(bot - R[1]) <= 2 and abs(cx - R[2]) <= 2:
        return im
    sc = (R[1] - R[0]) / (bot - top)
    # Ziel = sc * Quelle + t  ->  Quelle = (Ziel - t) / sc
    tx, ty = R[2] - sc * cx, R[0] - sc * top
    bg = tuple(int(v) for v in np.median(np.asarray(im)[5:40, 5:120].reshape(-1, 3), 0))
    return im.transform(im.size, Image.AFFINE, (1 / sc, 0, -tx / sc, 0, 1 / sc, -ty / sc), Image.BICUBIC, fillcolor=bg)


def bg_field(a):
    """Hintergrund-Helligkeit als glatte Fläche (quadratisch in x, y), aus den Rändern links/rechts der Puppe geschätzt."""
    h, w, _ = a.shape
    yy, xx = np.mgrid[0:h:8, 0:w:8]
    smp = a[::8, ::8]
    side = (xx < 220) | (xx > 630)
    mx, mn = smp.max(-1), smp.min(-1)
    ok = side & ((mx - mn) < 18) & (mx > 120)
    X = np.stack([np.ones(ok.sum()), xx[ok] / w, yy[ok] / h, (xx[ok] / w) ** 2, (yy[ok] / h) ** 2, xx[ok] * yy[ok] / w / h], 1)
    Y, Xg = np.mgrid[0:h, 0:w]
    G = np.stack([np.ones_like(Xg, dtype=np.float32), Xg / w, Y / h, (Xg / w) ** 2, (Y / h) ** 2, Xg * Y / w / h], -1).astype(np.float32)
    out = np.zeros((h, w, 3), np.float32)
    for c in range(3):
        coef, *_ = np.linalg.lstsq(X, smp[..., c][ok].astype(np.float64), rcond=None)
        out[..., c] = G @ coef.astype(np.float32)
    return out


REF_BG = None


def match_bg(im, ref_path):
    """Gleicher Hintergrund wie das Bezugsbild (sonst sieht man Kanten, wo Teile aus verschiedenen Bildern zusammenkommen)."""
    global REF_BG
    if REF_BG is None:
        REF_BG = bg_field(np.asarray(Image.open(ref_path).convert("RGB").resize((832, 1248))).astype(np.float32))
    a = np.asarray(im).astype(np.float32)
    f = REF_BG / np.maximum(bg_field(a), 1)
    if np.abs(f - 1).max() < .015:
        return im
    return Image.fromarray(np.clip(a * f, 0, 255).astype(np.uint8))


def main():
    src, dst, pairs = sys.argv[1], sys.argv[2], sys.argv[3:]
    global DAMEN, TIGHTS, REF_D, REF_BG, SHOE
    for p in pairs:
        key, f = p.split("=", 1)
        SHOE = key.startswith("S")
        dm = key.startswith("D") or key.startswith("SD")
        if DAMEN != dm:
            REF_BG = None
        DAMEN = dm
        if DAMEN and REF_D is None:
            REF_D = landmarks(Image.open(f"{src}/D01-t-shirt-jeans-sneaker.jpg").convert("RGB").resize((832, 1248)))
        TIGHTS = "strumpfhose" in f
        im = match_bg(align(Image.open(f"{src}/{f}").convert("RGB")), f"{src}/D01-t-shirt-jeans-sneaker.jpg" if DAMEN else f"{src}/H02.jpg")
        m = masks(im)
        rgb = np.stack([m["t"], m["b"], m["s"]], -1)
        Image.fromarray((rgb * 255).astype(np.uint8)).resize((OUT_W, OUT_H), Image.BOX).save(f"{dst}/{key}-maske.png", optimize=True)
        im.resize((OUT_W, OUT_H), Image.LANCZOS).save(f"{dst}/{key}.webp", quality=90, method=6)
        if (m["j"] > .5).sum() > 2000:  # Jackenbild: eigene Graustufen-Maske
            Image.fromarray((m["j"] * 255).astype(np.uint8)).resize((OUT_W, OUT_H), Image.BOX).save(f"{dst}/{key}-jacke.png", optimize=True)
        if TIGHTS:
            Image.fromarray((m["p"] * 255).astype(np.uint8)).resize((OUT_W, OUT_H), Image.BOX).save(f"{dst}/{key}-strumpf.png", optimize=True)
        print(key)


if __name__ == "__main__":
    main()
