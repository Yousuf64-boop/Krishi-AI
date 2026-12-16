"""Regional ensembles. Never include the current crop, area, district ID or year in X."""

import numpy as np
from sklearn.compose import make_column_transformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import FEATURES, SEASONS, centres

SEED = 42
TREES = 300
NEIGHBOURS = 17
BASE_WIDTH = len(FEATURES) + len(SEASONS)
REGIONAL_VERSION = "regional-v2"
HISTORY_VERSION = "regional-history-v1"
REGIONAL_VERSIONS = ("regional-v1", REGIONAL_VERSION, HISTORY_VERSION)
RF = "Random Forest"
KNN = "Scaled KNN"
VOTE = "Soft vote"


def matrix(frame):
    season = np.column_stack([frame.season.eq(s).to_numpy() for s in SEASONS])
    if not (season.sum(axis=1) == 1).all():
        raise ValueError("Unknown season")
    return np.column_stack([frame[FEATURES].to_numpy(dtype=float), season])


def geographic_matrix(frame):
    # Public district reference points, independent of any selected private field.
    locations = centres()
    return np.column_stack([matrix(frame), [locations[k] for k in frame.district_key]])


def grouped(frame, column="district_key"):
    return list(GroupKFold(n_splits=5).split(frame, groups=frame[column]))


def fit(x, y, *, geographic):
    forest = RandomForestClassifier(
        n_estimators=TREES, min_samples_leaf=5, max_depth=16, random_state=SEED, n_jobs=2
    )
    # Give a one-degree location difference unit distance. Standardizing location
    # across India would reduce the influence of nearby districts considerably.
    scale = (
        make_column_transformer((StandardScaler(), slice(0, BASE_WIDTH)), remainder="passthrough")
        if geographic
        else StandardScaler()
    )
    knn = make_pipeline(scale, KNeighborsClassifier(n_neighbors=NEIGHBOURS, weights="distance"))
    forest.fit(x, y)
    knn.fit(x, y)
    if not np.array_equal(forest.classes_, knn.classes_):
        raise ValueError("Mismatched model classes")
    return forest, knn


def scores(estimators, x):
    forest, knn = estimators
    a, b = forest.predict_proba(x), knn.predict_proba(x)
    return {RF: a, KNN: b, VOTE: (2 * a + b) / 3}
