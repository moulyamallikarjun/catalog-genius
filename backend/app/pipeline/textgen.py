"""Text-to-image with FLUX.1 schnell on Cloudflare Workers AI."""
import base64, io, logging, os
import httpx
from PIL import Image

MODEL = "@cf/black-forest-labs/flux-1-schnell"
log = logging.getLogger(__name__)

def generate(prompt):
    """Return a PIL image, or None on any failure."""
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID")
    token = os.getenv("CLOUDFLARE_API_TOKEN")
    if not account or not token:
        log.warning("Cloudflare keys are not set")
        return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    try:
        r = httpx.post(url, headers={"Authorization": f"Bearer {token}"},
                       json={"prompt": prompt, "steps": 4}, timeout=60)
        r.raise_for_status()
        raw = base64.b64decode(r.json()["result"]["image"])
        return Image.open(io.BytesIO(raw)).convert("RGB")
    except httpx.HTTPStatusError as e:
        log.warning("Cloudflare returned HTTP %s", e.response.status_code)
    except Exception as e:
        log.warning("Image generation failed: %s", type(e).__name__)
    return None
