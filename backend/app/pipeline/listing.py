"""Grounded listing generation: uses ONLY seller input (+ image-detected colour, labelled). Unknown fields stay blank and are reported."""
import re
LABELS = {"en": dict(colour="Colour", material="Material", size="Size", brand="Brand", price="Price", features="Key features", ai="Images are AI-enhanced; the product itself is unaltered."),
          "hi": dict(colour="रंग", material="सामग्री", size="आकार", brand="ब्रांड", price="कीमत", features="मुख्य विशेषताएँ", ai="छवियाँ AI से बेहतर बनाई गई हैं; उत्पाद में कोई बदलाव नहीं है।"),
          "kn": dict(colour="ಬಣ್ಣ", material="ಸಾಮಗ್ರಿ", size="ಗಾತ್ರ", brand="ಬ್ರಾಂಡ್", price="ಬೆಲೆ", features="ಮುಖ್ಯ ವೈಶಿಷ್ಟ್ಯಗಳು", ai="ಚಿತ್ರಗಳನ್ನು AI ಮೂಲಕ ಸುಧಾರಿಸಲಾಗಿದೆ; ಉತ್ಪನ್ನ ಬದಲಾಗಿಲ್ಲ.")}
BANNED = ["best seller", "free shipping", "#1", "guaranteed", "cheapest", "sale", "100% original", "discount"]   # Amazon/Flipkart title policy
REQUIRED = ["brand", "material", "size", "price"]

import functools

