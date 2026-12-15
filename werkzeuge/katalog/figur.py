# Baut die Foto-Holzfigur für die App: Figur freigestellt, Variante ohne Arme/Schultern, Hände, Maße.
# Aufruf: python3 figur.py <ordner-mit-figur-herren-gerade.jpg/figur-damen-gerade.jpg> <app/katalog>  → gibt JSON für index.html aus
import sys, os, json
from PIL import Image, ImageFilter, ImageDraw
import numpy as np
src, dst = sys.argv[1], sys.argv[2]
CX, ARM_L, ARM_R, HAND_Y, HEAD_Y, LEG_Y0, LEG_Y1 = 415, 326, 506, 648, 262, 500, 1100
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
    # lange Hose: Beine ausblenden, damit zwischen den Hosenbeinen kein Holz durchscheint (Füße bleiben)
    legs = np.zeros_like(fg); legs[LEG_Y0:LEG_Y1, ARM_L:ARM_R+1] = True
    save(fg & ~legs, f"figur-{key}-ohne-beine.webp")
    save(fg & ~arm & ~(shoulder & fg) & ~legs, f"figur-{key}-ohne-arme-ohne-beine.webp")
    info = {"w": w, "h": h}
    for side in ("l", "r"):
        m = hands.copy()
        if side == "l": m[:, CX:] = False
        else: m[:, :CX] = False
        ys, xs = np.where(m); box = (int(xs.min()), int(ys.min()), int(xs.max())+1, int(ys.max())+1)
        save(m, f"figur-{key}-hand-{side}.webp", box)
        top = np.where(m[box[1]])[0]
        info["hand" + side] = [box[2]-box[0], box[3]-box[1], round(float(top.mean()) - box[0], 1)]
    # Kopf + Hals: liegt über Kapuzen, damit die Kapuze hinter dem Kopf hängt
    head = fg.copy(); head[HEAD_Y:] = False; head[:, :CX-75] = False; head[:, CX+75:] = False
    ys, xs = np.where(head); hb = (int(xs.min()), int(ys.min()), int(xs.max())+1, int(ys.max())+1)
    save(head, f"figur-{key}-kopf.webp", hb)
    info["kopf"] = [hb[0], hb[1], hb[2]-hb[0], hb[3]-hb[1]]
    out[key] = info
# Kleidung: Lage auf der Figur (Pixel der 832×1248-Figur)
WRIST = 668
RULES = {"Hemd": (240, "arm"), "Bluse": (240, "arm"), "Longsleeve": (246, "arm"), "Blazer": (234, "arm"), "Mantel": (234, "arm"),
         "Pullover": (246, "arm"), "Rollkragenpullover": (246, "arm"), "Sweatshirt": (246, "arm"), "Strickjacke": (246, "arm"),
         "Hoodie": (270, "sharm"), "Zip-Hoodie": (270, "sharm"),
         "T-Shirt": (248, ("body", 200)), "Funktionsshirt": (248, ("body", 200)), "Polo": (236, ("body", 208)),
         "Top": (264, ("body", 172)), "Sport-BH": (264, ("w", 214)), "Chino": (498, ("h", 615, .86)), "Jeans": (498, ("h", 615, .84)), "Stoffhose": (498, ("h", 615, .84)), "Rock": (496, ("h", 385, 1)), "Sneaker": (0, ("foot", 236)), "Halbschuhe": (0, ("foot", 236)), "Sandalen": (0, ("foot", 236)),
         "Stiefel": (0, ("foot", 210)), "Stiefeletten": (0, ("foot", 220)), "Pumps": (0, ("foot", 170)), "Sportschuhe": (0, ("foot", 236)),
         "Skijacke": (270, "sharm"), "Regenjacke": (270, "sharm"), "Weste": (236, ("w", 236)),
         "Anzug": (234, ("h", 877, 1)), "Hosenanzug": (234, ("h", 877, 1)), "Smoking": (234, ("h", 877, .9)), "Kostüm": (234, ("h", 606, 1)),
         "Bikini": (268, ("w", 176)), "Strumpfhose": (498, ("h", 665, .95)), "Badeanzug": (262, ("h", 290, 1)), "Badehose": (498, ("waist", 168)), "Badeshorts": (498, ("waist", 180)),
         "Jogginghose": (498, ("h", 615, .89)), "Skihose": (498, ("h", 615, .95)), "Leggings": (498, ("h", 615, .97)),
         "Radlerhose": (498, ("waist", 172)), "Shorts": (498, ("waist", 180)),
         "Sommerkleid": (248, ("h", 592, 1)), "Maxikleid": (248, ("h", 842, 1)), "Etuikleid": (256, ("h", 584, 1)),
         "Abendkleid": (248, ("h", 847, 1)), "Strickkleid": (246, "arm"), "Blusenkleid": (240, "arm"), "Jumpsuit": (248, ("h", 863, 1)),
         "Jacke": (234, "arm"), "Zip-Jacke": (234, "arm"), "Daunenjacke": (232, "arm"), "Lederjacke": (234, "arm"), "Parka": (270, "sharm"),
         # ab Nr. 79 (Beispielschrank-Thread)
         "Body": (246, "arm"), "Overshirt": (236, "arm"), "Minikleid": (246, "arm"), "Trenchcoat": (232, "arm"), "Steppjacke": (234, "arm"), "Bomberjacke": (234, "arm"), "Fleecejacke": (234, "arm"),
         "Lederhose": (498, ("h", 612, 1.02)), "Schlaghose": (498, ("h", 615, .9)), "Culotte": (498, ("h", 470, 1)),
         "Minirock": (496, ("h", 290, 1)), "Bleistiftrock": (496, ("h", 370, 1)),
         "Wickelkleid": (250, ("h", 600, 1)), "Trägerkleid": (262, ("h", 700, 1)),
         "Ballerinas": (0, ("foot", 200)), "Loafer": (0, ("foot", 220)), "Chelsea Boots": (0, ("foot", 215)), "Pantoletten": (0, ("foot", 220))}
