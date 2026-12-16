"""Build a dated, server-owned snapshot. Live context never modifies model features."""

import json
import os
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from time import monotonic

import requests
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods
from django_ratelimit.decorators import ratelimit

from . import gemini, providers
from .models import DiseaseScan, Farm
from .services import disease_service as leaf
from .services import public_scene
from .services import satellite_service as sat
from .services.history import history
from .workspace import authenticated, body, error

HERE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def centres():
    return json.loads((HERE / "regional/centres.json").read_text())


def resolve_context(user, key, settings):
    """Only explicitly selected, owner-scoped farm and scan IDs are accepted."""
    if not isinstance(settings, dict) or set(settings) - {"farm", "scan"}:
        raise ValueError("Invalid field settings.")
    farm_id, scan_id = settings.get("farm"), settings.get("scan")
    for pk in (farm_id, scan_id):
        if pk is not None and (type(pk) is not int or not 0 < pk < 2**63):
            raise ValueError("Invalid selection.")
    lat, lon = centres()[key]
    point = {"name": "District reference point", "lat": lat, "lon": lon, "farm": None}
    if farm_id is not None:
        farm = Farm.objects.filter(owner=user, pk=farm_id).first()
        if not farm:
            raise ValueError("Field unavailable.")
        point = {
            "name": farm.name,
            "lat": farm.latitude,
            "lon": farm.longitude,
            "farm": farm.pk,
            "area": float(farm.area),
        }
    sat.bounds(point["lat"], point["lon"], 100)
    result = {"point": point}
    if scan_id is not None:
        scan = DiseaseScan.objects.filter(owner=user, pk=scan_id).first()
        if not scan:
            raise ValueError("Scan unavailable.")
        screened = leaf.for_display(scan.result)
        result["scan"] = {
            "crop": screened.get("crop"),
            "condition": screened.get("condition"),
            "date": scan.created_at.date().isoformat(),
        }
    return result


def remember(request, trend):
    if trend and trend.get("series"):
        request.session["last_scene"] = {
            k: trend["series"][-1][k]
            for k in ("lat", "lon", "timestamp", "ndvi", "scene", "valid_percent")
        }


@require_GET
@authenticated
@ratelimit(key="user", rate="6/m", method="GET", block=False)
def trend(request):
    if getattr(request, "limited", False):
        return error("Please wait before loading more satellite history.", 429)
    if request.GET.get("sample") == "1":
        return JsonResponse(json.loads((HERE / "data/sentinel_history.json").read_text()))
    try:
        lat, lon = providers.coords(request)
        data = history(lat, lon, int(request.GET.get("radius", "100")))
        remember(request, data)
        return JsonResponse(data)
    except ValueError:
        return error("Use a supported point and a sampling half-width of 50–500 m.")
    except sat.NoUsableImagery as exc:
        return error(str(exc), 422)
    except sat.SatelliteServiceError as exc:
        return error(str(exc), 502)


def unwrap(response):
    data = json.loads(response.content)
    if response.status_code != 200:
        raise ValueError("Data unavailable")
    return data


def get_context(key, lat, lon, state):
    if key == "satellite":
        return history(lat, lon, 100)
    if key == "weather":
        w = unwrap(providers.weather_at(lat, lon))
        c = w["current"]
        return {
            "temp": float(c["temp"]),
            "humidity": float(c["humidity"]),
            "rain": int(c["rain_probability"]),
            "condition": str(c["condition"])[:85],
            "observed": w["observed_at"],
        }
    if key == "soil":
        ph = float(unwrap(providers.soil_at(lat, lon))["ph"])
        if not 0 <= ph <= 14:
            raise ValueError("Invalid soil response")
        return {"ph": ph}
    if key == "market":
        return unwrap(providers.market_for(state))
    raise ValueError("Unknown source")


def collect(request, info, state):
    lat, lon = info["point"]["lat"], info["point"]["lon"]
    ready = configured()
    jobs = {}
    failures = {}
    pool = ThreadPoolExecutor(max_workers=4)
    for key in ("weather", "soil", "market", "satellite"):
        if ready[key]:
            jobs[key] = pool.submit(get_context, key, lat, lon, state)
        else:
            failures[key] = "Missing credentials"
    wait(jobs.values(), timeout=43)
    pool.shutdown(wait=False, cancel_futures=True)
    for key, task in jobs.items():
        if not task.done() or task.cancelled():
            failures[key] = "Timed out"
            continue
        try:
            data = task.result()
            json.dumps(data, allow_nan=False)
            if key == "market":
                if not data:
                    failures[key] = "No market records returned"
                    continue
                data = data[:100]
            info[key] = data
        except sat.NoUsableImagery:
            failures[key] = "No usable land observations"
        except sat.SatelliteServiceError:
            failures[key] = "Satellite data unavailable. Retry in Satellite Monitoring."
        except Exception:  # noqa: BLE001 - isolate third-party adapter failures
            # Never expose upstream URLs, request headers or provider response bodies.
            failures[key] = "Provider unavailable"
    remember(request, info.get("satellite"))
    info["unavailable"] = failures
    info["assembled"] = datetime.now(UTC).isoformat()
    return info


def configured():
    def has(*names):
        return all(os.getenv(k, "").strip() for k in names)

    return {
        "gemini": has("GEMINI_API_KEY"),
        "weather": has("OPENWEATHER_API_KEY"),
        "market": has("DATA_GOV_API_KEY", "DATA_GOV_RESOURCE_ID"),
        "satellite": True,
        "soil": True,
        "cdse": sat.configured(),
        "disease": True,
    }


def probe(key):
    if key == "gemini":
        r = requests.get(
            gemini.endpoint(), headers=gemini.headers(), timeout=8, allow_redirects=False
        )
        r.raise_for_status()
        if "generateContent" not in r.json()["supportedGenerationMethods"]:
            raise ValueError("No chat support")
        return "Model metadata available. Generation quota untested."
    if key == "cdse":
        sat._token()
        return "OAuth token available"
    if key == "satellite":
        r = requests.get(
            public_scene.SEARCH, params={"collections": "sentinel-2-l2a", "limit": 1}, timeout=10
        )
        r.raise_for_status()
        if not r.json()["features"]:
            raise ValueError("No catalogue result")
        return "Earth Search catalogue reachable"
    if key == "disease":
        leaf._session()
        return "Local ONNX session loaded"
    data = get_context(key, 23.185, 88.215, "West Bengal")
    return "Data returned" if data else "Connected, no records returned"


@require_http_methods(["GET", "POST"])
@authenticated
@ratelimit(key="user", rate="18/m", method="POST", block=False)
def connections(request):
    ready = configured()
    if request.method == "GET":
        return JsonResponse(ready)
    if getattr(request, "limited", False):
        return error("Please wait before repeating these checks.", 429)
    service = body(request).get("service")
    if not isinstance(service, str) or service not in ready:
        return error("Unknown provider.")
    if not ready[service]:
        return JsonResponse({"status": "unconfigured", "detail": "Missing server credentials"})
    start = monotonic()
    try:
        detail = probe(service)
        status = "ok"
    except requests.HTTPError as exc:
        detail = (
            f"Provider returned HTTP {exc.response.status_code}"
            if exc.response is not None
            else "Request failed"
        )
        status = "error"
    except Exception:  # noqa: BLE001 - redact third-party adapter errors
        detail = "Check service availability and configuration"
        status = "error"
    return JsonResponse(
        {
            "status": status,
            "detail": detail,
            "ms": round((monotonic() - start) * 1000),
            "checked": datetime.now(UTC).isoformat(),
        }
    )
