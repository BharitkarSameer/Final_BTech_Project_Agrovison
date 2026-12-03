"""Split the leaf photos into training, tuning and test parts without near-copies crossing over.

Run after leaf_photos, in the training environment:  .venv/Scripts/python -m pipeline.leaf_split

Photos stay together when they were taken on the same day (soybean, which has many days) or without a
pause of more than 10 seconds (cotton), or when they look almost the same to a general image network
(sugarcane, whose photos carry no time). Training photos that still look like a tuning or test photo
of the same class are left out.
"""
import csv
import hashlib
import os
import random
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torchvision.models import ResNet50_Weights, resnet50

from .leaf_photos import shrink

ROOT = Path(__file__).resolve().parent.parent / "leaf_photos"
GAP_SECONDS = 10
SAME_LOOK = 0.90
SHARES = {"test": 0.18, "tune": 0.14}  # the rest is for training
CLASSES = {
    "sugarcane": {"Healthy": "Healthy", "Mosaic": "Mosaic", "RedRot": "Red rot", "Rust": "Rust", "Yellow": "Yellow leaf"},
    "cotton": {"Healthy Leaf": "Healthy", "Bacterial Blight": "Bacterial blight", "Curl Virus": "Leaf curl virus",
               "Herbicide Growth Damage": "Weedkiller damage", "Leaf Hopper Jassids": "Jassid damage",
               "Leaf Redding": "Leaf reddening", "Leaf Variegation": "Variegation"},
    "soybean": {"Healthy_Soyabean": "Healthy", "Soyabean_Frog_Leaf_Eye": "Frogeye leaf spot",
                "Soyabean_Spectoria_Brown_Spot": "Septoria brown spot", "Soyabean_Mosaic": "Mosaic", "Soyabean_Rust": "Rust",
                "Caterpillar and Semilooper Pest Attack": "Caterpillar damage"},
}


def features(files):
    """One unit vector per photo, kept on disk so a second run is quick."""
    store = ROOT / "features.npz"
    known = dict(np.load(store)) if store.exists() else {}
    todo = [f for f in files if f not in known]
    if todo:
        w = ResNet50_Weights.IMAGENET1K_V2
        net = resnet50(weights=w)
        net.fc = torch.nn.Identity()
        net.eval().cuda()
        tf = w.transforms()
        for i in range(0, len(todo), 64):
            part = todo[i:i + 64]
            x = torch.stack([tf(Image.open(ROOT / f)) for f in part]).cuda()
            with torch.no_grad(), torch.autocast("cuda"):
                v = torch.nn.functional.normalize(net(x).float(), dim=1).cpu().numpy().astype("float16")
            known.update(zip(part, v))
        np.savez(store, **known)
    return np.stack([known[f] for f in files]).astype("float32")


def groups(rows, v):
    """Group number of each photo of one class. v holds their features."""
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    if not any(r["taken"] for r in rows):
        for i, j in zip(*np.where(np.triu(v @ v.T, 1) > SAME_LOOK)):
            parent[root(int(i))] = root(int(j))
    timed = sorted((datetime.strptime(r["taken"], "%Y:%m:%d %H:%M:%S"), i) for i, r in enumerate(rows) if r["taken"])
    for (a, i), (b, j) in zip(timed, timed[1:]):
        if (b - a).total_seconds() <= GAP_SECONDS or (rows[i]["crop"] == "soybean" and a.date() == b.date()):
            parent[root(i)] = root(j)
    return [root(i) for i in range(len(rows))]


def load():
    """Photos that can be used: one copy of each, and none that the publisher filed under two names."""
    rows = list(csv.DictReader(open(ROOT / "manifest.csv", encoding="utf-8")))
    names = defaultdict(set)
    for r in rows:
        names[r["sha256"]].add(r["folder"])
    out = {}
    for r in rows:
        if len(names[r["sha256"]]) == 1 and r["folder"] in CLASSES[r["crop"]]:
            out.setdefault(r["sha256"], {**r, "label": CLASSES[r["crop"]][r["folder"]]})
    print(f"{len(rows)} photos, {len(out)} after removing copies and photos filed under two names")
    return list(out.values())


def other_plants():
    """Photos of other plants, so that the model can say "this is not your crop". Bell pepper is never trained on:
    it shows how the model treats a plant it has not met."""
    old = ROOT.parent / "Crop health/plant-health-monitor/data/processed"
    out = []
    for folder, part in (("train", "train"), ("validation", "tune"), ("test", "test")):
        for d in sorted((old / folder).iterdir()):
            pepper = d.name.startswith("Pepper")
            if pepper and part != "test":
                continue
            for f in sorted(d.iterdir()):
                target = ROOT / "other" / f"{hashlib.sha256(f'{folder}/{d.name}/{f.name}'.encode()).hexdigest()[:16]}.jpg"
                if not target.exists():
                    target.parent.mkdir(exist_ok=True)
                    # Some names make the path longer than Windows allows without this prefix.
                    with open(("\\\\?\\" if os.name == "nt" else "") + str(f), "rb") as h:
                        shrink(h.read(), target)
                out.append({"file": target.relative_to(ROOT).as_posix(), "crop": "other", "label": "Other plant", "part": part,
                            "group": "pepper" if pepper else d.name.split("___")[0], "sha256": ""})
    return out


def main():
    rng = random.Random(7)
    by = defaultdict(list)
    for r in load():
        by[r["crop"], r["label"]].append(r)
    done = []
    for (crop, label), rows in sorted(by.items()):
        v = features([r["file"] for r in rows])
        g = groups(rows, v)
        sizes = Counter(g)
        order = sorted(sizes)
        rng.shuffle(order)
        part, used = {}, Counter()
        for k in order:
            part[k] = next((p for p, s in SHARES.items() if used[p] + sizes[k] <= 1.2 * s * len(rows)), "train")
            used[part[k]] += sizes[k]
        for r, k in zip(rows, g):
            r.update(group=f"{crop}-{label}-{k}", part=part[k])
        kept = np.array([r["part"] != "train" for r in rows])
        for i in np.where(~kept)[0]:
            if (v[i] @ v[kept].T > SAME_LOOK).any():
                rows[i]["part"] = "left out"
        done += rows
        c = Counter(r["part"] for r in rows)
        print(f"{crop:10}{label:22}{len(rows):5} photos {len(sizes):4} groups, biggest {max(sizes.values()):4} | train {c['train']:4} tune {c['tune']:4} test {c['test']:4} left out {c['left out']:4}")
    others = other_plants()
    soy = {p: [r for r in done if r["crop"] == "soybean" and r["part"] == p] for p in ("train", "tune", "test")}
    for p, n in (("train", 400), ("tune", 80), ("test", 150)):
        others += [{**r, "crop": "other", "label": "Other plant", "group": "soybean"} for r in rng.sample(soy[p], n)]
    done += others
    print("other plants:", dict(Counter(r["part"] for r in others)))
    with open(ROOT / "split.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["file", "crop", "label", "part", "group", "sha256"], extrasaction="ignore")
        w.writeheader()
        w.writerows(done)


if __name__ == "__main__":
    main()
