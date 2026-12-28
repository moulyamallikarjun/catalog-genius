import csv, io, os
# stores need a full image link, not a relative one
def public(path): return os.getenv("PUBLIC_URL", "").rstrip("/") + path
DISC = "<p><em>Product images are AI-enhanced (background/scene only). The product is unaltered.</em></p>"
def shopify(l, img_url, handle):
    img_url = public(img_url)
    o = io.StringIO(); w = csv.writer(o)
    w.writerow(["Handle", "Title", "Body (HTML)", "Vendor", "Type", "Tags", "Published", "Variant Price", "Image Src", "Image Alt Text", "SEO Title", "SEO Description", "Status"])
    body = "<ul>" + "".join(f"<li>{b}</li>" for b in l["bullets"]) + "</ul><p>" + l["description"] + "</p>" + DISC
    w.writerow([handle, l["title"], body, l["specs"].get("Brand", ""), "", ", ".join(l["tags"]), "FALSE", l["price"], img_url, l["title"] + " (AI-enhanced image)", l["seo"]["meta_title"], l["seo"]["meta_description"], "draft"])
    return o.getvalue()
def woocommerce(l, img_url, handle):
    img_url = public(img_url)
    o = io.StringIO(); w = csv.writer(o)
    w.writerow(["Type", "SKU", "Name", "Published", "Short description", "Description", "Regular price", "Categories", "Tags", "Images"])
    w.writerow(["simple", handle, l["title"], 0, " | ".join(l["bullets"]), l["description"] + " " + DISC, l["price"], "", ", ".join(l["tags"]), img_url])
    return o.getvalue()