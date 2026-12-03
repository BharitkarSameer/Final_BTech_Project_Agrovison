# CropSense — technical explanation

College of Engineering Pune (COEP) project. Product name in the interface: **CropSense**.

This note is written so it can be presented to a scientist. It describes what the software actually does, at the level of datasets, equations, model hyperparameters, spatial resolution, and known limits. It does not upgrade a prototype number into a field-validated result.

The system is **decision support** for eight Maharashtra districts. It is not a laboratory soil test, not a weighbridge yield, and not a legal pesticide prescription.

---

## 1. What the system is

Four jobs, one website:

| Job | Question it answers | What produces the number or label |
|---|---|---|
| Crop ranking | Which of 13 crops fit this pin? | Random Forest (70%) blended with agronomic range scores (30%) |
| Yield | About how many kg/ha? | LightGBM, then blended with an NDVI baseline |
| Field notes | What should a farmer think about this season? | Google Gemini, language only. It does not compute the yield |
| Leaf scan | What does this leaf photo look like? | MobileNetV2, 18 classes. Care steps come from a written guide, not from the network |

Geography is gated. A pin outside the box is rejected with HTTP 400.

**Service box**

| Bound | Value |
|---|---|
| Latitude | 16.25° to 20.65° N |
| Longitude | 73.15° to 77.05° E |
| Districts | Pune, Nashik, Ahmednagar, Satara, Solapur, Sangli, Kolhapur, Latur |

The box is a rectangle around those districts, not the official district polygons. A pin inside the rectangle but outside a district boundary is still accepted. The nearest district centroid is then used for the NPK table.

**Crops in the yield and recommendation catalogue**

sugarcane, grapes, onion, jowar (sorghum), bajra (pearl millet), wheat, maize, soybean, chickpea, rice, tomato, groundnut, cotton.

**Leaf-scan crops are a different list.** The camera model knows only apple, maize, bell pepper, potato, and tomato. It does not diagnose the 13 field crops above.

**Languages.** English, Hindi, and Marathi. Language changes labels and explanatory sentences. It does not change model inputs, crop identifiers, season names sent to the API (`Kharif`, `Rabi`, `Zaid`), or numeric outputs.

---

## 2. How a request moves through the system

```mermaid
flowchart TD
  user[Phone or laptop browser]
  ui[React PWA]
  api[FastAPI on port 8000]

  user --> ui --> api

  api --> autofill[POST /autofill]
  api --> rec[POST /recommend]
  api --> yld[POST /yield or /yield/batch]
  api --> notes[POST /analyze]
  api --> leaf[POST /api/plant-health/analyze]

  autofill --> meteo[Open-Meteo]
  autofill --> grids[SoilGrids 0 to 5 cm]
  autofill --> npk[District NPK table]

  rec --> rf[Random Forest plus range scores]

  yld --> s2[Sentinel-2 L2A via Planetary Computer]
  yld --> meteo2[Open-Meteo season window]
  yld --> grids2[SoilGrids]
  yld --> lgbm[LightGBM regressor]

  notes --> gemini[Gemini text only]

  leaf --> cnn[MobileNetV2 224 by 224]
  leaf --> guide[Written disease guide]
```

One Python process serves both the website and the API. The leaf model is loaded inside that same process. It is not a second server.

---

## 3. Module A — location, climate, and soil

### 3.1 What the user supplies

Latitude and longitude, from the browser GPS or from a click on an OpenStreetMap / Leaflet map. Season is chosen in the interface. The user can overwrite N, P, K, pH, temperature, humidity, and rainfall before asking for a crop ranking. Those edits are what the crop model sees. The yield model does **not** use the edited N, P, K. It rebuilds its own feature vector on the server.

### 3.2 Climate — Open-Meteo

No API key.

| Call | Endpoint | Variables | Window |
|---|---|---|---|
| Current conditions | `api.open-meteo.com/v1/forecast` | temperature at 2 m, relative humidity at 2 m, precipitation | Instant |
| Crop-model climate | `archive-api.open-meteo.com/v1/archive` | daily mean, max, and min temperature at 2 m; daily mean relative humidity; daily precipitation sum | Last 365 days, ending 2 days before today |
| Yield-model climate | same archive | same daily variables | The selected season window, also ending no later than 2 days before today |

Rainfall for the **crop model** is the **sum** of daily precipitation over those 365 days, in millimetres. Temperature and humidity are **means** of the daily values. Missing days are dropped before the mean.

Rainfall for the **yield model** is the sum over the season window only, not the full year.

This is a gridded reanalysis interpolated to the coordinate (Open-Meteo archive, ERA5 family). It is not a rain gauge in the field. The farm and a farm 5 km away can receive the same grid cell.

### 3.3 Soil maps — SoilGrids v2.0

Point query:

`https://rest.isric.org/soilgrids/v2.0/properties/query`

| Setting | Value used |
|---|---|
| Depth | `0-5cm` only |
| Statistic | `mean` |
| Properties | `phh2o`, `soc`, `clay`, `sand`, `nitrogen`, `cec`, `bdod` |

SoilGrids 2.0 is a global 250 m digital soil map (ISRIC). The query returns the map cell that contains the pin. It is not a sample from 0–15 cm or 0–30 cm, and it is not a laboratory test of that field.

