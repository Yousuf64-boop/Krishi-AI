# Sentinel-2 history in 2.6

Open **Satellite Monitoring** and choose **Load selected area history** after selecting a point. The authenticated endpoint `GET /api/v1/satellite/history?lat=23.185&lon=88.215&radius=200` uses public Earth Search and Sentinel-2 L2A assets. No OAuth token is needed. Radius is half the side of a square in metres (50–500).

The last 42 complete UTC days are split into six seven-day windows. Among the first 100 matching items, the service selects the scene with the lowest tile cloud estimate per window, breaking ties in favour of the newest. Tile cloud cover may differ from conditions at the field. The reader calculates mean pixel NDVI from red and near-infrared reflectance over valid land. It applies the same quality thresholds as individual scenes. Missing, masked or failed windows stay empty. Change is the difference between the two most recent valid observations, which can be more than a week apart. These are individual acquisitions. The optional Copernicus API below aggregates weekly mosaics.

The [saved West Bengal example](backend/krishiai_backend/predictor/data/sentinel_history.json) contains modified Copernicus Sentinel data (2026) via [Earth Search](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a). It covers 4 November through 15 December 2026, including scene IDs, UTC times and valid fractions. Use `sample=1` to read it offline. Live requests never substitute archived readings.

# Monitoring in 2.4

[Single-acquisition NDVI and the leaf evaluation](PRESENTATION.md) supplement the weekly service documented below. No key is needed for individual Earth Search scenes. The two saved scenes are explicitly labelled. Weekly mosaics still require OAuth. Maize disease names are withheld after testing identified unreliable results for unsupported blight. The model download now checks the exact SHA-256 digest.

## Prior monitoring setup and weekly API


## 1. Run or upgrade

Use the root `.env.example` as a reference. If upgrading a working 2.0 installation, preserve its existing `.env`, database volume, Compose project name and secret values; add the new variables. Back up PostgreSQL before migrating. Fresh installations follow README.md.

```bash
docker compose up --build -d
docker compose ps
docker compose logs api
```

The API image defaults to downloading the actual published ONNX weights during its build. The model is not included in this ZIP. Internet access to the package registry and Hugging Face is required at build time; inference subsequently runs locally without an AI API key. The build intentionally fails if the model cannot be retrieved or fails the smoke test. To run the core app without disease screening, set `INSTALL_DISEASE_MODEL=false` in root `.env` and rebuild; scans then return an explicit 503. For local non-Docker development, install requirements, set `DISEASE_MODEL_PATH` to a writable absolute path in the shell and backend `.env`, and run `python backend/download_disease_model.py` from the repository root. Do not load untrusted model files.

## 2. Satellite NDVI

1. Create an account at https://dataspace.copernicus.eu/ and create an OAuth client in the Sentinel Hub dashboard: https://shapps.dataspace.copernicus.eu/ . Review available quotas and terms.
2. Add `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET` to the root `.env` (server-side only). Do not commit or paste credentials in browser code.
3. `docker compose up -d --force-recreate api`.
4. Sign in, open **Satellite intelligence**, select an agricultural location on the map, choose a 50–500 m sampling half-width and retrieve observations.

The service sends a bounded square around the selected point and requests 42 completed UTC days, aggregated into six 7-day intervals using Sentinel-2 L2A surface reflectance. Pixel NDVI = (B08 − B04)/(B08 + B04). The SCL filter retains classes 4 (vegetation) and 5 (bare land), excludes water, cloud, shadow, snow and uncertain classes, and requires a positive band sum. A period must have at least 5 valid samples and 30% valid pixels. The API returns mean, range, standard deviation, coverage and change from the previous usable period. Missing periods are omitted; weekly interval dates are not acquisition timestamps. Nominal sample spacing is approximately 10 m; scene classification is coarser. This is a sampled square, not a surveyed polygon. NDVI does not directly measure disease, moisture, yield or a crop-health percentage. The separate scene endpoint supplies a grid. Neither endpoint segments field boundaries. The UI map rectangle represents the sampled area. Cache is shared across identical coordinates for six hours; OAuth tokens are cached until shortly before expiry. No mock NDVI is returned.

