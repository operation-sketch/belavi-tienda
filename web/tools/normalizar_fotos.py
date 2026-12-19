"""Estandariza fotos de producto: quita el fondo blanco, recorta al producto y lo centra en un lienzo cuadrado
con el mismo margen para todas. Uso: python3 normalize.py <entrada_dir> <salida_dir>"""
import sys, os, glob
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

SIZE, FILL = 800, 0.76   # lienzo 800x800, el producto ocupa como máximo 76 % del lado

def cutout(im):
    im = im.convert("RGBA")
    a = np.array(im).astype(np.int16)
    rgb, alpha = a[..., :3], a[..., 3]
    if (alpha < 250).mean() > 0.05:          # ya viene recortada (PNG con transparencia)
        mask = alpha > 12
    else:
        mn, mx = rgb.min(-1), rgb.max(-1)
        whiteish = (mn > 232) & ((mx - mn) < 18)
        lab, _ = ndimage.label(whiteish)
        border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        bg = np.isin(lab, list(border))
        mask = ~bg
        mask = ndimage.binary_opening(mask, iterations=1)
    m = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    out = im.copy(); out.putalpha(Image.fromarray(np.minimum(np.array(m), alpha.astype(np.uint8))))
    return out

def place(im):
    bb = im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
    im = im.crop(bb)
    s = min(SIZE * FILL / im.width, SIZE * FILL / im.height)
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    c = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    c.alpha_composite(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2))
    return c

if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    os.makedirs(dst, exist_ok=True)
    for f in sorted(glob.glob(os.path.join(src, "*.webp"))):
        out = place(cutout(Image.open(f)))
        out.save(os.path.join(dst, os.path.basename(f)), "WEBP", quality=84, method=4)
    print("ok")
