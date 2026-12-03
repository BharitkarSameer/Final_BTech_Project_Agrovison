"""Score the sugarcane and cotton leaf model on photos it never saw, through the website's own code.

Run from the project root after leaf_train --save:  python -m pipeline.leaf_test
Writes field_crops_test.json next to the model.
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from backend.services import plant_health_bridge as ph

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "leaf_photos"

ph.ensure_loaded()
from app.services.field_crop_service import FOLDER, SURE, field_crop_service as service  # noqa: E402  (found through the bridge)

assert service.is_ready(), service.error
rows = [r for r in csv.DictReader(open(PHOTOS / "split.csv", encoding="utf-8")) if r["part"] == "test"]
out = {"version": service.info["version"], "sure": SURE, "crops": {}}
for crop in ("Sugarcane", "Cotton"):
    mine = [r for r in rows if r["crop"] == crop.lower()]
    seen, named, wrong, c = Counter(), Counter(), defaultdict(Counter), Counter()
    for r in mine:
        a = service.predict((PHOTOS / r["file"]).read_bytes(), crop)
        sick, status = r["label"] != "Healthy", a["health_status"]
        p, _ = service.chances((PHOTOS / r["file"]).read_bytes(), crop)
        best = max(p, key=p.get)
        seen[r["label"]] += 1
        named[r["label"]] += best == r["label"]
        if best != r["label"]:
            wrong[r["label"]][best] += 1
        c["sick" if sick else "healthy"] += 1
        if status == "Uncertain":
            c["sick_unsure" if sick else "healthy_unsure"] += 1
        elif (status == "Diseased") == sick:
            c["sick_right" if sick else "healthy_right"] += 1
        if sick and status == "Diseased":
            c["named_first"] += a["disease"] == r["label"]
            c["named_listed"] += r["label"] in [k["condition"] for k in a["top_candidates"]]
            c["said_sick"] += 1
    out["crops"][crop] = {"photos": len(mine), **c, "right_condition": sum(named.values()),
                          "by_condition": {k: {"photos": seen[k], "right": named[k], "mistaken_for": dict(wrong[k].most_common(2))} for k in sorted(seen)}}
    print(f"\n{crop}: {len(mine)} photos the model never saw")
    print(f"  right condition: {sum(named.values())} of {len(mine)} ({100 * sum(named.values()) / len(mine):.0f}%)")
    print(f"  sick leaves:    {c['sick_right']} of {c['sick']} called sick, {c['sick_unsure']} not sure")
    print(f"  healthy leaves: {c['healthy_right']} of {c['healthy']} called healthy, {c['healthy_unsure']} not sure")
    print(f"  when it says sick and it is: right name first {c['named_first']} of {c['said_sick']}, in the list {c['named_listed']}")
    for k in sorted(seen):
        print(f"    {k:20} {named[k]:3} of {seen[k]:3}  {dict(wrong[k].most_common(2)) or ''}")
# Photos of other plants, scanned as if they were the crop. Bell pepper was never used in training.
others = [r for r in rows if r["crop"] == "other"]
for crop in ("Sugarcane", "Cotton"):
    c = Counter()
    for r in others:
        kind = "new_plant" if r["group"] == "pepper" else "known_plants"
        a = service.predict((PHOTOS / r["file"]).read_bytes(), crop)
        c[kind] += 1
        c[kind + "_refused"] += a["health_status"] == "Uncertain"
    out["crops"][crop]["other_plants"] = dict(c)
    print(f"Other plants scanned as {crop}: {c['known_plants_refused']} of {c['known_plants']} refused; "
          f"bell pepper, never seen: {c['new_plant_refused']} of {c['new_plant']}")
(FOLDER / "field_crops_test.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
