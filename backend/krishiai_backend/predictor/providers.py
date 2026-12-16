"""Provider adapters. Never substitute fabricated readings for failed live requests."""
import os, math
from datetime import datetime, timezone, timedelta
from collections import defaultdict
import requests
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from .services.soil_service import get_soil_data
from .workspace import authenticated
from django_ratelimit.decorators import ratelimit

def fail(message,status=503): return JsonResponse({'error':message},status=status)
def coords(request):
    lat=float(request.GET.get('lat','')); lon=float(request.GET.get('lon',''))
    if not (math.isfinite(lat) and math.isfinite(lon) and -90<=lat<=90 and -180<=lon<=180): raise ValueError()
    return lat,lon

def cached(key,ttl,load):
    value=cache.get(key)
    if value is None:
        value=load();cache.set(key,value,ttl)
    return value

@require_http_methods(['GET'])
@authenticated
@ratelimit(key='user',rate='30/m',method='GET',block=False)
def weather(request):
    if getattr(request,'limited',False): return fail('Too many provider requests.',429)
    try: lat,lon=coords(request)
    except (ValueError,TypeError): return fail('Valid latitude and longitude required.',400)
    return weather_at(lat,lon)

def weather_at(lat,lon):
    key=os.getenv('OPENWEATHER_API_KEY')
    if not key: return fail('Weather provider is not configured. Set OPENWEATHER_API_KEY on the server.')
    def load():
        params={'lat':lat,'lon':lon,'appid':key,'units':'metric'}
        a=requests.get('https://api.openweathermap.org/data/2.5/weather',params=params,timeout=8);a.raise_for_status();c=a.json()
        b=requests.get('https://api.openweathermap.org/data/2.5/forecast',params=params,timeout=8);b.raise_for_status();f=b.json()
        zone=timezone(timedelta(seconds=int(f['city']['timezone'])))
        dt=lambda ts:datetime.fromtimestamp(ts,zone)
        groups=defaultdict(list)
        for x in f['list']:groups[dt(x['dt']).date().isoformat()].append(x)
        forecast=[{'time':dt(x['dt']).strftime('%d %b %H:%M'),'temp':x['main']['temp'],'rain':x.get('rain',{}).get('3h',0)} for x in f['list'][:8]]
        daily=[{'date':day,'min':min(x['main']['temp_min'] for x in xs),'max':max(x['main']['temp_max'] for x in xs),'rain':round(sum(x.get('rain',{}).get('3h',0) for x in xs),2),'condition':xs[0]['weather'][0]['description']} for day,xs in groups.items()]
        return {'observed_at':dt(c['dt']).isoformat(),'source':'OpenWeather current and 3-hour forecast','current':{'temp':c['main']['temp'],'feels_like':c['main']['feels_like'],'humidity':c['main']['humidity'],'pressure':c['main']['pressure'],'wind_speed':round(c['wind']['speed']*3.6,1),'rain_probability':round(f['list'][0].get('pop',0)*100),'clouds':c['clouds']['all'],'visibility':c.get('visibility',0)/1000 if 'visibility' in c else None,'uv_index':None,'aqi':None,'sunrise':dt(c['sys']['sunrise']).strftime('%H:%M'),'sunset':dt(c['sys']['sunset']).strftime('%H:%M'),'condition':c['weather'][0]['description']},'hourly':forecast,'daily':daily}
    try:return JsonResponse(cached(f'weather:{lat:.3f}:{lon:.3f}',600,load))
    except (requests.RequestException,KeyError,ValueError,TypeError,IndexError):return fail('Weather provider unavailable. No forecast has been fabricated.',502)

@require_http_methods(['GET'])
@authenticated
@ratelimit(key='user',rate='15/m',method='GET',block=False)
def soil(request):
    if getattr(request,'limited',False): return fail('Too many provider requests.',429)
    try: lat,lon=coords(request)
    except (ValueError,TypeError): return fail('Valid latitude and longitude required.',400)
    return soil_at(lat,lon)

def soil_at(lat,lon):
    raw=cached(f'soil:{lat:.3f}:{lon:.3f}',3600,lambda:get_soil_data(lat,lon))
    if raw.get('status')!='ok':return fail('SoilGrids pH estimate unavailable. Use a measured soil test.',502)
    return JsonResponse({'ph':raw['pH'],'source':'SoilGrids modeled pH estimate; not a laboratory measurement'})

@require_http_methods(['GET'])
@authenticated
@ratelimit(key='user',rate='20/m',method='GET',block=False)
def market(request):
    if getattr(request,'limited',False): return fail('Too many provider requests.',429)
    return market_for(request.GET.get('state','').strip()[:80])

def market_for(state):
    key=os.getenv('DATA_GOV_API_KEY');resource=os.getenv('DATA_GOV_RESOURCE_ID')
    if not key or not resource:return fail('Market feed not configured. Set DATA_GOV_API_KEY and DATA_GOV_RESOURCE_ID.')
    def load():
        params={'api-key':key,'format':'json','limit':100}
        if state:params['filters[state]']=state
        r=requests.get('https://api.data.gov.in/resource/'+resource,params=params,timeout=10);r.raise_for_status()
        rows=[]
        for x in r.json()['records']:
            d={k.lower():v for k,v in x.items()}
            try:
                price=float(d['modal_price'])
                if not math.isfinite(price) or price<0: continue
            except (KeyError,ValueError,TypeError):continue
            rows.append({'crop':d.get('commodity','Unknown'),'market':d.get('market',''),'state':d.get('state',''),'date':d.get('arrival_date',''),'price':price,'variety':d.get('variety','')})
        return rows
    try:return JsonResponse(cached('market:'+state.lower(),900,load),safe=False)
    except (requests.RequestException,KeyError,ValueError,TypeError):return fail('Market provider unavailable.',502)