The code divides the returned integer by the layer `d_factor`. After that division the values are used as:

| Field | Meaning in this project |
|---|---|
| `ph_h2o` | pH in water |
| `organic_carbon` | soil organic carbon, g/kg after the SoilGrids scale factor |
| `clay_pct` | clay, treated as percent after the scale factor |
| `sand_pct` | sand, same treatment |
| `nitrogen_g_per_kg` | total nitrogen, g/kg |
| `cec_cmol_per_kg` | cation exchange capacity |
| `bulk_density_kg_per_m3` | bulk density |

Only pH, clay, and organic carbon enter the yield model. Nitrogen from SoilGrids is **not** the N in kg/ha used by the crop model.

### 3.4 N, P, K — district table, not the pin

File: `india_soil_data.csv`.

Columns: `state`, `district`, `year`, `season`, `N`, `P`, `K`, `ph`.

Units as used by the model: N, P, and K in kg/ha. The file covers many Indian districts. At runtime the code keeps rows where `state` is Maharashtra and `district` is one of the eight names.

Selection rule:

1. Find the district centroid closest to the pin (haversine distance is reported back to the user in kilometres).
2. Keep that district.
3. If a season was requested and that season exists, keep it.
4. Take the latest year in the remaining rows.
5. If one row matches the season, use it. Otherwise average N, P, and K for that year.

Example, not a live soil test: Pune Kharif 2014 in the file is N 54.8, P 29.3, K 200.3, pH 6.72. Later years exist in the same file and the latest year wins.

If the district is missing, the fallback is N 55, P 27, K 185, pH 6.8, labelled `source: fallback`.

The interface tells the user that this NPK is a district average. SoilGrids pH is preferred for the pH field when the map responds. The user can type a laboratory value over any of these.

**The crop model was not trained on this CSV.** The CSV is only the live lookup.

---

## 4. Module B — crop ranking

### 4.1 Question and output

Input vector, always in this order:

`N, P, K, temperature, humidity, ph, rainfall`

Output: the top 5 of the 13 crops. Each row has a blended score, a percentage capped at 99.0, the agronomic season tag, the Random Forest class probability, and the rule score.

### 4.2 Training data — read this before quoting the accuracy

The saved model was trained on **2,340 rows** (`data/crop_training.csv`), on 22 September 2026.

Two sources are mixed.

**Public table, five crops only.** The trainer tries to download the well-known crop-recommendation CSV (the Harvestify / Atharva Ingle table: N, P, K, temperature, humidity, pH, rainfall, label). It keeps only `rice`, `maize`, `chickpea`, `grapes`, and `cotton`. Those labels are renamed into this project’s crop ids. If both URLs fail, that part is skipped and training continues on synthetic rows only.

**Synthetic rows for every catalogue crop.** For each crop, values are drawn from a normal distribution centred on the agronomic envelope in `backend/config.py` (`CROP_PROFILES`). Crops that already came from the public table get 80 extra synthetic rows. The other crops get 180. Values are clipped to broad physical bounds (for example pH 4.5–8.8, rainfall 150–2,500 mm). Random seed 42.

So the reported accuracy is **not** the accuracy on Maharashtra farm trials. The test set is an 80/20 stratified split of this same mixture (`random_state=42`). Synthetic test rows were generated from the same envelopes as the training rows, so the model is partly being asked to recover the envelopes it was sampled from.

### 4.3 Algorithm

`sklearn.ensemble.RandomForestClassifier`

| Hyperparameter | Value |
|---|---|
| Trees | 250 |
| Max depth | 14 |
| Min samples per leaf | 2 |
| `random_state` | 42 |
| Split | stratified 80% train, 20% test |

**Hold-out accuracy stored with the model: 0.748** (74.8%). That number is the test-split accuracy above. It should be described as internal accuracy on a mixed public and synthetic table, not as field accuracy.

### 4.4 What happens at a live pin

1. Random Forest `predict_proba` gives a probability for each class.
2. A rule score is computed for every crop. Each of the seven features is scored against that crop’s envelope. Inside the envelope the feature scores 100. Outside, the score falls linearly with distance, in units of the envelope width, and is floored at 0. The seven feature scores are averaged and divided by 100, so the rule score is 0 to 1.
3. Blend, for every catalogue crop:

`score = 0.70 × forest probability + 0.30 × rule score`

4. Sort, keep 5. The percentage shown in the interface is `min(score × 100, 99)`.

Envelopes (pH, N, P, K, temperature °C, humidity %, rainfall mm, season tag):

