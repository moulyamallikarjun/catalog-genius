"""Laptop -> Kaggle model servers. Returns None whenever the model cannot be used."""
import os, logging, httpx

def call(url_env, route, timeout=90, **kw):
    base = os.getenv(url_env, "").strip().rstrip("/")
    if not base:
        return None
    try:
        r = httpx.post(base + route, timeout=timeout, **kw)
        r.raise_for_status()
        return r
    except Exception as e:
        logging.warning("%s%s failed: %s", url_env, route, e)
        return None
