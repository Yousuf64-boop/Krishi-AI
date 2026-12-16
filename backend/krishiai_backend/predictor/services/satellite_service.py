"""Sentinel-2 L2A NDVI from Copernicus Data Space Statistical API."""
import math
import os
from datetime import datetime, timezone, timedelta
import requests

TOKEN_URL = 'https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token'
STATS_URL = 'https://sh.dataspace.copernicus.eu/statistics/v1'
SOURCE = 'Copernicus Sentinel-2 L2A / Sentinel Hub Statistical API'
EVALSCRIPT = '''//VERSION=3
function setup() {
  return {input:[{bands:["B04","B08","SCL","dataMask"]}],output:[
    {id:"ndvi",bands:1,sampleType:"FLOAT32"},{id:"dataMask",bands:1}]};
}
function evaluatePixel(s) {
  let sum = s.B08+s.B04;
  // Retain classified vegetation and bare land only; exclude cloud, shadow, snow, water, uncertain pixels.
  let valid = s.dataMask && (s.SCL===4 || s.SCL===5) && sum>0;
  return {ndvi:[valid ? (s.B08-s.B04)/sum : 0],dataMask:[valid ? 1:0]};
}'''

class SatelliteServiceError(Exception): pass
class SatelliteNotConfigured(SatelliteServiceError): pass
class NoUsableImagery(SatelliteServiceError): pass

def configured():
    return bool(os.getenv('CDSE_CLIENT_ID') and os.getenv('CDSE_CLIENT_SECRET'))

def bounds(lat, lon, radius):
    if not all(math.isfinite(x) for x in (lat,lon,radius)) or not (-80<=lat<=80 and -180<lon<180 and 50<=radius<=500):
        raise ValueError('Latitude must be -80 to 80, longitude -180 to 180, radius 50–500 m.')
    dy=radius/111320; dx=dy/math.cos(math.radians(lat))
    if lon-dx<=-180 or lon+dx>=180: raise ValueError('Sampling area crosses the antimeridian.')
    return [lon-dx,lat-dy,lon+dx,lat+dy]

def make_request(lat,lon,radius,now):
    box=bounds(lat,lon,radius)
    end=now.astimezone(timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0)
    start=end-timedelta(days=42)
    stamp=lambda d:d.strftime('%Y-%m-%dT%H:%M:%SZ')
    n=round(2*radius/10)
    return {'input':{'bounds':{'bbox':box,'properties':{'crs':'http://www.opengis.net/def/crs/OGC/1.3/CRS84'}},'data':[{'type':'sentinel-2-l2a','dataFilter':{'mosaickingOrder':'leastCC'}}]},'aggregation':{'timeRange':{'from':stamp(start),'to':stamp(end)},'aggregationInterval':{'of':'P7D'},'evalscript':EVALSCRIPT,'width':n,'height':n}}

def parse_stats(raw):
    rows=[]
    for item in raw['data']:
        if 'error' in item: continue
        try:
            s=item['outputs']['ndvi']['bands']['B0']['stats']; total=int(s['sampleCount']); valid=total-int(s['noDataCount'])
            mean,lo,hi,sd=(float(s[k]) for k in ('mean','min','max','stDev'))
            if total<=0 or valid<5 or valid/total<.30 or not all(math.isfinite(x) for x in (mean,lo,hi,sd)) or not (-1<=lo<=mean<=hi<=1 and sd>=0): continue
            a=item['interval']['from']; b=item['interval']['to']
            datetime.fromisoformat(a.replace('Z','+00:00'));datetime.fromisoformat(b.replace('Z','+00:00'))
            rows.append({'from':a,'to':b,'ndvi':round(mean,4),'min':round(lo,4),'max':round(hi,4),'stdev':round(sd,4),'valid_pixels':valid,'sample_pixels':total,'valid_percent':round(100*valid/total,1)})
        except (KeyError,TypeError,ValueError,OverflowError,ZeroDivisionError): continue
    return sorted(rows,key=lambda r:r['from'])

def _token():
    from django.core.cache import cache
    if not configured(): raise SatelliteNotConfigured('Set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET on the server.')
    token=cache.get('cdse:oauth:v1')
    if token: return token
    r=requests.post(TOKEN_URL,data={'grant_type':'client_credentials','client_id':os.environ['CDSE_CLIENT_ID'],'client_secret':os.environ['CDSE_CLIENT_SECRET']},timeout=(4,8));r.raise_for_status();d=r.json()
    token=d['access_token']; cache.set('cdse:oauth:v1',token,max(1,int(d.get('expires_in',60))-30));return token

def analyze(lat,lon,radius=100):
    from django.core.cache import cache
    now=datetime.now(timezone.utc); payload=make_request(lat,lon,radius,now)
    if not configured(): raise SatelliteNotConfigured('Satellite access is not configured. Set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET.')
    key=f'ndvi:v3:{lat:.6f}:{lon:.6f}:{radius}:{now.date()}'
    cached=cache.get(key)
    if cached is not None:return cached
    try:
        response=requests.post(STATS_URL,json=payload,headers={'Authorization':'Bearer '+_token(),'Accept':'application/json'},timeout=(5,25))
        if response.status_code==401: cache.delete('cdse:oauth:v1')
        response.raise_for_status(); rows=parse_stats(response.json())
    except (requests.RequestException,KeyError,ValueError,TypeError,OverflowError) as exc:
        raise SatelliteServiceError('Satellite provider unavailable or quota exhausted. Retry later.') from exc
    if not rows: raise NoUsableImagery('No sufficiently clear land pixels in the last 42 days. Try another location or a larger sampling area.')
    latest=rows[-1]; v=latest['ndvi']; status='Low vegetation signal' if v<.2 else 'Sparse vegetation signal' if v<.4 else 'Moderate vegetation signal' if v<.6 else 'Dense vegetation signal'
    result={**latest,'series':rows,'bounds':payload['input']['bounds']['bbox'],'radius_m':radius,'source':SOURCE,'satellite_source':SOURCE,'status':'ok','vegetation_status':status,'field_health_summary':'NDVI indicates vegetation greenness, not a direct diagnosis of crop health. Sampling square may include neighboring land.','satellite_advisory':'Compare against crop stage and inspect changes on the ground.','error':None,'change':round(v-rows[-2]['ndvi'],4) if len(rows)>1 else None}
    cache.set(key,result,6*3600);return result

def get_satellite_data(lat,lon):
    try:return analyze(lat,lon)
    except (SatelliteServiceError,ValueError) as exc:
        return {'ndvi':None,'vegetation_status':'Unavailable','field_health_summary':'No verified satellite reading.','satellite_advisory':'Inspect the field directly.','satellite_source':'unavailable','status':'unavailable','error':str(exc)}
