import unittest
import io
from datetime import datetime, timezone
import numpy as np
from PIL import Image
from predictor.services import satellite_service as sat, disease_service as disease

class Upload(io.BytesIO):
    @property
    def size(self):return len(self.getbuffer())

def photo(color=(255,0,127)):
    f=Upload();Image.new('RGB',(100,80),color).save(f,format='PNG');f.seek(0);return f

def interval(mean=.55,valid=80,total=100):
    return {'interval':{'from':'2026-11-01T00:00:00Z','to':'2026-11-08T00:00:00Z'},'outputs':{'ndvi':{'bands':{'B0':{'stats':{'mean':mean,'min':.1,'max':.8,'stDev':.1,'sampleCount':total,'noDataCount':total-valid}}}}}}

class MonitoringCore(unittest.TestCase):
    def test_satellite_request(self):
        p=sat.make_request(22,88,100,datetime(2026,11,30,tzinfo=timezone.utc));a=p['aggregation'];self.assertEqual(a['width'],20);self.assertEqual(a['aggregationInterval']['of'],'P7D');self.assertIn('B08',a['evalscript']);self.assertEqual(a['timeRange']['from'],'2026-10-19T00:00:00Z')
    def test_invalid_coords(self):
        for x in [(float('nan'),88,100),(22,180,100),(22,88,900)]:
            with self.assertRaises(ValueError):sat.bounds(*x)
    def test_stats_quality(self):
        rows=sat.parse_stats({'data':[interval(),interval(valid=20),interval(mean=float('nan'))]});self.assertEqual(len(rows),1);self.assertEqual(rows[0]['valid_percent'],80);self.assertEqual(rows[0]['ndvi'],.55)
    def test_empty_stats(self):self.assertEqual(sat.parse_stats({'data':[]}),[])
    def test_image_normalization(self):
        x=disease.preprocess(photo());self.assertEqual(x.shape,(1,3,224,224));self.assertEqual(x.dtype,np.float32);self.assertAlmostEqual(float(x[0,0,0,0]),1);self.assertAlmostEqual(float(x[0,1,0,0]),-1)
    def test_invalid_image(self):
        with self.assertRaises(disease.InvalidImage):disease.preprocess(Upload(b'not a photo'))
    def test_prediction_and_mismatch(self):
        x=np.zeros(13);x[9]=10;self.assertEqual(disease.summarize(x,'Rice')['condition'],'Leaf Blast');self.assertEqual(disease.summarize(x,'Wheat')['status'],'inconclusive')
    def test_inconclusive(self):
        self.assertEqual(disease.summarize(np.zeros(13),'Rice')['status'],'inconclusive');x=np.zeros(13);x[3]=10;self.assertIsNone(disease.summarize(x,'Rice')['condition'])
    def test_invalid_output(self):
        with self.assertRaises(disease.ModelUnavailable):disease.summarize([float('nan')]*13,'Rice')
