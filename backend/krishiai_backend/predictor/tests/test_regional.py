from hashlib import sha256
import json
import numpy as np
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from predictor.models import Recommendation
from predictor.regional import api
from predictor.regional.data import FEATURES, HERE
from predictor.regional.models import matrix, VOTE

URL = "/api/v1/regional/"


@override_settings(RATELIMIT_ENABLE=False)
class RegionalTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="regional-demo")
        self.client.force_login(self.user)
        self.key = next(r["key"] for r in api.catalog()["locations"] if r["district"]=="Nadia")
        self.params = {"district":self.key, "season":"Kharif"}

    def send(self, params):
        return self.client.post(URL+"rank",params,content_type="application/json")

    def test_rows_and_hash(self):
        manifest = json.loads((HERE/"manifest.json").read_text())
        data = b"".join(self.client.get(URL+"data.csv").streaming_content)
        self.assertEqual(sha256(data).hexdigest(), manifest["csv_sha256"])
        self.assertEqual(len(data.splitlines()),34345)
        self.assertEqual(sum(manifest["exclusions"].values())+manifest["rows"],manifest["joined"])
        validation = self.client.get("/api/v1/research").json()["regional"]["validation"]
        self.assertEqual(validation["sha256"],manifest["csv_sha256"])
        self.assertEqual(validation["studies"]["district"]["n"],34344)

    def test_separation(self):
        df, splits, mapping = api.archive()
        self.assertEqual(len(mapping),651)
        self.assertEqual(len(df.dominant_crop.unique()),59)
        self.assertEqual(len(df),34344)
        self.assertEqual(matrix(df).shape,(34344,len(FEATURES)+6))
        self.assertTrue(np.array_equal(np.sort(np.concatenate([b for _,b in splits])),np.arange(len(df))))
        for i,(a,b) in enumerate(splits):
            self.assertFalse(set(df.iloc[a].district_key) & set(df.iloc[b].district_key))
            self.assertTrue(all(mapping[k]==i for k in set(df.iloc[b].district_key)))

    def test_validation_and_auth(self):
        for bad in [{"district":"invalid"},{"season":"wrong"},{"features":{"P":4}},
                    {"features":{"rainfall_mm":-1}},{"features":{"humidity_pct":False}},
                    {"features":{"temp_mean_c":float("nan")}}]:
            self.assertEqual(self.send({**self.params,**bad}).status_code,400)
        self.assertFalse(Recommendation.objects.exists())
        self.client.logout()
        self.assertEqual(self.send(self.params).status_code,401)
        for name in ("options","profile","data.csv"):
            self.assertEqual(self.client.get(URL+name).status_code,401)

    def test_scenario_and_chat(self):
        info = self.client.get(URL+"profile",self.params).json()
        self.assertTrue(info["history"])
        self.assertEqual(set(info["features"]),set(FEATURES))
        report = self.send(dict(self.params,features={"rainfall_mm":700})).json()
        self.assertEqual(report["inputs"]["features"]["rainfall_mm"],700)
        self.assertEqual(report["ranking"][0]["name"],report["leaders"][VOTE])
        for row in report["ranking"]:
            self.assertAlmostEqual(row["confidence"], (2*row["forest"]+row["knn"])/3, delta=.011)
        self.assertEqual(Recommendation.objects.get().owner,self.user)
        for question in ("My latest recommendation", "Why that crop?"):
            response = self.client.post("/api/v1/assistant",{"question":question},content_type="application/json")
            self.assertEqual(response.json()["source"],"Regional model history")
        self.assertIn("700", response.json()["answer"])