@functools.lru_cache(maxsize=1)          # load the model only once
def _translator():
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    from IndicTransToolkit.processor import IndicProcessor
    name = "ai4bharat/indictrans2-en-indic-dist-200M"
    tok = AutoTokenizer.from_pretrained(name, trust_remote_code=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(name, trust_remote_code=True).eval()
    ip = IndicProcessor(inference=True)

    def run(texts):
        batch = ip.preprocess_batch(texts, src_lang="eng_Latn", tgt_lang="kan_Knda")
        enc = tok(batch, padding=True, truncation=True, return_tensors="pt")
        with torch.no_grad():
            out = model.generate(**enc, max_length=256, num_beams=1, use_cache=False)
        return ip.postprocess_batch(tok.batch_decode(out, skip_special_tokens=True), lang="kan_Knda")
    return run

def translate(texts):
    try:
        return _translator()(texts)
    except Exception as e:
        print("translation failed:", e)
        return None

import json
LINK = "a an the and or with of in on for from to is are it this made has by at product item colour material size brand price priced feature"
COLOURS = "black white grey gray red blue green yellow orange purple pink brown beige"

def _words(t):
    return {w[:-1] if w.endswith("s") and len(w) > 3 else w
            for w in re.findall(r"[a-z]+|\d+(?:\.\d+)?", t.lower())}

def _qwen(facts, image_path):
    try:
        from ..models import call
        with open(image_path, "rb") as img:
            r = call("MODEL_URL_LISTING", "/describe", files={"image": img},
                     data={"facts": json.dumps(facts)})
        if r is None:
            return None
        r.raise_for_status()
        d = r.json()
        text = " ".join([d["title"], *d["highlights"], d["description"], *d["tags"],
                         d["seo_title"], d["seo_description"]])
        allowed = _words(" ".join(facts.values()) + " " + LINK)
        if not facts.get("colour"):
            allowed |= _words(COLOURS)
        extra = _words(text) - allowed
        if extra or not d["title"] or not d["description"]:
            print("qwen rejected:", extra)
            return None
        return d
    except Exception as e:
        print("qwen failed:", e)
        return None

def _trim(text, limit, field, warnings):
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    warnings.append(f"{field} trimmed to {limit} characters")
    cut = text[:limit + 1]
    cut = cut.rsplit(" ", 1)[0] if " " in cut else cut
    return cut[:limit].rstrip(" ,;:.")

def _platforms(res, seo_title, seo_desc):
    s, w = [], []
    title, desc = res["title"], res["description"]
    short = " ".join(f"{b}." for b in res["bullets"]) or desc
    return {
        "shopify": {"title": _trim(title, 255, "title", s), "description": desc,
                    "seo_title": _trim(seo_title, 70, "seo_title", s),
                    "seo_description": _trim(seo_desc, 160, "seo_description", s),
                    "warnings": s},
        "woocommerce": {"title": _trim(title, 150, "title", w),
                        "short_description": _trim(short, 400, "short_description", w),
                        "description": desc, "warnings": w}}

def build(f: dict, lang="en", detected_colour=None, image_path=None):
    lang = lang if lang in LABELS else "en"
    L = LABELS[lang]; g = lambda k: (f.get(k) or "").strip()
    colour = g("colour") or (detected_colour or "")
    csrc = "seller" if g("colour") else ("image" if detected_colour else None)
    name = g("name") or g("category") or "Product"
    material = g("material")
    feats = [x.strip(" -•") for x in re.split(r"[\n;]|,(?![^()]*\))", g("features")) if x.strip(" -•")]
    bullets = [x[:200].capitalize() if x.islower() else x[:200] for x in feats][:5]

    # checks and tags use the English text, before translating
    english = f"{g('brand')} {name} {material} {colour} {g('features')}".lower()
    warn = [f"Title contains restricted phrase '{b}'" for b in BANNED if b in english]
    tags = sorted({w.lower() for w in re.findall(r"[A-Za-z]{3,}", f"{name} {g('category')} {colour} {material}")} | {"ai-assisted-imagery"})

    translated_by = "none"
    if lang == "kn":                      # brand, size and price stay as typed
        words = [name, material, colour] + bullets
        done = translate([w for w in words if w])
        if done:
            it = iter(done)
            name, material, colour, *bullets = [next(it) if w else "" for w in words]
            translated_by = "indictrans2"
        else:
            translated_by = "template"

    bullets = [b.rstrip(" .") for b in bullets]
    title = " ".join(x for x in [g("brand"), name, material, colour.title(), g("size")] if x)
    title = re.sub(r"\s+", " ", title)[:200]
    specs = {L[k]: v for k, v in [("brand", g("brand")), ("material", material), ("colour", colour), ("size", g("size"))] if v}
    desc = " ".join([f"{title}."] + [f"{k}: {v}." for k, v in specs.items()] + ([f"{L['features']}: " + "; ".join(bullets) + "."] if bullets else [])) + " " + L["ai"]
    missing = [k for k in REQUIRED if not g(k)] + (["features"] if not bullets else [])
    res={
        "title": title, "bullets": bullets, "description": desc, "specs": specs, "tags": tags,
            "price": g("price"), "brand": g("brand"),
            "seo": {"meta_title": title[:60], "meta_description": desc[:155]},
            "language": lang, "colour_source": csrc, "missing_fields": missing, "policy_warnings": warn,
            "engines": {"listing": "template", "translate": translated_by},
            "note": "Nothing here was invented: blank fields are listed in missing_fields for the seller to fill."}
    seo_title, seo_desc = title, desc
    if lang == "en" and image_path:
        facts = {k: g(k) for k in ["name", "category", "brand", "price", "material", "size", "colour", "features"] if g(k)}
        if detected_colour:
            facts.setdefault("colour", detected_colour)
        q = _qwen(facts, image_path)
        if q:
            res.update(title=q["title"][:200], bullets=q["highlights"][:5],
                       description=q["description"] + " " + L["ai"],
                       tags=sorted(set(q["tags"]) | {"ai-assisted-imagery"}),
                       seo={"meta_title": q["seo_title"][:60], "meta_description": q["seo_description"][:155]})
            res["engines"]["listing"] = "qwen"
            seo_title, seo_desc = q["seo_title"], q["seo_description"]
    res["category"] = g("category")
    res["platforms"] = _platforms(res, seo_title, seo_desc)
    shop = res["platforms"]["shopify"]
    res["seo"] = {"meta_title": shop["seo_title"], "meta_description": shop["seo_description"]}
    return res

import os, threading
if os.getenv("PRELOAD_KN"):
    threading.Thread(target=lambda: translate(["Chair"]) and print("Kannada ready"), daemon=True).start()