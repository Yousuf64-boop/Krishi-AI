"""Authenticated, throttled satellite and disease endpoints."""
from pathlib import Path
import json
from django.core.cache import cache
from .services import public_scene
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django_ratelimit.decorators import ratelimit
from .workspace import authenticated, error
from .services import satellite_service as sat, disease_service as disease
from .models import DiseaseScan
from .regional.api import evidence

@require_http_methods(['GET'])
@authenticated
@ratelimit(key='user',rate='12/m',method='GET',block=False)
def satellite(request):
    if getattr(request,'limited',False):return error('Too many satellite requests.',429)
    try:
        lat=float(request.GET.get('lat',''));lon=float(request.GET.get('lon',''));radius=int(request.GET.get('radius','100'))
        return JsonResponse(sat.analyze(lat,lon,radius))
    except ValueError:return error('Valid coordinates and a radius between 50 and 500 m are required.')
    except sat.SatelliteNotConfigured as exc:return error(str(exc),503)
    except sat.NoUsableImagery as exc:return error(str(exc),422)
    except sat.SatelliteServiceError as exc:return error(str(exc),502)

@require_http_methods(['POST'])
@authenticated
@ratelimit(key='user',rate='6/m',method='POST',block=False)
def disease_predict(request):
    if getattr(request,'limited',False):return error('Too many scans. Retry shortly.',429)
    photo=request.FILES.get('image')
    if not photo:return error('Upload a leaf photo.')
    try: result=disease.predict(photo,request.POST.get('crop',''))
    except disease.InvalidImage as exc:return error(str(exc),400)
    except disease.ModelUnavailable as exc:return error(str(exc),503)
    result = disease.for_display(result)
    scan=DiseaseScan.objects.create(owner=request.user,result=result)
    return JsonResponse({'id':scan.pk,'created_at':scan.created_at.isoformat(),**result})

@require_http_methods(['GET'])
@authenticated
def disease_history(request):
    return JsonResponse({'scans':[{'id':s.pk,'created_at':s.created_at.isoformat(),**disease.for_display(s.result)} for s in DiseaseScan.objects.filter(owner=request.user).order_by('-created_at')[:30]]})


HERE = Path(__file__).resolve().parent


@require_http_methods(["GET"])
@authenticated
def research(request):
    return JsonResponse({
        "regional": evidence(),
        "benchmark": json.loads((HERE / "model_benchmark.json").read_text()),
        "leaves": json.loads((HERE / "leaf_study.json").read_text()),
        "district": json.loads((HERE / "district_study.json").read_text()),
    })


@require_http_methods(["GET"])
@authenticated
@ratelimit(key="user", rate="8/m", method="GET", block=False)
def scene(request):
    if getattr(request, "limited", False):
        return error("Too many scene requests. Retry in a minute.", 429)
    if request.GET.get("sample") == "1":
        name = "sentinel_previous.json" if request.GET.get("older") == "1" else "sentinel_example.json"
        return JsonResponse(json.loads((HERE / "data" / name).read_text()))
    try:
        lat = float(request.GET.get("lat", ""))
        lon = float(request.GET.get("lon", ""))
        radius = int(request.GET.get("radius", "100"))
        sat.bounds(lat, lon, radius)
        older = request.GET.get("older") == "1"
        key = f"scene:v1:{lat}:{lon}:{radius}:{older}"
        result = cache.get(key)
        if result is None:
            result = public_scene.retrieve(lat, lon, radius, older)
            cache.set(key, result, 3600)
        request.session["last_scene"] = {k:result[k] for k in ("lat","lon","timestamp","ndvi","scene","valid_percent")}
        return JsonResponse(result)
    except ValueError:
        return error("Enter valid coordinates and a half-width of 50–500 metres.")
    except sat.NoUsableImagery as exc:
        return error(str(exc), 422)
    except sat.SatelliteServiceError as exc:
        return error(str(exc), 502)


@require_http_methods(["GET"])
@authenticated
def disease_status(request):
    try:
        disease._session()
    except disease.ModelUnavailable as exc:
        return JsonResponse({"ready":False, "message":str(exc)})
    return JsonResponse({"ready":True, "model":disease.MODEL_ID, "classes":len(disease.LABELS)})
