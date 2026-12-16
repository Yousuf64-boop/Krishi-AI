"""KrishiAI 2.6 contracts. No live keys, imagery requests, or paid model calls."""

import json
import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import requests
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, SimpleTestCase, TestCase, override_settings

from predictor.models import DiseaseScan, Farm, Recommendation
from predictor.services import history as earth
from predictor.services.satellite_service import NoUsableImagery, SatelliteServiceError

API = "/api/v1/"
CHAT = "assistant/stream"
RANK = "regional/rank"
LOCATION = {"district": "19_336", "season": "Kharif"}
EMPTY_KEYS = {
    "GEMINI_API_KEY": "",
    "GEMINI_MODEL": "",
    "OPENWEATHER_API_KEY": "",
    "DATA_GOV_API_KEY": "",
}


@override_settings(RATELIMIT_ENABLE=False)
class FarmTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="owner")
        self.other = get_user_model().objects.create_user(username="other")
        self.client.force_login(self.user)
        self.farm = Farm.objects.create(
            owner=self.user, name="North field", area=2, latitude=23.185, longitude=88.215
        )
        self.scan = DiseaseScan.objects.create(
            owner=self.user, result={"crop": "Corn", "condition": "Common Rust"}
        )
        self.context = {"farm": self.farm.pk, "scan": self.scan.pk}
        env = patch.dict(os.environ, EMPTY_KEYS)
        env.start()
        self.addCleanup(env.stop)

    def post(self, path, data):
        return self.client.post(API + path, data, content_type="application/json")

    def test_all_new_routes_private(self):
        self.client.logout()
        for path in ("connections", "satellite/history?sample=1", "reports/1.pdf"):
            self.assertEqual(self.client.get(API + path).status_code, 401)
        self.assertEqual(self.post(CHAT, {}).status_code, 401)
        login = Client(enforce_csrf_checks=True)
        login.force_login(self.user)
        for path in (CHAT, "connections", RANK):
            self.assertEqual(login.post(API + path, {}).status_code, 403)

    def test_no_foreign_points_or_scans(self):
        self.client.force_login(self.other)
        with patch("predictor.farm_analysis.collect") as collect:
            for ctx in (
                {"farm": self.farm.pk},
                {"scan": self.scan.pk},
                {"farm": True},
                {"scan": 2**64},
                [],
                {"lat": 23},
            ):
                self.assertEqual(self.post(RANK, {**LOCATION, "analysis": ctx}).status_code, 400)
            collect.assert_not_called()

    @patch("predictor.farm_analysis.get_context")
    def test_assembled_report_keeps_its_inputs_and_explains_each_crop(self, fetch):
        sample = self.client.get(API + "satellite/history?sample=1").json()
        self.assertTrue(sample.pop("archived"))
        self.assertEqual(len(sample["series"]), 6)
        self.assertNotIn("last_scene", self.client.session)

        def stub(source, lat, lon, state):
            self.assertEqual((lat, lon, state), (23.185, 88.215, "West Bengal"))
            if source == "soil":
                return {"ph": 7.9}
            if source == "satellite":
                return sample
            if source == "weather":
                return {
                    "temp": 25,
                    "humidity": 85,
                    "condition": "clear",
                    "rain": 10,
                    "observed": "2026-04-22T08:00:00Z",
                }
            return [{"crop": "Jute", "price": 5000, "date": "22/04/2026", "market": "Test market"}]

        fetch.side_effect = stub
        with patch.dict(
            os.environ,
            OPENWEATHER_API_KEY="test",
            DATA_GOV_API_KEY="test",
            DATA_GOV_RESOURCE_ID="test",
        ):
            view = self.post(RANK, {**LOCATION, "analysis": self.context}).json()
        self.assertEqual(fetch.call_count, 4)
        snap = view["inputs"]["analysis"]
        self.assertEqual(snap["unavailable"], {})
        self.assertIsNone(snap["scan"]["condition"])
        self.assertEqual(snap["point"]["name"], "North field")
        self.assertEqual(snap["market"][0]["price"], 5000)
        self.assertEqual(self.client.session["last_scene"]["scene"], sample["series"][-1]["scene"])
        self.assertGreaterEqual(len(view["ranking"]), 2)
        for crop in view["ranking"]:
            shap = crop["shap"]
            self.assertEqual(len(shap["effects"]), 14)
            self.assertIn("District location", shap["effects"])
            self.assertAlmostEqual(
                shap["base"] + sum(shap["effects"].values()), crop["confidence"], delta=0.0051
            )
        quick = self.post(RANK, LOCATION).json()
        self.assertEqual(quick["ranking"], view["ranking"])
        self.assertNotIn("analysis", quick["inputs"])
        for data in (view, quick):
            url = API + f"reports/{data['id']}.pdf"
            report = self.client.get(url)
            self.assertEqual(report["Content-Type"], "application/pdf")
            self.assertTrue(b"".join(report.streaming_content).startswith(b"%PDF"))
        self.assertEqual(fetch.call_count, 4)
        self.client.force_login(self.other)
        for data in (view, quick):
            self.assertEqual(self.client.get(API + f"reports/{data['id']}.pdf").status_code, 404)

    @patch(
        "predictor.farm_analysis.get_context", side_effect=RuntimeError("sensitive provider body")
    )
    def test_partial_data_no_fabricated_readings(self, fetch):
        result = self.post(RANK, {**LOCATION, "analysis": {}})
        self.assertNotIn(b"sensitive", result.content)
        a = result.json()["inputs"]["analysis"]
        self.assertEqual(len(a["unavailable"]), 4)
        self.assertEqual(a["unavailable"]["weather"], "Missing credentials")
        self.assertNotIn("satellite", a)
        self.assertEqual(fetch.call_count, 2)
        self.assertIsNone(a["point"]["farm"])
        self.assertEqual(Recommendation.objects.get().inputs["analysis"], a)

    def test_legacy_report(self):
        row = Recommendation.objects.create(
            owner=self.user, inputs={}, results=[{"name": "Rice"}], model_version="regional-v1"
        )
        self.assertEqual(self.client.get(API + f"reports/{row.pk}.pdf").status_code, 404)

    @patch("predictor.farm_analysis.probe")
    def test_configuration_and_probes(self, probe):
        self.assertFalse(self.client.get(API + "connections").json()["gemini"])
        self.assertEqual(
            self.post("connections", {"service": "gemini"}).json()["status"], "unconfigured"
        )
        self.assertEqual(
            self.post("connections", {"service": "https://example.test"}).status_code, 400
        )
        probe.assert_not_called()
        probe.side_effect = ValueError("test-private")
        with patch.dict(os.environ, GEMINI_API_KEY="test-private"):
            state = self.client.get(API + "connections")
            self.assertNotIn(b"test-private", state.content)
            self.assertTrue(state.json()["gemini"])
            checked = self.post("connections", {"service": "gemini"})
            self.assertNotIn(b"test-private", checked.content)
            self.assertEqual(checked.json()["status"], "error")

    @patch("predictor.gemini.requests.post")
    def test_validation_before_generation(self, post):
        self.assertEqual(self.post(CHAT, {"question": "Rice?"}).status_code, 503)
        with patch.dict(os.environ, GEMINI_API_KEY="test"):
            for data in (
                {"question": " "},
                {"language": "unsupported"},
                {"history": ["one"]},
                {"history": [""] * 8},
                {"question": "?" * 501},
            ):
                self.assertEqual(self.post(CHAT, {"question": "Crop?", **data}).status_code, 400)
        post.assert_not_called()

    @patch.dict(os.environ, GEMINI_API_KEY="test-private")
    @patch("predictor.gemini.requests.post")
    def test_multilingual_stream_context(self, post):
        response = post.return_value.__enter__.return_value
        response.status_code = 200
        response.iter_lines.return_value = [
            b'data: {"candidates":[{"content":{"parts":[{"thought":true,"text":"hide"},{"text":"A"}]}}]}',
            b"",
            b'data: {"candidates":[{"content":{"parts":[{"text":"B"}]},"finishReason":"STOP"}]}',
        ]
        for lang, name in (("bn-IN", "Bengali"), ("hi-IN", "Hindi"), ("en-IN", "English")):
            result = self.post(
                CHAT, {"question": "Rice?", "language": lang, "history": ["Crop?", "Yes"]}
            )
            self.assertEqual(
                [json.loads(x) for x in result.streaming_content],
                [{"delta": "A"}, {"delta": "B"}, {"done": True}],
            )
            url = post.call_args.args[0]
            self.assertIn(":streamGenerateContent?alt=sse", url)
            self.assertNotIn("test-private", url)
            payload = post.call_args.kwargs["json"]
            self.assertIn(name, payload["systemInstruction"]["parts"][0]["text"])
            self.assertNotIn("North field", str(payload))
            self.assertEqual([x["role"] for x in payload["contents"]], ["user", "model", "user"])

    @patch.dict(os.environ, GEMINI_API_KEY="test-private")
    @patch("predictor.gemini.requests.post")
    def test_stream_handles_quota_and_interruption(self, post):
        response = post.return_value.__enter__.return_value
        response.iter_lines.return_value = [
            b'data: {"candidates":[{"content":{"parts":[{"text":"part"}]}}]}'
        ]
        for code in (429, 403, 200):
            response.status_code = code
            events = [
                json.loads(x) for x in self.post(CHAT, {"question": "Crop?"}).streaming_content
            ]
            self.assertIn("error", events[-1])
            self.assertNotIn("test-private", str(events))


