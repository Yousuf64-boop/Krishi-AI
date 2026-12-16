"""Temporal experiment on Indian district statistics. Never append these rows to NPK data."""
from pathlib import Path
import hashlib
import io
import json
import sys
import requests
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder
from threadpoolctl import threadpool_limits

SOURCE = "https://www.data.gov.in/resource/district-wise-season-wise-crop-production-statistics-1997"
MIRROR = ("https://raw.githubusercontent.com/madanreddy123/r-studio-research-thesis/master/"
          "District-wise%2C%20season-wise%20crop%20production%20statistics%20from%201997.csv")
SHA = "5b2637058ca4aff2ef7c0e0f2f391bca712300d082693b585f489871fd91d520"
KEY = ["State_Name", "District_Name", "Season"]


def load(path=None):
    if path:
        raw = Path(path).read_bytes()
    else:
        response = requests.get(MIRROR, timeout=60)
        response.raise_for_status()
        raw = response.content
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Source changed. Review before recomputing the study.")
    data = pd.read_csv(io.BytesIO(raw))
    for col in KEY + ["Crop"]:
        data[col] = data[col].str.strip()
    return data


def study(data):
    # 2015 has only 562 records nationwide. Keep whole-year series separate by season key.
    valid = data[(data.Crop_Year < 2015) & (data.Area > 0)].copy()
    groups = KEY + ["Crop_Year"]
    if valid.duplicated(groups + ["Crop"]).any():
        raise ValueError("Duplicate area rows")
    leaders = valid[valid.Area == valid.groupby(groups).Area.transform("max")]
    leaders = leaders.drop_duplicates(groups, keep=False).sort_values("Crop_Year").copy()
    leaders["place"] = leaders.State_Name + "/" + leaders.District_Name
    leaders["local_season"] = leaders.place + "/" + leaders.Season
    leaders["state_season"] = leaders.State_Name + "/" + leaders.Season
    train = leaders[leaders.Crop_Year <= 2011]
    future = leaders[leaders.Crop_Year >= 2012]
    prior = train.drop_duplicates("local_season", keep="last").set_index("local_season").Crop
    test = future[future.local_season.isin(prior.index)]
    features = ["place", "state_season", "local_season"]
    model = make_pipeline(OneHotEncoder(handle_unknown="ignore"),
                          LogisticRegression(max_iter=500, random_state=42))
    model.fit(train[features], train.Crop)
    outputs = {"Last observed through 2011": test.local_season.map(prior),
               "Logistic regression": model.predict(test[features])}
    scores = {}
    for name, pred in outputs.items():
        scores[name] = dict(accuracy=accuracy_score(test.Crop, pred),
                            macro_f1=f1_score(test.Crop, pred, average="macro",
                                              labels=sorted(test.Crop.unique()), zero_division=0))
    bengal = {}
    for (district, season), group in leaders[leaders.State_Name == "West Bengal"].groupby(KEY[1:]):
        bengal.setdefault(district.title(), {})[season] = [
            [int(row.Crop_Year), row.Crop, float(row.Area)] for row in group.itertuples()]
    return dict(source=SOURCE, sha256=SHA, raw_rows=len(data), area_rows=len(valid),
                excluded_ties=len(valid.groupby(groups))-len(leaders), leader_rows=len(leaders),
                train_rows=len(train), test_rows=len(test), unseen_groups_excluded=len(future)-len(test),
                train_classes=train.Crop.nunique(), test_classes=test.Crop.nunique(),
                scikit_learn=sklearn.__version__, scores=scores, west_bengal=bengal)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        result = study(load(sys.argv[1] if len(sys.argv)>1 else None))
    print({k:v for k,v in result.items() if k != "west_bengal"})
    Path(__file__).with_name("district_study.json").write_text(json.dumps(result)+"\n")
