"""Authenticated, throttled satellite and disease endpoints."""
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django_ratelimit.decorators import ratelimit
from .workspace import authenticated, error
from .services import satellite_service as sat, disease_service as disease
from .models import DiseaseScan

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
    scan=DiseaseScan.objects.create(owner=request.user,result=result)
    return JsonResponse({'id':scan.pk,'created_at':scan.created_at.isoformat(),**result})

@require_http_methods(['GET'])
@authenticated
def disease_history(request):
    return JsonResponse({'scans':[{'id':s.pk,'created_at':s.created_at.isoformat(),**s.result} for s in DiseaseScan.objects.filter(owner=request.user).order_by('-created_at')[:30]]})