class NDVITests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.end = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)

    def item(self, days, clouds=0):
        return {
            "id": str(days),
            "properties": {
                "datetime": (self.end - timedelta(days=days)).isoformat(),
                "eo:cloud_cover": clouds,
            },
        }

    def test_windows_cloud_selection_and_boundaries(self):
        items = [
            self.item(0),
            self.item(1, 80),
            self.item(7, 5),
            self.item(8),
            self.item(42),
            self.item(43),
            {},
        ]
        self.assertEqual([s["id"] for s in earth.select(items, self.end)], ["7", "8", "42"])

    @patch("predictor.services.history.scene.read_item")
    @patch("predictor.services.history.requests.get")
    def test_partial_series_retry_and_cache(self, get, read):
        res = get.return_value
        get.side_effect = [requests.Timeout(), res]
        res.json.return_value = {"features": [self.item(i) for i in (1, 8, 15, 22)]}

        def sample(item, *args):
            if item["id"] == "8":
                raise NoUsableImagery()
            if item["id"] == "15":
                raise ValueError()
            return {
                "timestamp": item["properties"]["datetime"],
                "ndvi": 0.4 if item["id"] == "1" else 0.6,
                "grid": [[]],
            }

        read.side_effect = sample
        a = earth.history(23, 88)
        self.assertEqual(a, earth.history(23, 88))
        self.assertEqual(get.call_count, 2)
        self.assertEqual((a["masked"], a["failed"], a["empty"], a["change"]), (1, 1, 2, -0.2))
        self.assertNotIn("grid", a["series"][0])
        self.assertEqual(read.call_count, 4)

    @patch("predictor.services.history.scene.read_item")
    @patch("predictor.services.history.requests.get")
    def test_clear_land_vs_provider_failure(self, get, read):
        get.return_value.json.return_value = {"features": [self.item(2)]}
        read.side_effect = NoUsableImagery()
        with self.assertRaises(NoUsableImagery):
            earth.history(23, 88)
        read.side_effect = ValueError()
        with self.assertRaises(SatelliteServiceError):
            earth.history(23, 88)
