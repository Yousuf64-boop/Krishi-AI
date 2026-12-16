"""Shared fit definitions for the experiment and the optional live crop ranker."""
from functools import lru_cache
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
CSV = HERE / "data/crop_recommendation.csv"
FEATURES = ["N", "P", "K", "ph", "temperature", "rainfall", "humidity"]
VOTE = "Soft vote (RF + KNN + logistic)"


def dataset():
    df = pd.read_csv(CSV)
    df["label"] = df.label.str.strip().str.lower()
    x, y = df[FEATURES].to_numpy(float), df.label.to_numpy()
    if not np.isfinite(x).all() or df.label.isna().any() or df.duplicated(FEATURES).any():
        raise ValueError("Check missing values and repeated feature vectors before splitting.")
    return x, y


def candidates():
    opts = dict(n_estimators=300, min_samples_leaf=2, random_state=42,
                class_weight="balanced", n_jobs=1)
    forest = RandomForestClassifier(**opts)
    knn = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))
    lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, random_state=42))
    return {
        "Random Forest": forest, "Extra Trees": ExtraTreesClassifier(**opts),
        "SVM (RBF)": make_pipeline(StandardScaler(), SVC(C=10)),
        "KNN": knn, "Logistic Regression": lr,
        VOTE: VotingClassifier([("forest", forest), ("knn", knn), ("logistic", lr)],
                               voting="soft"),
    }


@lru_cache(maxsize=1)
def live_vote():
    # Fit once per worker, on demand. No test metrics are computed on this fit.
    return candidates()[VOTE].fit(*dataset())
