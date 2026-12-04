# KrishiDrishti MVP: two-day roadmap

**Goal.** A farmer or extension officer picks a Maharashtra district and gets crops that are proven there, with a realistic yield range, and can see where every number comes from.

**Rule for every decision.** A smaller feature that works and can be traced to its source beats a bigger one that cannot.

## Scope fixed at the start

| Item | Target | Decision |
|---|---|---|
| Districts | at least 20 | **34**: every district except Mumbai City and Mumbai Suburban, which have almost no farming |
| Crops | around 30 | **30**: 20 field crops with official district yield history, 10 horticulture crops with official district area and state yield |
| Yield data | official, traceable | Ministry of Agriculture (DES) district tables, 1997-98 to 2024-25 |
| Satellite | only if reliable and feasible | Tested against official yields first; kept only for the job it can do |
| Kaggle | none | Old Kaggle and synthetic tables are out of the product, kept in `legacy/` for reference |

## Must have, in build order

| # | Deliverable | Done when | Status |
|---|---|---|---|
| M1 | Official data pipeline | Scripts re-download each table; a manifest records source, date, row count and checksum | Done |
| M2 | Yield estimate with a range | Method chosen by testing on years it has not seen; error and range coverage published | Done: typical error 26.5%; the range held 73.6% of harvests against a target of 80% |
| M3 | Crop recommendation | Ranks only crops with official evidence in that district; each score is broken into its reasons | Done |
| M4 | District flow on the website | District, season and water source in; ranked crops with yield range and history out | Done |
| M5 | Data and limits page | Sources, coverage, measured error and known gaps visible inside the product | Done |
| M6 | English, Hindi, Marathi | Whole new flow works in all three | Done; wording still needs a check by native speakers |
| M7 | Automated checks | API and data tests pass; flow checked in a browser at phone and laptop width | Done: 163 tests, including the features added later |
| M8 | Project report (Word) | Test results and coverage in it come from the file the website uses | Done |

## Stretch, only after every must-have passes

| # | Feature | Outcome |
|---|---|---|
| S1 | Satellite season signal per district | Built. It shows how green the last monsoon was. It does not change the yield figures |
| S2 | Detect my district from GPS | Built. The position stays on the phone. Needs HTTPS or the laptop itself |
| S3 | Gemini notes using only the official numbers | Built. Needs a key; hidden without one |

## Second step: My farm

Added after the MVP was judged correct but too general. The district pages stay as they were. My farm adds what one farmer needs.

| # | Feature | Outcome |
|---|---|---|
| F1 | My harvest | Built. The farmer's past harvests and acres move the district range. The method is our judgement and is not tested |
| F2 | My income | Built. Support price or own price, minus the farmer's costs |
| F3 | My soil | Built. Soil Health Card values adjust a published dose, shown in bags |
| F4 | My weather | Built. Seven-day forecast, alerts, and rain against the last ten years |
| F5 | My plan in plain words | Built. Gemini rewrites the page's figures. Numbers we did not supply are rejected |
| F6 | My field from space | Built. Greenness against nearby farmland. It is not a yield prediction |
| F7 | Honest leaf scan | Built. Sick, healthy or not sure, with possible causes instead of one name |

## Third step: from a plan to a helper

| # | Feature | Outcome |
|---|---|---|
| H1 | Field by latitude and longitude | Built. Type or paste a point, then mark a square of the farm's size |
| H2 | Mandi price beside the government price | Built. The farmer enters the price. The site links to the official page and does not copy it |
| H3 | Compare two or three crops | Built. Same calculation as the plan, which does not change unless asked |
| H4 | Leaf scan for cotton and sugarcane | Built. Right condition on 95% of 496 sugarcane and 88% of 450 cotton test photos. Still a trial in real fields |
| H5 | Patches that are weak every year | Built. 64% of marked patches were weak again later, against 24% of all patches |
| H6 | Pale leaves | Built. 67% of marked patches were pale again, against 10% of all patches. It is not a nitrogen test |
| H7 | Soil moisture, and a warning when the marked land is not farmland | Built. Soil moisture is for the area and comes from a weather model |
| H8 | Schemes and state farm news | Built. Nine schemes, to be checked again before each season |
| H9 | Voice and text helper in three languages | Built. Not yet tried with real farmers' voices. The microphone needs HTTPS on a phone |
| H10 | New design | Built for phone and laptop |
| H11 | Full project report | Done, with screenshots, sources, methods and test results |

## Deliberately deferred

- A tested farm-level yield model. It needs field boundaries, sowing dates and crop-cut measurements.
- Deep learning on satellite images.
- Ranking every crop by profit. It needs a maintained market price feed. Government cost data stops at 2021-22. Farmers can compare two or three crops with their own prices and costs.
- Soybean in the leaf scan. The photos are ready, but the model is not trained.
- Accounts, notifications and full offline use. Crop lists already opened can be seen again offline.

## Schedule

### Day 1: data and method
| Block | Work | Milestone |
|---|---|---|
| Morning | Find and fetch official tables; cross-check the two yield tables; fix district and crop lists | **Gate 1:** at least 20 districts and 25 crops have official data. **Passed:** 34 and 30 |
| Midday | Clean yield history; backtest candidate estimators | **Gate 2:** pick the method with the lowest error on unseen years. **Passed:** the seven-year average, 26.5% against 27.0% for machine learning |
| Afternoon | Satellite test against official yields; build the product data file | **Gate 3:** keep satellite only if it helps. **Result:** no reliable gain, so it is a separate season signal |
| Evening | Recommendation and yield API; start the report | API answers for all districts and seasons |

### Day 2: product and report
| Block | Work | Milestone |
|---|---|---|
| Morning | District flow, crop detail, data and limits page | End-to-end demo works in English |
| Midday | Hindi and Marathi; phone layout; GPS | Feature freeze |
| Afternoon | Tests, browser checks, fixes | All must-haves pass |
| Evening | Finish report, rehearse demo, back up | Hand over |

**If time runs short,** cut in this order: S3, S2, S1. Never cut M5 or M7.

## Risks

| Risk | Response |
|---|---|
| Government site is down during the demo | All data is stored in the repository; recommendations need no internet |
| A district average is read as a farm forecast | The interface shows a range, names it a district figure and shows the measured error |
| Official tables contain entry errors | Values more than four times the state median are left out (29). Very low values are kept, because they are drought failures. Values repeated from the year before are marked and shown only as a rough guide |
| Reviewers ask why there is no deep model | The backtest compares simple and machine-learning methods on the same unseen years |