Provider documentation: https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Statistical.html and https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Overview/Authentication.html

## 3. Disease screening

Model: Wambugu Kinyua's crop_leaf_diseases_vit, exported as ONNX. Use the fixed revision `72c3499e00355c651b534bd5eb8b90f35f015da4` and original full-precision 22.3 MB checkpoint. Model repository: https://huggingface.co/wambugu71/crop_leaf_diseases_vit_onnx ; original training model and config: https://huggingface.co/wambugu71/crop_leaf_diseases_vit . The ONNX repository is marked MIT; the upstream metadata says MIT while its narrative card says Apache 2.0. Confirm the applicable license and dataset permissions before commercial redistribution. No independent validation accuracy is claimed by KrishiAI.

| Crop | Supported disease classes | Other class |
| --- | --- | --- |
| Rice | Brown spot, leaf blast | Healthy |
| Wheat | Brown rust, yellow rust | Healthy |
| Maize | Common rust, gray leaf spot | Healthy |
| Potato | Early blight, late blight | Healthy |
| Other | — | Invalid |

The exact checkpoint config contains 13 output classes. Upload a clear photograph of a single leaf as JPEG, PNG or WebP, up to 5 MB, between 64 px on each side and 16 megapixels total. Pillow verifies decoding, rejects animated/oversized files and corrects EXIF orientation. RGB is resized to 224×224 using bilinear interpolation and normalized from 0–255 to [-1,1], as specified in the source preprocessor configuration. ONNX Runtime performs CPU inference; an upload is not sent to a third-party classifier. Results (not images) are persisted to the authenticated user's history. Django may temporarily spool larger uploads to disk. The result is withheld unless the top crop agrees with the selected crop, the class is not Invalid, the softmax score is at least 70%, and the margin over runner-up is at least 15 points. These heuristic thresholds are not calibrated, and high confidence does not guarantee correctness. Consult agricultural extension services before treatment. No pesticide prescriptions or fabricated severity percentages are returned.

## 4. API contracts

All requests require an authenticated session. POST requests also require the CSRF cookie/token. The same-origin React application handles them automatically.

| Method | Path | Parameters |
| --- | --- | --- |
| GET | `/api/v1/satellite` | `lat`, `lon`, `radius` (optional, defaults to 100 m) |
| POST | `/api/v1/disease/predict` | multipart `image`, `crop` = Rice, Wheat, Corn or Potato |
| GET | `/api/v1/disease/history` | latest 30 scans belonging to the signed-in user |

Errors: 400 malformed coordinates/image/crop, 401 unauthenticated, 403 CSRF failure, 422 no usable imagery, 429 quota/rate limit, 502 satellite provider failure, 503 provider/model not configured. The satellite endpoint allows 12 calls/minute/account and scan endpoint 6/minute/account; provider quotas and capacity may require additional global limits.

## 5. Acceptance checks before public use

- Run `python manage.py test predictor` inside the backend container; run frontend CI/build. Verify the model smoke check during build and record its printed SHA256.
- Verify `/api/v1/ready`, sign in, request satellite statistics for an actual known field and compare the interval, coverage and NDVI with Copernicus Browser or an independently calculated same-area product. Check no-credential and cloudy-location behavior.
- Upload labeled, independently sourced field photographs of supported healthy and diseased leaves, invalid inputs, unsupported crops, crop mismatches, and low-quality images. Confirm the predictions and abstention behavior; measure local class-level precision/recall before use in production. The build smoke test only verifies tensor compatibility, not accuracy.
- Verify different users cannot see each other's scan records; POST without CSRF fails. Check corrupt files, oversized uploads and rate limiting. Confirm no uploaded photo is retained in application storage.
- Existing farm/recommendation flows remain present; validate all existing acceptance gates in VERIFICATION.md. This is a deployment-configured release candidate, not a verified live deployment.
