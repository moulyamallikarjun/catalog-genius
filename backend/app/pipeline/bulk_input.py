"""Reads and checks the CSV for bulk image generation."""
import csv, io, unicodedata

MAX_ROWS, MAX_PROMPT, MAX_NAME = 50, 2048, 60


def _safe_name(text):
    """Keep letters (any language), digits, - and _; everything else becomes -."""
    kept = "".join(c if c in "-_" or unicodedata.category(c)[0] in "LMN" else "-" for c in text)
    return "-".join(p for p in kept.split("-") if p)[:MAX_NAME]


def parse_csv(data: bytes):
    """Return [{"name", "prompt"}]. Raise ValueError with a message for the user."""
    try:
        text = data.decode("utf-8-sig")           # -sig drops the mark Excel adds
    except UnicodeDecodeError:
        raise ValueError("Save the file as CSV UTF-8 and upload it again.")

    try:
        reader = csv.DictReader(io.StringIO(text, newline=""))
        reader.fieldnames = [h.strip().lower() for h in reader.fieldnames or []]
        missing = [c for c in ("name", "prompt") if c not in reader.fieldnames]
        if missing:
            raise ValueError("Missing column: " + ", ".join(missing))
        records = list(reader)
    except csv.Error:
        raise ValueError("The file is not a readable CSV.")

    rows, used = [], set()
    for line, record in enumerate(records, start=2):    # line 1 is the header
        name = (record.get("name") or "").strip()
        prompt = (record.get("prompt") or "").strip()
        if not name and not prompt:
            continue
        if not prompt:
            raise ValueError(f"Row {line}: prompt is empty.")
        if len(prompt) > MAX_PROMPT:
            raise ValueError(f"Row {line}: prompt is over {MAX_PROMPT} characters.")
        base = _safe_name(name) or f"image-{len(rows) + 1}"
        unique, n = base, 2
        while unique.lower() in used:
            unique, n = f"{base}-{n}", n + 1
        used.add(unique.lower())
        rows.append({"name": unique, "prompt": prompt})

    if not rows:
        raise ValueError("The file has no rows.")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"{len(rows)} rows found; the limit is {MAX_ROWS}.")
    return rows