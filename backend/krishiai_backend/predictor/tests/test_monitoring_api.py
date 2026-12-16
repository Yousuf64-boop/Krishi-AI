from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from predictor.models import DiseaseScan
from predictor.services.disease_service import ModelUnavailable

@override_settings(RATELIMIT_ENABLE=False)
class MonitoringAPI(TestCase):
    def setUp(self):
        U=get_user_model();self.a=U.objects.create_user(username='a');self.b=U.objects.create_user(username='b');self.client.force_login(self.a)
    def test_auth_required(self):
        self.client.logout();self.assertEqual(self.client.get('/api/v1/satellite').status_code,401);self.assertEqual(self.client.get('/api/v1/disease/history').status_code,401)
    def test_csrf_required(self):
        c=Client(enforce_csrf_checks=True);c.force_login(self.a);self.assertEqual(c.post('/api/v1/disease/predict').status_code,403)
    @patch('predictor.monitoring.sat.analyze',return_value={'ndvi':.55,'source':'test fixture'})
    def test_satellite_success(self,m):
        r=self.client.get('/api/v1/satellite',{'lat':22,'lon':88,'radius':100});self.assertEqual(r.status_code,200);m.assert_called_once_with(22.,88.,100)
    @patch('predictor.monitoring.disease.predict',return_value={'status':'inconclusive','crop':'Rice'})
    def test_history_owner(self,m):
        DiseaseScan.objects.create(owner=self.b,result={'status':'private'});r=self.client.post('/api/v1/disease/predict',{'crop':'Rice','image':SimpleUploadedFile('x.png',b'fixture')});self.assertEqual(r.status_code,200);rows=self.client.get('/api/v1/disease/history').json()['scans'];self.assertEqual(len(rows),1);self.assertEqual(rows[0]['crop'],'Rice')
    @patch('predictor.monitoring.disease.predict',side_effect=ModelUnavailable('missing'))
    def test_model_unavailable(self,m):
        r=self.client.post('/api/v1/disease/predict',{'crop':'Rice','image':SimpleUploadedFile('x.png',b'fixture')});self.assertEqual(r.status_code,503);self.assertEqual(DiseaseScan.objects.count(),0)
