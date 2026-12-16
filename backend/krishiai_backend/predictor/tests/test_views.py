"""
predictor/tests/test_views.py
==============================
Tests for all KrishiAI API endpoints.

Run with:
    cd backend/krishiai_backend
    python manage.py test predictor
"""

import json
from django.test import Client, TestCase


VALID_PAYLOAD = {
    "N": 90, "P": 42, "K": 43,
    "pH": 6.5, "temperature": 21,
    "rainfall": 200, "humidity": 82,
}

VALID_CROPS_PAYLOAD = {
    "nitrogen": 90, "phosphorus": 42, "potassium": 43,
    "ph": 6.5, "temperature": 21,
    "rainfall": 200, "humidity": 82,
}


class HealthEndpointTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_health_returns_200_when_model_loaded(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["model_loaded"])
        self.assertTrue(data["encoder_loaded"])
        self.assertIn("crops", data)
        self.assertGreaterEqual(len(data["crops"]), 20)

    def test_health_available_at_versioned_path(self):
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)

    def test_health_available_at_api_path(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)


class PredictEndpointTests(TestCase):
    def setUp(self):
        self.client = Client()

    def _post(self, payload, path="/predict"):
        return self.client.post(
            path, data=json.dumps(payload), content_type="application/json"
        )

    def test_valid_payload_returns_prediction(self):
        response = self._post(VALID_PAYLOAD)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("crop", data)
        self.assertIn("confidence", data)
        self.assertIn("alternatives", data)
        self.assertIn("feature_importance", data)
        self.assertIsInstance(data["crop"], str)
        self.assertGreater(data["confidence"], 0)
        self.assertLessEqual(data["confidence"], 100)

    def test_rice_like_conditions_predict_rice(self):
        response = self._post(VALID_PAYLOAD)
        data = response.json()
        self.assertEqual(data["crop"], "Rice")

    def test_feature_importance_keys_match_api_fields(self):
        response = self._post(VALID_PAYLOAD)
        data = response.json()
        expected_keys = {"N", "P", "K", "pH", "temperature", "rainfall", "humidity"}
        self.assertEqual(set(data["feature_importance"].keys()), expected_keys)

    def test_missing_field_returns_400(self):
        payload = dict(VALID_PAYLOAD)
        del payload["N"]
        response = self._post(payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_non_numeric_field_returns_400(self):
        payload = dict(VALID_PAYLOAD)
        payload["N"] = "not-a-number"
        response = self._post(payload)
        self.assertEqual(response.status_code, 400)

    def test_out_of_range_field_returns_400(self):
        payload = dict(VALID_PAYLOAD)
        payload["pH"] = 99
        response = self._post(payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("pH", response.json()["error"])

    def test_invalid_json_returns_400(self):
        response = self.client.post(
            "/predict", data="not-json", content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    def test_get_method_not_allowed(self):
        response = self.client.get("/predict")
        self.assertEqual(response.status_code, 405)

    def test_predict_available_at_versioned_path(self):
        response = self._post(VALID_PAYLOAD, path="/api/v1/predict")
        self.assertEqual(response.status_code, 200)

    def test_options_request_succeeds_for_cors_preflight(self):
        response = self.client.options("/predict")
        self.assertEqual(response.status_code, 200)


class CropsRecommendEndpointTests(TestCase):
    """Tests for the frontend-native /crops/recommend endpoint."""
    def setUp(self):
        self.client = Client()

    def _post(self, payload, path="/crops/recommend"):
        return self.client.post(
            path, data=json.dumps(payload), content_type="application/json"
        )

    def test_valid_payload_returns_list(self):
        response = self._post(VALID_CROPS_PAYLOAD)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertGreater(len(data), 0)

    def test_result_has_required_fields(self):
        response = self._post(VALID_CROPS_PAYLOAD)
        self.assertEqual(response.status_code, 200)
        crop = response.json()[0]
        for field in ["name", "confidence", "expected_yield", "water_requirement",
                      "growing_duration", "profitability", "best_sowing_month", "fertilizer"]:
            self.assertIn(field, crop, f"Missing field: {field}")

    def test_missing_field_returns_400(self):
        payload = dict(VALID_CROPS_PAYLOAD)
        del payload["nitrogen"]
        response = self._post(payload)
        self.assertEqual(response.status_code, 400)

    def test_available_at_versioned_path(self):
        response = self._post(VALID_CROPS_PAYLOAD, path="/api/v1/crops/recommend")
        self.assertEqual(response.status_code, 200)


from django.test import override_settings
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile

class ProviderTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        self.client.force_login(get_user_model().objects.create_user(username="provider-test"))
    def test_bad_coords(self):
        for path in ['/weather','/soil','/satellite']:
            self.assertEqual(self.client.get(path, {'lat': 100,'lon':0}).status_code,400)
    @patch.dict('os.environ', {'OPENWEATHER_API_KEY':''})
    def test_weather_unconfigured(self):
        self.assertEqual(self.client.get('/weather',{'lat':22,'lon':88}).status_code,503)
    @patch('predictor.providers.get_soil_data',return_value={'status':'ok','pH':6.4})
    def test_soil_estimate(self, mock):
        response=self.client.get('/soil',{'lat':21.123,'lon':87.123})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['ph'],6.4)
        self.assertNotIn('nitrogen',response.json())
    @patch.dict("os.environ", {"CDSE_CLIENT_ID":"","CDSE_CLIENT_SECRET":""})
    def test_satellite_unavailable(self):
        self.assertEqual(self.client.get('/satellite',{'lat':22,'lon':88}).status_code,503)
    @patch.dict('os.environ', {'DATA_GOV_API_KEY':'','DATA_GOV_RESOURCE_ID':''})
    def test_market_unconfigured(self):
        self.assertEqual(self.client.get('/market/prices').status_code,503)
    def test_disease_bad_image(self):
        self.assertEqual(self.client.post('/disease/predict',{'crop':'Rice','image':SimpleUploadedFile('a.png',b'not a diagnosis',content_type='image/png')}).status_code,400)
