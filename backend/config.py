from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRODUCT_PATH = ROOT / "data" / "product" / "cropsense.json"
MANIFEST_PATH = ROOT / "data" / "official" / "manifest.json"
DISTRICTS_GEOJSON = ROOT / "data" / "official" / "districts.geojson"
GUIDE_PATH = ROOT / "data" / "official" / "farm_guide.json"
ROADMAP_GUIDE_PATH = ROOT / "data" / "official" / "roadmap_guide.json"
PAIRS_PATH = ROOT / "data" / "official" / "pairs.json"
MONEY_PATH = ROOT / "data" / "product" / "money.json"
CONTINGENCY_PATH = ROOT / "data" / "official" / "contingency.json"
CACHE_DIR = ROOT / "data" / "cache"
