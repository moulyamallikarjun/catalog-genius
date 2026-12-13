"""Grounded listing generation: uses ONLY seller input (+ image-detected colour, labelled). Unknown fields stay blank and are reported."""
import re
LABELS = {"en": dict(colour="Colour", material="Material", size="Size", brand="Brand", price="Price", features="Key features", ai="Images are AI-enhanced; the product itself is unaltered."),
          "hi": dict(colour="रंग", material="सामग्री", size="आकार", brand="ब्रांड", price="कीमत", features="मुख्य विशेषताएँ", ai="छवियाँ AI से बेहतर बनाई गई हैं; उत्पाद में कोई बदलाव नहीं है।"),
          "kn": dict(colour="ಬಣ್ಣ", material="ಸಾಮಗ್ರಿ", size="ಗಾತ್ರ", brand="ಬ್ರಾಂಡ್", price="ಬೆಲೆ", features="ಮುಖ್ಯ ವೈಶಿಷ್ಟ್ಯಗಳು", ai="ಚಿತ್ರಗಳನ್ನು AI ಮೂಲಕ ಸುಧಾರಿಸಲಾಗಿದೆ; ಉತ್ಪನ್ನ ಬದಲಾಗಿಲ್ಲ.")}
BANNED = ["best seller", "free shipping", "#1", "guaranteed", "cheapest", "sale", "100% original", "discount"]   # Amazon/Flipkart title policy
REQUIRED = ["brand", "material", "size", "price"]

def build(f: dict, lang="en", detected_colour=None):
    L = LABELS.get(lang, LABELS["en"]); g = lambda k: (f.get(k) or "").strip()
    colour = g("colour") or (detected_colour or ""); csrc = "seller" if g("colour") else ("image" if detected_colour else None)
    name = g("name") or g("category") or "Product"
    title = " ".join(x for x in [g("brand"), name, g("material"), colour.title() if colour else "", g("size")] if x)
    title = re.sub(r"\s+", " ", title)[:200]
    warn = [f"Title contains restricted phrase '{b}'" for b in BANNED if b in (title + " " + g("features")).lower()]
    feats = [x.strip(" -•") for x in re.split(r"[\n;]|,(?![^()]*\))", g("features")) if x.strip(" -•")]
    bullets = [x[:200].capitalize() if x.islower() else x[:200] for x in feats][:5]
    specs = {L[k]: v for k, v in [("brand", g("brand")), ("material", g("material")), ("colour", colour), ("size", g("size"))] if v}
    desc = " ".join([f"{title}."] + [f"{k}: {v}." for k, v in specs.items()] + ([f"{L['features']}: " + "; ".join(bullets) + "."] if bullets else [])) + " " + L["ai"]
    tags = sorted({w.lower() for w in re.findall(r"[A-Za-z]{3,}", f"{name} {g('category')} {colour} {g('material')}")} | {"ai-assisted-imagery"})
    missing = [k for k in REQUIRED if not g(k)] + (["features"] if not bullets else [])
    return {"title": title, "bullets": bullets, "description": desc, "specs": specs, "tags": tags, "price": g("price"),
            "seo": {"meta_title": title[:60], "meta_description": desc[:155]}, "language": lang, "colour_source": csrc,
            "missing_fields": missing, "policy_warnings": warn,
            "note": "Nothing here was invented: blank fields are listed in missing_fields for the seller to fill." }
