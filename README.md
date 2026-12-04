# KrishiDrishti (कृषि दृष्टि)

KrishiDrishti: A Satellite-Enabled, Multilingual AI Platform for Precision Crop Planning, Yield Forecasting, and Plant Health Management.

A website for farmers in Maharashtra, covering 34 districts and 30 crops in English, Hindi and Marathi.

- **My district** shows which crops do well in a district, their usual yield and how steady they are, from official harvest records up to 2024-25.
- **My farm** makes a plan for one field: likely harvest and income, fertiliser in bags, season dates, weather alerts, soil moisture for the area, and a satellite check that can also find patches that are weak every year. It can also plan two crops on the same field, in mixed rows or on separate parts.
- **Leaf scan** (trial) tells whether a leaf looks sick or healthy.
- **Schemes and news** lists nine government schemes with their sources, and the latest farm news from the state government.
- **Ask** is a helper that answers by voice or text in all three languages, using this site's records.

More to read:

- [Project report](docs/KrishiDrishti_Project_Report.docx): sources, method, test results, limits and next steps
- [Two-day roadmap](docs/ROADMAP.md): priorities, milestones and what was finished
- [Data pipeline](pipeline/README.md): how the data file is rebuilt

## Run it

You need Python 3.11 or newer and Node.js 18 or newer. From the project folder:

```powershell
python -m pip install -r backend/requirements.txt
```
```powershell
npm --prefix frontend install
```
```powershell
npm --prefix frontend run build
```
```powershell
python run_server.py
```

Open http://127.0.0.1:8000. The first three commands are needed once, and the build again after any change in `frontend/`.

If port 8000 is in use, stop the other server or choose another port:

```powershell
$env:PORT = 8010; python run_server.py
```

TensorFlow is only used by the leaf scan. Without it, the rest of the site still works.

**On a phone:** join the same Wi-Fi and open the phone address that `run_server.py` prints. If it does not load, allow Python through Windows Firewall on private networks, or use a phone hotspot. Browsers allow "Use my location" only over HTTPS or on the laptop itself, so on the phone pick the district from the list or the map. The same rule applies to the microphone: over plain Wi-Fi, type the question instead.

## Optional: AI plan and growing notes

