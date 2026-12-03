from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
MODELS_DIR = BACKEND_DIR / "models"
SOIL_CSV = ROOT / "india_soil_data.csv"
SHC_CSV = DATA_DIR / "maharashtra_district_year_npk_features__FINAL.csv"
CROP_REC_CSV = DATA_DIR / "Crop_recommendation_WITH_SEASON.csv"

SERVICE_DISTRICTS = [
    "Pune",
    "Nashik",
    "Ahmednagar",
    "Satara",
    "Solapur",
    "Sangli",
    "Kolhapur",
    "Latur",
]

# Union of the eight districts (Maharashtra).
SERVICE_BBOX = {
    "lat_min": 16.25,
    "lat_max": 20.65,
    "lon_min": 73.15,
    "lon_max": 77.05,
}

# Back-compat aliases used by older imports
PUNE_BBOX = SERVICE_BBOX
REGION_CENTER = {"lat": 18.5204, "lon": 73.8567}
PUNE_CENTER = REGION_CENTER

# Yield model catalogue (unchanged).
YIELD_CROPS = [
    "sugarcane",
    "grapes",
    "onion",
    "jowar",
    "bajra",
    "wheat",
    "maize",
    "soybean",
    "chickpea",
    "rice",
    "tomato",
    "groundnut",
    "cotton",
]
PUNE_CROPS = YIELD_CROPS

# Crop recommender catalogue (Crop_recommendation_WITH_SEASON.csv).
RECOMMEND_CROPS = [
    "apple",
    "banana",
    "blackgram",
    "chickpea",
    "coconut",
    "coffee",
    "cotton",
    "grapes",
    "jute",
    "kidneybeans",
    "lentil",
    "maize",
    "mango",
    "mothbeans",
    "mungbean",
    "muskmelon",
    "orange",
    "papaya",
    "pigeonpeas",
    "pomegranate",
    "rice",
    "watermelon",
]

CROP_EMOJI = {
    "sugarcane": "🎋",
    "grapes": "🍇",
    "onion": "🧅",
    "jowar": "🌾",
    "bajra": "🌾",
    "wheat": "🌾",
    "maize": "🌽",
    "soybean": "🌱",
    "chickpea": "🫘",
    "rice": "🌾",
    "tomato": "🍅",
    "groundnut": "🥜",
    "cotton": "🌸",
    "apple": "🍎",
    "banana": "🍌",
    "blackgram": "🫘",
    "coconut": "🥥",
    "coffee": "☕",
    "jute": "🌿",
    "kidneybeans": "🫘",
    "lentil": "🫘",
    "mango": "🥭",
    "mothbeans": "🫘",
    "mungbean": "🫘",
    "muskmelon": "🍈",
    "orange": "🍊",
    "papaya": "🧡",
    "pigeonpeas": "🫘",
    "pomegranate": "🔴",
    "watermelon": "🍉",
}

CROP_INFO = {
    "sugarcane": "Long-duration cash crop; needs irrigation and warm months.",
    "grapes": "Well-drained soils and a dry ripening window.",
    "onion": "Grown in rabi or late kharif; needs moderate nitrogen and drainage.",
    "jowar": "Sorghum — drought-hardy cereal for rainfed kharif.",
    "bajra": "Pearl millet — suited to lighter soils and lower rainfall.",
    "wheat": "Rabi cereal; cooler nights and irrigation help tillering.",
    "maize": "Flexible cereal when moisture is reliable.",
    "soybean": "Kharif oilseed/legume on medium-black soils.",
    "chickpea": "Rabi pulse; residual moisture and a near-neutral pH.",
    "rice": "Where rainfall or irrigation can hold water on the field.",
    "tomato": "Irrigated horticulture; sensitive to waterlogging.",
    "groundnut": "Needs sandy-loam and a dry harvest spell.",
    "cotton": "Kharif fibre crop on deeper soils with a long frost-free season.",
    "apple": "Cooler perennial orchard crop; high K and P in the training table.",
    "banana": "Perennial; warm humid months and steady moisture.",
    "blackgram": "Pulse for kharif or rabi; moderate rainfall.",
    "coconut": "Coastal perennial; high humidity.",
    "coffee": "Perennial shade crop; needs even rainfall.",
    "jute": "Kharif fibre crop in a wet monsoon window.",
    "kidneybeans": "Pulse suited to cooler, drier spells.",
    "lentil": "Rabi pulse on residual moisture.",
    "mango": "Perennial orchard; warm season and well-drained soil.",
    "mothbeans": "Drought-tolerant kharif pulse.",
    "mungbean": "Short-duration pulse in kharif or rabi.",
    "muskmelon": "Zaid (summer) cucurbit; low rainfall, high heat.",
    "orange": "Perennial citrus; well-drained soil.",
    "papaya": "Perennial fruit; frost-free and well drained.",
    "pigeonpeas": "Kharif pulse (tur); longer duration.",
    "pomegranate": "Perennial horticulture on lighter soils.",
    "watermelon": "Zaid (summer) cucurbit; sandy soil and heat.",
}

