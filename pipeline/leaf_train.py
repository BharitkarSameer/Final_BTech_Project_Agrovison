"""Train the field-crop leaf model on the graphics card and save it as an ONNX file.

Run after leaf_split, in the training environment:
  .venv/Scripts/python -m pipeline.leaf_train [--crops sugarcane cotton] [--epochs 20] [--save]

It is gentle on a laptop: it rests when the graphics card gets warm (--warm) and goes on when it has cooled
(--cool). Progress is saved after every round, so it can be stopped at any time and started again with the
same command.

Only the training and tuning photos are used here. The test photos are read by leaf_test alone.
"""
import argparse
import csv
import io
import json
import random
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageFilter
from torch import nn
from torchvision import models
from torchvision.transforms import v2

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "leaf_photos"
OUT = ROOT / "Crop health/plant-health-monitor/artifacts/field_crops"
SIZE = 256
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)

# Farmers use many phones and stand at different distances, so colour, sharpness and framing are varied a lot.
VARY = v2.Compose([
    v2.RandomRotation(25),
    v2.RandomResizedCrop(SIZE, scale=(0.3, 1.0), ratio=(0.75, 1.33), antialias=True),
    v2.RandomHorizontalFlip(),
    v2.RandomVerticalFlip(),
    v2.ColorJitter(0.35, 0.35, 0.3, 0.03),
])


def read(row, train):
    with Image.open(PHOTOS / row["file"]) as im:
        im = im.convert("RGB")
    if not train:
        return square(im)
    im = VARY(im)
    if random.random() < 0.3:
        im = im.filter(ImageFilter.GaussianBlur(random.uniform(0.3, 1.8)))
    if random.random() < 0.4:
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=random.randint(35, 90))
        im = Image.open(buf).convert("RGB")
    return np.asarray(im)


def square(im):
    """The middle square of the photo. The website prepares a farmer's photo in the same way."""
    s = min(im.size)
    x, y = (im.width - s) // 2, (im.height - s) // 2
    return np.asarray(im.crop((x, y, x + s, y + s)).resize((SIZE, SIZE), Image.Resampling.BILINEAR))


def batches(rows, size, pool, train=False):
    for i in range(0, len(rows), size):
        part = rows[i:i + size]
        x = np.stack(list(pool.map(lambda r: read(r, train), part)))
        yield to_input(torch.from_numpy(x).cuda()), part


def to_input(x):
    x = x.permute(0, 3, 1, 2).float() / 255
    return (x - torch.tensor(MEAN, device=x.device).view(1, 3, 1, 1)) / torch.tensor(STD, device=x.device).view(1, 3, 1, 1)


def rest(warm, cool):
    """Wait while the graphics card is warm. Returns the seconds waited."""
    def heat():
        return float(subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                                    capture_output=True, text=True, check=True).stdout.split()[0])
    start = time.time()
    if heat() >= warm:
        while heat() > cool and time.time() - start < 180:
            time.sleep(5)
    return time.time() - start


def make(name, n):
    net = models.get_model(name, weights="DEFAULT")
    last = net.classifier[-1]
    net.classifier[-1] = nn.Linear(last.in_features, n)
    return net


def scores(net, rows, pool):
    net.eval()
    out = []
    with torch.no_grad(), torch.autocast("cuda"):
        for x, _ in batches(rows, 64, pool):
            out.append(net(x).float().cpu())
    return torch.cat(out).numpy()


