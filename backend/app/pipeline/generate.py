"""Generate images: seller photos -> create.run, or description only -> labelled illustration.
Then match check and listing."""
import logging
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, PngImagePlugin
from . import create, textgen, listing

VIEWS = ("front", "side", "angle")
ILLUSTRATION_NOTE = {
    "en": "The image is an AI illustration, not a photo of the product.",
    "hi": "यह चित्र AI से बना है, उत्पाद की फ़ोटो नहीं है।",
    "kn": "ಈ ಚಿತ್ರವನ್ನು AI ರಚಿಸಿದೆ; ಇದು ಉತ್ಪನ್ನದ ಫೋಟೋ ಅಲ್ಲ.",
}

def _prompt(facts):
    details = ", ".join(f"{k}: {facts[k]}" for k in ("colour", "material", "size", "features") if facts.get(k))
    text = ". ".join(x for x in (facts.get("name") or facts.get("category"), facts.get("description"), details) if x)
    return f"Product photo of exactly one item, upright and centered, alone on an empty plain white background, with a blank unmarked surface. {text}"[:2000]

def _illustration(facts, outdir):
    img = textgen.generate(_prompt(facts))
    if img is None:
        raise RuntimeError("Image generation failed. Try again or upload a photo.")
    s = create.CANVAS / max(img.size)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    meta = PngImagePlugin.PngInfo(); meta.add_text("AIDisclosure", "Fully AI-generated illustration, not a product photo.")
    path = outdir / "illustration.png"; img.save(path, pnginfo=meta)
    return path

def _check(paths, description):
    skipped = {"status": "not_checked", "issues": []}
    if not paths or not description:
        return skipped
    try:
        from . import check
        return check.run([str(p) for p in paths], description)
    except Exception as e:
        logging.warning("match check did not run: %s", e)
        return skipped

def _relabel(node, old, new):
    """Swap the photo disclosure for the illustration one everywhere in the listing."""
    if isinstance(node, dict): return {k: _relabel(v, old, new) for k, v in node.items()}
    if isinstance(node, list): return [_relabel(v, old, new) for v in node]
    return node.replace(old, new) if isinstance(node, str) else node

def run(facts, lang, photos, outdir):
    """photos: {view: PIL image}, may be empty. Files go to outdir, served at /outputs/<outdir.name>/."""
    lang = lang if lang in ILLUSTRATION_NOTE else "en"
    base = f"/outputs/{outdir.name}"
    views = [v for v in VIEWS if v in photos]
    inputs = {}
    for v in views:                                  # saved first so check and listing can start at once
        (outdir / v).mkdir()
        inputs[v] = outdir / v / f"{v}.jpg"             # check.run names issues by file stem
        photos[v].save(inputs[v], quality=92)

    with ThreadPoolExecutor(max_workers=5) as pool:
        made = {v: pool.submit(create.run, photos[v], outdir / v) for v in views}
        drawing = None if views else pool.submit(_illustration, facts, outdir)

        def build():
            if not views:                            # a generated picture is not evidence about the product
                return listing.build(facts, lang, None, image_path=None)
            colour = None if facts.get("colour") else made[views[0]].result()["detected_colour"]
            return listing.build(facts, lang, colour, image_path=inputs[views[0]])

        listed = pool.submit(build)
        if drawing: drawing.result()                 # raises if generation failed
        paths = [inputs[v] for v in views]          # never check our own illustration
        match = pool.submit(_check, paths, facts.get("description"))

        images = []
        for v in views:
            fid = made[v].result()["fidelity"]
            for shot in ("packshot", "lifestyle"):     # published images sit directly in the job folder
                (outdir / v / f"{shot}.png").replace(outdir / f"{v}_{shot}.png")
            images += [{"view": v, "url": f"{base}/{v}_{shot}.png", "kind": "photo", "fidelity": fid.get(shot, fid)}
                       for shot in ("packshot", "lifestyle")]
        if not views:
            images = [{"view": "illustration", "url": f"{base}/illustration.png", "kind": "illustration", "fidelity": None}]
        lst, match = listed.result(), match.result()

    lst.pop("engines", None)
    lst.setdefault("category", facts.get("category", ""))
    if not views:
        lst = _relabel(lst, listing.LABELS[lang]["ai"], ILLUSTRATION_NOTE[lang])
        lst["seo"]["meta_description"] = lst["description"][:155]
    return {"images": images, "match": match, "listing": lst}
