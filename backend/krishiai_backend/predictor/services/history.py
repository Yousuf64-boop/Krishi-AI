"""Keyless NDVI. At most one acquisition per trailing seven-day window."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError, as_completed
from datetime import UTC, datetime, timedelta
from time import monotonic

import requests
from django.core.cache import cache

from . import public_scene as scene
from .satellite_service import NoUsableImagery, SatelliteServiceError, bounds


def select(items, end):
    selected = {}
    for item in items:
        try:
            props = item["properties"]
            when = datetime.fromisoformat(props["datetime"])
            slot = (end - when - timedelta(microseconds=1)) // timedelta(days=7)
            if not 0 <= slot < 6:
                continue
            rank = (float(props.get("eo:cloud_cover", 100)), -when.timestamp())
            if slot not in selected or rank < selected[slot][0]:
                selected[slot] = (rank, item)
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
    return [selected[k][1] for k in sorted(selected)]


def _sample(item, lat, lon, radius, box, deadline):
    try:
        if monotonic() >= deadline:
            return None
        data = scene.read_item(item, lat, lon, radius, box, deadline)
        return {k: v for k, v in data.items() if k != "grid" and k != "bounds"}
    except NoUsableImagery:
        return {"masked": True}
    except (
        SatelliteServiceError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        requests.RequestException,
        OSError,
        ArithmeticError,
        IndexError,
    ):
        return None


def history(lat, lon, radius=100):
    box = bounds(lat, lon, radius)
    end = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=42)
    key = f"earth:history:1:{lat}:{lon}:{radius}:{end.date()}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    period = f"{start.date()}T00:00:00Z/{(end - timedelta(seconds=1)).date()}T23:59:59Z"
    deadline = monotonic() + 40
    params = {
        "collections": "sentinel-2-l2a",
        "bbox": ",".join(map(str, box)),
        "datetime": period,
        "limit": 100,
    }
    # Give transient catalogue failures one retry within the same scene budget.
    for attempt in range(2):
        try:
            res = requests.get(scene.SEARCH, params=params, timeout=(5, 10))
            res.raise_for_status()
            items = select(res.json()["features"], end)
            break
        except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
            retry = isinstance(exc, (requests.ConnectionError, requests.Timeout)) or (
                isinstance(exc, requests.HTTPError)
                and exc.response is not None
                and exc.response.status_code >= 500
            )
            if attempt or not retry or deadline - monotonic() < 18:
                raise SatelliteServiceError("Earth Search catalogue unavailable.") from exc
    if not items:
        raise NoUsableImagery("No indexed scenes in the last 42 complete days.")
    pool = ThreadPoolExecutor(max_workers=3)
    jobs = [pool.submit(_sample, i, lat, lon, radius, box, deadline) for i in items]
    results = []
    try:
        for job in as_completed(jobs, timeout=max(0, deadline - monotonic())):
            results.append(job.result())
    except TimeoutError:
        pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    series = sorted((r for r in results if r and not r.get("masked")), key=lambda s: s["timestamp"])
    masked = sum(1 for r in results if r and r.get("masked"))
    failed = len(items) - masked - len(series)
    if not series:
        if failed:
            raise SatelliteServiceError("Could not read the selected scenes. Retry later.")
        raise NoUsableImagery("No scenes passed the clear-land threshold in the last 42 days.")
    result = {
        "series": series,
        "from": str(start.date()),
        "to": str((end - timedelta(days=1)).date()),
        "masked": masked,
        "failed": failed,
        "empty": 6 - len(items),
        "bounds": box,
        "change": round(series[-1]["ndvi"] - series[-2]["ndvi"], 4) if len(series) > 1 else None,
    }
    cache.set(key, result, 300 if failed else 3600)
    return result
