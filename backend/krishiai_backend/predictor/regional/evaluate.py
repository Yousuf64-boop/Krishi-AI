"""Pooled out-of-fold predictions and future-year backtest. Run from predictor/."""

import json

import numpy as np
import sklearn
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from .data import HERE, load
from .history import forecast_data, training_data
from .models import (
    KNN,
    NEIGHBOURS,
    RF,
    SEED,
    TREES,
    VOTE,
    fit,
    geographic_matrix,
    grouped,
    scores,
)


def evaluate(frame, splits, group=None, *, history=False):
    if not history:
        x = geographic_matrix(frame)
    top3 = 0
    y = frame.dominant_crop.to_numpy()
    predictions = {name: [] for name in ["Majority crop", RF, KNN, VOTE]}
    if history:
        predictions["Repeat last leader"] = []
    truth, counts = [], []
    for train, test in splits:
        if group and set(frame.iloc[train][group]) & set(frame.iloc[test][group]):
            raise ValueError("Overlapping groups")
        baseline = frame.iloc[train].dominant_crop.mode().iloc[0]
        if history:
            past, future = frame.iloc[train], frame.iloc[test]
            if past.crop_year.max() >= future.crop_year.min():
                raise ValueError("History must precede every test year")
            features, labels_train = training_data(past)
            target, previous = forecast_data(past, future)
            predictions["Repeat last leader"].extend(previous.fillna(baseline))
        else:
            features, labels_train, target = x[train], y[train], x[test]
        estimators = fit(features, labels_train, geographic=not history)
        labels = estimators[0].classes_
        pred = scores(estimators, target)
        del estimators
        # Match dashboard ordering, including stable ties and positive scores only.
        top = np.argsort(-pred[VOTE], axis=1, kind="stable")[:, :3]
        positive = np.take_along_axis(pred[VOTE], top, axis=1) > 0
        top3 += int(np.any((labels[top] == y[test, None]) & positive, axis=1).sum())
        truth.extend(y[test])
        predictions["Majority crop"].extend([baseline] * len(test))
        for model, prob in pred.items():
            predictions[model].extend(labels[prob.argmax(axis=1)])
        counts.append({"train": len(train), "test": len(test)})
    if sum(a["test"] for a in counts) != len(np.unique(np.concatenate([t for _, t in splits]))):
        raise ValueError("Duplicate validation samples")
    labels = np.unique(truth)
    metrics = {}
    for name, p in predictions.items():
        metrics[name] = {
            "accuracy": round(accuracy_score(truth, p), 6),
            "macro_f1": round(f1_score(truth, p, labels=labels, average="macro", zero_division=0), 6),
            "correct": int(np.sum(np.array(p) == truth)),
        }
    result = {"n": len(truth), "classes_in_test": len(labels), "splits": counts, "scores": metrics}
    result["vote_top3_correct"] = top3
    if history:
        result["without_history"] = int(previous.isna().sum())
    if group == "district_key":
        result["per_crop"] = {label: {"count": truth.count(label)} for label in labels}
        for name, p in predictions.items():
            recall = recall_score(truth, p, labels=labels, average=None, zero_division=0)
            for label, value in zip(labels, recall):
                result["per_crop"][label][name] = round(float(value), 6)
    return result


def protocols(frame):
    """Shared outer partitions for the fixed ensemble and the bandit comparison."""
    year = frame.crop_year.to_numpy()
    return [
        ("history", [(np.flatnonzero(year <= 2011), np.flatnonzero(year >= 2012))], None),
        ("district", grouped(frame), "district_key"),
        ("year", [(np.flatnonzero(year <= 2011), np.flatnonzero(year >= 2012))], None),
        ("state", grouped(frame, "state"), "state"),
        ("random", list(KFold(5, shuffle=True, random_state=SEED).split(frame)), None),
    ]


def main():
    frame = load()
    manifest = json.loads((HERE / "manifest.json").read_text())
    results = {
        "sha256": manifest["csv_sha256"],
        "sklearn": sklearn.__version__,
        "trees": TREES,
        "neighbours": NEIGHBOURS,
        "weights": [2, 1],
        "studies": {},
    }
    for name, splits, group in protocols(frame):
        result = evaluate(frame, splits, group, history=name == "history")
        print(name, result["n"], result["scores"], flush=True)
        results["studies"][name] = result
    (HERE / "validation.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
