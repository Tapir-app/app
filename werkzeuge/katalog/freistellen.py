import sys, glob, os
from PIL import Image, ImageFilter, ImageDraw
import numpy as np
src, dst = sys.argv[1], sys.argv[2]
NAMES = {"01-t-shirt":"T-Shirt","02-hemd":"Hemd","03-bluse":"Bluse","05-jeans":"Jeans","06-stoffhose":"Stoffhose","07-rock":"Rock","08-blazer":"Blazer","09-mantel":"Mantel","11-longsleeve":"Longsleeve"}
def mask_white(L):
    mk = Image.fromarray(((L < 228)*255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    ImageDraw.floodfill(mk, (0,0), 128)
    return np.asarray(mk) != 128
def mask_plane(L):
    h,w = L.shape; yy,xx = np.mgrid[0:h,0:w]
    b = np.zeros_like(L, bool); b[:12,:]=b[-12:,:]=b[:,:12]=b[:,-12:]=True
    A = np.c_[xx[b], yy[b], np.ones(b.sum())]; c,*_ = np.linalg.lstsq(A, L[b].astype(float), rcond=None)
    bg = c[0]*xx + c[1]*yy + c[2]
    d = L.astype(float) - bg
    m = (d < -14) | (d > 7)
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
for f in sorted(glob.glob(os.path.join(src, "*.jpg"))):
    key = os.path.basename(f)[:-4]
    if key not in NAMES: continue
    L = np.asarray(Image.open(f).convert("L"))
    m = mask_plane(L) if L[5,5] < 245 else mask_white(L)
    m = biggest(m)
    alpha = Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))
    med = float(np.median(L[m]))
    dark = np.clip(L.astype(np.float32)/med*255, 0, 255).astype(np.uint8)
    ys, xs = np.where(m); x0,x1,y0,y1 = xs.min(), xs.max(), ys.min(), ys.max()
    side = int(max(x1-x0, y1-y0)*1.04); cx, cy = (x0+x1)//2, (y0+y1)//2
    box = (cx-side//2, cy-side//2, cx-side//2+side, cy-side//2+side)
    out = Image.merge("LA", (Image.fromarray(dark), alpha)).crop(box).resize((480,480), Image.LANCZOS).convert("RGBA")
    out.save(os.path.join(dst, key + ".webp"), quality=86, method=4)
    if key == "10-sneaker":  # weiße Sohle bleibt weiß
        sole = (L > 222) & m
        sa = Image.fromarray((sole*255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0))
        o2 = Image.merge("LA", (Image.fromarray(L), sa)).crop(box).resize((480,480), Image.LANCZOS).convert("RGBA")
        o2.save(os.path.join(dst, key + "-fest.webp"), quality=86, method=4)
    print(key, round(med), os.path.getsize(os.path.join(dst, key + ".webp")))
