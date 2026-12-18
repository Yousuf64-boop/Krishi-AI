"""One-step reinforcement learning on up to five positive soft-vote candidates.

The offline simulator reveals only the selected action's binary reward. The
dashboard loads fixed coefficients and never explores or learns from users.
"""

import json
import logging
from functools import lru_cache
from hashlib import sha256

import numpy as np

from .data import HERE, SEASONS, TABLE
from .models import KNN, NEIGHBOURS, RF, SEED, TREES, VOTE

VERSION = "linucb-v1"
LIMIT = 5
ALPHA = 1.0
RIDGE = 1.0
ARTIFACT = HERE / "bandit.json"
FEATURES = [
    "intercept",
    "forest",
    "knn",
    "product",
    "forest_first",
    "knn_first",
    "both_first",
    *[f"forest_{s}" for s in SEASONS],
    *[f"knn_{s}" for s in SEASONS],
]
LOG = logging.getLogger(__name__)


def signature():
    return {
        "version": VERSION,
        "features": FEATURES,
        "limit": LIMIT,
        "trees": TREES,
        "neighbours": NEIGHBOURS,
        "seed": SEED,
        "alpha": ALPHA,
        "ridge": RIDGE,
        "csv_sha256": sha256(TABLE.read_bytes()).hexdigest(),
        "centres_sha256": sha256((HERE / "centres.json").read_text().encode()).hexdigest(),
    }


def partition_id(indices):
    """Check policy and training-fold alignment across library versions."""
    return sha256(np.asarray(indices, dtype="<i8").tobytes()).hexdigest()


def candidates(prob, seasons):
    """Shared training/serving representation. No outcomes or test-set statistics."""
    vote = prob[VOTE]
    indices = np.argsort(-vote, axis=1, kind="stable")[:, :LIMIT]
    valid = np.take_along_axis(vote, indices, axis=1) > 0
    if not valid.any(axis=1).all():
        raise ValueError("Missing candidate")
    season = np.asarray(seasons)[:, None] == np.asarray(SEASONS)
    if season.shape[0] != len(vote) or not season.any(axis=1).all():
        raise ValueError("Invalid season")
    f, k = (np.take_along_axis(prob[key], indices, axis=1) for key in (RF, KNN))
    first_f, first_k = (indices == prob[key].argmax(axis=1)[:, None] for key in (RF, KNN))
    features = np.stack([np.ones_like(f), f, k, f * k, first_f, first_k, first_f & first_k], axis=2)
    # Interactions allow the two models' influence to vary by season.
    x = np.concatenate(
        [features, f[:, :, None] * season[:, None], k[:, :, None] * season[:, None]], axis=2
    )
    return indices, x.round(10), valid


class LinUCB:
    """Shared linear reward model. Only the selected crop contributes to A and b."""

    def __init__(self):
        self.inverse = np.eye(len(FEATURES)) / RIDGE
        self.b = np.zeros(len(FEATURES))

    @property
    def weights(self):
        return self.inverse @ self.b

    def choose(self, actions):
        variance = ((actions @ self.inverse) * actions).sum(axis=1)
        optimistic = actions @ self.weights + ALPHA * np.sqrt(np.maximum(variance, 0))
        return int(optimistic.argmax())

    def update(self, action, reward):
        # Sherman-Morrison update of (A + xx^T)^-1.
        v = self.inverse @ action
        self.inverse -= np.outer(v, v) / (1 + action @ v)
        self.b += reward * action


def learn(x, valid, labels, truth, seed=SEED):
    """One pass of simulated bandit feedback, never an update on a held-out row."""
    agent = LinUCB()
    for i in np.random.default_rng(seed).permutation(len(x)):
        available = np.flatnonzero(valid[i])
        a = available[agent.choose(x[i, available])]
        reward = int(labels[i, a] == truth[i])
        agent.update(x[i, a], reward)
    return agent.weights


def greedy(weights, x, valid):
    """Choose without an exploration bonus. Ties follow the original soft vote."""
    return np.where(valid, x @ weights, -np.inf).argmax(axis=1)


@lru_cache(maxsize=1)
def artifact():
    try:
        data = json.loads(ARTIFACT.read_text())
        if data["signature"] != signature():
            raise ValueError("Stale bandit artifact")
        if set(data["studies"]) != {"district", "history", "random", "state", "year"}:
            raise ValueError("Missing experiments")
        if set(data["policies"]) != {"history", *(f"district-{i}" for i in range(1, 6))}:
            raise ValueError("Missing policies")
        for study in data["studies"].values():
            if (
                not study["per_seed"]
                or not study["n"]
                or study["per_seed"][str(SEED)]["correct"] != study["correct"]
            ):
                raise ValueError("Invalid experiment results")
        for item in data["policies"].values():
            if not isinstance(item["partition"], str):
                raise TypeError("Invalid training partition")
            theta = np.asarray(item["weights"], dtype=float)
            if theta.shape != (len(FEATURES),) or not np.isfinite(theta).all():
                raise ValueError("Invalid bandit coefficients")
        return data
    except (OSError, TypeError, AttributeError, KeyError, ValueError):
        LOG.warning("LinUCB unavailable. Regenerate with python -m regional.bandit_eval")
        return None


def compare(prob, labels, season, fold, training_indices):
    """Compare with the fixed ranking without changing its scores or explanations."""
    name = "history" if fold is None else f"district-{fold + 1}"
    item = (artifact() or {}).get("policies", {}).get(name)
    if not item or item["partition"] != partition_id(training_indices):
        return None
    indices, x, valid = candidates(prob, [season])
    weights = np.asarray(item["weights"], dtype=float)
    choice = int(greedy(weights, x, valid)[0])
    # These linear values are for comparison only and need not fall in [0, 1].
    values = (x[0] @ weights)[valid[0]]
    return {
        "version": VERSION,
        "policy": name,
        "crop": str(labels[indices[0, choice]]),
        "original_rank": choice + 1,
        "values": values.tolist(),
        "candidates": int(valid.sum()),
    }
