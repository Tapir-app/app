import sys, glob, os
from PIL import Image, ImageFilter, ImageDraw
import numpy as np
src, dst = sys.argv[1], sys.argv[2]
ONLY = set(sys.argv[3:])  # optional: nur diese Schlüssel neu bauen, z. B. 36-lederjacke
NAMES = {"108-gummistiefel":"Gummistiefel","100-wanderschuhe":"Wanderschuhe","106-shopper":"Shopper","107-bauchtasche":"Bauchtasche","41-halbschuhe-neu":"Halbschuhe","97-loafer-neu":"Loafer","80-overshirt-neu":"Overshirt","79-body-neu":"Body","01-t-shirt":"T-Shirt","02-hemd":"Hemd","03-bluse":"Bluse","05-jeans":"Jeans","06-stoffhose":"Stoffhose","07-rock":"Rock","08-blazer":"Blazer","09-mantel":"Mantel","11-longsleeve":"Longsleeve",
         "04-pullover":"Pullover","78-rollkragenpullover":"Rollkragenpullover","10-sneaker":"Sneaker","12-top":"Top","13-funktionsshirt":"Funktionsshirt","14-sport-bh":"Sport-BH","15-polo":"Polo",
         "16-hoodie":"Hoodie","17-zip-hoodie":"Zip-Hoodie","18-sweatshirt":"Sweatshirt","19-strickjacke":"Strickjacke","20-chino":"Chino",
         "21-jogginghose":"Jogginghose","22-leggings":"Leggings","23-radlerhose":"Radlerhose","24-shorts":"Shorts","25-skihose":"Skihose",
         "26-sommerkleid":"Sommerkleid","27-etuikleid":"Etuikleid","28-abendkleid":"Abendkleid","29-maxikleid":"Maxikleid","30-strickkleid":"Strickkleid",
         "31-blusenkleid":"Blusenkleid","32-jumpsuit":"Jumpsuit","33-jacke":"Jacke","34-zip-jacke":"Zip-Jacke","35-parka":"Parka","36-lederjacke":"Lederjacke","37-daunenjacke":"Daunenjacke",
         "38-skijacke":"Skijacke","39-regenjacke":"Regenjacke","40-weste":"Weste","41-halbschuhe":"Halbschuhe","42-stiefel":"Stiefel","43-stiefeletten":"Stiefeletten",
         "44-sandalen":"Sandalen","45-pumps":"Pumps","46-sportschuhe":"Sportschuhe","47-anzug":"Anzug","48-hosenanzug":"Hosenanzug","49-kostuem":"Kostüm","50-smoking":"Smoking","51-bikini":"Bikini",
         "52-badeanzug":"Badeanzug","53-badehose":"Badehose","54-badeshorts":"Badeshorts","55-sonnenbrille":"Sonnenbrille","56-guertel":"Gürtel","57-schal":"Schal",
         "58-muetze":"Mütze","59-cap":"Cap","60-hut":"Hut","61-handschuhe":"Handschuhe","62-strumpfhose":"Strumpfhose","63-krawatte":"Krawatte","64-haarschmuck":"Haarschmuck","65-regenschirm":"Regenschirm",
         "66-tasche":"Tasche","67-rucksack":"Rucksack","68-sporttasche":"Sporttasche","69-reisetasche":"Reisetasche",
         "70-koffer":"Koffer","71-armband":"Armband","72-kette":"Kette","73-ohrringe":"Ohrringe","74-ring":"Ring","75-uhr":"Uhr","76-brosche":"Brosche","77-fusskettchen":"Fußkettchen",
         "79-body":"Body","80-overshirt":"Overshirt","83-culotte":"Culotte","84-lederhose":"Lederhose","85-schlaghose":"Schlaghose","86-minirock":"Minirock","87-bleistiftrock":"Bleistiftrock",
         "88-minikleid":"Minikleid","89-wickelkleid":"Wickelkleid","90-traegerkleid":"Trägerkleid","91-trenchcoat":"Trenchcoat","93-steppjacke":"Steppjacke","94-bomberjacke":"Bomberjacke","95-fleecejacke":"Fleecejacke",
         "96-ballerinas":"Ballerinas","97-loafer":"Loafer","98-chelsea-boots":"Chelsea Boots","99-pantoletten":"Pantoletten"}
