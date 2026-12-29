# Catalog Genius (CODERED'26, team up_late)

One phone photo or a short text in; product images and a marketplace-ready listing out, with checks that show how far the images and text can be trusted.

## Why

Small sellers often cannot pay for photo shoots, copywriting or a separate listing for each store. AI tools can help, but they can also change the product, invent details or pass off a drawing as a photo. Catalog Genius is built around avoiding that:

- Product pixels come from the seller's photo. Only the background or scene is made.
- Listings use the seller's facts (and a colour read from the photo, when none is given). Blank fields are reported, not invented.
- AI-generated content is disclosed, and a check that did not run says so.

## Features

| Feature | What it does | Why it matters |
|---|---|---|
| Create a listing | One photo gives a white-background packshot, a lifestyle scene and a listing | Store-ready from a phone photo |
| Generate images | A description and/or front, side and angle photos give images, a match check, a listing and a CSV | One flow for sellers with or without photos |
| Description only | FLUX.1 schnell draws an image, labelled **illustration** | A drawing is never presented as a photo |
| Uploaded views only | No side or angle views are made up | Buyers see only the real product |
| Cut-out | BiRefNet, with OpenCV GrabCut as fallback; the mask is found on a 768 px copy and scaled back | Fast, and keeps the full photo |
| Fidelity gate | Colour (ΔE) and hue-histogram check between the original and published product | Flags a product whose colour drifted |
| Match check | A vision model (Qwen3-VL) compares photos with the description: colour, product type, printed text, count, context | Catches listings that contradict the photo |
| Listing | Title, bullets, description, specs, tags, SEO text, missing fields and restricted-phrase warnings | Less typing, fewer policy problems |
| Kannada | Listing translation with IndicTrans2 (English fallback wording if it cannot run) | Sellers can list in their own language |
| Platform versions | Separate Shopify and WooCommerce text, trimmed to length limits, with warnings | Each store gets text that fits it |
| Review and approve | The seller edits and approves before export | A person has the final say |
| CSV export | Shopify and WooCommerce draft products with an AI disclosure | Import without retyping |
| Check an image | Real-vs-AI estimate with reasons, EXIF and C2PA signals, noise map and an **inconclusive** result | Explains the verdict instead of guessing |
| Bulk images | CSV of `name,prompt` (up to 50 rows) gives illustrations and a ZIP | Many images in one go |

## Run

Run all commands from the repo root.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn backend.app.main:app --env-file .env
```

**macOS / Linux**

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn backend.app.main:app --env-file .env
```

Open http://127.0.0.1:8000. If you have no `.env` file yet, create an empty one or leave out `--env-file .env`.

The first photo run may download the cut-out model.

### Settings (`.env`)

Never commit this file.

```
CLOUDFLARE_ACCOUNT_ID=
CLOUDFLARE_API_TOKEN=
MODEL_URL_CHECK=
```

| Variable | Needed for | If not set |
|---|---|---|
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Description-only and bulk images (token needs Workers AI permission) | Those fail; photo flows still work |
| `MODEL_URL_CHECK` | Match check server | Result is "not checked" |
| `MODEL_URL_LISTING` | Optional vision-model listing (English); the server is not in this repo | Template listing |
| `VERIFY_ENGINE=baseline` | Skip CLIP and use the lighter heuristic | CLIP is tried first |
| `CUTOUT=grabcut` | Skip BiRefNet | BiRefNet is tried first |
| `PUBLIC_URL` | Full image links in the CSV, so stores can fetch the images | Links are relative |
| `PRELOAD_KN=1` | Load the Kannada model at startup | It loads on first use |

### Optional models

Not in `requirements.txt`:

```bash
pip install torch transformers                 # CLIP real-vs-AI check
pip install IndicTransToolkit sentencepiece    # Kannada (also needs torch and transformers)
pip install c2pa-python                        # full C2PA manifest reading
```

Models download from Hugging Face on first use; some may ask you to accept their terms and log in.

### Match check server

Open `notebooks/check_server.ipynb` on Kaggle with GPU and internet on, run all cells, and copy the printed `MODEL_URL_CHECK=...` line into `.env`. The address changes each time the notebook restarts. Photos and descriptions are sent to this server.

## Tests

```bash
pip install pytest
python -m pytest -q
```

On a low-memory or Windows machine, set `VERIFY_ENGINE=baseline` if loading CLIP crashes Python.

## API

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Server is up |
| `POST /api/create` | One photo to images and listing |
| `POST /api/generate` | Description and/or photos to images, match check and listing |
| `POST /api/verify` | Real-vs-AI estimate |
| `POST /api/export/{shopify\|woocommerce}` | CSV for a job |
| `POST /api/bulk`, `GET /api/bulk/{id}`, `GET /api/bulk/{id}/zip` | Bulk image generation |

## Structure

```
backend/app/main.py                 FastAPI app and routes
backend/app/bulk.py                 bulk image jobs
backend/app/models.py               calls to remote model servers
backend/app/pipeline/create.py      cut-out, exposure fix, packshot, lifestyle scene, fidelity gate
backend/app/pipeline/generate.py    photo and description-only flows
backend/app/pipeline/textgen.py     text-to-image (Cloudflare FLUX.1 schnell)
backend/app/pipeline/check.py       photo vs description check
backend/app/pipeline/listing.py     EN/KN listing and platform versions
backend/app/pipeline/verify.py      CLIP or baseline detector, EXIF, C2PA, heatmap
backend/app/pipeline/export.py      Shopify and WooCommerce CSV
backend/app/pipeline/bulk_input.py  bulk CSV validation
frontend/index.html                 mobile-friendly UI
detector/                           detector training, weights and metrics
notebooks/                          match check server and test script
tests/  docs/ROADMAP.md  outputs/
```

## Detector results

CLIP ViT-L/14 features with a logistic regression head, on 7,000 test images from Tiny-GenImage (`detector/metrics.json`):

| Measure | Result |
|---|---|
| Accuracy, all test images | 85.2% |
| Accuracy without Midjourney | 88.8% |
| Midjourney (not seen in training) | 38.2% |
| Accuracy when a verdict is given | 90.2% |
| Marked inconclusive | 16.8% |

These numbers apply to the CLIP detector, not the baseline heuristic. Tiny-GenImage is licensed CC BY-NC-SA 4.0 (non-commercial).

## Limitations

- The real-vs-AI result is an estimate, not proof. It is weak on generators it has not seen.
- Illustrations can contain extra objects or wrong text, and are not evidence about the product.
- The lifestyle scene is drawn by code, not by an image model.
- The match check cannot confirm things a photo cannot show, such as price or material.
- Cloudflare's free allowance is limited per account per day.
- Bulk job status is held in memory and is lost when the server restarts.

## Rubric map

| Rubric | Where it shows |
|---|---|
| Problem understanding | Small sellers need cheap listings; buyers and trust teams need explainable authenticity |
| Differentiation | Fidelity gate, photo vs description check, inconclusive verdicts, AI disclosure, listings grounded in seller input |
| Functionality | Photo or text to images, EN/KN listing, review and Shopify/WooCommerce CSV; image checker; bulk images |
| Technical execution | Views and listing processed in parallel, fallbacks for models, tests |
| Business model | Free trial, pay-per-listing, subscription (batch), API plan; see `docs/ROADMAP.md` |
| Scalability | Job-id outputs (can move to S3), model servers separate from the app; a job queue would be the next step |
