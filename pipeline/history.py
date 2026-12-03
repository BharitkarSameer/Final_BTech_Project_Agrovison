"""Clean district yield history: one row per district, crop, season and harvest year (kg/ha)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from pipeline.fetch_official import RAW
from pipeline.scope import CROPS, DISTRICTS

BALE_KG = 170  # DES reports cotton production in bales of 170 kg lint; UPAg reports kg/ha directly
MIN_AREA = 100  # hectares; below this a district average rests on very few fields


def load() -> pd.DataFrame:
    des = pd.read_csv(RAW / "apy_des_maharashtra.csv")
    upag = pd.read_csv(RAW / "apy_upag_maharashtra.csv")
    des_id = {c["des"]: k for k, c in CROPS.items() if c["des"]}
    upag_id = {c["upag"]: k for k, c in CROPS.items() if c["upag"]}

    a = des.assign(crop=des.crop_name.map(des_id), kg=des["yield"] * 1000, src="DES")
    a.loc[a.crop == "cotton", "kg"] *= BALE_KG / 1000
    b = upag.assign(crop=upag.crop_name.map(upag_id), kg=upag["yield"], src="UPAg")
    a["y"] = a.year.str[:4].astype(int)
    b["y"] = b.year.str[:4].astype(int)
    # Both tables carry the same DES numbers where they overlap. UPAg runs later, so it wins from 2013-14.
    df = pd.concat([a[a.y < 2013], b], ignore_index=True)
    df = df[df.crop.notna() & df.district_name.isin(DISTRICTS)]
    df.loc[df.crop == "sugarcane", "season"] = "Annual"
    df.loc[(df.crop == "cotton") & (df.season == "Whole Year"), "season"] = "Kharif"
    df = df[df.season.isin(["Kharif", "Rabi", "Summer", "Annual"])]
    df = df.rename(columns={"district_name": "district", "y": "year", "year": "label"})
    df = df[["district", "crop", "season", "year", "area", "kg", "src"]]
    df = df.groupby(["district", "crop", "season", "year"], as_index=False).agg(area=("area", "max"), kg=("kg", "max"), src=("src", "first"))

    ok = (df.area >= MIN_AREA) & (df.kg > 0)
    df = df[ok].copy()
    # Leave out only values more than 4x ABOVE the crop-season's state median: no district average gets there.
    # Very low values stay in. They cluster in drought years (2015-16 most of all), so they are crop failures,
    # and dropping them would make every average too hopeful.
    med = df.groupby(["crop", "season"]).kg.transform("median")
    df["outlier"] = df.kg > 4 * med
    # The same figure two years running, to the kilogram, is carried forward rather than measured (common in summer
    # crops: bajra is 910 kg/ha in district after district). It may be averaged but must not count as a test success.
    df = df.sort_values(["district", "crop", "season", "year"])
    step = df.groupby(["district", "crop", "season"]).kg.diff().abs()
    df["copied"] = step <= 1
    return df.reset_index(drop=True)


if __name__ == "__main__":
    d = load()
    print(len(d), d.year.min(), d.year.max(), d.district.nunique(), d.crop.nunique(), "outliers", int(d.outlier.sum()))
    print(d.groupby("crop").agg(rows=("kg", "size"), dist=("district", "nunique"), med=("kg", "median"), out=("outlier", "sum")))
