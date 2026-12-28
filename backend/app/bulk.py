import io, re, threading, uuid, zipfile
from pathlib import Path
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response

router = APIRouter(prefix="/api/bulk")
OUT = Path("outputs") / "bulk"
JOBS = {}   # in memory: cleared when the server restarts

def _run(bulk_id, prompts):
    job = JOBS[bulk_id]
    for i, (row, prompt) in enumerate(zip(job["rows"], prompts), 1):
        row["status"] = "running"
        try:
            from .pipeline import textgen
            img = textgen.generate(prompt)
            if img is None:
                raise RuntimeError("generator returned nothing")
            safe = re.sub(r"[^A-Za-z0-9_-]+", "_", row["name"])[:60]
            fname = f"{i:02d}_{safe}.png"
            img.save(OUT / bulk_id / fname)
            row.update(status="ok", image_url=f"/outputs/bulk/{bulk_id}/{fname}")
        except Exception as e:
            print("bulk row failed:", e)
            row.update(status="failed", error="Image generation failed")
    job["done"] = True

def _job(bulk_id):
    if bulk_id not in JOBS:
        raise HTTPException(404, "Unknown batch")
    return JOBS[bulk_id]

@router.post("")
def start(file: UploadFile = File(...)):
    from .pipeline.bulk_input import parse_csv
    try:
        items = parse_csv(file.file.read())
    except ValueError as e:
        raise HTTPException(400, str(e))
    bulk_id = uuid.uuid4().hex[:12]
    (OUT / bulk_id).mkdir(parents=True, exist_ok=True)
    JOBS[bulk_id] = {"done": False, "rows": [
        {"name": r["name"], "status": "queued", "image_url": None, "error": None} for r in items]}
    threading.Thread(target=_run, args=(bulk_id, [r["prompt"] for r in items]), daemon=True).start()
    return {"bulk_id": bulk_id}

@router.get("/{bulk_id}")
def status(bulk_id: str):
    return _job(bulk_id)

@router.get("/{bulk_id}/zip")
def download(bulk_id: str):
    ok = [r for r in _job(bulk_id)["rows"] if r["status"] == "ok"]
    if not ok:
        raise HTTPException(409, "No finished images yet")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for r in ok:
            fname = r["image_url"].rsplit("/", 1)[-1]
            z.write(OUT / bulk_id / fname, fname)
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f"attachment; filename=bulk_{bulk_id}.zip"})