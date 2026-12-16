"""Paired validation, rainfall shift and negative control on the bundled data."""
import hashlib
import json
import numpy as np
import sklearn
from sklearn.base import clone
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.metrics import accuracy_score, f1_score
from threadpoolctl import threadpool_limits
from crop_models import HERE, CSV, FEATURES, candidates, dataset


def wet_split(x, y):
    # Per-class upper tail, chosen before fitting. A stress test, not a regional holdout.
    test = []
    for label in np.unique(y):
        idx = np.flatnonzero(y == label)
        order = np.argsort(x[idx, FEATURES.index("rainfall")], kind="stable")
        test.extend(idx[order[-max(1, len(idx)//5):]])
    return np.setdiff1d(np.arange(len(y)), test), np.array(test)


def evaluate(model, x, y, split):
    train, test = split
    predictions = clone(model).fit(x[train], y[train]).predict(x[test])
    return {"accuracy": accuracy_score(y[test], predictions),
            "macro_f1": f1_score(y[test], predictions, average="macro"),
            "correct": int((predictions == y[test]).sum()), "total": len(test),
            "errors": [{"actual": a, "predicted": b} for a,b in zip(y[test], predictions) if a != b]}


def main():
    x, y = dataset()
    folds = list(StratifiedKFold(n_splits=5, shuffle=True, random_state=42).split(x,y))
    holdout = train_test_split(np.arange(len(y)), test_size=.2, stratify=y, random_state=42)
    wet = wet_split(x, y)
    rows = []
    models = candidates()
    for name, model in models.items():
        scores = cross_validate(model, x, y, cv=folds, scoring=["accuracy","f1_macro"], error_score="raise")
        test = evaluate(model, x, y, holdout)
        stress = evaluate(model, x, y, wet)
        del stress["errors"]
        row = {"model": name, "accuracy_mean": float(np.mean(scores["test_accuracy"])),
               "accuracy_std": float(np.std(scores["test_accuracy"])),
               "macro_f1_mean": float(np.mean(scores["test_f1_macro"])),
               "fold_accuracy": scores["test_accuracy"].tolist(), "holdout": test, "wet_tail":stress}
        rows.append(row)
        print(name, row["accuracy_mean"], test["correct"], stress["correct"], flush=True)
    shuffled = y.copy()
    shuffled[holdout[0]] = np.random.default_rng(42).permutation(y[holdout[0]])
    control = evaluate(models["Random Forest"], x, shuffled, holdout)
    result = {"dataset_rows":len(x), "classes":len(np.unique(y)), "features":FEATURES,
              "sha256":hashlib.sha256(CSV.read_bytes()).hexdigest(), "duplicate_inputs":0,
              "scikit_learn":sklearn.__version__, "folds":5, "random_state":42, "results":rows,
              "shuffled_training_accuracy":control["accuracy"],
              "limitations":"Shared benchmark only. Rainfall shift is a sensitivity test, not independent field validation."}
    (HERE/"model_benchmark.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
