"""Download the soybean, sugarcane and cotton leaf photos and keep small copies for training.

Run from the project root:  python -m pipeline.leaf_photos

Every archive is checked against the SHA-256 that Mendeley Data publishes, read, and then deleted.
Photos are saved with the shorter side at most 384 pixels in leaf_photos/<dataset>/<folder>/, and
leaf_photos/manifest.csv lists every photo with the time it was taken (when the camera stored it).
Only the photographers' original pictures are used, not the ready-made altered copies.
"""
import csv
import hashlib
import io
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

OUT = Path(__file__).resolve().parent.parent / "leaf_photos"
BASE = "https://data.mendeley.com/public-files/datasets/{}/files/{}/file_downloaded"
SHORT_SIDE = 384

# crop: (dataset id, [(archive name, file id, SHA-256)])
SOURCES = {
    "sugarcane": ("9424skmnrk", [
        ("Sugarcane Leaf Disease Dataset.rar", "ddcec869-f1ba-447d-aad4-77a8e625eca4", "4ec757cb7bf2fb6c415ac019b325f0986d05662f188fddce9771cb225c2f068f"),
    ]),
    "cotton": ("b3jy2p6k8w", [
        ("Original Dataset.zip", "9a365367-8a96-4c15-8bcc-a533ab79c7d6", "cb4f662985a33831e92d37644fe6092e76be321dd6b4bf443e65f9ae130d137a"),
    ]),
    "soybean": ("hkbgh5s3b7", [
        ("Soyabean_Frog_Leaf_Eye.zip", "2e0003b8-93e4-4aa9-9c45-4649ac5998f4", "a49325f986f3fbc2a571b32332cbb105656ae46596afc4edffe6e7fd12922a7b"),
        ("Soyabean_Spectoria_Brown_Spot.zip", "382d1967-a744-42e5-884b-d7de5b8cf6cb", "48f442d2bcccd3d94a0003ef7de557113670ad758cb6d4f18ea9644afe13201d"),
        ("Healthy_Soyabean.zip", "788527b8-bc25-45b0-bb6a-52283bf75a7a", "f7b7321fd0e53d164c631ca0a7d68791d8fe452f803d60285494136937783164"),
        ("Caterpillar and Semilooper Pest Attack.zip", "a41cd343-676b-4a32-91bc-2f76e0d418ae", "467c5c46f45eef6fecd2b5dbf2ada3127ae551ec8c7e63e5e9f12e7b9e421216"),
        ("Soyabean_Mosaic.zip", "0b799906-a954-4696-854e-b699bc38761b", "77f93fffaa3e58f9c2597d53ffaede50f372e1783da1555bb91bd78742a9564d"),
        ("Soyabean_Rust.zip", "4b0fd745-56e5-4848-804d-23a7c68915a6", "de51c9f57677efae042ee4a780d4b6b71c632606dedba6dda8b0c70267b6ee93"),
    ]),
}
FIELDS = ["file", "crop", "folder", "original", "taken", "camera", "width", "height", "sha256"]


def download(url, target, sha):
    digest = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(target, "wb") as out:
        while block := r.read(1 << 20):
            digest.update(block)
            out.write(block)
    if digest.hexdigest() != sha:
        raise RuntimeError(f"{target.name}: the file does not match the published SHA-256")


def members(archive, tmp):
    """(name, bytes) of every file in the archive."""
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            for i in z.infolist():
                if not i.is_dir():
                    yield i.filename, z.read(i)
    else:  # Windows' own tar.exe also opens .rar files
        box = tmp / "rar"
        box.mkdir()
        subprocess.run([r"C:\Windows\System32\tar.exe", "-xf", str(archive), "-C", str(box)], check=True)
        for f in sorted(box.rglob("*")):
            if f.is_file() and not f.is_symlink():
                yield f.relative_to(box).as_posix(), f.read_bytes()


def shrink(data, target):
    with Image.open(io.BytesIO(data)) as im:
        exif = im.getexif()
        taken = exif.get_ifd(0x8769).get(36867) or exif.get(306) or ""
        camera = f"{exif.get(271, '')} {exif.get(272, '')}".strip()
        size = im.size
        im = ImageOps.exif_transpose(im).convert("RGB")
        k = SHORT_SIDE / min(im.size)
        if k < 1:
            im = im.resize((round(im.width * k), round(im.height * k)), Image.Resampling.LANCZOS)
        im.save(target, "JPEG", quality=92)
    return str(taken).strip("\0 "), camera.replace("\0", ""), size


def main():
    OUT.mkdir(exist_ok=True)
    for crop, (dataset, files) in SOURCES.items():
        for name, file_id, sha in files:
            part = OUT / f"manifest_{crop}_{Path(name).stem.replace(' ', '_')}.csv"
            if part.exists():
                continue
            print("downloading", name, flush=True)
            tmp = Path(tempfile.mkdtemp(dir=OUT))
            try:
                archive = tmp / f"archive{Path(name).suffix}"
                download(BASE.format(dataset, file_id), archive, sha)
                rows, bad = [], 0
                for original, data in members(archive, tmp):
                    if Path(original).suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                        continue
                    parent = Path(original).parent.name
                    folder = parent if parent and parent != "." else Path(name).stem
                    digest = hashlib.sha256(data).hexdigest()
                    target = OUT / crop / folder / f"{digest[:16]}.jpg"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        taken, camera, size = shrink(data, target)
                    except Exception as e:
                        bad += 1
                        print("  cannot read", original, e, flush=True)
                        continue
                    rows.append([target.relative_to(OUT).as_posix(), crop, folder, original, taken, camera, *size, digest])
                with open(part, "w", newline="", encoding="utf-8") as f:
                    csv.writer(f).writerows([FIELDS, *rows])
                print(f"  {len(rows)} photos kept, {bad} unreadable", flush=True)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
    rows = [r for p in sorted(OUT.glob("manifest_*.csv")) for r in csv.DictReader(open(p, encoding="utf-8"))]
    with open(OUT / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    print("total", len(rows))


if __name__ == "__main__":
    main()
