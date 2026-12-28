# %% setup (Kaggle: GPU on, internet on)
import io, json, numpy as np, torch
from PIL import Image
from datasets import load_dataset
from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix

MODEL, SIZE, MJ = "openai/clip-vit-large-patch14", 256, 4   # MJ = Midjourney id
rng = np.random.default_rng(0)
assert torch.cuda.is_available(), "Turn the GPU on"

ds = load_dataset("TheKernel01/Tiny-GenImage")              # ~8 GB, CC BY-NC-SA 4.0
proc = CLIPImageProcessor.from_pretrained(MODEL)
clip = CLIPVisionModelWithProjection.from_pretrained(MODEL).to("cuda").eval()

# %% features
def same_format(im, q):                                     # identical for both classes
    b = io.BytesIO()
    im.convert("RGB").resize((SIZE, SIZE), Image.BICUBIC).save(b, "JPEG", quality=q)
    return Image.open(b).convert("RGB")

def embed(split, idx):
    out = []
    for s in range(0, len(idx), 64):
        rows = split[[int(i) for i in idx[s:s + 64]]]["image"]
        ims = [same_format(im, int(rng.integers(70, 96))) for im in rows]
        px = proc(images=ims, return_tensors="pt").pixel_values.to("cuda")
        with torch.no_grad():
            e = clip(pixel_values=px).image_embeds
        out.append(torch.nn.functional.normalize(e, dim=-1).cpu().numpy())
        if s % 1280 == 0: print(f"{s}/{len(idx)}")
    return np.concatenate(out)

# %% sample train WITHOUT Midjourney: 4000 to fit, 1000 separate to calibrate
tr = ds["train"]
y, g = np.array(tr["label"]), np.array(tr["generator"])
real = rng.permutation(np.where(y == 0)[0])
ai = rng.permutation(np.where((y == 1) & (g != MJ))[0])
fit = np.r_[real[:2000], ai[:2000]]
cal = np.r_[real[2000:2500], ai[2000:2500]]
Xf, Xc = embed(tr, fit), embed(tr, cal)

# %% train + calibrate
clf = LogisticRegression(C=10, max_iter=5000).fit(Xf, y[fit])
platt = LogisticRegression(C=1e6).fit(clf.decision_function(Xc)[:, None], y[cal])
a, b = platt.coef_[0, 0], platt.intercept_[0]
coef, intercept = a * clf.coef_[0], a * clf.intercept_[0] + b
prob = lambda X: 1 / (1 + np.exp(-(X @ coef + intercept)))

pc = prob(Xc)                                               # aim: at most 5% wrong calls per class
high = float(max(0.60, np.quantile(pc[y[cal] == 0], 0.95)))
low = float(min(0.40, np.quantile(pc[y[cal] == 1], 0.05)))

# %% test on validation split (never used above)
va = ds["validation"]
yt, gt = np.array(va["label"]), np.array(va["generator"])
p = prob(embed(va, np.arange(len(va))))
pred = (p >= 0.5).astype(int)
decided = (p >= high) | (p <= low)

m = {
    "n_test": int(len(yt)),
    "accuracy_all": float(accuracy_score(yt, pred)),
    "accuracy_without_midjourney": float(accuracy_score(yt[gt != MJ], pred[gt != MJ])),
    "midjourney_accuracy_unseen": float(pred[gt == MJ].mean()),
    "confusion_[[real_ok,real_as_ai],[ai_as_real,ai_ok]]": confusion_matrix(yt, pred).tolist(),
    "real_called_ai_at_0.5": float(pred[yt == 0].mean()),
    "real_called_likely_ai": float((p[yt == 0] >= high).mean()),
    "inconclusive_share": float((~decided).mean()),
    "accuracy_when_decided": float(accuracy_score(yt[decided], (p[decided] >= high).astype(int))),
    "thresholds": {"low": low, "high": high},
}
print(json.dumps(m, indent=2))

np.savez("head.npz", coef=coef.astype(np.float32), intercept=np.float32(intercept),
         low=np.float32(low), high=np.float32(high), size=SIZE)
json.dump(m, open("metrics.json", "w"), indent=2)