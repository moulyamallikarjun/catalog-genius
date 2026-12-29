"""Lane 2 - Verify: real-vs-AI estimate from pixel/frequency statistics + EXIF + C2PA, with heatmap and an inconclusive band.
BASELINE heuristic - swap `pixel_score` for the fine-tuned CLIP/ViT head (see docs/ROADMAP.md)."""
import io, base64, numpy as np, cv2
from PIL import Image

AI_MARKERS = [b"midjourney", b"dall-e", b"dalle", b"stable diffusion", b"firefly", b"imagen", b"flux", b"trainedAlgorithmicMedia"]

import pathlib, functools
from PIL import ImageOps
HEAD = pathlib.Path(__file__).resolve().parents[3] / "detector" / "head.npz"

@functools.lru_cache(maxsize=1)
def _clip():
    import os
    if os.getenv("VERIFY_ENGINE") == "baseline":
        return None
    try:
        import torch
        from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection
        name = "openai/clip-vit-large-patch14"
        return (torch, CLIPImageProcessor.from_pretrained(name),
                CLIPVisionModelWithProjection.from_pretrained(name).eval(), np.load(HEAD))
    except Exception as e:
        print("CLIP unavailable, using baseline:", e)

def clip_score(img):
    m = _clip()
    if m is None: return None
    torch, proc, model, h = m
    size = int(h["size"]); b = io.BytesIO()
    ImageOps.exif_transpose(img).convert("RGB").resize((size, size), Image.BICUBIC).save(b, "JPEG", quality=85)
    px = proc(images=Image.open(b).convert("RGB"), return_tensors="pt").pixel_values
    with torch.no_grad():
        e = model(pixel_values=px).image_embeds
    e = torch.nn.functional.normalize(e, dim=-1)[0].numpy()
    return float(e @ h["coef"] + h["intercept"]), float(h["low"]), float(h["high"])

def provenance(data, img):
    ex = img.getexif(); cam = " ".join(str(ex.get(k, "")) for k in (271, 272)).strip()
    c2pa = False
    try:
        import c2pa; c2pa.Reader.from_stream(img.format and f"image/{img.format.lower()}", io.BytesIO(data)); c2pa = True
    except Exception:
        c2pa = b"c2pa" in data[:3_000_000] or b"jumb" in data[:3_000_000]
    low = data[:3_000_000].lower()
    return {"camera": cam or None, "software": str(ex.get(305) or "") or None, "c2pa_manifest": c2pa,
            "ai_marker": next((m.decode() for m in AI_MARKERS if m.lower() in low), None)}

def pixel_score(gray):
    g = cv2.resize(gray, (512, int(512 * gray.shape[0] / gray.shape[1]))) if gray.shape[1] > 512 else gray
    res = g - cv2.GaussianBlur(g, (0, 0), 1.6); noise = float(res.std())
    F = np.fft.fftshift(np.abs(np.fft.fft2(g - g.mean()))); h, w = F.shape; yy, xx = np.ogrid[:h, :w]
    r = np.hypot(yy - h / 2, xx - w / 2); hf = (r > .35 * min(h, w) / 2) & (r < min(h, w) / 2)
    hf_ratio = float(F[hf].mean() / (F[(r > 4) & (r < .15 * min(h, w))].mean() + 1e-6))
    band = np.log1p(F[hf]); peak = float((band.max() - np.median(band)) / (band.std() + 1e-6))
    b = 16; H, W = (res.shape[0] // b) * b, (res.shape[1] // b) * b
    loc = res[:H, :W].reshape(H // b, b, W // b, b).std((1, 3)); med = np.median(loc) + 1e-6
    z = np.abs(np.log((loc + 1e-3) / med))
    smooth = float(np.clip(1 - noise / 5.0, 0, 1)); lowhf = float(np.clip(1 - hf_ratio / .02, 0, 1))
    periodic = float(np.clip((peak - 6) / 10, 0, 1)); incons = float(np.clip(z.mean() / 1.2, 0, 1))
    raw = .35 * smooth + .20 * lowhf + .15 * periodic + .30 * incons
    return raw, z, dict(noise=noise, hf_ratio=hf_ratio, peak=peak, incons=incons, smooth=smooth)

def analyze(data: bytes):
    img = Image.open(io.BytesIO(data)); prov = provenance(data, img); rgb = np.array(img.convert("RGB"))
    raw, z, f = pixel_score(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32))
    clip = clip_score(img)
    engine = "clip" if clip else "baseline"
    logit, low, high = clip if clip else ((raw - .45) * 7, .32, .68)
    reasons = []
    if prov["ai_marker"]: logit += 4; reasons.append(f"Metadata names an AI tool ({prov['ai_marker']}).")
    if prov["camera"]: logit -= 1.2; reasons.append(f"Camera EXIF present ({prov['camera']}); consistent with a real capture.")
    else: logit += 0 if clip else .5; reasons.append("No camera EXIF; common for AI images, but also for screenshots and re-uploads.")
    if prov["c2pa_manifest"]: reasons.append("C2PA provenance manifest found - verify its signer before trusting.")
    if f["smooth"] > .6: reasons.append("Unusually smooth texture: low sensor-like noise.")
    if f["incons"] > .5: reasons.append("Noise level varies strongly between regions (see noise map).")
    if f["peak"] > 10: reasons.append("Periodic high-frequency pattern typical of generator up-sampling.")
    p = float(1 / (1 + np.exp(-logit)))
    verdict = "likely_ai" if p >= high else "likely_real" if p <= low else "inconclusive"
    if min(img.size) < 256 or (img.format == "JPEG" and f["noise"] < 1.2 and not prov["camera"]):
        verdict, _ = "inconclusive", reasons.append("Small or heavily compressed image: pixel evidence is unreliable.")
    zn = cv2.resize((z / (z.max() + 1e-6) * 255).astype(np.uint8), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_CUBIC)
    heat = cv2.cvtColor(cv2.applyColorMap(cv2.GaussianBlur(zn, (0, 0), 9), cv2.COLORMAP_JET), cv2.COLOR_BGR2RGB)
    over = Image.fromarray((rgb * .5 + heat * .5).astype(np.uint8)); over.thumbnail((640, 640)); buf = io.BytesIO(); over.save(buf, "PNG")
    return {"verdict": verdict, "p_ai": round(p, 3), "confidence_pct": round(100 * max(p, 1 - p)) if verdict != "inconclusive" else None,
            "reasons": reasons, "provenance": prov, "signals": {k: round(float(v), 3) for k, v in f.items()},
            "heatmap_png_b64": base64.b64encode(buf.getvalue()).decode(),
            "engine": engine, "thresholds": {"low": round(low, 3), "high": round(high, 3)},
            "disclaimer": "Estimate from an automated detector. Not proof; never use alone to accuse a seller."}
