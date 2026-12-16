from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from predictor.models import Recommendation
from .test_views import VALID_CROPS_PAYLOAD

@override_settings(RATELIMIT_ENABLE=False)
class WorkspaceTests(TestCase):
    def post(self,client,path,data):return client.post('/api/v1'+path,data,content_type='application/json')
    def register(self,client,email):return self.post(client,'/auth/register',{'email':email,'name':'Test Farmer','phone':'','password':'Garden-Blue-Cloud-294!'} )
    def test_register_and_logout(self):
        self.assertEqual(self.register(self.client,'test@example.org').status_code,201)
        self.assertTrue(get_user_model().objects.get(username='test@example.org').check_password('Garden-Blue-Cloud-294!'))
        self.assertEqual(self.client.get('/api/v1/auth/me').status_code,200)
        self.assertEqual(self.post(self.client,'/auth/logout',{}).status_code,200)
        self.assertEqual(self.client.get('/api/v1/farms').status_code,401)
        self.assertEqual(self.post(self.client,'/auth/login',{'email':'test@example.org','password':'wrong'}).status_code,401)
        self.assertEqual(self.post(self.client,'/auth/login',{'email':'test@example.org','password':'Garden-Blue-Cloud-294!'}).status_code,200)
    def test_csrf(self):
        c=Client(enforce_csrf_checks=True)
        self.assertEqual(self.register(c,'csrf@example.org').status_code,403)
        c.get('/api/v1/auth/csrf')
        response=c.post('/api/v1/auth/register',{'name':'CSRF Farmer','email':'csrf@example.org','password':'Garden-Blue-Cloud-294!'},content_type='application/json',HTTP_X_CSRFTOKEN=c.cookies['csrftoken'].value)
        self.assertEqual(response.status_code,201)
    def test_farm_task_and_ownership(self):
        self.register(self.client,'a@example.org'); b=Client();self.register(b,'b@example.org')
        r=self.post(self.client,'/farms',{'name':'Paddy','area':2.5,'latitude':22,'longitude':88})
        self.assertEqual(r.status_code,201); fid=r.json()['id']
        self.assertEqual(b.get('/api/v1/farms').json(),[])
        self.assertEqual(self.post(b,f'/farms/{fid}/delete',{}).status_code,404)
        r=self.post(self.client,f'/farms/{fid}/tasks',{'title':'Soil sampling','due':'2027-01-10'})
        self.assertEqual(r.status_code,201);tid=r.json()['id']
        self.assertEqual(self.post(b,f'/tasks/{tid}',{'done':True}).status_code,404)
        self.assertTrue(self.post(self.client,f'/tasks/{tid}',{'done':True}).json()['done'])
    def test_history(self):
        self.register(self.client,'a@example.org'); b=Client();self.register(b,'b@example.org')
        r=self.post(self.client,'/crops/recommend',VALID_CROPS_PAYLOAD)
        self.assertEqual(r.status_code,200);self.assertEqual(Recommendation.objects.count(),1)
        self.assertEqual(len(self.client.get('/api/v1/history').json()),1)
        self.assertEqual(b.get('/api/v1/history').json(),[])

    def test_assistant_access_and_validation(self):
        self.assertEqual(self.post(self.client,'/assistant',{'question':'soil'}).status_code,401)
        self.register(self.client,'assistant@example.org')
        self.assertEqual(self.post(self.client,'/assistant',{'question':' '}).status_code,400)
        self.assertEqual(self.post(self.client,'/assistant',{'question':'x'*501}).status_code,400)
        r=self.post(self.client,'/assistant',{'question':'How can I improve soil?'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['source'],'rule-based guidance')
        self.assertIn('soil test',r.json()['answer'])
