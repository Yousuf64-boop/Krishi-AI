"""No district identifiers, crop-area variables, coordinates or crop years enter X."""
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import FEATURES, SEASONS

SEED = 42
RF = "Random Forest"
KNN = "Scaled KNN"
VOTE = "Soft vote"


def matrix(frame):
    season = np.column_stack([frame.season.eq(s).to_numpy() for s in SEASONS])
    if not (season.sum(axis=1) == 1).all():
        raise ValueError("Unknown season")
    return np.column_stack([frame[FEATURES].to_numpy(dtype=float), season])


def grouped(frame, column="district_key"):
    return list(GroupKFold(n_splits=5).split(frame, groups=frame[column]))


def fit(x, y):
    forest = RandomForestClassifier(n_estimators=80, min_samples_leaf=5, max_depth=16,
                                    random_state=SEED, n_jobs=2)
    knn = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=17, weights="distance"))
    forest.fit(x, y)
    knn.fit(x, y)
    if not np.array_equal(forest.classes_, knn.classes_):
        raise ValueError("Mismatched model classes")
    return forest, knn


def scores(estimators, x):
    forest, knn = estimators
    a, b = forest.predict_proba(x), knn.predict_proba(x)
    return {RF:a, KNN:b, VOTE:(2*a+b)/3}