| Crop | pH | N | P | K | Temp | Humidity | Rain | Season tag |
|---|---|---|---|---|---|---|---|---|
| sugarcane | 6.0–7.5 | 80–160 | 40–80 | 40–120 | 20–35 | 50–85 | 800–1500 | Annual |
| grapes | 6.0–7.5 | 40–90 | 30–70 | 50–150 | 15–35 | 40–70 | 500–900 | Annual |
| onion | 6.0–7.5 | 50–100 | 40–80 | 40–90 | 13–28 | 50–75 | 400–800 | Rabi |
| jowar | 6.0–8.0 | 40–90 | 20–50 | 20–60 | 22–35 | 40–75 | 400–750 | Kharif |
| bajra | 6.5–8.5 | 30–80 | 15–45 | 15–50 | 25–38 | 35–70 | 300–650 | Kharif |
| wheat | 6.0–7.5 | 60–120 | 30–60 | 30–60 | 12–25 | 40–70 | 400–800 | Rabi |
| maize | 5.5–7.5 | 60–120 | 35–70 | 30–80 | 18–32 | 50–80 | 500–1000 | Kharif |
| soybean | 6.0–7.5 | 40–90 | 30–70 | 30–70 | 20–32 | 55–85 | 600–1100 | Kharif |
| chickpea | 6.0–8.0 | 20–70 | 20–50 | 20–50 | 15–28 | 40–70 | 300–650 | Rabi |
| rice | 5.0–7.0 | 70–130 | 35–60 | 30–50 | 20–32 | 70–95 | 1000–2000 | Kharif |
| tomato | 6.0–7.5 | 70–140 | 40–90 | 50–120 | 18–30 | 50–80 | 500–900 | Rabi |
| groundnut | 6.0–7.5 | 20–60 | 30–70 | 30–80 | 22–33 | 45–75 | 450–900 | Kharif |
| cotton | 6.0–8.0 | 60–120 | 30–70 | 40–90 | 21–34 | 45–80 | 600–1200 | Kharif |

These ranges are project envelopes for western Maharashtra. They are not a copied ICAR package of practices table.

The season tag on a recommendation card is this envelope tag. It is not a prediction that the crop can only be grown in that season.

---

## 5. Module C — yield

### 5.1 What is predicted

Target: `yield_kg_ha`, kilograms per hectare.

Cotton in the training table is on the order of a few hundred kg/ha, because the base value used to build the table is **420 kg/ha in Kharif**. That is lint order of magnitude, not seed-cotton. Do not compare it with a seed-cotton figure of 1,500–2,000 kg/ha without saying so.

The number on screen is **not** the raw LightGBM output. See the blend in section 5.6.

### 5.2 Sentinel-2 — resolution, window, and indices

**Collection.** `sentinel-2-l2a` on Microsoft Planetary Computer STAC (`https://planetarycomputer.microsoft.com/api/stac/v1`). Level-2A is surface reflectance, already corrected for the atmosphere. No project API key. The Planetary Computer library signs the Cloud-Optimized GeoTIFF URLs.

**Native band resolution. The code does not resample.**

| Band | Name | Native resolution | Used for |
|---|---|---|---|
| B04 | Red | 10 m | NDVI, EVI |
| B08 | NIR | 10 m | NDVI, EVI, NDWI |
| B03 | Green | 10 m | EVI, NDWI |
| B8A | Narrow NIR | 20 m | only if B08 is missing |
| B11 | SWIR | 20 m | NDMI, which is computed per scene but is **not** a model feature |

NDVI is therefore a **10 m** calculation (Red and NIR), then averaged over the window below.

**Window around the pin.**

`BUFFER_DEG = 0.0015` degrees on every side.

| | Calculation | Length |
|---|---|---|
| North–south half-width | 0.0015 × 111,320 m | about 167 m |
| North–south full side | twice that | about **334 m** |
| East–west full side near 18.5° N | 0.003 × 111,320 × cos(18.5°) | about **317 m** |

The queried ground patch is about **0.11 km²**, on the order of **10–11 hectares**. It is not the whole farm unless the farm happens to be that size, and it is not a single 10 m pixel. Every valid 10 m pixel inside the patch is averaged.

A pixel is kept when the scaled reflectance is strictly between 0 and 1. Digital numbers are multiplied by the GeoTIFF scale, and if that scale is 0 or 1 the code forces **0.0001**, which is the usual Sentinel-2 reflectance scale.

**Cloud screening, two layers.**

1. **Scene level.** A scene is dropped when metadata `eo:cloud_cover` is 45% or higher.
2. **Pixel level (SCL).** Inside an accepted scene, the L2A Scene Classification band is read, warped to the 10 m Red/NIR grid with nearest-neighbour resampling, and only classes **4 (vegetation), 5 (bare), and 7 (unclassified)** are kept. Cloud shadow (3), cloud (8/9), cirrus (10), water (6), snow (11), and other non-clear labels are dropped. NDVI and EVI are the mean of the remaining clear 10 m pixels. A scene with fewer than **20** clear pixels is skipped. The API returns `valid_pixel_count`, `clear_fraction`, and a note that names this mask.

**How many images.** The STAC search asks for at most 20 scenes in the date window. They are sorted by cloud cover. At most **8** of the clearer scenes are read. If none of those produce a finite NDVI, the code does not fail. It substitutes the weather proxy in section 5.4 and sets `scene_count` to 0.

**Cache.** The key is latitude and longitude rounded to 4 decimal places (about 11 m) plus the start and end date. A repeat click on almost the same pin does not re-download the GeoTIFFs.

**Season windows.** The end date is never later than today minus 2 days, because the archive and the L2A catalogue lag.

