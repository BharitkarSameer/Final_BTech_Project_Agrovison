# Legacy prototype, not used by the product

Nothing in this folder is loaded by the website. It is the first prototype, kept for reference.

It was retired because:

- the crop recommender was trained on a Kaggle table whose rainfall scale does not match Maharashtra's yearly rainfall;
- the yield model was trained on yields produced by a formula, not on harvests;
- the Sentinel-2 reader did not remove the reflectance offset used since January 2022, so NDVI was read too low.

`data/new_data/` holds the partly filled government-yield file. Its `government_yield_kg_ha` column is replaced by the
full official series in `data/official/`.

`backend_app.py` and `backend_config.py` are the prototype versions, including edits that were never committed. The prototype will not run from here without moving files back;
use commit `f94370a` for the last committed version.
