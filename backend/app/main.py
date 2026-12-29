import io, json, uuid, shutil, pathlib, inspect
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from PIL import Image, ImageOps
from .pipeline import create, verify, listing, export, generate
from .bulk import router as bulk_router

ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / "outputs"; OUT.mkdir(exist_ok=True)
app = FastAPI(title="Catalog Genius", version="0.1.0")
app.include_router(bulk_router)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/outputs", StaticFiles(directory=OUT), name="outputs")

def _img(raw):
    try: return ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    except Exception: raise HTTPException(400, "Could not read image. Upload a JPG, PNG or WebP file.")

@app.get("/api/health")
def health(): return {"ok": True}

@app.post("/api/create")
async def create_listing(image: UploadFile = File(...), fields: str = Form("{}"), lang: str = Form("en")):
    raw = await image.read(); im = _img(raw); jid = uuid.uuid4().hex[:10]; d = OUT / jid; d.mkdir()
    res = create.run(im, d); 
    extra = {"image_path": d / "original.jpg"} if "image_path" in inspect.signature(listing.build).parameters else {}
    lst = listing.build(json.loads(fields or "{}"), lang, res["detected_colour"], **extra)
    engines = {**res.pop("engines", {}), **lst.pop("engines", {})}
    return {"job_id": jid, "images": {k: f"/outputs/{jid}/{k}.{'jpg' if k == 'original' else 'png'}" for k in ("original", "packshot", "lifestyle")},
            **res, "engines": engines, "listing": lst, "needs_review": (not res["fidelity"]["passed"]) or bool(lst["missing_fields"])}

@app.post("/api/generate")
def generate_images(description: str = Form(""), name: str = Form(""), brand: str = Form(""), price: str = Form(""),
                    material: str = Form(""), size: str = Form(""), colour: str = Form(""), features: str = Form(""),
                    category: str = Form(""), lang: str = Form("en"), front: UploadFile = File(None),
                    side: UploadFile = File(None), angle: UploadFile = File(None)):
    facts = {k: v.strip() for k, v in dict(description=description, name=name, brand=brand, price=price, material=material,
                                           size=size, colour=colour, features=features, category=category).items()}
    photos = {v: _img(f.file.read()) for v, f in (("front", front), ("side", side), ("angle", angle)) if f and f.filename}
    if not photos and not facts["description"]:
        raise HTTPException(400, "Add a description or at least one photo.")
    jid = uuid.uuid4().hex[:10]; d = OUT / jid; d.mkdir()
    try:
        res = generate.run(facts, lang, photos, d)
    except RuntimeError as e:
        shutil.rmtree(d, ignore_errors=True); raise HTTPException(502, str(e))
    return {"job_id": jid, **res}

def _job_image(job_id):
    """First published image of a job from either /api/create or /api/generate."""
    for p in ("packshot.png", "front/packshot.png", "side/packshot.png", "angle/packshot.png", "illustration.png"):
        if (OUT / job_id / p).is_file(): return p
    raise HTTPException(404, "job has no image")

@app.post("/api/verify")
async def verify_image(image: UploadFile = File(...)):
    raw = await image.read(); _img(raw); return verify.analyze(raw)

class ExportReq(BaseModel):
    job_id: str; listing: dict

@app.post("/api/export/{platform}")
def export_csv(platform: str, req: ExportReq):
    if platform not in ("shopify", "woocommerce"): raise HTTPException(404, "platform must be shopify or woocommerce")
    if not (OUT / req.job_id).is_dir(): raise HTTPException(404, "unknown job")
    fn = export.shopify if platform == "shopify" else export.woocommerce
    image = _job_image(req.job_id)
    csv_text = fn(req.listing, f"/outputs/{req.job_id}/{image}", f"cg-{req.job_id}")
    if image == "illustration.png":                  # never call an illustration an enhanced photo
        csv_text = csv_text.replace(export.DISC, "<p><em>The image is an AI illustration, not a photo of the product.</em></p>")
        csv_text = csv_text.replace("(AI-enhanced image)", "(AI illustration)")
    return Response(csv_text, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={platform}_{req.job_id}.csv"})

@app.get("/")
def index(): return FileResponse(ROOT / "frontend" / "index.html")
