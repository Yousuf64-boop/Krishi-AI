from unittest.mock import patch

import numpy as np
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from predictor.models import Recommendation, DiseaseScan
from predictor.services import public_scene
from predictor.services.satellite_service import NoUsableImagery
from .test_views import VALID_CROPS_PAYLOAD


@override_settings(RATELIMIT_ENABLE=False)
class EvidenceTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="viewer")
        self.client.force_login(self.user)

    def ask(self, question):
        return self.client.post("/api/v1/assistant", {"question":question},
                                content_type="application/json").json()

    def test_protected_routes(self):
        self.client.logout()
        for path in ("research", "satellite/scene", "disease/status"):
            self.assertEqual(self.client.get("/api/v1/"+path).status_code, 401)

    def test_published_results(self):
        data = self.client.get("/api/v1/research").json()
        b = data["benchmark"]
        from predictor.crop_models import CSV
        from hashlib import sha256
        self.assertEqual(b["sha256"], sha256(CSV.read_bytes()).hexdigest())
        for model in b["results"]:
            test = model["holdout"]
            self.assertEqual(test["total"], test["correct"]+len(test["errors"]))
        d = data["district"]
        self.assertEqual(d["train_rows"]+d["test_rows"]+d["unseen_groups_excluded"], d["leader_rows"])
        self.assertIn("Bardhaman", d["west_bengal"])
        self.assertIn(data["leaves"]["unsupported"], data["leaves"]["matrix"])

    def test_live_vote(self):
        def post(ranker):
            return self.client.post("/api/v1/crops/recommend", dict(VALID_CROPS_PAYLOAD, ranker=ranker),
                                    content_type="application/json")
        self.assertEqual(post("unknown").status_code,400)
        prediction = post("vote").json()[0]
        self.assertEqual(prediction["name"].lower(),"rice")
        self.assertEqual(Recommendation.objects.get().model_version, "soft-vote-v1")
        self.assertIn(prediction["name"], self.ask("My recommendation")["answer"])
        self.assertIn("rainfall: 200", self.ask("Why that crop?")["answer"])

    def test_example_is_separate_from_account(self):
        for older in (0,1):
            data = self.client.get("/api/v1/satellite/scene", {"sample":1,"older":older}).json()
            values = [n for row in data["grid"] for n in row if n is not None]
            self.assertEqual(len(values), data["valid_pixels"])
            self.assertAlmostEqual(np.mean(values), data["ndvi"], places=3)
        self.assertEqual(self.ask("NDVI")["source"], "NDVI guide")

    @patch("predictor.monitoring.public_scene.retrieve")
    def test_scene_chat(self, get):
        get.return_value = dict(lat=22,lon=88,ndvi=.56,timestamp="2026-01-01",scene="fixture",valid_percent=95)
        url="/api/v1/satellite/scene"
        self.assertEqual(self.client.get(url,{"lat":"NaN","lon":88}).status_code,400)
        self.assertEqual(self.client.get(url,{"lat":22,"lon":88}).status_code,200)
        self.assertIn("0.560",self.ask("NDVI")["answer"])

    def test_mask(self):
        red = np.ones((3,3))
        nir = red*3
        scl = np.array([[4,5,4],[5,5,9],[8,1,6]])
        result = public_scene.summarize(red,nir,scl)
        self.assertEqual(result["ndvi"], .5)
        self.assertEqual(result["valid_pixels"],5)
        self.assertIsNone(result["grid"][2][0])
        with self.assertRaises(NoUsableImagery):
            public_scene.summarize(red,nir,np.zeros_like(scl))

    def test_private_scans(self):
        other = get_user_model().objects.create_user(username="other")
        DiseaseScan.objects.create(owner=other,result={"crop":"Rice","condition":"Private"})
        self.assertIn("No saved", self.ask("leaf scan")["answer"])
        DiseaseScan.objects.create(owner=self.user,result={"crop":"Corn","condition":"Gray Leaf Spot"})
        self.assertIn("inconclusive", self.ask("leaf scan")["answer"])
        scan = self.client.get("/api/v1/disease/history").json()["scans"][0]
        self.assertIsNone(scan["condition"])
        self.assertEqual(scan["alternatives"], [])

    @patch.dict("os.environ", {"OLLAMA_MODEL":"fixture"})
    @patch("predictor.assistant.requests.post")
    def test_optional_generation(self, post):
        import requests
        self.ask("My next tasks")
        post.assert_not_called()
        post.return_value.json.return_value = {"message":{"content":"Test response"}}
        self.assertIn("reference", self.ask("Water needs for rice?"))
        post.side_effect = requests.Timeout()
        self.assertIn("offline", self.ask("Water needs for rice?")["source"])
