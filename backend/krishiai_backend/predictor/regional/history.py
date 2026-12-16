"""Fixed-origin, history-assisted crop-area rankings.

Training inputs use the last *earlier* leader and expanding district-season
medians. For prediction, freeze both at the end of the training archive.
"""

import numpy as np

from .data import FEATURES
from .models import matrix

KEYS = ["district_key", "season"]


def with_leader(profiles, previous, classes):
    # All zeros means that a district-season has no prior leader on record.
    codes = np.asarray(previous, dtype=str)[:, None] == np.asarray(classes)
    return np.column_stack([matrix(profiles), codes])


def training_data(train):
    if train.duplicated(KEYS + ["crop_year"]).any():
        raise ValueError("Ambiguous district-season history")
    ordered = train.sort_values("crop_year").reset_index(drop=True)
    groups = ordered.groupby(KEYS)
    previous = groups.dominant_crop.shift().fillna("")
    # Shift before computing medians so the target year's conditions are excluded.
    shifted = groups[FEATURES].shift()
    keys = [ordered[k] for k in KEYS]
    medians = shifted.groupby(keys).expanding().median().droplevel([0, 1])
    ordered[FEATURES] = medians.reindex(ordered.index).fillna(train[FEATURES].median())
    y = ordered.dominant_crop.to_numpy()
    return with_leader(ordered, previous, np.unique(y)), y


def forecast_data(train, targets):
    """Read only target keys, never later weather or labels, even for missing groups."""
    groups = train.sort_values("crop_year").groupby(KEYS)
    profiles = targets[KEYS].join(groups[FEATURES].median(), on=KEYS)
    profiles[FEATURES] = profiles[FEATURES].fillna(train[FEATURES].median()).round(4)
    previous = targets[KEYS].join(groups.dominant_crop.last(), on=KEYS).dominant_crop
    classes = np.unique(train.dominant_crop)
    return with_leader(profiles, previous.fillna(""), classes), previous
