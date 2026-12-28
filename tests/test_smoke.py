import io, numpy as np, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from backend.app.main import app
c = TestClient(app)

def sample():
    im = Image.new("RGB", (800, 800), (200, 200, 195)); d = ImageDraw.Draw(im); d.rounded_rectangle((280, 150, 520, 650), 40, fill=(130, 90, 190))
    a = np.array(im).astype(int) + np.random.randint(-6, 6, (800, 800, 3)); b = io.BytesIO(); Image.fromarray(a.clip(0, 255).astype("uint8")).save(b, "JPEG"); return b.getvalue()

def test_create_verify_export():
    r = c.post("/api/create", files={"image": ("a.jpg", sample(), "image/jpeg")}, data={"fields": '{"name":"Water bottle","brand":"Hydra"}', "lang": "en"}).json()
    assert r["fidelity"]["passed"] and "material" in r["listing"]["missing_fields"]
    assert c.post("/api/export/shopify", json={"job_id": r["job_id"], "listing": r["listing"]}).status_code == 200
    v = c.post("/api/verify", files={"image": ("a.jpg", sample(), "image/jpeg")}).json()
    assert v["verdict"] in ("likely_ai", "likely_real", "inconclusive") and v["heatmap_png_b64"]

def test_fallbacks_and_kannada(monkeypatch):
    for k in ("MODEL_URL_SCENE", "MODEL_URL_LISTING"):
        monkeypatch.delenv(k, raising=False)
    r = c.post("/api/create", files={"image": ("a.jpg", sample(), "image/jpeg")}, data={"fields": '{"name":"Water bottle"}', "lang": "kn"})
    assert r.status_code == 200 and r.json()["listing"]["title"]
