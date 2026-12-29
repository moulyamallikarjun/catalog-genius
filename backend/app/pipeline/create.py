"""Lane 1 - Create: cut-out, enhance, packshot + lifestyle scene, fidelity gate.
Product pixels are never regenerated; only the background/scene is synthesised."""
import os, functools, logging, threading
import numpy as np, cv2
from PIL import Image, PngImagePlugin, ImageFilter

CANVAS = 1200
MASK_SIDE = 768
_LOCK = threading.Lock()
NAMED = {"black": (20, 20, 20), "white": (240, 240, 240), "grey": (128, 128, 128), "red": (200, 30, 40),
         "pink": (230, 120, 160), "orange": (240, 130, 30), "yellow": (240, 210, 40), "green": (40, 150, 70),
         "blue": (40, 90, 200), "navy": (20, 30, 90), "purple": (130, 70, 180), "brown": (120, 80, 50),
         "beige": (220, 200, 165)}

def _fit(img, m=1024):
    img = img.convert("RGB"); s = m / max(img.size)
    return img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS) if s < 1 else img

def _session():
    with _LOCK:                                     # parallel views must not load the model twice
        return _load_session()

@functools.lru_cache(maxsize=1)
def _load_session():
    from rembg import new_session
    return new_session("birefnet-general-lite")      # loaded once, then reused

def _mask(img):
    """Soft alpha (uint8), method. BiRefNet if it runs, else OpenCV GrabCut."""
    if os.getenv("CUTOUT") != "grabcut":            # set CUTOUT=grabcut to skip the model
        try:
            from rembg import remove
            alpha = np.array(remove(img, session=_session()).convert("RGBA"))[..., 3]
            if (alpha > 127).mean() > .01:          # an empty cut-out counts as a failure
                return alpha, "birefnet"
        except Exception as e:
            logging.warning("BiRefNet failed, using GrabCut: %s", e)
    a = np.array(img); h, w = a.shape[:2]; m = np.zeros((h, w), np.uint8)
    cv2.grabCut(a, m, (int(w * .04), int(h * .04), int(w * .92), int(h * .92)), np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_RECT)
    mk = ((m == 1) | (m == 3)).astype(np.uint8)
    mk = cv2.morphologyEx(mk, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(mk)           # keep largest blob
    if n > 1: mk = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    return cv2.GaussianBlur(mk * 255, (5, 5), 0), "grabcut"

def cutout(img):
    """Returns RGBA, bool mask, method. Mask is found on a small copy, then scaled back to the full photo."""
    alpha, method = _mask(_fit(img, MASK_SIDE))
    alpha = Image.fromarray(alpha).resize(img.size, Image.LANCZOS)
    rgba = img.convert("RGB").copy(); rgba.putalpha(alpha)
    return rgba, np.array(alpha) > 127, method

def enhance(rgba):
    a = np.array(rgba).astype(np.float32); rgb, al = a[..., :3], a[..., 3] > 127
    if al.any():
        lum = rgb[al].mean(); k = np.clip(1 + .25 * (140 / (lum + 1e-6) - 1), .95, 1.05); rgb = rgb * k   # gentle exposure correction, capped
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a[..., 3]]).astype(np.uint8), "RGBA")

