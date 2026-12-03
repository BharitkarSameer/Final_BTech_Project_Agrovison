# Data pipeline

```
python -m pip install -r pipeline/requirements.txt
python -m pipeline.fetch_official     # ministry tables
python -m pipeline.fetch_context      # boundaries, climate, FAO crop needs, census, soil health
python -m pipeline.fetch_ndvi         # MODIS, about 5 minutes
python -m pipeline.satellite_test     # does satellite data improve yield estimates?
python -m pipeline.build_product      # backtest, ranges, product file
python -m pipeline.check_ranking      # ranking checks, added to the product file
python -m pytest tests -q
```

Districts and crops are defined once, in `scope.py`. Sources, dates, row counts and checksums are in `data/official/manifest.json`.
