"""Do the seller's photos agree with the description? Any failure = not_checked."""
import io, logging, pathlib, re
from PIL import Image, ImageOps
from ..models import call

TYPES = {"colour", "product type", "printed text", "count", "context"}

def _words(text):
    return " " + " ".join(re.findall(r"\w+", str(text).lower())) + " "

def _jpeg(path):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((768, 768))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=90)
    return buf.getvalue()

def _issues(path, description):
    """List of mismatch strings, or None if this image was not checked."""
    try:
        r = call("MODEL_URL_CHECK", "/check", files={"image": ("image.jpg", _jpeg(path), "image/jpeg")},
                 data={"description": description})
        if r is None:
            return None
        out = []
        for i in r.json()["issues"]:
            if i["type"] not in TYPES:
                raise ValueError(f"unknown issue type: {i['type']}")
            if _words(i["description_says"]) in _words(i["image_shows"]):
                continue  # the photo shows what was described: not a contradiction
            out.append(f"{i['type']} ({pathlib.Path(path).stem}): description says "
                       f"{i['description_says']}, image shows {i['image_shows']}")
        return out
    except Exception as e:
        logging.warning("check failed for %s: %s", path, e)
        return None

def run(image_paths, description):
    description = (description or "").strip()
    paths = list(image_paths or [])
    issues, complete = [], bool(description and paths)
    for p in paths if description else []:
        found = _issues(p, description)
        if found is None:
            complete = False
            break
        issues += found
    status = "mismatch" if issues else "match" if complete else "not_checked"
    return {"status": status, "issues": issues}