| Season | Start | End, before the “today minus 2 days” clip |
|---|---|---|
| Kharif | 1 June | 31 October |
| Rabi | 1 November of the previous season year | 31 March |
| Zaid | 1 March | 15 June |

If today is before 1 June, Kharif uses the previous calendar year’s June–October. If today is in November or later, Rabi starts on 1 November of the current year.

**Indices, per scene, on the window means of the bands** (not the mean of a per-pixel index).

Let R, N, G, S be the mean reflectance of red, NIR, green, and SWIR.

```
NDVI = (N − R) / (N + R + 10⁻⁶)

EVI  = 2.5 × (N − R) / (N + 6R − 7.5G + 1)

NDWI = (G − N) / (G + N + 10⁻⁶)     McFeeters form

NDMI = (N − S) / (N + S + 10⁻⁶)     computed, not fed to the model
```

Standard EVI uses the blue band and a canopy background term written as `L = 1` in the denominator (`NIR + C1·Red − C2·Blue + L`). This code uses **green in place of blue** when green was read, and red if green is missing. Say that explicitly if asked. It is an EVI-like index, not the Huete EVI with blue.

**Across the scenes that were read**, the model receives:

| Feature | Definition |
|---|---|
| `ndvi_mean` | mean of the per-scene NDVI values |
| `ndvi_max` | maximum of those scene values |
| `ndvi_p90` | 90th percentile of those scene values |
| `evi_mean` | mean of per-scene EVI |
| `ndwi_mean` | mean of per-scene NDWI |
| `scene_count` | how many scenes survived |

`ndvi_p90` is a percentile **across scenes**, not across the 10 m pixels. With only a few scenes, the 90th percentile is close to the maximum.

The chart on the yield page is this short scene series. It is not a daily 10 m time series.

**On-screen NDVI words**, from the latest scene’s NDVI (or the mean if there is no latest date):

| NDVI | Sentence |
|---|---|
| below 0 | Water, snow, or cloud — not a crop surface |
| 0 to 0.1 | Bare soil or fallow |
| 0.1 to 0.3 | Sparse or emerging cover |
| 0.3 to 0.6 | Moderate cover |
| 0.6 to 0.8 | Good canopy |
| 0.8 and above | Dense canopy |

### 5.3 Features the regressor actually sees

In this order:

`crop_id, season_id, year, ndvi_mean, ndvi_max, ndvi_p90, evi_mean, ndwi_mean, scene_count, rainfall_mm, temperature_mean_c, avg_tmax_c, avg_tmin_c, humidity_mean_pct, ph, clay_pct, soc`

`crop_id` and `season_id` are integers from the training vocabulary, not one-hot columns.

| Crop | id | Season | id |
|---|---|---|---|
| bajra | 0 | Kharif | 0 |
| chickpea | 1 | Rabi | 1 |
| cotton | 2 | | |
| grapes | 3 | | |
| groundnut | 4 | | |
| jowar | 5 | | |
| maize | 6 | | |
| onion | 7 | | |
| rice | 8 | | |
| soybean | 9 | | |
| sugarcane | 10 | | |
| tomato | 11 | | |
| wheat | 12 | | |

**Zaid is not in the season vocabulary.** If a Zaid request arrives, `season_id` falls back to 0, which is Kharif. The climate and satellite window can still be the Zaid dates. The model then scores that window as if the season label were Kharif. Do not present Zaid yield as a separately trained season.

`year` at prediction time is the current calendar year. The training years stop at 2023, so a prediction in 2026 asks the tree model to extrapolate the year feature.

N, P, and K are **not** yield features. They are sent only to Gemini later, if the user asks for notes.

If a live value is missing, the scorer fills defaults: NDVI mean 0.4, NDVI max 0.5, NDVI p90 0.48, EVI 0.3, NDWI 0, rainfall 500 mm, mean temperature 26 °C, max 32 °C, min 20 °C, humidity 60%, pH 6.8, clay 30, organic carbon 8.

### 5.4 If Sentinel cannot be read

The proxy is a function of seasonal rain and maximum temperature, not of a satellite:

```
NDVI = clip( 0.18 + 0.00045 × rain_mm − 0.008 × max(tmax − 33, 0) , 0.08, 0.82 )
EVI  = clip( NDVI × 0.85 , 0.05, 0.70 )
NDWI = clip( 0.05 + 0.0002 × rain_mm − 0.01 × max(tmax − 30, 0) , −0.2, 0.4 )
```

`scene_count` is 0 and `source` is `proxy`. The note on the result says the NDVI was estimated from seasonal weather. The yield model still runs. A scientist should treat that yield as weather-driven, not canopy-driven.

### 5.5 How the training table was built

This is the most important caveat in the yield module.

File: `data/yield_training.csv`, **1,792 rows**. Companion label file: `data/apy_west_maharashtra.csv`. The label column is named like an Area-Production-Yield table, but the generator marks the source as `compiled_apy_like`.

It is **not** the official Directorate of Economics and Statistics APY series, and it is **not** a download from data.gov.in. The script did not pull historical Sentinel scenes for those years.

Construction (`ml/build_yield_dataset.py`):

1. For each year 2010–2023, each of the eight districts, each crop, and each season that the script allows for that crop, a yield is

`base × district factor × drought factor × Normal(1, 0.08)`

