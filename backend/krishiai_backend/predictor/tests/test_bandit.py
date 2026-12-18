"""Regression tests for reward simulation, nested partitions and the frozen policy."""

from unittest.mock import patch

import numpy as np
from django.test import SimpleTestCase

from predictor.regional import api
from predictor.regional import bandit as rl
from predictor.regional import bandit_eval as experiment
from predictor.regional.evaluate import protocols
from predictor.regional.models import KNN, RF, SEED, VOTE


class LearningTests(SimpleTestCase):
    def test_exploration_and_selected_action_update(self):
        x = np.eye(len(rl.FEATURES))[:2]
        agent = rl.LinUCB()
        self.assertEqual(agent.choose(x), 0)
        agent.update(x[0], 0)
        # A zero-reward try reduces uncertainty for the chosen arm only.
        self.assertEqual(agent.choose(x), 1)
        self.assertEqual(agent.inverse[1, 1], 1)
        agent.update(x[1], 1)
        np.testing.assert_allclose(agent.weights, x[1] / 2)
        np.testing.assert_allclose(agent.inverse, np.linalg.inv(np.eye(x.shape[1]) + x.T @ x))

    def test_feedback_and_frozen_choice(self):
        x = np.eye(len(rl.FEATURES))[None, :2, :]
        mask = np.array([[True, True]])
        choices = np.array([["Wheat", "Rice"]])
        trained = rl.learn(x, mask, choices, ["Wheat"])
        np.testing.assert_allclose(trained, x[0, 0] / 2)
        # No reward on the chosen crop cannot reveal a reward for the other crop.
        np.testing.assert_array_equal(rl.learn(x, mask, choices, ["Rice"]), np.zeros(len(rl.FEATURES)))
        before = trained.copy()
        self.assertEqual(rl.greedy(trained, x, mask).item(), 0)
        self.assertEqual(rl.greedy(trained, x, np.array([[False, True]])).item(), 1)
        np.testing.assert_array_equal(before, trained)

    def test_shortlist_ties_zeros_and_season(self):
        p = np.array([[0.1, 0.3, 0.3, 0.1, 0.1, 0.1], [0, 0, 0, 0, 1, 0]])
        prob = {k: p for k in (RF, KNN, VOTE)}
        indices, x, valid = rl.candidates(prob, ["Kharif", "Rabi"])
        self.assertEqual(indices[0].tolist(), [1, 2, 0, 3, 4])
        self.assertEqual(valid.sum(axis=1).tolist(), [5, 1])
        self.assertEqual(x[0, 0, rl.FEATURES.index("forest_Kharif")], 0.3)
        self.assertEqual(x[1, 0, rl.FEATURES.index("forest_Kharif")], 0)
        self.assertEqual(x[1, 0, rl.FEATURES.index("knn_Rabi")], 1)
        with self.assertRaises(ValueError):
            rl.candidates(prob, ["Kharif", "invalid"])

    def test_stale_policy_never_silently_crosses_folds(self):
        with patch.object(rl, "artifact", return_value=None):
            self.assertIsNone(rl.compare({}, [], "Kharif", 0, []))
        self.assertIsNone(rl.compare({}, [], "Kharif", 0, [0, 1]))
        with patch.object(rl, "signature", return_value={}), self.assertLogs(rl.LOG, level="WARNING"):
            self.assertIsNone(rl.artifact.__wrapped__())


class ProtocolTests(SimpleTestCase):
    def test_nested_partitions_and_weights(self):
        frame = api.archive()[0]
        policies = rl.artifact()["policies"]
        for name, parts, group in protocols(frame):
            for fold, (train_idx, test_idx) in enumerate(parts, 1):
                train, test = frame.iloc[train_idx], frame.iloc[test_idx]
                base, feedback = experiment.calibration_split(train, name, group)
                self.assertEqual(set(base.index) | set(feedback.index), set(train.index))
                self.assertFalse(set(base.index) & set(feedback.index))
                self.assertFalse(set(test.index) & set(train.index))
                if group:
                    self.assertFalse(set(base[group]) & set(feedback[group]))
                    self.assertFalse(set(train[group]) & set(test[group]))
                if name in ("year", "history"):
                    self.assertEqual(base.crop_year.max(), 2008)
                    self.assertEqual(feedback.crop_year.min(), 2009)
                    self.assertEqual(feedback.crop_year.max(), 2011)
                    self.assertEqual(test.crop_year.min(), 2012)
                if name in ("district", "history"):
                    key = "history" if name == "history" else f"district-{fold}"
                    self.assertEqual(policies[key]["partition"], rl.partition_id(train_idx))

    def test_reject_overlap_before_fitting(self):
        frame = api.archive()[0]
        rows = frame[frame.district_key.eq("19_336")]
        with self.assertRaisesRegex(ValueError, "overlap"):
            experiment.predict(rows, rows, "random", None)
        with self.assertRaisesRegex(ValueError, "Geographic"):
            experiment.predict(rows.iloc[:1], rows.iloc[1:], "district", "district_key")
        with self.assertRaisesRegex(ValueError, "Temporal"):
            experiment.predict(rows.iloc[1:], rows.iloc[:1], "history", None)

    def test_export_matches_baselines_and_primary_seed(self):
        evidence = api.evidence()
        report = evidence["bandit"]
        self.assertNotIn("policies", report)
        self.assertEqual(report["seed"], SEED)
        for name, ref in evidence["validation"]["studies"].items():
            study = report["studies"][name]
            self.assertEqual(study["n"], ref["n"])
            self.assertEqual(study["correct"], study["per_seed"][str(SEED)]["correct"])
            self.assertEqual(len(study["per_seed"]), 5)
            self.assertEqual(study["correct"], sum(f["policy_correct"] for f in study["folds"]))
            self.assertEqual(study["n"], sum(f["test"] for f in study["folds"]))
            self.assertEqual(
                study["correct"] - ref["scores"][VOTE]["correct"], study["gained"] - study["lost"]
            )
            self.assertGreaterEqual(study["changed"], study["gained"] + study["lost"])
            self.assertAlmostEqual(study["correct"] / study["n"], study["accuracy"], places=5)
