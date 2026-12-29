from backend.app.pipeline.listing import build

def test_platform_limits():
    r = build({"name": "Phone case " * 40, "category": "Phone cases"})
    p = r["platforms"]
    assert len(p["shopify"]["seo_title"]) <= 70
    assert len(p["woocommerce"]["title"]) <= 150
    assert p["woocommerce"]["warnings"]
    assert r["category"] == "Phone cases"