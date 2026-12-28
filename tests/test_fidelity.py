import io, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw
from backend.app.pipeline import create

def sample():
    im = Image.new("RGB", (800, 800), (200, 200, 195))
    ImageDraw.Draw(im).rounded_rectangle((280, 150, 520, 650), 40, fill=(130, 90, 190))
    return im

def test_untouched_product_passes(tmp_path):
    f = create.run(sample(), tmp_path)["fidelity"]
    assert f["packshot"]["passed"] and f["lifestyle"]["passed"]

def test_recoloured_product_fails(tmp_path, monkeypatch):
    def recolour(rgba):                       # swap red and green: purple becomes teal-ish
        r, g, b, a = rgba.split()
        return Image.merge("RGBA", (g, r, b, a))
    monkeypatch.setattr(create, "enhance", recolour)
    f = create.run(sample(), tmp_path)["fidelity"]
    assert not f["passed"] and not f["packshot"]["passed"] and not f["lifestyle"]["passed"]
