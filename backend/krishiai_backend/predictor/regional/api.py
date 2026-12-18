"""Regional and history-assisted scenarios. Only the server supplies past crop labels."""

import json
import math
from functools import lru_cache
from threading import Lock

import numpy as np
from django.http import FileResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST
from django_ratelimit.decorators import ratelimit
from threadpoolctl import threadpool_limits

from ..farm_analysis import collect, resolve_context
from ..models import Recommendation
from ..workspace import authenticated, body, error
from . import bandit
from .data import FEATURES, HERE, SEASONS, TABLE, centres, load
from .explain import explain
from .history import training_data, with_leader
from .models import (
    HISTORY_VERSION,
    KNN,
    NEIGHBOURS,
    REGIONAL_VERSION,
    RF,
    SEED,
    TREES,
    VOTE,
    fit,
    geographic_matrix,
    grouped,
    scores,
)

ADJUST = ["soil_ph_h2o_0_30cm", "temp_mean_c", "humidity_pct", "rainfall_mm"]
LOCK = Lock()


def evidence():
    experiment = bandit.artifact()
    return {
        "bandit": (
            {"version": bandit.VERSION, "seed": SEED, "studies": experiment["studies"]}
            if experiment
            else None
        ),
        "manifest": json.loads((HERE / "manifest.json").read_text()),
        "validation": json.loads((HERE / "validation.json").read_text()),
    }


@lru_cache(maxsize=1)
def archive():
    frame = load()
    folds = grouped(frame)
    fold_map = {
        key: i for i, (_, test) in enumerate(folds) for key in frame.iloc[test].district_key.unique()
    }
    return frame, folds, fold_map


@lru_cache(maxsize=1)
def catalog():
    frame, _, _ = archive()
    rows = []
    for key, group in frame.groupby("district_key"):
        first = group.iloc[0]
        rows.append(
            dict(
                key=key,
                state=first.state.title(),
                district=first.district,
                centre=centres()[key],
                seasons=[s for s in SEASONS if s in group.season.values],
            )
        )
    limits = {name: [float(frame[name].min()), float(frame[name].max())] for name in ADJUST}
    return {
        "locations": sorted(rows, key=lambda d: (d["state"], d["district"])),
        "ranges": limits,
        "manifest": evidence()["manifest"],
    }


@require_GET
@authenticated
def options(request):
    return JsonResponse(catalog())


@require_GET
@authenticated
def csv_download(request):
    return FileResponse(
        TABLE.open("rb"),
        as_attachment=True,
        filename="KrishiAI-India-34344.csv",
        content_type="text/csv",
    )


def records(key, season):
    frame, _, _ = archive()
    if not isinstance(key, str) or not isinstance(season, str):
        return frame.iloc[:0]
    return frame[frame.district_key.eq(key) & frame.season.eq(season)]


def defaults(rows):
    return {k: round(float(v), 4) for k, v in rows[FEATURES].median().items()}


@require_GET
@authenticated
def profile(request):
    rows = records(request.GET.get("district"), request.GET.get("season"))
    if rows.empty:
        return error("No observations for this district and season.", 404)
    return JsonResponse(
        {
            "features": defaults(rows),
            "history": [{"year": int(r.crop_year), "crop": r.dominant_crop} for r in rows.itertuples()],
        }
    )


@lru_cache(maxsize=1)
def fold_model(fold):
    frame, folds, _ = archive()
    if fold is None:
        x, y = training_data(frame)
    else:
        train = frame.iloc[folds[fold][0]]
        x, y = geographic_matrix(train), train.dominant_crop.to_numpy()
    models = fit(x, y, geographic=fold is not None)
    # Share the exact training representation between the model and SHAP.
    reference = np.random.default_rng(SEED).choice(len(x), size=24, replace=False)
    return models, x[reference], len(x)


@require_POST
@authenticated
@ratelimit(key="user", rate="12/m", method="POST", block=False)
def rank(request):
    if getattr(request, "limited", False):
        return error("Too many requests. Please retry shortly.", 429)
    query = body(request)
    mode = query.get("mode", "geographic")
    if mode not in ("geographic", "history"):
        return error("Choose geographic or history mode.")
    history = mode == "history"
    key, season = query.get("district"), query.get("season")
    rows = records(key, season)
    if rows.empty:
        return error("Select a district and season with historical records.")
    settings = query.get("features", {})
    if not isinstance(settings, dict) or set(settings) - set(ADJUST):
        return error("Only pH, temperature, humidity and rainfall may be adjusted.")
    features = defaults(rows)
    for name, value in settings.items():
        lo, hi = catalog()["ranges"][name]
        if type(value) not in (float, int) or not lo <= value <= hi or not math.isfinite(value):
            return error(f"{name} must be between {lo} and {hi}.")
        features[name] = value
    try:
        context = resolve_context(request.user, key, query["analysis"]) if "analysis" in query else None
    except ValueError as exc:
        return error(str(exc))
    frame, folds, mapping = archive()
    fold = None if history else mapping[key]
    previous = rows.loc[rows.crop_year.idxmax()] if history else None
    row = rows.iloc[:1].copy()
    for col, val in features.items():
        row[col] = float(val)
    # Serialize cold fits and bound each worker to one cached forest.
    with LOCK, threadpool_limits(limits=1):
        estimators, reference, train_count = fold_model(fold)
        labels = estimators[0].classes_
        scenario = (
            with_leader(row, [previous.dominant_crop], labels) if history else geographic_matrix(row)
        )
        predictions = scores(estimators, scenario)
        # The history policy is frozen at 2011 even for post-archive scenarios.
        policy_rows = frame.index[frame.crop_year <= 2011] if history else folds[fold][0]
        comparison = bandit.compare(predictions, labels, season, fold, policy_rows)
        results = {name: probs[0] for name, probs in predictions.items()}
        order = np.argsort(-results[VOTE], kind="stable")[: bandit.LIMIT]
        order = order[results[VOTE][order] > 0]
        explanations = explain(estimators, scenario[0], reference, order, history=history)
    ranking = [
        dict(
            name=labels[i],
            confidence=round(float(100 * results[VOTE][i]), 2),
            forest=round(float(100 * results[RF][i]), 2),
            knn=round(float(100 * results[KNN][i]), 2),
            years_leading=int((rows.dominant_crop == labels[i]).sum()),
            years_observed=len(rows),
            shap=explanation,
        )
        for i, explanation in zip(order, explanations)
    ]
    location = rows.iloc[0]
    inputs = dict(
        district_key=key,
        district=location.district,
        state=location.state.title(),
        season=season,
        features=features,
        mode=mode,
        trees=TREES,
        neighbours=NEIGHBOURS,
        bandit=comparison,
        train_count=train_count,
        fold=None if history else fold + 1,
    )
    if history:
        inputs["last_leader"] = {"year": int(previous.crop_year), "crop": previous.dominant_crop}
    else:
        inputs["centre"] = centres()[key]
    if context:
        inputs["analysis"] = collect(request, context, inputs["state"])
    saved = Recommendation.objects.create(
        owner=request.user,
        inputs=inputs,
        results=ranking,
        model_version=HISTORY_VERSION if history else REGIONAL_VERSION,
    )
    return JsonResponse(
        {
            "id": saved.pk,
            "inputs": inputs,
            "ranking": ranking,
            "leaders": {m: labels[p.argmax()] for m, p in results.items()},
        }
    )