with a floor of 50 kg/ha. Seed 42.

2. District factors: Pune 1.05, Ahmednagar 0.95, Satara 1.00, Solapur 0.88, Nashik 1.08, Sangli 1.02, Kolhapur 1.12, Latur 0.90.

3. Drought years in the generator: 2012, 2015, 2018, 2023, factor uniform between 0.72 and 0.88. Wetter years: 2013, 2016, 2020, 2021, factor uniform between 1.05 and 1.18. Other years: factor 1.

4. Base yields (kg/ha) that everything else multiplies:

| Crop | Kharif | Rabi | Zaid |
|---|---:|---:|---:|
| sugarcane | 82000 | 80000 | 76000 |
| grapes | 16000 | 20000 | 15000 |
| onion | 14000 | 18000 | 12000 |
| jowar | 1250 | 1100 | 900 |
| bajra | 1150 | 800 | 700 |
| wheat | 900 | 1950 | 1100 |
| maize | 2600 | 2200 | 1800 |
| soybean | 1250 | 800 | 700 |
| chickpea | 600 | 980 | 700 |
| rice | 2300 | 1800 | 1400 |
| tomato | 18000 | 22000 | 16000 |
| groundnut | 1550 | 1200 | 1000 |
| cotton | 420 | 280 | 200 |

5. Not every crop–season pair is generated. Sugarcane, bajra, maize, soybean, rice, groundnut, and cotton are Kharif only in the table. Grapes, wheat, and chickpea are Rabi only. Onion, jowar, and tomato have Kharif and Rabi. **No Zaid rows are written**, even though Zaid bases exist in the dictionary.

6. Features attached to each row are mostly synthetic as well.
   - Coordinates are the **district centroid**, not a farm.
   - Climate is a seasonal climatology (district Kharif rain guesses, then 12% of that for Rabi and 6% for Zaid, times a uniform 0.7–1.3 noise) unless the trainer was started with `--live-weather`. Even then, live Open-Meteo is requested only for **2018 and later**.
   - NDVI is **not satellite**. It is the same weather proxy as section 5.4, then multiplied by a factor of the row’s yield relative to the base yield:

`ndvi_mean = clip( proxy × (0.75 + 0.25 × yield/base) , 0.08, 0.85 )`

   So in the training table, greener NDVI and higher yield are tied together by construction.
   - pH, clay, and organic carbon are random draws around 6.7, 28, and 8.5. They are not SoilGrids samples for those years.
   - `scene_count` is hardcoded to 4 when the year is 2017 or later, otherwise 0.

### 5.6 The regressor

Saved artefact: `backend/models/yield_lgbm.joblib` plus `yield_meta.json`. Trained 22 September 2026.

`lightgbm.LGBMRegressor`

| Hyperparameter | Value |
|---|---|
| Trees | 400 |
| Learning rate | 0.05 |
| Max depth | 6 |
| Row subsample | 0.85 |
| Column subsample | 0.85 |
| `random_state` | 42 |

**Hold-out.** Last year in the table, **2023**, is the test year. Earlier years train the model. This is a leave-one-year-out split, which is stricter than a random row split. It is still a split of the synthetic table.

Stored hold-out scores:

| Metric | Value |
|---|---|
| MAE | 1,400 kg/ha |
| RMSE | 2,967 kg/ha |
| R² | 0.970 |

The R² is high because the labels and the NDVI feature were generated from related formulas, and because crop identity alone explains most of the gap between a 400 kg/ha cotton row and an 80,000 kg/ha sugarcane row. **Do not present 0.97 as skill against measured harvests.** The honest statement is: on a synthetic district table, with a held-out synthetic year, the regressor fits tightly.

If LightGBM cannot be imported, the trainer falls back to `GradientBoostingRegressor` (250 trees, depth 4). The saved metadata says the artefact that is actually loaded is `LGBMRegressor`.

**Interval.** Training residuals (training years only, not 2023) have a global standard deviation of about 1,294 kg/ha, and a per-crop standard deviation. The 80% interval drawn on screen is

`raw prediction ± 1.28 × crop residual standard deviation`

using the normal-distribution factor for 80%. This is not a conformal interval and it was not calibrated on the 2023 hold-out. Sugarcane’s residual standard deviation is about 4,449 kg/ha, so its band is wide. Bajra’s is about 506 kg/ha.

**The number the user sees** is a second blend:

```
baseline = typical_yield(crop) × (0.55 + 0.9 × ndvi_mean)
shown    = 0.85 × raw_LightGBM + 0.15 × baseline
```

`typical_yield` is a single hand-set constant per crop (sugarcane 80,000; grapes 18,000; onion 16,000; jowar 1,200; bajra 1,100; wheat 1,800; maize 2,500; soybean 1,200; chickpea 900; rice 2,200; tomato 20,000; groundnut 1,500; cotton 400; anything else 2,000).

The interval is centred on the **raw** prediction, not on `shown`. The two can differ.

**Batch yield** (`POST /yield/batch`) downloads Sentinel, climate, and soil **once** for the pin and the requested season, then runs the regressor once per crop. Comparing five crops does not compare five different satellite windows.

---

## 6. Module D — Gemini field notes

