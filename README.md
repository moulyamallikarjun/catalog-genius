# Catalog Genius (CODERED'26, team up_late, MyStartupWave PS 01)

One phone photo or short text in; a marketplace-ready listing out, plus a trust report showing how far each image can be trusted.

## Run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.app.main:app --reload      # open http://localhost:8000
pytest -q                                   # smoke test of both lanes + export
```
Optional upgrades are auto-detected: `pip install rembg` (better cut-out), `pip install c2pa-python` (manifest validation).

## Structure
```
backend/app/main.py            FastAPI: /api/create, /api/verify, /api/export/{shopify|woocommerce}
backend/app/pipeline/create.py cut-out, exposure fix, packshot, lifestyle scene, FIDELITY GATE
backend/app/pipeline/verify.py noise + FFT + EXIF + C2PA, calibrated verdict, heatmap, inconclusive band
backend/app/pipeline/listing.py grounded EN/HI/KN listing, Amazon/Flipkart title rules, missing-field report
backend/app/pipeline/export.py Shopify + WooCommerce CSV with AI disclosure
frontend/index.html            mobile-friendly UI (Create / Check tabs)
tests/  docs/ROADMAP.md  outputs/ (generated jobs)
```

## Rubric map
| Rubric | Where it shows in the MVP |
|---|---|
| Problem understanding | Small sellers need cheap listings; buyers/trust teams need explainable authenticity. Both lanes in one tool |
| Differentiation | Fidelity gate (ΔE + hue-histogram check that the product is unchanged), explained verdicts with Inconclusive band, AI disclosure in every export, listings grounded only in seller input |
| Functionality | Upload -> packshot + lifestyle -> listing (EN/HI/KN) -> editable review -> Shopify/WooCommerce CSV; separate image checker with heatmap |
| Technical execution | Typed API, parallel-ready stages, per-stage fallbacks (rembg -> GrabCut), tests, timing shown in UI |
| Business model | Free trial, pay-per-listing, subscription (batch), API plan; see docs/ROADMAP.md |
| Scalability | Stateless stages, job-id outputs (swap to S3), GPU workers behind a queue, cached results |
| Roadmap | docs/ROADMAP.md (24-hour sprint plan + post-hackathon) |

## Honest MVP limits (say these before the judges ask)
- Lifestyle scene is procedural (gradient wall + table + shadow). The SDXL/FLUX inpainting hook is the planned swap; product pixels are already protected by design.
- The detector is a **baseline heuristic** (noise, spectrum, noise consistency, metadata). It is not the fine-tuned CLIP/ViT model, and the 85% accuracy target is NOT yet measured. Do not claim it.
- Translation covers field labels and the disclosure only; the seller's own text is not auto-translated yet (LLM hook).
- No GPU needed for the demo, which is why it is fast and reliable.

## 3-minute demo script
1. Create tab: sample photo, fill name only, create. Point at fidelity badge and the blank-fields warning (no invented specs).
2. Fill brand/material, switch to Hindi, regenerate, download Shopify CSV (show disclosure row).
3. Check tab: upload the generated lifestyle image, then a real phone photo. Show heatmap, reasons, and one Inconclusive case.
