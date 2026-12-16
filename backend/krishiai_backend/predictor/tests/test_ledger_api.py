from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from predictor.models import Farm

@override_settings(RATELIMIT_ENABLE=False)
class LedgerApiTests(TestCase):
    def setUp(self):
        U=get_user_model();self.user=U.objects.create_user(username='a',password='Original-Garden-123!');self.other=U.objects.create_user(username='b');self.client.force_login(self.user);self.b=Client();self.b.force_login(self.other)
        self.farm=Farm.objects.create(owner=self.user,name='Paddy',area=2,latitude=22,longitude=88);self.url=f'/api/v1/farms/{self.farm.pk}/ledger'
        self.payload={'date':'2025-01-01','kind':'income','category':'crop_sales','amount':'100.25','note':'Harvest'}
    def post(self,c,url,data):return c.post(url,data,content_type='application/json')
    def test_create_filter_and_delete(self):
        r=self.post(self.client,self.url,self.payload);self.assertEqual(r.status_code,201);eid=r.json()['id']
        self.assertEqual(self.client.get(self.url).json()['totals']['net'],'100.25')
        self.assertEqual(self.client.get(self.url,{'start':'2025-02-01'}).json()['entries'],[])
        self.assertEqual(self.client.get(self.url,{'start':'2025-02-01','end':'2025-01-01'}).status_code,400)
        self.assertEqual(self.post(self.client,f'/api/v1/ledger/{eid}/delete',{}).status_code,200)
        self.assertEqual(self.client.get(self.url).json()['totals']['net'],'0.00')
    def test_owner_isolation_and_protection(self):
        eid=self.post(self.client,self.url,self.payload).json()['id']
        self.assertEqual(self.b.get(self.url).status_code,404)
        self.assertEqual(self.post(self.b,self.url,self.payload).status_code,404)
        self.assertEqual(self.post(self.b,f'/api/v1/ledger/{eid}/delete',{}).status_code,404)
        self.assertEqual(self.post(self.client,f'/api/v1/farms/{self.farm.pk}/delete',{}).status_code,409)
        self.assertEqual(Client().get(self.url).status_code,401)
    def test_invalid_records(self):
        for invalid in [{'amount':'-1'},{'amount':'0.001'},{'category':'seeds'},{'date':'2099-01-01'},{'amount':'NaN'}]:
            self.assertEqual(self.post(self.client,self.url,{**self.payload,**invalid}).status_code,400)
    def test_change_password(self):
        url='/api/v1/auth/password';new='New-Garden-Blue-874!'
        self.assertEqual(self.post(self.client,url,{'current_password':'wrong','new_password':new}).status_code,400)
        self.assertEqual(self.post(self.client,url,{'current_password':'Original-Garden-123!','new_password':new}).status_code,200)
        self.user.refresh_from_db();self.assertTrue(self.user.check_password(new));self.assertEqual(self.client.get('/api/v1/auth/me').status_code,200)
    def test_private_providers(self):
        for name in ['weather','soil','market/prices']:
            r=Client().get('/api/v1/'+name);self.assertEqual(r.status_code,401);self.assertIn('no-store',r['Cache-Control'])