Copy `.env.example` to `.env`, add a key from [Google AI Studio](https://aistudio.google.com/apikey) as `LLM_API_KEY`, and restart. Without a key the AI plan, news summaries and the helper are off and everything else works. The free key has a small daily limit for each model. When one runs out, the server tries the next. Never commit `.env`.

## What to know before relying on it

- My farm moves the district figure using the harvests a farmer enters. That step is our own method and is not tested, because no public farm records exist.
- Income uses government support prices unless the farmer enters a price. Markets may pay less.
- A published fertiliser dose for the right region exists for only some crops. The page says when a dose is missing or comes from another region.
- In tests on 7,989 past harvests the typical error was 26.5%. In the 2015-16 drought only 37% of harvests fell inside the range shown.
- The ten fruit, vegetable and spice crops use a Maharashtra average, because no recent district yield is published.
- "Weak every year" was checked at 11 places (`data/product/field_check.json`, made by `pipeline/check_field.py`): 64% of marked patches were weak again later, against 24% of all patches. It gives no cause. Soil moisture comes from a weather model for an area about 10 km wide.
- "About this land" was checked in `pipeline/check_land.py` (`data/product/land_check.json`). In 6 of 11 places the drought of 2018 is the least green winter, but year by year the match with the district's winter crop area is only moderate (0.39). Greenness is seen, the crop is not. Slope was within about 0.4 percentage points of a second height map. Monsoon rain matched NASA's district record at 0.78, with a typical difference of 19%. The world soil map was no better than one guess for every place and is not used.
- "Two crops together" has no district record behind it. Each crop is worked out from its own record. In mixed rows it counts by its share of the rows, and only pairs advised by an official body are offered (`data/official/pairs.json`). "Bad years" are the 3 worst of the last 10 in the district's record, at today's price. The line on the map is a suggestion.
- "Costs and target" and "If things do not go to plan" use old figures and say so. Item costs come from the national cost survey of 2021-22 and cover 14 crops, with at least 20 farms each. Bad seasons are the 5 most extreme of each kind in the NASA record of the district, compared with the years around them (`python -m pipeline.build_money` makes `data/product/money.json`). The steps are from one ICAR contingency plan per region, written around 2011 (`data/official/contingency.json`). No official list of machine prices was found, so the farmer types them. The 20% price fall is an example, not a forecast. The page asks `POST /api/farm/money`.
- "My farm report" is a PDF in English or Marathi, made by `POST /api/farm/report` in memory and not kept. It uses the same figures and texts as the page (`backend/services/report.py`, its own sentences are in `report_text.json`). Two crops together is not in it. It needs PyMuPDF, which has the AGPL licence: free for this project with its code open, but a closed product would need a paid licence. The font is Mukta (`data/fonts/`, SIL Open Font License). Two samples are in `docs/Sample_Farm_Report_*.pdf`.
- The scheme list (`data/product/schemes.json`) was checked by hand on 4 December 2026 and must be checked again when rules change.
- Weather, news, the helper, map pictures, the satellite check and the AI plan use outside services and need the internet. Everything else runs on this server alone.
- The leaf scan is a trial. For cotton and sugarcane it named the right condition in 88% of 450 and 95% of 496 photos it had not seen. Those photos come from the same sets it learned from, and the cotton ones from Bangladesh, so a new field can give worse results. For tomato, potato, maize, apple and bell pepper it tells sick from healthy well on 55 field photos, but names the right disease only about half the time.

**Privacy.** My farm answers are saved only in the browser. The server uses them to work out the plan and does not store them. Field corners are used to read the satellite image and are not stored. Map pictures come from Esri. The AI plan sends the farm figures, without name or position, to Google Gemini. The helper sends the question, the recent conversation and the saved farm figures, and the sound if the phone cannot write speech down itself. None of it is stored on this server. A browser's own speech feature may send sound to its maker. Leaf photos are stored on the server until removed, and there is no login.

**Before public hosting,** serve it over HTTPS, add a login for leaf photos, and check the terms of the Esri map pictures and Open-Meteo, which is free for non-commercial use.

## Folders

| Folder | Contents |
|---|---|
| `backend/` | FastAPI server |
| `frontend/` | React website |
| `data/official/` | Source tables and `manifest.json` (origin, date, checksum) |
| `data/official/farm_guide.json` | Support prices, fertiliser doses and dates for My farm, each with its source |
| `data/product/` | The data file behind the district pages |
| `pipeline/` | Scripts that download, test and build the data |
| `tests/` | Automated checks |
| `docs/` | Report, roadmap and the scripts that build the report |
| `Crop health/` | Leaf scan model |
| `legacy/` | First version, kept for reference and not loaded |

## Check it and rebuild the report

```powershell
python -m pip install -r pipeline/requirements.txt
```
```powershell
python -m pytest tests -q
```
```powershell
python -m pipeline.check_leaf
```
```powershell
python docs/make_report.py
```

## Train the cotton and sugarcane leaf model again

The photos and the training tools are not in the repository. The photo download is about 6.5 GB and keeps under 1 GB. Training needs an NVIDIA graphics card and its own environment (`.venv`) with the CUDA build of `torch` and `torchvision`, plus `onnx`. Run `python -m pipeline.leaf_photos` first, then `leaf_split`, `leaf_train --save` and `leaf_test`. Each script explains itself at the top. The published model was trained for 10 rounds and then 4 more with photos of other plants.

The report takes its test results and coverage from the product file. `docs/report_charts.py` draws its charts. Its screenshots are in `docs/report_figures/` and are replaced by hand. With Microsoft Word installed, the page numbers in the contents are filled in. Add `--out name.docx` to write to another file, `--pdf name.pdf` for a PDF, and run it once with `--fit` first when text or pictures have changed, so that no open spaces are left.
