"""Baukasten-Bilder vorbereiten: Gemini-Outfit (Holzpuppe, Signalfarben) -> baukasten/<ID>.webp + <ID>-maske.png

Maske: R = Oberteil (rot), G = Hose/Rock (grün), B = Schuhe (gelb), 0..255 = Deckkraft.
Wird in voller Größe (832x1248) berechnet und dann flächig verkleinert, so werden die Kanten weich.
Aufruf: python3 -I werkzeuge/baukasten/masken.py <ordner-mit-jpgs> baukasten  ID=datei.jpg ...
"""
import sys
import numpy as np
from PIL import Image, ImageFilter

OUT_W, OUT_H = 416, 624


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
        "t": (S > .68) & (V > .2) & ((H < 6) | (H > 335)),  # Holz-Schatten der Puppe: S .55-.69, H 7-20
        "b": (S > .3) & (H >= 78) & (H < 170),
        "s": (H < 75) & (((S > .35) & (H >= 44)) | ((S > .5) & (H >= 33))),
        "j": (S > .35) & (H >= 200) & (H < 290),  # Jacke blau
    }
    loose = {"t": (H < 12) | (H > 330), "b": (H >= 70) & (H < 180), "s": (H >= 30) & (H < 80), "j": (H >= 190) & (H < 300)}
    out = {}
    for k, m in core.items():
        m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))) > 127
        if k == "t":  # dünne Schattenzipfel unter dem Ärmel abschneiden
            m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))) > 127
        m = keep_big(m, 3 if k == "s" else 9)  # Schuhe (Sandalenriemen) sind schmal
        ring = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 127
        soft = np.clip((S - .15) / .45, 0, 1) * (ring & ~m & loose[k])
        out[k] = np.maximum(m.astype(np.float32), soft)
    return out


def main():
    src, dst, pairs = sys.argv[1], sys.argv[2], sys.argv[3:]
    for p in pairs:
        key, f = p.split("=", 1)
        im = Image.open(f"{src}/{f}").convert("RGB")
        m = masks(im)
        rgb = np.stack([m["t"], m["b"], m["s"]], -1)
        Image.fromarray((rgb * 255).astype(np.uint8)).resize((OUT_W, OUT_H), Image.BOX).save(f"{dst}/{key}-maske.png", optimize=True)
        im.resize((OUT_W, OUT_H), Image.LANCZOS).save(f"{dst}/{key}.webp", quality=90, method=6)
        if (m["j"] > .5).sum() > 2000:  # Jackenbild: eigene Graustufen-Maske
            Image.fromarray((m["j"] * 255).astype(np.uint8)).resize((OUT_W, OUT_H), Image.BOX).save(f"{dst}/{key}-jacke.png", optimize=True)
        print(key)


if __name__ == "__main__":
    main()
