"""Interventional permutation SHAP on a common background for both estimators.

Group the season indicators, and group the location or lagged crop columns. A path replaces one training example
with the scenario, one feature at a time. Average forward and reverse paths.
"""

import numpy as np

from .data import FEATURES
from .models import BASE_WIDTH, VOTE, scores

NAMES = [
    "Soil pH",
    "Total nitrogen",
    "Organic carbon",
    "Cation exchange",
    "Clay",
    "Sand",
    "Elevation",
    "Solar radiation",
    "Wind speed",
    "Temperature",
    "Humidity",
    "Rainfall",
    "Season",
]


def explain(models, scenario, background, indices, *, history, seed=42):
    rng = np.random.default_rng(seed)
    names = [*NAMES, "Previous crop leader" if history else "District location"]
    groups = [[i] for i in range(len(FEATURES))]
    groups.extend([list(range(len(FEATURES), BASE_WIDTH)), list(range(BASE_WIDTH, len(scenario)))])
    paths, orders = [], []
    for ref in background:
        order = rng.permutation(len(groups))
        for sequence in (order, order[::-1]):
            x = ref.copy()
            paths.append(x.copy())
            for i in sequence:
                cols = groups[i]
                x[cols] = scenario[cols]
                paths.append(x.copy())
            orders.append(sequence)
    # Each output uses the exact same 2:1 probability blend as the ranking.
    p = scores(models, np.asarray(paths))[VOTE][:, indices]
    p = p.reshape(len(orders), len(groups) + 1, len(indices)) * 100
    marginal = np.diff(p, axis=1)
    phi = np.zeros((len(groups), len(indices)))
    for order, delta in zip(orders, marginal):
        phi[order] += delta / len(orders)
    base = p[:, 0].mean(axis=0)
    if not np.allclose(base + phi.sum(axis=0), p[0, -1], atol=1e-6):
        raise ValueError("Attribution sum check failed")
    return [
        {
            "base": round(float(base[j]), 5),
            "effects": {name: round(float(phi[i, j]), 5) for i, name in enumerate(names)},
        }
        for j in range(len(indices))
    ]