def within_crop(logits, rows, classes, heat=1.0):
    """Chance of each class when the crop is known, as on the website."""
    crop = np.array([c["crop"] for c in classes])
    z = np.where(crop[None] == np.array([r["crop"] for r in rows])[:, None], logits / heat, -np.inf)
    e = np.exp(z - z.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


def balanced(p, y, rows, crop):
    """Average, over the classes of one crop, of the share named right."""
    m = np.array([r["crop"] == crop for r in rows])
    return float(np.mean([(p[m & (y == k)].argmax(1) == k).mean() for k in np.unique(y[m])]))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--net", default="efficientnet_b0")
    a.add_argument("--crops", nargs="+", default=["sugarcane", "cotton"])
    a.add_argument("--epochs", type=int, default=20)
    a.add_argument("--speed", type=float, default=4e-4)
    a.add_argument("--start-from", help="begin with the best weights of an earlier run that did not know other plants")
    a.add_argument("--finish-in", type=int, help="end a stopped run early: this many more rounds, with the learning speed going down to zero")
    a.add_argument("--warm", type=float, default=72)
    a.add_argument("--cool", type=float, default=64)
    a.add_argument("--seed", type=int, default=1)
    a.add_argument("--save", action="store_true")
    a = a.parse_args()
    random.seed(a.seed), np.random.seed(a.seed), torch.manual_seed(a.seed)
    torch.backends.cudnn.benchmark = True

    data = list(csv.DictReader(open(PHOTOS / "split.csv", encoding="utf-8")))
    data = [r for r in data if r["crop"] in (*a.crops, "other")]
    names = sorted({(r["crop"], r["label"]) for r in data})
    classes = [{"crop": c, "label": l} for c, l in names]
    at = {k: i for i, k in enumerate(names)}
    train, tune = ([r for r in data if r["part"] == p] for p in ("train", "tune"))
    y_tune = np.array([at[r["crop"], r["label"]] for r in tune])
    count = Counter((r["crop"], r["label"]) for r in train)
    weight = [count[r["crop"], r["label"]] ** -0.7 for r in train]  # rare classes are seen more often
    print(f"{len(train)} training and {len(tune)} tuning photos, {len(classes)} classes", flush=True)

    net = make(a.net, len(classes)).cuda()
    per_epoch, bs = len(train), 32
    if a.start_from:
        old = torch.load(PHOTOS / a.start_from, map_location="cpu", weights_only=True)["keep"]
        mine = net.state_dict()
        rows = [i for i, k in enumerate(names) if k[0] != "other"]
        for k, v in old.items():
            if v.shape == mine[k].shape:
                mine[k] = v
            else:  # the last layer, which has one more class now
                mine[k][rows] = v.to(mine[k].device)
        net.load_state_dict(mine)
    opt = torch.optim.AdamW(net.parameters(), lr=a.speed, weight_decay=0.02)
    steps = a.epochs * -(-per_epoch // bs)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, a.speed, total_steps=steps, pct_start=0.15)
    scale = torch.amp.GradScaler("cuda")
    loss_of = nn.CrossEntropyLoss(label_smoothing=0.1)
    best, keep, first = -1, None, 0
    spot = PHOTOS / f"progress_{'topup_' if a.start_from else ''}{a.net}_{'_'.join(a.crops)}_{SIZE}_{a.epochs}_{a.seed}.pt"
    if spot.exists():
        old = torch.load(spot, map_location="cpu", weights_only=True)
        net.load_state_dict(old["net"])
        opt.load_state_dict(old["opt"])
        plan.load_state_dict(old["plan"])
        scale.load_state_dict(old["scale"])
        best, keep, first = old["best"], old["keep"], old["epoch"]
        random.seed(a.seed + first)
        print(f"going on after round {first}", flush=True)
        if a.finish_in is not None and first < a.epochs:
            a.epochs = first + a.finish_in
            spot = spot.with_name("short_" + spot.name)  # the long run can still be continued later
            speed = opt.param_groups[0]["lr"]
            for g in opt.param_groups:
                g["lr"] = g["initial_lr"] = speed
            plan = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.finish_in * -(-per_epoch // bs))
    print(f"plan: {a.epochs} rounds", flush=True)
    with ThreadPoolExecutor(4) as pool:
        for epoch in range(first, a.epochs):
            net.train()
            t, total, waited = time.time(), 0, 0
            for n, (x, part) in enumerate(batches(random.choices(train, weight, k=per_epoch), bs, pool, True)):
                if n % 10 == 0:
                    waited += rest(a.warm, a.cool)
                y = torch.tensor([at[r["crop"], r["label"]] for r in part]).cuda()
                with torch.autocast("cuda"):
                    loss = loss_of(net(x), y)
                opt.zero_grad()
                scale.scale(loss).backward()
                scale.step(opt)
                scale.update()
                plan.step()
                total += loss.item() * len(part)
            z = scores(net, tune, pool)
            p = within_crop(z, tune, classes)
            s = {c: balanced(p, y_tune, tune, c) for c in a.crops}
            crop_of = np.array([c["crop"] for c in classes])[z.argmax(1)]
            truth = np.array([r["crop"] for r in tune])
            s["others_spotted"] = float((crop_of == "other")[truth == "other"].mean())
            s["own_kept"] = float((crop_of == truth)[truth != "other"].mean())
            mean = float(np.mean(list(s.values())))
            if mean >= best:
                best, keep = mean, {k: v.detach().cpu().clone() for k, v in net.state_dict().items()}
            print(f"epoch {epoch + 1:2} loss {total / per_epoch:.3f} tuning " + " ".join(f"{c} {v:.3f}" for c, v in s.items())
                  + f" mean {mean:.3f} | {time.time() - t:.0f}s, of which resting {waited:.0f}s, {torch.cuda.max_memory_allocated() / 1e9:.1f} GB", flush=True)
            part_file = spot.with_suffix(".part")
            torch.save({"net": net.state_dict(), "opt": opt.state_dict(), "plan": plan.state_dict(), "scale": scale.state_dict(),
                        "best": best, "keep": keep, "epoch": epoch + 1}, part_file)
            part_file.replace(spot)
        net.load_state_dict(keep)
        z = scores(net, tune, pool)
    # How much to soften the scores so that "80% sure" is right about 80% of the time, chosen on the tuning photos.
    heat = min(np.arange(0.3, 3.01, 0.05), key=lambda h: -np.log(within_crop(z, tune, classes, h)[np.arange(len(tune)), y_tune] + 1e-9).mean())
    print(f"best tuning mean {best:.3f}, softening {heat:.2f}")
    if a.save:
        OUT.mkdir(parents=True, exist_ok=True)
        net.eval().cpu()
        torch.onnx.export(net, torch.zeros(1, 3, SIZE, SIZE), OUT / "leaf_field_crops.onnx", input_names=["photo"], output_names=["scores"],
                          dynamic_axes={"photo": {0: "n"}, "scores": {0: "n"}}, opset_version=17, dynamo=False)
        (OUT / "leaf_field_crops.json").write_text(json.dumps({
            "version": time.strftime("field-crops-%Y-%m-%d"), "net": a.net, "size": SIZE, "mean": MEAN, "std": STD,
            "softening": round(float(heat), 2), "classes": classes,
            "photos": {p: len([r for r in data if r["part"] == p and r["crop"] != "other"]) for p in ("train", "tune", "test")},
            "other_plants": len([r for r in data if r["part"] == "train" and r["crop"] == "other"]),
        }, indent=1), encoding="utf-8")
        print("saved", OUT)


if __name__ == "__main__":
    main()
