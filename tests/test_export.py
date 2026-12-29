import csv, io, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from backend.app.pipeline import export

L = {"title": "Cup", "description": "A cup.", "category": "Kitchen", "bullets": [], "tags": [], "price": "99",
     "images": [{"url": "/outputs/a/f.png", "kind": "photo"}],
     "platforms": {"shopify": {"title": "S", "description": "SD", "seo_title": "ST", "seo_description": "SEO"},
                   "woocommerce": {"title": "W", "short_description": "Short", "description": "Long"}}}

def rows(fn, l=L): return list(csv.DictReader(io.StringIO(fn(l, "/x.png", "cg-a"))))

def test_shopify_seo_and_public_url(monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "https://x.test/")
    r = rows(export.shopify)[0]
    assert (r["SEO Title"], r["SEO Description"]) == ("ST", "SEO")
    assert r["Image Src"] == "https://x.test/outputs/a/f.png"

def test_woocommerce_descriptions_and_category():
    r = rows(export.woocommerce)[0]
    assert r["Short description"] == "Short" and r["Description"].startswith("Long") and r["Categories"] == "Kitchen"

def test_illustration_is_disclosed():
    l = {**L, "images": [{"url": "/outputs/a/s.png", "kind": "illustration"}]}
    r = rows(export.shopify, l)[0]
    assert "illustrations" in r["Body (HTML)"] and "illustration" in r["Image Alt Text"]
