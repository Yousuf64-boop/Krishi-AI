"""Train LinUCB on simulated one-step choices and evaluate on frozen outer folds."""

import json

import numpy as np
import sklearn
from sklearn.metrics import f1_score
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits

from .bandit import ARTIFACT, candidates, greedy, learn, partition_id, signature
from .data import HERE, load
from .evaluate import protocols
from .history import forecast_data, training_data
from .models import KNN, RF, SEED, VOTE, fit, geographic_matrix, grouped, scores

SEEDS = (SEED, 43, 44, 45, 46)


def calibration_split(train, protocol, group):
    """Only outer training records can be used to simulate feedback."""
    if protocol in ("history", "year"):
        early = train.crop_year.to_numpy() <= 2008
        base, calibration = np.flatnonzero(early), np.flatnonzero(~early)
    elif group:
        base, calibration = grouped(train, group)[0]
    else:
        base, calibration = next(KFold(5, shuffle=True, random_state=SEED).split(train))
    return train.iloc[base], train.iloc[calibration]


def predict(train, target, protocol, group):
    if train.index.intersection(target.index).size:
        raise ValueError("Training records overlap evaluation records")
    if group and set(train[group]).intersection(target[group]):
        raise ValueError("Geographic groups overlap")
    if protocol in ("year", "history") and train.crop_year.max() >= target.crop_year.min():
        raise ValueError("Temporal overlap")
    if protocol == "history":
        x, y = training_data(train)
        query, _ = forecast_data(train, target)
    else:
        x, y = geographic_matrix(train), train.dominant_crop.to_numpy()
        query = geographic_matrix(target)
    models = fit(x, y, geographic=protocol != "history")
    return models[0].classes_, scores(models, query)


def folds(frame):
    for protocol, partitions, group in protocols(frame):
        for fold, (tr, te) in enumerate(partitions, start=1):
            train, test = frame.iloc[tr], frame.iloc[te]
            base, calibration = calibration_split(train, protocol, group)
            inner = predict(base, calibration, protocol, group)
            outer = predict(train, test, protocol, group)
            yield protocol, fold, train, calibration, test, inner, outer


def metrics(truth, guessed):
    correct = int((truth == guessed).sum())
    return {
        "correct": correct,
        "accuracy": round(correct / len(truth), 6),
        "macro_f1": round(
            f1_score(truth, guessed, labels=np.unique(truth), average="macro", zero_division=0), 6
        ),
    }


def summarize(parts, reference):
    merged = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    y, baseline, primary = merged["truth"], merged[VOTE], merged[SEED]
    if len(np.unique(merged["index"])) != len(y) or len(y) != reference["n"]:
        raise ValueError("Duplicate or missing test rows")
    for model in (VOTE, RF, KNN):
        if metrics(y, merged[model]) != reference["scores"][model]:
            raise ValueError(f"Regenerate validation.json before comparing {model}")
    result = metrics(y, primary)
    result.update(
        n=len(y),
        changed=int((baseline != primary).sum()),
        gained=int(((baseline != y) & (primary == y)).sum()),
        lost=int(((baseline == y) & (primary != y)).sum()),
        per_seed={str(s): metrics(y, merged[s]) for s in SEEDS},
    )
    return result


def experiment(batches, validation):
    """Use the same first seed in all tests and the application. No best-seed selection."""
    results = {}
    records = {}
    policies = {}
    for name, fold, train, calibration, test, inner, outer in batches:
        labels, prob = inner
        idx, x, valid = candidates(prob, calibration.season)
        options = labels[idx]
        # Each feedback stream sees only the calibration rows, in a different order.
        weights = {
            seed: learn(x, valid, options, calibration.dominant_crop.to_numpy(), seed) for seed in SEEDS
        }
        if name in ("district", "history"):
            key = "history" if name == "history" else f"district-{fold}"
            policies[key] = {"partition": partition_id(train.index), "weights": weights[SEED].tolist()}

        classes, pred = outer
        idx, features, mask = candidates(pred, test.season)
        part = {"truth": test.dominant_crop.to_numpy(), "index": test.index.to_numpy()}
        for model in (RF, KNN, VOTE):
            part[model] = classes[pred[model].argmax(axis=1)]
        for seed, theta in weights.items():
            actions = greedy(theta, features, mask)
            part[seed] = classes[idx[np.arange(len(test)), actions]]
        results.setdefault(name, []).append(part)
        records.setdefault(name, []).append(
            {
                "fold": fold,
                "train": len(train),
                "feedback": len(calibration),
                "test": len(test),
                "vote_correct": int((part[VOTE] == part["truth"]).sum()),
                "policy_correct": int((part[SEED] == part["truth"]).sum()),
            }
        )
        print(name, records[name][-1], flush=True)

    if set(results) != set(validation["studies"]):
        raise ValueError("Incomplete evaluation")
    studies = {}
    for name, parts in results.items():
        summary = summarize(parts, validation["studies"][name])
        studies[name] = {**summary, "folds": records[name]}
        print(name, summary["correct"], summary["accuracy"], summary["macro_f1"], flush=True)
    return {
        "signature": signature(),
        "sklearn": sklearn.__version__,
        "studies": studies,
        "policies": policies,
    }


def main():
    reference = json.loads((HERE / "validation.json").read_text())
    frame = load()
    if reference["sha256"] != signature()["csv_sha256"]:
        raise ValueError("Dataset and baselines do not match")
    with threadpool_limits(limits=1):
        result = experiment(folds(frame), reference)
    path = ARTIFACT.with_suffix(".tmp")
    path.write_text(json.dumps(result, indent=2) + "\n")
    path.replace(ARTIFACT)


if __name__ == "__main__":
    main()
