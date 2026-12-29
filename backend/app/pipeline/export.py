import csv, io, os
# stores need a full image link, not a relative one
def public(path): return path if path.startswith("http") else os.getenv("PUBLIC_URL", "").rstrip("/") + path
DISC = "<p><em>Product images are AI-enhanced (background/scene only). The product is unaltered.</em></p>"
DISC_ILL = "<p><em>Some images are AI-generated illustrations, not photos of the product.</em></p>"

def _images(l, img_url):
    ims = l.get("images") or [{"url": img_url, "kind": "photo"}]
    return [(public(i["url"]), i.get("kind", "photo")) for i in sorted(ims, key=lambda i: i.get("kind") != "photo")]

def _disc(ims): return DISC_ILL if any(k == "illustration" for _, k in ims) else DISC

def shopify(l, img_url, handle):
    p = (l.get("platforms") or {}).get("shopify") or {}
    seo = l.get("seo") or {}; ims = _images(l, img_url)
    title = p.get("title") or l["title"]
    bullets = "".join(f"<li>{b}</li>" for b in l.get("bullets", []))
    body = (f"<ul>{bullets}</ul>" if bullets else "") + "<p>" + (p.get("description") or l["description"]) + "</p>" + _disc(ims)
    alt = lambda k: title + (" (AI-generated illustration)" if k == "illustration" else " (AI-enhanced image)")
    head = ["Handle", "Title", "Body (HTML)", "Vendor", "Type", "Tags", "Published", "Variant Price", "Image Src", "Image Position", "Image Alt Text", "SEO Title", "SEO Description", "Status"]
    o = io.StringIO(); w = csv.DictWriter(o, head); w.writeheader()
    w.writerow({"Handle": handle, "Title": title, "Body (HTML)": body,
                "Vendor": l.get("brand") or (l.get("specs") or {}).get("Brand", ""), "Type": l.get("category", ""),
                "Tags": ", ".join(l.get("tags", [])), "Published": "FALSE", "Variant Price": l.get("price", ""),
                "Image Src": ims[0][0], "Image Position": 1, "Image Alt Text": alt(ims[0][1]),
                "SEO Title": p.get("seo_title") or seo.get("meta_title", ""),
                "SEO Description": p.get("seo_description") or seo.get("meta_description", ""), "Status": "draft"})
    for n, (url, kind) in enumerate(ims[1:], 2):
        w.writerow({"Handle": handle, "Image Src": url, "Image Position": n, "Image Alt Text": alt(kind)})
    return o.getvalue()

def woocommerce(l, img_url, handle):
    p = (l.get("platforms") or {}).get("woocommerce") or {}
    ims = _images(l, img_url)
    o = io.StringIO(); w = csv.writer(o)
    w.writerow(["Type", "SKU", "Name", "Published", "Short description", "Description", "Regular price", "Categories", "Tags", "Images"])
    w.writerow(["simple", handle, p.get("title") or l["title"], 0,
                p.get("short_description") or " | ".join(l.get("bullets", [])) or l["description"][:155],
                (p.get("description") or l["description"]) + " " + _disc(ims), l.get("price", ""), l.get("category", ""),
                ", ".join(l.get("tags", [])), ", ".join(u for u, _ in ims)])
    return o.getvalue()