FILES = {t: t.lower().replace("ü", "ue").replace("ä", "ae").replace("ö", "oe").replace(" ", "-") for t in RULES}
FOOT_Y = 1200  # Unterkante der Schuhe
# Jacken: V-Ausschnitt (Futter hinten) im 480er-Bild. An der Figur wird er durchsichtig, darin sieht man das Oberteil
VHOLE = {"Blazer": [(200,14),(277,14),(276,30),(268,80),(242,212),(235,212),(206,80),(200,30)],
         "Mantel": [(214,12),(268,12),(266,30),(256,60),(240,110),(235,110),(220,70),(213,30)],
         "Anzug": [(218,10),(260,10),(258,30),(250,70),(240,135),(236,135),(226,70),(219,30)],
         "Hosenanzug": [(219,10),(246,10),(262,40),(248,90),(241,117),(237,117),(226,60),(219,30)],
         "Kostüm": [(214,10),(262,10),(266,30),(256,80),(242,145),(238,145),(224,80),(215,30)],
         "Smoking": [(215,10),(264,10),(262,40),(250,100),(241,157),(238,157),(228,100),(217,40)]}
place = {}
for t, (top, rule) in RULES.items():
    im = Image.open(os.path.join(dst, FILES[t] + ".webp")).convert("RGBA"); A0 = np.asarray(im)[..., 3] > 40
    ys, xs = np.where(A0); bx = (xs.min(), ys.min(), xs.max()+1, ys.max()+1); A = A0[bx[1]:bx[3], bx[0]:bx[2]]; gh, gw = A.shape
    sx = sy = 1
    def body(y):
        c = gw // 2; l = r = c
        while l > 0 and A[y, l-1]: l -= 1
        while r < gw-1 and A[y, r+1]: r += 1
        return r - l + 1
    sh = int(np.argmax(A.sum(1) >= .55*gw))  # Schulterzeile (bei Kapuzen unter der Kapuze)
    if rule in ("arm", "sharm"):
        sf = max(np.where(A[:, :int(gw*.06)].any(1))[0].max(), np.where(A[:, int(gw*.94):].any(1))[0].max()) / gh
        sy = sx = (WRIST - top) / (sf * gh) if rule == "arm" else (WRIST - top) / (sf * gh - sh)
        if rule == "sharm": top -= sh * sy
    elif rule[0] == "w": sx = sy = rule[1] / gw
    elif rule[0] == "foot": sx = sy = rule[1] / gw; top = FOOT_Y - gh * sy
    elif rule[0] == "waist": sx = sy = rule[1] / (np.ptp(np.where(A[5])[0]) + 1)
    elif rule[0] == "body": sx = sy = rule[1] / body(int(gh*.6))
    else: sy = rule[1] / gh; sx = sy * rule[2]
    W, H = gw*sx, gh*sy; x0 = CX - W/2
    # ganzes 480er-Bild so platzieren, dass der Inhalt (bx) an der richtigen Stelle sitzt
    full = [round(x0 - bx[0]*sx, 1), round(top - bx[1]*sy, 1), round(480*sx, 1), round(480*sy, 1)]
    mid = np.where(A[:, gw//2-3:gw//2+4].any(1))[0]  # Saum in der Mitte (ohne Ärmel)
    p = {"box": full, "c": [round(top, 1), round(top + gh*sy, 1), round(top + (mid.max() if len(mid) else gh)*sy, 1), round(x0, 1), round(x0 + W, 1)]}  # Oberkante, Unterkante, Saum Mitte
    if rule in ("arm", "sharm"):
        cuffs = []
        for side in ("l", "r"):
            outer = A[:, :int(gw*.06)] if side == "l" else A[:, int(gw*.94):]
            yb = np.where(outer.any(1))[0].max(); c0 = 0 if side == "l" else int(gw*.8)
            cx = np.where(A[yb-6, c0:c0+int(gw*.2)])[0].mean() + c0
            cuffs.append([round(x0 + cx*sx, 1), round(top + yb*sy, 1)])
        p["cuffs"] = cuffs
    if t in VHOLE:
        p["v"] = [[round(full[0] + x*full[2]/480, 1), round(full[1] + y*full[3]/480, 1)] for x, y in VHOLE[t]]
        hole = Image.new("L", im.size, 255); ImageDraw.Draw(hole).polygon(VHOLE[t], fill=0)
        hole = hole.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(1.2))  # Jacke reicht etwas über den Rand des Oberteils
        j = im.copy(); j.putalpha(Image.fromarray(np.minimum(np.asarray(im)[..., 3], np.asarray(hole))))
        j.save(os.path.join(dst, FILES[t] + "-figur.webp"), quality=86, method=4)
    place[t] = p
print(json.dumps({"fig": out, "place": place}, separators=(",", ":")))
