# Baut die Foto-Holzfigur für die App: Figur freigestellt, Variante ohne Arme/Schultern, Hände, Maße.
# Aufruf: python3 figur.py <ordner-mit-figur-herren-gerade.jpg/figur-damen-gerade.jpg> <app/katalog>  → gibt JSON für index.html aus
import sys, os, json
from PIL import Image, ImageFilter, ImageDraw
import numpy as np
src, dst = sys.argv[1], sys.argv[2]
CX, ARM_L, ARM_R, HAND_Y = 415, 326, 506, 648
out = {}
for key, fn in (("herren", "figur-herren-gerade.jpg"), ("damen", "figur-damen-gerade.jpg")):
    F = Image.open(os.path.join(src, fn)).convert("RGB"); L = np.asarray(F.convert("L")); h, w = L.shape
    C = np.asarray(F).astype(np.int16); chroma = C.max(2) - C.min(2)
    # Holz ist farbig, der graue Bodenschatten nicht: den lassen wir weg
    mk = Image.fromarray((((L < 238) & ((chroma > 14) | (L < 150)))*255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    ImageDraw.floodfill(mk, (0, 0), 128); fg = np.asarray(mk) != 128
    arm = np.zeros_like(fg)
    for y in range(300, 800):
        r = np.where(fg[y])[0]
        if not len(r): continue
        sp = np.where(np.diff(r) > 1)[0]; st = np.r_[r[0], r[sp+1]]; en = np.r_[r[sp], r[-1]]
        for s, e in zip(st, en):
            if not (s <= CX <= e) and (e < ARM_L or s > ARM_R): arm[y, s:e+1] = True
    arm[285:330, :318] |= fg[285:330, :318]; arm[285:330, 512:] |= fg[285:330, 512:]
    hands = arm.copy(); hands[:HAND_Y] = False
    shoulder = np.zeros_like(fg); shoulder[240:360, :] = True; shoulder[:, 372:458] = False
    rgb = np.asarray(F)
    def save(mask, name, box=None):
        a = Image.fromarray((mask*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
        im = Image.fromarray(rgb).convert("RGBA"); im.putalpha(a)
        if box: im = im.crop(box)
        im.save(os.path.join(dst, name), quality=84, method=4); return im
    save(fg, f"figur-{key}.webp")
    save(fg & ~arm & ~(shoulder & fg), f"figur-{key}-ohne-arme.webp")
    info = {"w": w, "h": h}
    for side in ("l", "r"):
        m = hands.copy()
        if side == "l": m[:, CX:] = False
        else: m[:, :CX] = False
        ys, xs = np.where(m); box = (int(xs.min()), int(ys.min()), int(xs.max())+1, int(ys.max())+1)
        save(m, f"figur-{key}-hand-{side}.webp", box)
        top = np.where(m[box[1]])[0]
        info["hand" + side] = [box[2]-box[0], box[3]-box[1], round(float(top.mean()) - box[0], 1)]
    out[key] = info
# Kleidung: Lage auf der Figur (Pixel der 832×1248-Figur)
WRIST = 668
RULES = {"Hemd": (240, "arm"), "Bluse": (240, "arm"), "Longsleeve": (246, "arm"), "Blazer": (234, "arm"), "Mantel": (234, "arm"),
         "T-Shirt": (252, ("w", 400)), "Jeans": (498, ("h", 615, .84)), "Stoffhose": (498, ("h", 615, .98)), "Rock": (496, ("h", 385, 1))}
FILES = {"T-Shirt": "t-shirt", "Longsleeve": "longsleeve", "Hemd": "hemd", "Bluse": "bluse", "Jeans": "jeans", "Stoffhose": "stoffhose", "Rock": "rock", "Blazer": "blazer", "Mantel": "mantel"}
place = {}
for t, (top, rule) in RULES.items():
    im = Image.open(os.path.join(dst, FILES[t] + ".webp")).convert("RGBA"); A0 = np.asarray(im)[..., 3] > 40
    ys, xs = np.where(A0); bx = (xs.min(), ys.min(), xs.max()+1, ys.max()+1); A = A0[bx[1]:bx[3], bx[0]:bx[2]]; gh, gw = A.shape
    sx = sy = 1
    if rule == "arm":
        sf = max(np.where(A[:, :int(gw*.06)].any(1))[0].max(), np.where(A[:, int(gw*.94):].any(1))[0].max()) / gh
        sy = sx = (WRIST - top) / (sf * gh)
    elif rule[0] == "w": sx = sy = rule[1] / gw
    else: sy = rule[1] / gh; sx = sy * rule[2]
    W, H = gw*sx, gh*sy; x0 = CX - W/2
    # ganzes 480er-Bild so platzieren, dass der Inhalt (bx) an der richtigen Stelle sitzt
    full = [round(x0 - bx[0]*sx, 1), round(top - bx[1]*sy, 1), round(480*sx, 1), round(480*sy, 1)]
    p = {"box": full}
    if rule == "arm":
        cuffs = []
        for side in ("l", "r"):
            outer = A[:, :int(gw*.06)] if side == "l" else A[:, int(gw*.94):]
            yb = np.where(outer.any(1))[0].max(); c0 = 0 if side == "l" else int(gw*.8)
            cx = np.where(A[yb-6, c0:c0+int(gw*.2)])[0].mean() + c0
            cuffs.append([round(x0 + cx*sx, 1), round(top + yb*sy, 1)])
        p["cuffs"] = cuffs
    place[t] = p
print(json.dumps({"fig": out, "place": place}, separators=(",", ":")))
