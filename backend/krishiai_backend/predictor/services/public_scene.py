"""Read a small Sentinel-2 L2A window via public COG range requests, without an OAuth token."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from math import ceil
import re
from time import monotonic

import numpy as np
from pyproj import Transformer
import requests
import tifffile

from .satellite_service import bounds, NoUsableImagery, SatelliteServiceError

SEARCH = "https://earth-search.aws.element84.com/v1/search"
HOST = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/"
FILES = {"red":"B04.tif", "nir":"B08.tif", "scl":"SCL.tif"}


def byte_range(url, start, count, deadline):
    remaining = deadline - monotonic()
    if remaining <= 0 or count > 4_194_304 or count < 1:
        raise ValueError("Out of range")
    end = start + count - 1
    with requests.get(url, headers={"Range": f"bytes={start}-{end}"},
                      allow_redirects=False, stream=True, timeout=(12, min(18, remaining))) as resp:
        if resp.status_code != 206 or not resp.headers.get("Content-Range","").startswith(f"bytes {start}-{end}/"):
            raise ValueError("Range request refused")
        data = resp.raw.read(count)
        if len(data) != count:
            raise ValueError("Short image read")
        return data


def window(item, name, east, north, deadline):
    asset = item["assets"][name]
    url = asset["href"]
    if not url.startswith(HOST) or not re.fullmatch(r"[A-Za-z0-9_/]+/"+re.escape(FILES[name]), url[len(HOST):]):
        raise ValueError("Unknown asset")
    # Only the TIFF directory and intersecting tiles, never a whole 100 km image.
    with tifffile.TiffFile(BytesIO(byte_range(url, 0, 65536, deadline))) as src:
        page = src.pages[0]
        h, w = page.tilelength, page.tilewidth
        if not page.is_tiled or not (0 < h <= 1024 and 0 < w <= 1024) or page.samplesperpixel != 1:
            raise ValueError("Unexpected tile layout")
        left, top = page.tags["ModelTiepointTag"].value[3:5]
        dx, dy = page.tags["ModelPixelScaleTag"].value[:2]
        col = np.floor((east-left)/dx).astype(int)
        row = np.floor((top-north)/dy).astype(int)
        if col.min()<0 or row.min()<0 or col.max()>=page.imagewidth or row.max()>=page.imagelength:
            raise NoUsableImagery("Sampling area crosses the scene edge. Move the centre or reduce the width.")
        indices = (row//h) * ceil(page.imagewidth/w) + col//w
        tiles = np.unique(indices)
        if len(tiles)>4:
            raise ValueError("Window too large")
        out = np.empty(row.shape, dtype=float)
        for i in tiles.tolist():
            data = byte_range(url, page.dataoffsets[i], page.databytecounts[i], deadline)
            pixels = page.decode(data, i)[0].reshape(h,w)
            mask = indices == i
            out[mask] = pixels[row[mask]%h, col[mask]%w]
    if name == "scl":
        return out
    band = asset["raster:bands"][0]
    out[out == band.get("nodata", 0)] = np.nan
    # Earth Search flags COGs whose BOA offset was already applied during conversion.
    offset = 0 if item["properties"].get("earthsearch:boa_offset_applied") else band["offset"]
    return out*band["scale"] + offset


def summarize(red, nir, scl):
    valid = np.isin(scl, [4,5]) & (red >= 0) & (nir >= 0) & ((red+nir)>0)
    valid &= np.isfinite(red) & np.isfinite(nir)
    if valid.sum() < 5 or valid.mean() < .30:
        raise NoUsableImagery("Too few clear land pixels. Try an earlier scene or a different area.")
    values = (nir[valid]-red[valid])/(nir[valid]+red[valid])
    grid = np.full(red.shape, None, dtype=object)
    grid[valid] = values.round(3)
    return {"ndvi": round(float(values.mean()),4), "min": round(float(values.min()),4),
            "max": round(float(values.max()),4), "grid":grid.tolist(),
            "valid_pixels":int(valid.sum()), "sample_pixels":int(valid.size),
            "valid_percent":round(float(valid.mean()*100),1)}


def retrieve(lat, lon, radius, older=False):
    box = bounds(lat,lon,radius)
    params = {"collections":"sentinel-2-l2a","bbox":",".join(map(str,box)), "limit":20}
    deadline = monotonic() + 38
    try:
        response = requests.get(SEARCH, params=params, timeout=(10,12))
        response.raise_for_status()
        items = sorted(response.json()["features"], key=lambda i:i["properties"]["datetime"], reverse=True)
        by_date = {}
        for item in items:
            by_date.setdefault(item["properties"]["datetime"][:10], item)
        choices = list(by_date.values())
        if not choices or (older and len(choices)<2):
            raise NoUsableImagery("No matching acquisition found.")
        item = choices[1 if older else 0]
        return read_item(item, lat, lon, radius, box, deadline)
    except (requests.RequestException, KeyError, ValueError, IndexError, TypeError,
            RuntimeError, OSError, ArithmeticError) as exc:
        raise SatelliteServiceError("Scene retrieval failed. Retry or select a different acquisition.") from exc


def read_item(item, lat, lon, radius, box, deadline):
    props = item["properties"]
    transform = Transformer.from_crs(4326, props.get("proj:epsg") or props["proj:code"], always_xy=True)
    x,y = transform.transform(lon,lat)
    size = round(2*radius/10)
    centres = (np.arange(size)+.5-size/2)*10
    east,north = np.meshgrid(x+centres, y-centres)
    with ThreadPoolExecutor(max_workers=3) as pool:
        bands = list(pool.map(lambda name: window(item,name,east,north,deadline), FILES))
    return {**summarize(*bands), "scene":item["id"], "timestamp":props["datetime"],
            "source":"Copernicus Sentinel-2 L2A via Earth Search", "bounds":box,
            "lat":lat,"lon":lon,"radius_m":radius}