Gemini is called only from `POST /analyze`.

It receives a JSON context: coordinates, district, crop, season, the yield that was already computed, the interval, the crop score, N, P, K, pH, temperature, humidity, rainfall, NDVI and the NDVI sentence, plus the seasonal climate and soil-map fields.

The system instruction tells it:

- it is advising farmers in the eight districts
- NPK may be a district average
- yield is a model estimate, not a measured harvest
- it must not invent weather, soil, pests, or recommendations that the context does not support
- pesticide language should stay at IPM and common legal products (urea, DAP, MOP are named as examples), not a spray prescription
- five headings: situation, fertiliser, water and climate, pests and disease, what to watch
- 400–700 words

A language line is appended for English, Hindi, or Marathi. The word “language” is not placed into the agronomic facts. Changing the explanation language does **not** rerun LightGBM.

Model name in configuration: `gemini-3.6-flash`, with fallbacks `gemini-2.5-flash` and `gemini-flash-latest`. The key lives in the project-root `.env` as `LLM_API_KEY`. Without the key, ranking, yield, and the leaf scan still run.

Gemini does not see the leaf photo and does not write the leaf-disease guide.

---

## 7. Module E — leaf health

### 7.1 What it can and cannot name

18 classes. The network never outputs a free-text disease. It outputs a softmax over this closed list:

| Class id in the file | Crop | Condition |
|---|---|---|
| Apple___Apple_scab | Apple | Apple scab |
| Apple___Black_rot | Apple | Black rot |
| Apple___Cedar_apple_rust | Apple | Cedar apple rust |
| Apple___healthy | Apple | Healthy |
| Corn_(maize)___Common_rust_ | Maize | Common rust |
| Corn_(maize)___Northern_Leaf_Blight | Maize | Northern leaf blight |
| Corn_(maize)___healthy | Maize | Healthy |
| Pepper,_bell___Bacterial_spot | Bell pepper | Bacterial spot |
| Pepper,_bell___healthy | Bell pepper | Healthy |
| Potato___Early_blight | Potato | Early blight |
| Potato___Late_blight | Potato | Late blight |
| Potato___healthy | Potato | Healthy |
| Tomato___Bacterial_spot | Tomato | Bacterial spot |
| Tomato___Early_blight | Tomato | Early blight |
| Tomato___Late_blight | Tomato | Late blight |
| Tomato___Septoria_leaf_spot | Tomato | Septoria leaf spot |
| Tomato___Tomato_Yellow_Leaf_Curl_Virus | Tomato | Tomato yellow leaf curl virus |
| Tomato___healthy | Tomato | Healthy |

Rice blast and rice brown spot exist in the written guide, but they are **not** among the 18 trained classes. The saved model cannot emit them.

If the user says “this is tomato” and the image is scored as apple, the API adds a mismatch warning. The class probabilities are not overwritten.

### 7.2 Image path

Accepted files: JPEG, PNG, WEBP, BMP, up to 15 MB.

At inference:

1. Decode, convert to RGB.
2. Resize to **224 × 224** with bilinear interpolation. Aspect ratio is not preserved. A phone photo is stretched to a square.
3. Normalise with the MobileNetV2 rule: `pixel / 127.5 − 1`, so the network sees values in **[−1, 1]**.
4. Batch shape `(1, 224, 224, 3)`.

There is no leaf segmentation, no background removal, and no colour calibration card.

### 7.3 Network

Artefact: `Crop health/plant-health-monitor/artifacts/model/plant_health_model.keras`

Version string: `v1.0.0-1795271856`. Trained 21 November 2026. Framework recorded on the artefact: TensorFlow 2.20 / Keras 3.12. The running machine may have a newer TensorFlow. The weight file is the same.

Architecture:

- Base: **MobileNetV2**, ImageNet weights, `include_top=False`, input 224 × 224 × 3.
- Global average pooling.
- Batch normalisation.
- Dense layer, 256 units, ReLU.
- Dropout 0.4.
- Dense 18, softmax.

Training is two-phase transfer learning.

| Phase | What is trained | Optimiser | Learning rate | Epochs on the saved run |
|---|---|---|---|---|
| 1 | Classification head only. Base is frozen | Adam | 1×10⁻³ | 4 |
| 2 | Base layers from index 100 upward. Earlier layers stay frozen | Adam | 1×10⁻⁴ | 4 |

Loss: categorical cross-entropy. Class weights are balanced, because some classes have about half as many training images as others. Early stopping watches validation loss (patience 3, best weights restored). The learning rate is halved when validation loss stalls (patience 2).

The training script’s default, if someone retrains, is 6 epochs plus 6 epochs. The **saved** `model_config.json` records 4 and 4. Quote the saved file when talking about the model that is running.

Augmentation on the training pipeline only: horizontal and vertical flips, rotation of ±15% of a full turn, zoom 0.1, contrast 0.1. Validation and test images are not augmented.

### 7.4 Dataset

Metadata file: `Crop health/plant-health-monitor/data/metadata/dataset_statistics.json`, processed 21 November 2026.

