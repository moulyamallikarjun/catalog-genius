import io, sys, time, pathlib, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pytest
from PIL import Image
from fastapi import FastAPI
from fastapi.testclient import TestClient

bulk = pytest.importorskip("backend.app.bulk")
textgen = pytest.importorskip("backend.app.pipeline.textgen")
app = FastAPI()
app.include_router(bulk.router)
c = TestClient(app)

def fake(prompt):
    return None if "fail" in prompt else Image.new("RGB", (8, 8))

@pytest.fixture(autouse=True)
def mock(monkeypatch):
    monkeypatch.setattr(textgen, "generate", fake)
    if hasattr(bulk, "generate"):
        monkeypatch.setattr(bulk, "generate", fake)

def upload(data):
    return c.post("/api/bulk", files={"file": ("a.csv", data, "text/csv")})

def test_batch_survives_a_failed_row():
    i = upload(b"name,prompt\nred,a red cup\nbad,please fail\nblue,a blue cup\n").json()["bulk_id"]
    for _ in range(100):
        d = c.get(f"/api/bulk/{i}").json()
        if d["done"]:
            break
        time.sleep(0.05)
    assert d["done"]
    assert [r["status"] for r in d["rows"]] == ["ok", "failed", "ok"]
    z = c.get(f"/api/bulk/{i}/zip")
    assert z.status_code == 200
    assert len(zipfile.ZipFile(io.BytesIO(z.content)).namelist()) == 2

def test_bad_csv_is_rejected():
    assert 400 <= upload(b"wrong,columns\n1,2\n").status_code < 500
