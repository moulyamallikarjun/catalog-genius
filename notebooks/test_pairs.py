"""Run from the repo root: python notebooks/test_pairs.py"""
import csv, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from backend.app.pipeline import check

score = {"match": [0, 0], "mismatch": [0, 0]}
skipped = 0
with open("my_photos/pairs.csv", newline="", encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        want = row["expected"].strip()
        got = check.run(["my_photos/" + row["image"].strip()], row["description"])
        print(f"{row['image']} | want {want} | got {got['status']} | {got['issues']}")
        if got["status"] == "not_checked":
            skipped += 1
            continue
        score[want][0] += got["status"] == want
        score[want][1] += 1
for want, (right, total) in score.items():
    print(f"{want}: {right}/{total} correct")
print(f"not_checked: {skipped}")