| Item | Count |
|---|---|
| Raw images scanned | 921 |
| Duplicates removed | 1 |
| Corrupted images removed | 0 |
| Images after cleaning | 920 |
| Train / validation / test | 641 / 132 / 147 |
| Intended split | 70% / 15% / 15%, stratified |

Sources the acquisition metadata names:

| Source | What it is | Images actually counted |
|---|---|---|
| PlantVillage | Laboratory and curated leaf photos. Hughes, Salathé, and Mohanty. License recorded as CC BY-SA 4.0 | 540 |
| PlantDoc | Field photos taken in ordinary conditions. IIT Kharagpur | 381 |
| ICAR rice and maize set on AI-Kosh | Indian field images. Download needs government sign-in | **0**. It was not in the training run |

920 images for 18 classes is a small set. Several classes have only 21 training images (black rot, healthy maize, healthy potato, tomato early blight, healthy tomato). The largest training classes have 42.

### 7.5 Test numbers, and how to say them

Evaluated 21 November 2026 on the **147** held-out images.

| Metric | Value |
|---|---|
| Accuracy | 0.680 |
| Macro precision | 0.709 |
| Macro recall | 0.707 |
| Macro F1 | 0.686 |
| Weighted F1 | 0.673 |

Split by where the test photo came from:

| Subset | Images | Accuracy |
|---|---:|---:|
| Curated PlantVillage | 92 | 0.859 |
| Real-world PlantDoc | 55 | 0.382 |

The network is much weaker on field photos than on curated leaves. That is the number to lead with if the audience asks whether a farmer’s phone photo will match the demo.

**Confidence gate.** If the top softmax probability is below **0.60**, the result is labelled **Uncertain** and the disease name is replaced with “uncertain condition”. The top class is still computed. It is just not offered as a diagnosis.

On the 147-image test, at 0.60:

| | Count |
|---|---|
| Accepted | 108 |
| Rejected as uncertain | 39 |
| Accuracy among the accepted | 0.806 |

Raising the gate to 0.80 accepts 88 images at 0.875 accuracy and rejects 59. The running system uses **0.60**, which is also the threshold the evaluation file recommends.

The interface also shows the top **3** softmax classes with their percentages. Those percentages are the network’s own probabilities. They are not calibrated probabilities from a temperature scale or a Platt fit.

### 7.6 The care steps are not a model

Symptoms, cause, prevention, and management are looked up in a Python dictionary keyed by the English crop name and the English disease name. The text was written in the style of extension advice (cultural control, biologicals, and a line that says to ask a KVK before using a registered product). It is not generated by Gemini and it is not predicted by MobileNetV2.

Hindi and Marathi are a second copy of those same sentences in the website. If a sentence has no translation, the English line is shown. Latin binomials are left in Latin.

Changing the language does not run the photograph through the network again.

Scans are stored in a local SQLite file with the English disease key, the confidence, and the image under `/uploads`.

---

## 8. End-to-end flows

### 8.1 Crop ranking

```mermaid
flowchart TD
  pin[Lat lon and optional season]
  gate{Inside 16.25 to 20.65 N and 73.15 to 77.05 E?}
  pin --> gate
  gate -->|no| stop[HTTP 400]
  gate -->|yes| climate[Open-Meteo last 365 days]
  gate -->|yes| soil[SoilGrids 0 to 5 cm]
  gate -->|yes| table[Nearest district NPK row latest year]
  climate --> form[Seven numbers N P K temp humidity pH rain]
  soil --> form
  table --> form
  form --> edit[User may edit any field]
  edit --> forest[Random Forest probabilities]
  edit --> rules[Envelope score 0 to 1]
  forest --> blend["0.70 forest + 0.30 rules"]
  rules --> blend
  blend --> top5[Top 5 crops]
```

### 8.2 Yield

```mermaid
flowchart TD
  req[Lat lon crop season]
  dates[Season start and end clipped to today minus 2 days]
  req --> dates
  stac[STAC search sentinel-2-l2a cloud cover under 45 percent]
  dates --> stac
  stac --> read[Up to 8 scenes mean of 10 m pixels in a 334 m by 317 m window]
  read --> ok{At least one finite NDVI?}
  ok -->|no| proxy[Weather formula for NDVI EVI NDWI]
  ok -->|yes| agg[Scene mean max and p90]
  dates --> wx[Open-Meteo sums and means on that window]
  req --> sg[SoilGrids pH clay organic carbon]
  proxy --> vec[17 feature vector]
  agg --> vec
  wx --> vec
  sg --> vec
  vec --> tree[LightGBM raw kg per ha]
  tree --> mix["shown = 0.85 raw + 0.15 NDVI baseline"]
  tree --> band["80 percent band = raw ± 1.28 s"]
```

### 8.3 Leaf

```mermaid
flowchart TD
  photo[JPEG PNG or WEBP up to 15 MB]
  prep[RGB bilinear 224 by 224 then pixel over 127.5 minus 1]
  photo --> prep
  net[MobileNetV2 softmax over 18 classes]
  prep --> net
  gate{Top probability at least 0.60?}
  net --> gate
  gate -->|no| unsure[Status Uncertain]
  gate -->|yes| name[Crop and disease from the class string]
  name --> book[Lookup symptoms cause prevention management]
  book --> lang[Show Hindi or Marathi copy if that language is selected]
```

