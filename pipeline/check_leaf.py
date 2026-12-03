"""How far to trust the leaf scan: field photos (PlantDoc) in the stored test set, which the model did not train on.

Run from the project root:  python -m pipeline.check_leaf
"""
import os
from pathlib import Path

from backend.services import plant_health_bridge as ph

TEST = Path(__file__).resolve().parent.parent / "Crop health/plant-health-monitor/data/processed/test"

ph.ensure_loaded()
ph.inference_service.initialize()
rows = []
for f in sorted(TEST.glob("*/plantdoc_*")):
    # Some file names make the path longer than Windows allows without this prefix.
    with open(("\\\\?\\" if os.name == "nt" else "") + str(f), "rb") as h:
        r = ph.inference_service.predict(h.read())
    top = r["top_candidates"]
    true = f.parent.name.split("___")[1].replace("_", " ").strip().lower().replace("tomato ", "")
    names = [c["condition"].lower().replace("tomato ", "") for c in top]
    rows.append({"sick": "healthy" not in true, "true": true, "names": names, "sure": r["health_status"] != "Uncertain",
                 "says_sick": names[0] != "healthy"})
for label, rs in (("All field photos", rows), ("Clear answer given", [r for r in rows if r["sure"]])):
    sick, well = [r for r in rs if r["sick"]], [r for r in rs if not r["sick"]]
    print(f"{label}: {len(rs)}")
    print(f"  sick leaves called sick: {sum(r['says_sick'] for r in sick)} of {len(sick)}")
    print(f"  healthy leaves called healthy: {sum(not r['says_sick'] for r in well)} of {len(well)}")
    print(f"  disease named right, first choice: {sum(r['names'][0] == r['true'] for r in sick)} of {len(sick)}")
    print(f"  disease among the first three: {sum(r['true'] in r['names'][:3] for r in sick)} of {len(sick)}")