# Yield-crop envelopes (western Maharashtra) plus recommender envelopes from the season table.
CROP_PROFILES = {
    "sugarcane": {"ph": (6.0, 7.5), "n": (80, 160), "p": (40, 80), "k": (40, 120), "temp": (20, 35), "hum": (50, 85), "rain": (800, 1500), "season": "Annual"},
    "onion": {"ph": (6.0, 7.5), "n": (50, 100), "p": (40, 80), "k": (40, 90), "temp": (13, 28), "hum": (50, 75), "rain": (400, 800), "season": "Rabi"},
    "jowar": {"ph": (6.0, 8.0), "n": (40, 90), "p": (20, 50), "k": (20, 60), "temp": (22, 35), "hum": (40, 75), "rain": (400, 750), "season": "Kharif"},
    "bajra": {"ph": (6.5, 8.5), "n": (30, 80), "p": (15, 45), "k": (15, 50), "temp": (25, 38), "hum": (35, 70), "rain": (300, 650), "season": "Kharif"},
    "wheat": {"ph": (6.0, 7.5), "n": (60, 120), "p": (30, 60), "k": (30, 60), "temp": (12, 25), "hum": (40, 70), "rain": (400, 800), "season": "Rabi"},
    "soybean": {"ph": (6.0, 7.5), "n": (40, 90), "p": (30, 70), "k": (30, 70), "temp": (20, 32), "hum": (55, 85), "rain": (600, 1100), "season": "Kharif"},
    "tomato": {"ph": (6.0, 7.5), "n": (70, 140), "p": (40, 90), "k": (50, 120), "temp": (18, 30), "hum": (50, 80), "rain": (500, 900), "season": "Rabi"},
    "groundnut": {"ph": (6.0, 7.5), "n": (20, 60), "p": (30, 70), "k": (30, 80), "temp": (22, 33), "hum": (45, 75), "rain": (450, 900), "season": "Kharif"},
    "apple": {"ph": (5.6, 6.3), "n": (2, 35), "p": (122, 144), "k": (196, 205), "temp": (21, 24), "hum": (90, 95), "rain": (103, 122), "season": "Perennial"},
    "banana": {"ph": (5.6, 6.3), "n": (85, 117), "p": (72, 92), "k": (45, 55), "temp": (25, 29), "hum": (76, 84), "rain": (91, 118), "season": "Perennial"},
    "blackgram": {"ph": (6.6, 7.6), "n": (22, 57), "p": (58, 78), "k": (15, 24), "temp": (26, 34), "hum": (61, 69), "rain": (62, 74), "season": "Both"},
    "chickpea": {"ph": (6.3, 8.5), "n": (24, 57), "p": (57, 78), "k": (76, 85), "temp": (17, 21), "hum": (15, 19), "rain": (69, 91), "season": "Rabi"},
    "coconut": {"ph": (5.6, 6.4), "n": (3, 37), "p": (6, 29), "k": (26, 35), "temp": (25, 29), "hum": (91, 99), "rain": (141, 218), "season": "Perennial"},
    "coffee": {"ph": (6.1, 7.3), "n": (84, 117), "p": (18, 39), "k": (26, 35), "temp": (23, 28), "hum": (52, 67), "rain": (123, 193), "season": "Perennial"},
    "cotton": {"ph": (6.1, 7.8), "n": (102, 133), "p": (37, 57), "k": (15, 24), "temp": (22, 26), "hum": (76, 84), "rain": (65, 94), "season": "Kharif"},
    "grapes": {"ph": (5.6, 6.4), "n": (6, 39), "p": (122, 142), "k": (195, 204), "temp": (11, 39), "hum": (80, 84), "rain": (66, 74), "season": "Perennial"},
    "jute": {"ph": (6.1, 7.3), "n": (63, 91), "p": (38, 57), "k": (35, 44), "temp": (23, 27), "hum": (72, 88), "rain": (154, 194), "season": "Kharif"},
    "kidneybeans": {"ph": (5.6, 6.0), "n": (6, 35), "p": (58, 79), "k": (16, 24), "temp": (16, 24), "hum": (19, 25), "rain": (68, 140), "season": "Both"},
    "lentil": {"ph": (6.2, 7.7), "n": (3, 36), "p": (59, 78), "k": (15, 23), "temp": (20, 29), "hum": (61, 69), "rain": (37, 53), "season": "Rabi"},
    "maize": {"ph": (5.7, 6.8), "n": (62, 95), "p": (37, 59), "k": (16, 24), "temp": (19, 26), "hum": (58, 73), "rain": (65, 107), "season": "Both"},
    "mango": {"ph": (4.8, 6.8), "n": (3, 37), "p": (17, 37), "k": (26, 34), "temp": (28, 35), "hum": (46, 54), "rain": (90, 99), "season": "Perennial"},
    "mothbeans": {"ph": (4.2, 9.1), "n": (5, 36), "p": (37, 58), "k": (16, 24), "temp": (25, 31), "hum": (44, 62), "rain": (34, 71), "season": "Kharif"},
    "mungbean": {"ph": (6.4, 7.1), "n": (4, 35), "p": (37, 59), "k": (15, 24), "temp": (27, 30), "hum": (81, 89), "rain": (38, 58), "season": "Both"},
    "muskmelon": {"ph": (6.1, 6.7), "n": (83, 117), "p": (7, 26), "k": (46, 54), "temp": (27, 30), "hum": (90, 95), "rain": (21, 29), "season": "Zaid"},
    "orange": {"ph": (6.2, 7.8), "n": (5, 37), "p": (7, 28), "k": (6, 14), "temp": (12, 32), "hum": (90, 94), "rain": (102, 118), "season": "Perennial"},
    "papaya": {"ph": (6.6, 7.0), "n": (34, 68), "p": (48, 68), "k": (46, 54), "temp": (25, 42), "hum": (91, 94), "rain": (62, 235), "season": "Perennial"},
    "pigeonpeas": {"ph": (4.7, 7.1), "n": (5, 37), "p": (57, 77), "k": (17, 24), "temp": (20, 35), "hum": (35, 64), "rain": (100, 191), "season": "Kharif"},
    "pomegranate": {"ph": (5.8, 7.1), "n": (4, 38), "p": (8, 27), "k": (36, 44), "temp": (19, 25), "hum": (86, 94), "rain": (104, 111), "season": "Perennial"},
    "rice": {"ph": (5.4, 7.5), "n": (63, 95), "p": (36, 58), "k": (36, 44), "temp": (21, 27), "hum": (80, 84), "rain": (192, 284), "season": "Both"},
    "watermelon": {"ph": (6.1, 6.9), "n": (83, 118), "p": (7, 27), "k": (45, 55), "temp": (24, 27), "hum": (81, 89), "rain": (43, 58), "season": "Zaid"},
}

SEASON_IDS = {"Kharif": 0, "Rabi": 1, "Zaid": 2, "Perennial": 3}
SEASON_MATCH = {
    "Kharif": {"Kharif", "Both"},
    "Rabi": {"Rabi", "Both"},
    "Zaid": {"Zaid"},
    "Perennial": {"Perennial"},
}

SEASON_WINDOWS = {
    "Kharif": (6, 10),   # Jun–Oct
    "Rabi": (11, 3),     # Nov–Mar
    "Zaid": (3, 6),      # Mar–Jun
}

DISTRICT_CENTROIDS = {
    "Pune": (18.5204, 73.8567),
    "Ahmednagar": (19.0948, 74.7480),
    "Satara": (17.6805, 74.0183),
    "Solapur": (17.6599, 75.9064),
    "Nashik": (19.9975, 73.7898),
    "Sangli": (16.8524, 74.5815),
    "Kolhapur": (16.7050, 74.2433),
    "Latur": (18.4088, 76.5604),
}

MODEL_BLEND_RULE_WEIGHT = 0.30
MODEL_BLEND_ML_WEIGHT = 0.70
