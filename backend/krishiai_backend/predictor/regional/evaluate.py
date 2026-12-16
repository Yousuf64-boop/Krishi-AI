"""Pooled out-of-fold predictions and future-year backtest. Run from predictor/."""
import json
import numpy as np
import sklearn
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits
from .data import HERE, load
from .models import fit, grouped, matrix, scores, SEED, RF, KNN, VOTE


def evaluate(frame, splits, group=None):
    x = matrix(frame)
    y = frame.dominant_crop.to_numpy()
    predictions = {name:[] for name in ["Majority crop",RF,KNN,VOTE]}
    truth, counts = [], []
    for train, test in splits:
        if group and set(frame.iloc[train][group]) & set(frame.iloc[test][group]):
            raise ValueError("Overlapping groups")
        estimators = fit(x[train], y[train])
        labels = estimators[0].classes_
        pred = scores(estimators, x[test])
        baseline = frame.iloc[train].dominant_crop.mode().iloc[0]
        truth.extend(y[test])
        predictions["Majority crop"].extend([baseline]*len(test))
        for model, prob in pred.items():
            predictions[model].extend(labels[prob.argmax(axis=1)])
        counts.append({"train":len(train), "test":len(test)})
    if sum(a["test"] for a in counts) != len(np.unique(np.concatenate([t for _,t in splits]))):
        raise ValueError("Duplicate validation samples")
    labels = np.unique(truth)
    metrics = {}
    for name, p in predictions.items():
        metrics[name] = {"accuracy":round(accuracy_score(truth,p),6),
                         "macro_f1":round(f1_score(truth,p,labels=labels,average="macro",zero_division=0),6),
                         "correct":int(np.sum(np.array(p)==truth))}
    result = {"n":len(truth), "classes_in_test":len(labels), "splits":counts, "scores":metrics}
    if group == "district_key":
        result["per_crop"] = {label:{"count":truth.count(label)} for label in labels}
        for name, p in predictions.items():
            recall = recall_score(truth,p,labels=labels,average=None,zero_division=0)
            for label,value in zip(labels, recall):
                result["per_crop"][label][name] = round(float(value),6)
    return result


def main():
    frame = load()
    year = frame.crop_year.to_numpy()
    manifest = json.loads((HERE/"manifest.json").read_text())
    results = {"sha256":manifest["csv_sha256"], "sklearn":sklearn.__version__, "studies":{}}
    tests = [
        ("district", grouped(frame), "district_key"),
        ("year", [(np.flatnonzero(year<=2011), np.flatnonzero(year>=2012))], None),
        ("state", grouped(frame, "state"), "state"),
        ("random", list(KFold(5, shuffle=True, random_state=SEED).split(frame)), None),
    ]
    for name, splits, group in tests:
        result = evaluate(frame, splits, group)
        print(name, result["n"], result["scores"], flush=True)
        results["studies"][name] = result
    (HERE/"validation.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