def _place(prod, bg, frac=.78, shadow=True):
    bb = prod.getbbox(); prod = prod.crop(bb); s = CANVAS * frac / max(prod.size)
    prod = prod.resize((max(1, int(prod.width * s)), max(1, int(prod.height * s))), Image.LANCZOS)   # upscale hook: Real-ESRGAN
    x, y = (CANVAS - prod.width) // 2, int((CANVAS - prod.height) * .55)
    if shadow:
        sh = Image.new("L", (CANVAS, CANVAS), 0); cv2.ellipse(sh_a := np.zeros((CANVAS, CANVAS), np.uint8), (CANVAS // 2, y + prod.height), (prod.width // 2, 22), 0, 0, 360, 90, -1)
        sh = Image.fromarray(sh_a).filter(ImageFilter.GaussianBlur(18)); bg.paste((0, 0, 0), mask=sh)
    bg.paste(prod, (x, y), prod); return bg

def dominant_colour(rgb, mask):
    mean = rgb[mask].mean(0) if mask.any() else rgb.reshape(-1, 3).mean(0)
    return min(NAMED, key=lambda k: sum((mean[i] - NAMED[k][i]) ** 2 for i in range(3)))

def _lab_mean(rgb, mask):
    lab = cv2.cvtColor(rgb.astype(np.uint8)[None], cv2.COLOR_RGB2LAB)[0] if rgb.ndim == 2 else cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2LAB)
    return lab[mask].mean(0)

def fidelity(orig_rgb, orig_mask, final_rgb, final_alpha):
    """Fidelity gate: colour shift (deltaE) + hue-histogram correlation between original product and published product."""
    k = np.ones((15, 15), np.uint8); orig_mask = cv2.erode(orig_mask.astype(np.uint8), k) > 0   # compare product core, ignore soft edges
    m2 = cv2.erode((final_alpha > 240).astype(np.uint8), k) > 0
    if not orig_mask.any() or not m2.any(): return {"passed": False, "delta_e": None, "hist_corr": None, "reason": "No product detected"}
    de = float(np.linalg.norm(_lab_mean(orig_rgb, orig_mask) - _lab_mean(final_rgb, m2)))
    def hh(rgb, m):
        h = cv2.calcHist([cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2HSV)], [0], m.astype(np.uint8), [16], [0, 180]); h = cv2.GaussianBlur(h, (1, 3), 0); return cv2.normalize(h, h).flatten()
    hc = float(cv2.compareHist(hh(orig_rgb, orig_mask), hh(final_rgb, m2), cv2.HISTCMP_CORREL))
    ok = de < 12 and hc > .85
    return {"passed": ok, "delta_e": round(de, 2), "hist_corr": round(hc, 3),
            "reason": "Product colour and shape preserved" if ok else "Product colour drifted - flagged for re-generation / review"}

def _gate(orig_rgb, orig_mask, enh, shots):
    """Both published images must pass. Top-level numbers are the worst of the two."""
    res = {k: fidelity(orig_rgb, orig_mask, np.array(im), _alpha_of(enh, im.size, frac)) for k, (im, frac) in shots.items()}
    bad = [k for k, r in res.items() if not r["passed"]]
    de = [r["delta_e"] for r in res.values() if r["delta_e"] is not None]
    hc = [r["hist_corr"] for r in res.values() if r["hist_corr"] is not None]
    return {"passed": not bad, "delta_e": max(de, default=None), "hist_corr": min(hc, default=None),
            "reason": "Product colour and shape preserved" if not bad else "Fidelity check failed on: " + ", ".join(bad), **res}

def run(data_img: Image.Image, outdir):
    img = data_img.convert("RGB"); rgba, mask, method = cutout(img); enh = enhance(rgba)
    colour = dominant_colour(np.array(img), mask)
    pack = _place(enh, Image.new("RGB", (CANVAS, CANVAS), "white"), shadow=True)
    # lifestyle scene: gradient wall + table (procedural stand-in for SDXL/FLUX inpainting, product pixels untouched)
    g = np.linspace(0, 1, CANVAS)[:, None, None]; wall = (np.array([226, 232, 236]) * (1 - g) + np.array([196, 205, 212]) * g) * np.ones((1, CANVAS, 3))
    wall[int(CANVAS * .68):] = np.array([176, 140, 104]) * (1 - np.linspace(0, .25, CANVAS - int(CANVAS * .68)))[:, None, None]
    life = _place(enh, Image.fromarray(wall.astype(np.uint8)), frac=.62)
    disc = PngImagePlugin.PngInfo(); disc.add_text("AIDisclosure", "Background/scene synthetically generated; product pixels from seller photo.")
    pack.save(outdir / "packshot.png", pnginfo=disc); life.save(outdir / "lifestyle.png", pnginfo=disc); img.save(outdir / "original.jpg", quality=92)
    fid = _gate(np.array(img), mask, enh, {"packshot": (pack, .78), "lifestyle": (life, .62)})
    return {"engines": {"cutout": method, "scene": "procedural"}, "cutout_method": method, "detected_colour": colour, "fidelity": fid, "ai_generated": {"packshot": "background removed/enhanced (product unchanged)", "lifestyle": "scene synthesised, product unchanged"}}

def _alpha_of(enh, size, frac):
    """Alpha footprint of the product as placed on the canvas (same geometry as _place)."""
    bb = enh.getbbox(); p = enh.crop(bb); s = CANVAS * frac / max(p.size)
    p = p.resize((max(1, int(p.width * s)), max(1, int(p.height * s))), Image.LANCZOS)
    x, y = (CANVAS - p.width) // 2, int((CANVAS - p.height) * .55); a = np.zeros(size[::-1], np.uint8)
    a[y:y + p.height, x:x + p.width] = np.array(p)[..., 3]; return a
