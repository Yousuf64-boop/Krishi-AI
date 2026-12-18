import json
from hashlib import sha256

import numpy as np
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from predictor.models import Recommendation
from predictor.regional import api
from predictor.regional.data import FEATURES, HERE
from predictor.regional.models import VOTE, matrix

URL = "/api/v1/regional/"


@override_settings(RATELIMIT_ENABLE=False)
class RegionalTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="regional-demo")
        self.client.force_login(self.user)
        self.key = next(r["key"] for r in api.catalog()["locations"] if r["district"] == "Nadia")
        self.params = {"district": self.key, "season": "Kharif"}

    def send(self, params):
        return self.client.post(URL + "rank", params, content_type="application/json")

    def test_rows_and_hash(self):
        manifest = json.loads((HERE / "manifest.json").read_text())
        data = b"".join(self.client.get(URL + "data.csv").streaming_content)
        self.assertEqual(sha256(data).hexdigest(), manifest["csv_sha256"])
        self.assertEqual(len(data.splitlines()), 34345)
        self.assertEqual(sum(manifest["exclusions"].values()) + manifest["rows"], manifest["joined"])
        validation = self.client.get("/api/v1/research").json()["regional"]["validation"]
        self.assertEqual(validation["sha256"], manifest["csv_sha256"])
        self.assertEqual(validation["studies"]["district"]["n"], 34344)

    def test_separation(self):
        df, splits, mapping = api.archive()
        self.assertEqual(len(mapping), 651)
        self.assertEqual(len(df.dominant_crop.unique()), 59)
        self.assertEqual(len(df), 34344)
        self.assertEqual(matrix(df).shape, (34344, len(FEATURES) + 6))
        self.assertTrue(
            np.array_equal(np.sort(np.concatenate([b for _, b in splits])), np.arange(len(df)))
        )
        for i, (a, b) in enumerate(splits):
            self.assertFalse(set(df.iloc[a].district_key) & set(df.iloc[b].district_key))
            self.assertTrue(all(mapping[k] == i for k in set(df.iloc[b].district_key)))

    def test_validation_and_auth(self):
        for bad in [
            {"district": "invalid"},
            {"season": "wrong"},
            {"features": {"P": 4}},
            {"features": {"rainfall_mm": -1}},
            {"features": {"humidity_pct": False}},
            {"features": {"temp_mean_c": float("nan")}},
        ]:
            self.assertEqual(self.send({**self.params, **bad}).status_code, 400)
        self.assertFalse(Recommendation.objects.exists())
        self.client.logout()
        self.assertEqual(self.send(self.params).status_code, 401)
        for name in ("options", "profile", "data.csv"):
            self.assertEqual(self.client.get(URL + name).status_code, 401)

    def test_scenario_and_chat(self):
        info = self.client.get(URL + "profile", self.params).json()
        self.assertTrue(info["history"])
        self.assertEqual(set(info["features"]), set(FEATURES))
        report = self.send(dict(self.params, features={"rainfall_mm": 700})).json()
        self.assertEqual(report["inputs"]["features"]["rainfall_mm"], 700)
        self.assertEqual(report["ranking"][0]["name"], report["leaders"][VOTE])
        for row in report["ranking"]:
            self.assertAlmostEqual(row["confidence"], (2 * row["forest"] + row["knn"]) / 3, delta=0.011)
        self.assertEqual(Recommendation.objects.get().owner, self.user)
        for question in ("My latest recommendation", "Why that crop?"):
            response = self.client.post(
                "/api/v1/assistant", {"question": question}, content_type="application/json"
            )
            self.assertEqual(response.json()["source"], "Regional model history")
        self.assertIn("700", response.json()["answer"])

    def test_300_tree_ensemble_and_validation(self):
        from predictor.regional.models import NEIGHBOURS, REGIONAL_VERSION, TREES

        self.assertEqual((TREES, NEIGHBOURS), (300, 17))
        report = self.send(self.params).json()
        self.assertEqual(Recommendation.objects.get().model_version, REGIONAL_VERSION)
        self.assertEqual(report["inputs"]["mode"], "geographic")
        (forest, knn), background, n = api.fold_model(report["inputs"]["fold"] - 1)
        self.assertEqual(len(forest.estimators_), 300)
        self.assertEqual(knn[-1].n_neighbors, 17)
        self.assertEqual(background.shape, (24, len(FEATURES) + 6 + 2))
        self.assertEqual(n, report["inputs"]["train_count"])
        validation = api.evidence()["validation"]
        self.assertEqual(validation["trees"], TREES)
        self.assertEqual(validation["neighbours"], NEIGHBOURS)
        self.assertEqual(validation["weights"], [2, 1])
        for name, study in validation["studies"].items():
            self.assertEqual(study["n"], 4968 if name in ("history", "year") else 34344)
            self.assertLessEqual(study["vote_top3_correct"], study["n"])
            self.assertLessEqual(study["scores"][VOTE]["correct"], study["vote_top3_correct"])
            for score in study["scores"].values():
                self.assertAlmostEqual(score["accuracy"], score["correct"] / study["n"], places=5)
        self.assertEqual(validation["studies"]["history"]["without_history"], 125)

    def test_bandit_alternative_and_private_lookup(self):
        # Bihar, Saran and Nadia share a fold. The former has different picks.
        response = self.send({"district": "10_219", "season": "Kharif"}).json()
        decision = response["inputs"]["bandit"]
        self.assertEqual(response["ranking"][0]["name"], "Maize")
        self.assertEqual(decision["crop"], "Arhar/Tur")
        self.assertEqual(decision["original_rank"], 2)
        self.assertEqual(decision["candidates"], len(response["ranking"]))
        self.assertEqual(decision["original_rank"], 1 + np.argmax(decision["values"]))
        self.assertEqual(decision, Recommendation.objects.get().inputs["bandit"])
        url = "/api/v1/assistant"
        body = {"question": "What did LinUCB choose?"}
        reply = self.client.post(url, body, content_type="application/json").json()
        self.assertIn("Arhar/Tur", reply["answer"])
        other = get_user_model().objects.create_user(username="other-bandit")
        self.client.force_login(other)
        self.assertNotIn(
            "Arhar/Tur", self.client.post(url, body, content_type="application/json").json()["answer"]
        )

    def test_history_scenario_and_saved_reports(self):
        from predictor.regional.history import forecast_data
        from predictor.regional.models import HISTORY_VERSION

        self.assertEqual(self.send({**self.params, "mode": "bad"}).status_code, 400)
        r = self.send({**self.params, "mode": "history"}).json()
        saved = Recommendation.objects.get()
        self.assertEqual(saved.model_version, HISTORY_VERSION)
        self.assertIsNone(r["inputs"]["fold"])
        self.assertEqual(r["inputs"]["bandit"]["policy"], "history")
        self.assertIn(r["inputs"]["bandit"]["crop"], [row["name"] for row in r["ranking"]])
        self.assertEqual(r["inputs"]["train_count"], 34344)
        self.assertEqual(r["inputs"]["last_leader"], {"year": 2014, "crop": "Jute"})
        (forest, knn), _, _ = api.fold_model(None)
        self.assertEqual(len(forest.estimators_), 300)
        frame = api.archive()[0]
        target, _ = forecast_data(frame, api.records(self.key, "Kharif").iloc[:1])
        from predictor.regional.models import scores

        p = scores((forest, knn), target)[VOTE][0]
        self.assertEqual(forest.classes_[p.argmax()], r["ranking"][0]["name"])
        for crop in r["ranking"]:
            self.assertIn("Previous crop leader", crop["shap"]["effects"])
            self.assertAlmostEqual(
                crop["shap"]["base"] + sum(crop["shap"]["effects"].values()),
                crop["confidence"],
                delta=0.0051,
            )
        reply = self.client.post(
            "/api/v1/assistant", {"question": "Why that crop?"}, content_type="application/json"
        ).json()
        self.assertIn("Jute in 2014", reply["answer"])
        for row in [
            saved,
            Recommendation.objects.create(
                owner=self.user,
                model_version="regional-v1",
                inputs={
                    k: v
                    for k, v in saved.inputs.items()
                    if k in ("district", "season", "state", "features", "train_count")
                },
                results=saved.results,
            ),
        ]:
            response = self.client.get(f"/api/v1/reports/{row.pk}.pdf")
            self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF"))

    def test_history_features_do_not_use_later_records(self):
        from predictor.regional.evaluate import evaluate
        from predictor.regional.history import forecast_data, training_data
        from predictor.regional.models import BASE_WIDTH

        df = api.records(self.key, "Kharif").iloc[:5].copy()
        df["dominant_crop"] = ["A", "B", "A", "B", "C"]
        df["rainfall_mm"] = [100.0, 200.0, 900.0, 800.0, 700.0]
        train, future = df.iloc[:3], df.iloc[3:]
        x, _ = training_data(train.iloc[::-1])
        np.testing.assert_array_equal(x[:, BASE_WIDTH:], [[0, 0], [1, 0], [0, 1]])
        self.assertEqual(x[2, FEATURES.index("rainfall_mm")], 150.0)
        a, leaders = forecast_data(train, future)
        b, _ = forecast_data(train, future[["district_key", "season"]])
        np.testing.assert_array_equal(a, b)
        self.assertEqual(leaders.tolist(), ["A", "A"])
        self.assertTrue((a[:, FEATURES.index("rainfall_mm")] == 200).all())
        unknown, _ = forecast_data(train, future.assign(district_key="new"))
        self.assertFalse(unknown[:, BASE_WIDTH:].any())
        with self.assertRaises(ValueError):
            evaluate(df, [(np.array([0, 3]), np.array([1, 2]))], history=True)
