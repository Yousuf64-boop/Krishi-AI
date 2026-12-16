"""Build the district dataset from fixed public snapshots. No downloads during inference."""
import argparse
import hashlib
import io
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
TABLE = HERE / "india_crops.csv"
REV = "50bcbc77cf0f0a47ab7c71d4398d33527c8d3fc6"
BASE = f"https://raw.githubusercontent.com/priyanshupriyank04/india-district-crop-dataset/{REV}/data/"
SOURCES = {
    "final/india_district_crop_dataset_1997_2015.csv": "50d73c41dd3694557f3c6f573dd7b76b0d29f8666a8659b6094bec84b73b8096",
    "processed/crop_long_1997_2015.csv": "ed73009d655201336e002475705a239b57e48fe2a09150cedad9a8ccb1cd2534",
}
KEY = ["district_key","crop_year","season"]
FEATURES = ["soil_ph_h2o_0_30cm","soil_total_n_g_kg_0_30cm","soil_soc_g_kg_0_30cm",
            "soil_cec_cmol_kg_0_30cm","soil_clay_pct_0_30cm","soil_sand_pct_0_30cm",
            "elevation_m","solar_mj_m2_day","wind_m_s","temp_mean_c","humidity_pct","rainfall_mm"]
SEASONS = ["Kharif","Rabi","Summer","Autumn","Winter","Whole Year"]
COLUMNS = ["district_key","state","district","crop_year","season",*FEATURES,"dominant_crop"]


@lru_cache(maxsize=1)
def centres():
    return json.loads((HERE / "centres.json").read_text())


def fetch(name, path):
    if path:
        raw = Path(path).read_bytes()
    else:
        res = requests.get(BASE + name, timeout=90)
        res.raise_for_status()
        raw = res.content
    if hashlib.sha256(raw).hexdigest() != SOURCES[name]:
        raise ValueError("Unexpected data checksum for " + name)
    return pd.read_csv(io.BytesIO(raw), low_memory=False)


def validate(df):
    if list(df.columns) != COLUMNS or df.isna().any().any():
        raise ValueError("Missing values or incorrect schema")
    if df.duplicated(KEY).any() or df.duplicated(FEATURES + ["season"]).any():
        raise ValueError("Repeated key or feature vector")
    if not df.season.isin(SEASONS).all() or not np.isfinite(df[FEATURES]).all().all():
        raise ValueError("Invalid predictors")
    if not (df.humidity_pct.between(0,100) & df.rainfall_mm.ge(0)
            & df.soil_ph_h2o_0_30cm.between(0,14)).all():
        raise ValueError("Bad environmental range")


def prepare(joined, crops):
    # Recompute the leaders from recorded area, excluding upstream's non-target categories.
    rows = crops.loc[~crops.is_excluded & crops.Area.gt(0)].rename(
        columns={"Season":"season", "Crop_Year":"crop_year"})
    winners = rows[rows.Area.eq(rows.groupby(KEY).Area.transform("max"))]
    single = winners.drop_duplicates(KEY, keep=False)
    clean = joined.merge(single[KEY+["Crop"]], on=KEY, how="inner", validate="one_to_one")
    if not clean.dominant_crop.eq(clean.Crop.replace({"Paddy": "Rice"})).all() or len(winners.groupby(KEY)) != len(joined):
        raise ValueError("Recorded area does not reproduce source labels")
    exclusions = {"tied_area":len(joined)-len(clean)}
    for reason, keep in [
        ("partial_2015", lambda d: d.crop_year.lt(2015)),
        ("borrowed_soil", lambda d: d.soil_filled_from_nearest.isna()),
        ("mixed_labels", lambda d: ~d.dominant_crop.isin(["Cond-spcs other","Jute & mesta"])),
    ]:
        mask = keep(clean)
        exclusions[reason] = int((~mask).sum())
        clean = clean[mask]
    clean = clean[COLUMNS].sort_values(KEY).reset_index(drop=True)
    clean[FEATURES] = clean[FEATURES].round(4)
    validate(clean)
    return clean, exclusions


def load():
    raw = TABLE.read_bytes()
    expected = json.loads((HERE/"manifest.json").read_text())["csv_sha256"]
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Unexpected district table checksum. Rebuild from the pinned sources.")
    frame = pd.read_csv(io.BytesIO(raw))
    validate(frame)
    return frame


def build():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--joined")
    parser.add_argument("--crops")
    args = parser.parse_args()
    names = list(SOURCES)
    joined = fetch(names[0], args.joined)
    crops = fetch(names[1], args.crops)
    df, removed = prepare(joined, crops)
    csv = df.to_csv(index=False, lineterminator="\n").encode()
    # Keep the approximate sampling points out of the model features.
    keys = set(df.district_key)
    centres = {r.district_key: [round(r.centroid_lat, 5), round(r.centroid_lon, 5)]
               for r in joined.drop_duplicates("district_key").itertuples() if r.district_key in keys}
    (HERE/"centres.json").write_text(json.dumps(centres, indent=1, sort_keys=True, allow_nan=False)+"\n")
    TABLE.write_bytes(csv)
    stats = dict(revision=REV, input_sha256=SOURCES, crop_records=len(crops), joined=len(joined),
                 exclusions=removed, rows=len(df), classes=int(df.dominant_crop.nunique()),
                 districts=int(df.district_key.nunique()), states=int(df.state.nunique()),
                 start=int(df.crop_year.min()), end=int(df.crop_year.max()),
                 seasons=SEASONS, features=FEATURES, csv_sha256=hashlib.sha256(csv).hexdigest())
    (HERE/"manifest.json").write_text(json.dumps(stats,indent=2)+"\n")
    print(stats)


if __name__ == "__main__":
    build()
