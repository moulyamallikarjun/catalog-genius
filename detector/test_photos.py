import sys, pathlib, tempfile, collections
sys.path.insert(0, ".")
from PIL import Image
from backend.app.pipeline import verify, create

photos = sorted(p for p in pathlib.Path("my_photos").iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
real, life = collections.Counter(), collections.Counter()

def check(label, data, tally):
    r = verify.analyze(data); tally[r["verdict"]] += 1
    print(label, r["engine"], r["verdict"], r["p_ai"], flush=True)

for i, p in enumerate(photos):
    check(f"real {p.name}", p.read_bytes(), real)
    if False:  # lifestyle skipped, out of memory
        d = pathlib.Path(tempfile.mkdtemp())
        create.run(Image.open(p).convert("RGB"), d)
        check(f"lifestyle {p.name}", (d / "lifestyle.png").read_bytes(), life)

print("REAL PHOTOS:", sum(real.values()), dict(real))
print("APP LIFESTYLE:", sum(life.values()), dict(life))