---

## 9. What is an AI model, and what is not

| Piece | Kind | Trained on | Live input |
|---|---|---|---|
| Crop ranker | Random Forest, 250 trees, plus a formula | 2,340 mixed public and synthetic rows | 7 agronomic numbers |
| Yield | LightGBM, 400 trees, depth 6, plus a 15% NDVI baseline | 1,792 synthetic district rows, years 2010–2023 | Sentinel window, season weather, SoilGrids, crop id, year |
| Leaf | MobileNetV2 transfer learning from ImageNet | 641 train images, PlantVillage and PlantDoc | One 224×224 RGB photo |
| Gemini | Hosted large language model | Not trained in this project | The numbers already computed |
| Disease paragraphs | Dictionary | Not a model | English disease key |
| NPK | CSV lookup | Not a model | Nearest district |
| NDVI | Equation on satellite reflectance | Not a model | 10 m Red and NIR |

There is no fine-tuned agricultural LLM. There is no object detector around the leaf. There is no segmentation of the field. There is no weather forecast model of our own. There is no soil spectral model of our own.

---

## 10. Interfaces

The browser is a React 18 + TypeScript + Vite progressive web app. Maps are Leaflet and OpenStreetMap. Charts are CSS bars of the real series returned by the API, not decorative numbers.

| Method | Path | Role |
|---|---|---|
| GET | `/health` | Process is up. Also reports whether a Gemini key is set. This path is the API. The leaf page in the website is a client-side route with the same spelling, served only after the app shell has loaded |
| GET | `/crops` | The 13 crops, the box, the district list |
| POST | `/autofill` | Climate, SoilGrids, district NPK, and a source label for each |
| POST | `/recommend` | Top 5 crops |
| POST | `/yield` | One crop, kg/ha |
| POST | `/yield/batch` | Several crops, one satellite pull |
| POST | `/analyze` | Gemini text |
| POST | `/api/plant-health/analyze` | Leaf photo. Form fields: file, optional crop hint, optional user id |
| GET | `/api/plant-health/history` | Earlier scans on this machine |

Out-of-box coordinates return HTTP 400.

---

## 11. Limits to say out loud

1. **Yield labels are synthetic.** They follow published-order district yields and a drought script. They are not the official APY micro-data. The R² of 0.97 is on that synthetic hold-out year.

2. **Training NDVI is not Sentinel.** It is a formula of rain, heat, and the synthetic yield. At prediction time, NDVI **is** live Sentinel-2 when the catalogue responds. The model is therefore applied slightly off the distribution it was fit on. When the catalogue fails, prediction NDVI becomes the same formula, and the mismatch disappears for a bad reason.

3. **The satellite footprint is about 10 hectares at 10 m**, averaged after an SCL pixel mask removes cloud, shadow, and cirrus. It is still not a pure pixel on the crop, and it is not a farm boundary.

4. **SoilGrids is 0–5 cm at 250 m.** District NPK is a table, latest year, nearest of eight centroids. Neither is a 0–15 cm laboratory test unless the user types one.

5. **Open-Meteo is reanalysis at the point**, not an on-farm gauge.

6. **Crop-model accuracy of 74.8%** is an internal split of public plus envelope-sampled rows.

7. **Leaf accuracy is 68% overall and 38% on PlantDoc field photos.** Below 60% softmax the system refuses to name a disease. Only five crops and ten diseases are in the network. A grape leaf, an onion leaf, or a wheat leaf will still be forced toward one of the 18 classes, or marked uncertain.

8. **Zaid has no trained season id.** The model treats that id as Kharif.

9. **The 80% yield band** uses training-residual standard deviations and is drawn around the raw prediction, while the headline number is a blend with a hand-set baseline.

10. **Gemini can still phrase a cautious note badly.** The yield figure does not depend on it. The leaf guide does not depend on it.

11. **The service rectangle is not a district polygon.**

12. **ICAR rice and maize images were not in the trained leaf model**, even though the acquisition notes name that dataset.

---

## 12. What would make the scientific claim stronger

These are not implemented. They are the honest next measurements.

- Replace `apy_west_maharashtra.csv` with official district–season–crop yield, and retrain. Until that happens, quote the yield as indicative.
- Attach real Sentinel-2 season statistics to those historical district years, at a stated grid, and stop training on the weather proxy.
- Score yield on farms that were weighed, not on another synthetic year.
- ~~Add a pixel cloud mask (SCL) and report the number of 10 m pixels that survived.~~ Done in the live Sentinel reader.
- For the leaf model, collect a local test set of phone photos from Maharashtra fields, and publish per-class recall on that set. The PlantDoc accuracy of 0.38 is the current evidence that this matters.
- Train Zaid as its own season, or refuse Zaid in the yield API.

---

## 13. One-sentence version for the start of a talk

CropSense ranks 13 western Maharashtra crops from district nutrients and a year of weather, estimates kilograms per hectare with a gradient-boosted model driven by a 10 m Sentinel-2 average over roughly 10 hectares, explains those numbers with Gemini, and separately classifies a 224-pixel leaf photo into 18 PlantVillage-style classes with MobileNetV2, refusing the diagnosis when the top probability is under 60%.