HOLES = {"64-haarschmuck", "66-tasche", "68-sporttasche", "69-reisetasche", "70-koffer"}
CUT = {"41-halbschuhe": 374}  # dunkler Kontaktschatten unter der Sohle: ab dieser Zeile (im 480er-Bild) weg
SHADOW = {"76-brosche": 247, "75-uhr": 241, "41-halbschuhe": 199, "42-stiefel": 212}  # weicher Bodenschatten: strengere Schwelle
def mask_white(L, t=228):
    mk = Image.fromarray(((L < t)*255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    ImageDraw.floodfill(mk, (0,0), 128)
    return np.asarray(mk) != 128
def mask_plane(L, dt=-14):
    h,w = L.shape; yy,xx = np.mgrid[0:h,0:w]
    b = np.zeros_like(L, bool); b[:12,:]=b[-12:,:]=b[:,:12]=b[:,-12:]=True
    A = np.c_[xx[b], yy[b], np.ones(b.sum())]; c,*_ = np.linalg.lstsq(A, L[b].astype(float), rcond=None)
    bg = c[0]*xx + c[1]*yy + c[2]
    d = L.astype(float) - bg
    m = (d < dt) | (d > 7)
    mk = Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    ImageDraw.floodfill(mk, (0,0), 128)
    return np.asarray(mk) != 128
def biggest(m):
    # nur große zusammenhängende Flächen behalten (Schatten-Streifen, Flecken weg)
    sm = np.asarray(Image.fromarray((m*255).astype(np.uint8)).resize((256,256), Image.NEAREST)) > 0
    lab = np.zeros(sm.shape, np.int32); sizes=[0]
    for y0 in range(256):
        for x0 in range(256):
            if sm[y0,x0] and not lab[y0,x0]:
                i=len(sizes); st=[(y0,x0)]; lab[y0,x0]=i; n=0
                while st:
                    y,x=st.pop(); n+=1
                    for yy,xx in ((y+1,x),(y-1,x),(y,x+1),(y,x-1)):
                        if 0<=yy<256 and 0<=xx<256 and sm[yy,xx] and not lab[yy,xx]: lab[yy,xx]=i; st.append((yy,xx))
                sizes.append(n)
    keep = np.array([s_ >= max(sizes)*0.08 for s_ in sizes]); keep[0]=False
    k = np.asarray(Image.fromarray((keep[lab]*255).astype(np.uint8)).resize(m.shape[::-1], Image.NEAREST)) > 0
    k = np.asarray(Image.fromarray((k*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0
    return m & k
# Schmuck: feine Ketten und Löcher (Ring, Creolen) bleiben erhalten – kein Schrumpfen, kein Füllen, auch kleine Teile behalten
JEWEL = {"44-sandalen", "71-armband", "72-kette", "73-ohrringe", "74-ring", "77-fusskettchen"}
def mask_jewel(L, t=236):
    m = Image.fromarray(((L < t)*255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))
    # Glanzstellen schließen (sonst Löcher im Metall), große Öffnungen wie die Ringmitte bleiben
    m = m.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15))
    return np.asarray(m) > 0
def open_holes(m, L):
    # eingeschlossene weiße Flächen (Taschengriff, Scrunchie-Mitte) wieder durchsichtig machen
    S = 256; sm = np.asarray(Image.fromarray(((~m | (L >= 243))*255).astype(np.uint8)).resize((S, S), Image.NEAREST)) > 0
    sm[[0, -1], :] = False; sm[:, [0, -1]] = False
    reached = np.zeros_like(sm); bg = np.asarray(Image.fromarray((~m*255).astype(np.uint8)).resize((S, S), Image.NEAREST)) > 0
    lab = np.zeros(sm.shape, np.int32); n = 0; out = np.zeros_like(sm)
    for y0 in range(S):
        for x0 in range(S):
            if sm[y0, x0] and not lab[y0, x0] and not bg[y0, x0]:
                n += 1; st = [(y0, x0)]; lab[y0, x0] = n; pts = []
                while st:
                    y, x = st.pop(); pts.append((y, x))
                    for yy, xx in ((y+1, x), (y-1, x), (y, x+1), (y, x-1)):
                        if 0 <= yy < S and 0 <= xx < S and sm[yy, xx] and not lab[yy, xx] and not bg[yy, xx]: lab[yy, xx] = n; st.append((yy, xx))
                if len(pts) >= 40:
                    for y, x in pts: out[y, x] = True
    big = np.asarray(Image.fromarray((out*255).astype(np.uint8)).resize(m.shape[::-1], Image.NEAREST)) > 0
    return m & ~(big & (L >= 240))
MEDP = {"55-sonnenbrille": 92}   # Bezugsgrau = Gestell, nicht die dunklen Gläser
ACCENT = {"55-sonnenbrille": .62}
# Metallteile (Reißverschlüsse, Druckknöpfe) von Hand eingezeichnet: Linien [(Punkte), halbe Breite] und Kreise (x, y, r) im Originalbild.
# Sie bleiben silbern statt umgefärbt (eigenes neutrales Akzentbild wie bei der Sonnenbrille).
METAL = {"36-lederjacke": ([([(404,250),(413,330),(424,385),(446,465),(478,845)],8), ([(648,325),(560,385),(470,447)],6), ([(566,462),(688,378)],7),
                            ([(364,552),(334,722)],5), ([(658,556),(689,724)],5), ([(197,912),(197,935)],4), ([(830,912),(830,935)],4)],
                           [(358,237,10),(660,237,10),(392,308,10),(627,308,10),(348,180,10),(683,180,10)])}
def metal_mask(key, size):
    mm = Image.new("L", size, 0); d = ImageDraw.Draw(mm); lines, dots = METAL[key]
    for pts, w in lines: d.line(pts, fill=255, width=2*w, joint="curve")
    for x, y, r in dots: d.ellipse((x-r, y-r, x+r, y+r), fill=255)
    return np.asarray(mm) > 0
for f in sorted(glob.glob(os.path.join(src, "*.jpg"))):
    key = os.path.basename(f)[:-4]
    if key not in NAMES or (ONLY and key not in ONLY): continue
    L = np.asarray(Image.open(f).convert("L"))
    if key in JEWEL: m = mask_jewel(L, {"76-brosche": 247}.get(key, 236))
    elif key in HOLES: m = open_holes(biggest(mask_plane(L) if L[5,5] < 245 else mask_white(L, SHADOW.get(key, 228))), L)
    else: m = biggest(mask_plane(L, -14 - (228 - SHADOW.get(key, 228))) if L[5,5] < 245 else mask_white(L, SHADOW.get(key, 228)))
    alpha = Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))
    med = float(np.percentile(L[m], MEDP.get(key, 50)))
    dark = np.clip(L.astype(np.float32)/med*255, 0, 255).astype(np.uint8)
    # Lichter (alles heller als das mittlere Grau) getrennt speichern, sonst gehen Glanz und helle Kanten verloren
    top = max(float(np.percentile(L[m], 99.5)), med + 4)
    licht = np.clip((L.astype(np.float32) - med)/(top - med)*255, 0, 255).astype(np.uint8)
    ys, xs = np.where(m); x0,x1,y0,y1 = xs.min(), xs.max(), ys.min(), ys.max()
    side = int(max(x1-x0, y1-y0)*1.04); cx, cy = (x0+x1)//2, (y0+y1)//2
    box = (cx-side//2, cy-side//2, cx-side//2+side, cy-side//2+side)
    out = Image.merge("LA", (Image.fromarray(dark), alpha)).crop(box).resize((480,480), Image.LANCZOS).convert("RGBA")
    li = Image.merge("LA", (Image.fromarray(licht), alpha)).crop(box).resize((480,480), Image.LANCZOS).convert("RGBA")
    if key in ACCENT or key in METAL:  # Teile aus anderem Material (Brillengläser, Reißverschlüsse) werden nicht umgefärbt: eigenes, neutrales Bild darüber
        sel = metal_mask(key, L.shape[::-1]) if key in METAL else ((L.astype(np.float32)/med) < ACCENT[key])
        am = Image.fromarray((sel & m).astype(np.uint8)*255).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
        am = Image.fromarray(np.minimum(np.asarray(am), np.asarray(alpha)))
        Image.merge("LA", (Image.fromarray(L), am)).crop(box).resize((480,480), Image.LANCZOS).convert("RGBA").save(os.path.join(dst, key + "-akzent.webp"), quality=86, method=4)
    if key in CUT:
        o = np.asarray(out).copy(); o[CUT[key]:, :, 3] = 0; out = Image.fromarray(o)
        o = np.asarray(li).copy(); o[CUT[key]:, :, 3] = 0; li = Image.fromarray(o)
    out.save(os.path.join(dst, key + ".webp"), quality=86, method=4)
    li.save(os.path.join(dst, key + "-licht.webp"), quality=80, method=4)
    print(key, round(med), os.path.getsize(os.path.join(dst, key + ".webp")))
