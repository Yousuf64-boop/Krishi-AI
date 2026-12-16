# KrishiAI

[![KrishiAI CI](https://github.com/Yousuf64-boop/Krishi-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Yousuf64-boop/Krishi-AI/actions/workflows/ci.yml)
[Run locally](#run-locally) · [Try the demo](#try-the-demo) · [Model results](#model-results) · [Download CSV](https://raw.githubusercontent.com/Yousuf64-boop/Krishi-AI/main/backend/krishiai_backend/predictor/regional/india_crops.csv) · [Presentation guide](PRESENTATION.md)

KrishiAI is an agricultural decision support application for India. Choose a district and season, adjust the soil and weather assumptions, and see which crops historically occupied the most planted area under similar conditions. You can also inspect satellite imagery, screen leaf photos and keep field records in one dashboard.

**Version 2.5** uses 34,344 district–year–season observations from 651 districts, covering 59 crop labels and six seasons between 1997 and 2014. The regional model estimates historical planting patterns. A high score does not establish that a crop will thrive on a particular farm.

## Run locally

Install **Python 3.12 or 3.13** and **Node.js 22.12+ or 24** with npm. The first launch needs internet access. You can explore the regional model without API keys.

Clone the repository or [download and extract the ZIP](https://github.com/Yousuf64-boop/Krishi-AI/archive/refs/heads/main.zip). Run the launcher from the folder containing `demo.py`.

**Windows PowerShell**

```powershell
git clone https://github.com/Yousuf64-boop/Krishi-AI.git
Set-Location Krishi-AI
py -3.12 demo.py
```

If you installed Python 3.13, use `py -3.13 demo.py`. If you downloaded the ZIP, open PowerShell in the extracted folder and run only the launcher command.

**Linux or macOS**

```bash
git clone https://github.com/Yousuf64-boop/Krishi-AI.git
cd Krishi-AI
python3 demo.py
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173) when Vite starts and register a local account. Press **Ctrl+C** to stop both servers.

The [launcher](demo.py) creates a Python environment in `.demo/`, installs dependencies, prepares SQLite, downloads and verifies the leaf model, then starts Django and Vite. After a dependency update, append `--setup` to the launcher command. Keep this development setup on your own computer.

## Try the demo

1. Open **Crop Recommendation → Regional model**. Select **West Bengal → Nadia → Kharif**. Review the historical crop leaders and leave the seasonal inputs at their medians.
2. Click **Rank crops**. The first request may take a few seconds while the server fits the models. Switch to **Rabi**, leave its new medians in place and repeat.
3. Ask **KrishiBot** “Why that crop?” to see how the models contributed to your latest ranking.
4. Open **Model evidence** and switch from **Random rows** to **Unseen districts**. Select a crop to inspect its recall. Use **Download CSV** to examine the underlying records.

With the bundled data and default inputs, the Nadia example gives these results.

| Season | First-ranked crop | Random Forest | K-nearest neighbours | Combined score |
| --- | --- | ---: | ---: | ---: |
| Kharif | Jute | 81.73% | 100.00% | **87.82%** |
| Rabi | Rapeseed and mustard | 31.79% | 58.18% | **40.59%** |

The combined score gives Random Forest twice the weight of K-nearest neighbours (KNN). It measures model preference for a crop label. The application makes no estimate of the probability of a successful harvest.

## Model results

### Regional model

Each record identifies the eligible crop with the largest reported planted area in one district, year and season. The model uses **12 numerical features plus season**. These include soil properties, elevation, solar radiation, wind, temperature, humidity and rainfall. The district selects a historical profile and determines which observations to hold out. District names, coordinates, crop years and planted areas stay out of the predictor matrix.

An 80-tree Random Forest and a distance-weighted 17-neighbour classifier produce the scores. For an interactive ranking, the server fits both on the training fold that excludes the selected district. Changing a field on the form creates a scenario using the remaining historical medians.

| How the soft vote was tested | Correct / tested | Accuracy | Macro F1 |
| --- | ---: | ---: | ---: |
| Random rows, five folds | 27,554 / 34,344 | 80.23% | 42.72% |
| **Unseen districts, five folds** | **23,456 / 34,344** | **68.30%** | **25.43%** |
| Unseen states and territories, five folds | 17,521 / 34,344 | 51.02% | 10.80% |
| Train through 2011, test on 2012–2014 | 3,655 / 4,968 | 73.57% | 39.53% |

**Why the split matters.** Random splits allow the same district to appear in training and testing. Holding out whole districts reduced accuracy by 11.93 percentage points. Accuracy also gives common crops more influence. When each crop counted equally, macro F1 was 25.43% on unseen districts, and the model missed every example of 25 of the 59 labels.

The time test uses observed seasonal weather. Pre-sowing forecasts and farm-level outcomes still need separate evaluation.

[Data preparation and sources](REGIONAL-DATA.md) · [Validation results by crop](backend/krishiai_backend/predictor/regional/validation.json) · [Feature list and checksums](backend/krishiai_backend/predictor/regional/manifest.json)

### NPK benchmark

The **NPK benchmark** tab keeps the earlier 2,200-row, 22-crop experiment available. Its seven inputs are nitrogen, phosphorus, potassium, pH, temperature, rainfall and humidity. The 300-tree Random Forest correctly classified 437 of 440 held-out examples (99.32%).

The two datasets answer different questions. The regional table lacks phosphorus and potassium, and its nitrogen measurement is total soil nitrogen. The app keeps the datasets separate. The 99.32% result applies only to the smaller [benchmark](backend/krishiai_backend/predictor/model_benchmark.json).

## Explore the dashboard

| Module | What you can do | What to keep in mind |
| --- | --- | --- |
| Satellite Monitoring | Select a location and compare two Sentinel-2 acquisitions using the Normalized Difference Vegetation Index (NDVI). | Grey cells are masked. Greenness alone cannot establish disease, moisture stress or yield. |
| Disease Detection | Upload a single rice, wheat, maize or potato leaf as JPEG, PNG or WebP, up to 5 MB. The Vision Transformer runs locally on the CPU. | Screening has limited class coverage. The app saves results and discards the photo after processing. |
| KrishiBot | Ask about your latest crop ranking, leaf scan, pending tasks or last live satellite scene. | Account lookups run in Django. Optional local AI summaries cover selected general guidance. |
| Farm Workspace | Register fields, schedule tasks, compare profit scenarios and export rankings. | Task dates appear in the dashboard. Push reminders are unavailable. |
| Farm Ledger | Record income and expenses in INR, filter by date and export transactions. | Cash flow excludes unpaid amounts, inventory and depreciation. |
| Weather, Soil Health and Market Prices | Inspect forecasts, mapped soil pH and dated market records when providers are available. | Check dates and coverage before using observations. Soil pH is a mapped estimate. |

**Where leaf screening failed.** In a [771-image maize test](backend/krishiai_backend/predictor/leaf_study.json), the model matched all 574 images from supported classes but assigned incorrect labels to all 197 northern leaf blight images. That disease falls outside the model’s classes. KrishiAI therefore withholds specific maize disease names. Possible overlap with training images also limits what this test establishes.

On mobile, open **More** to reach the ledger, monitoring and research pages. Some interface text is available in Bengali and Hindi. The new regional views use English.

For a presentation without reliable internet, rehearse once online. The regional CSV, model evidence, two saved Sentinel-2 scenes, installed leaf model and saved account records remain available locally. Fresh satellite imagery, map tiles and provider requests need a connection.

## Architecture

```mermaid
flowchart TD
  UI["React, TypeScript and Vite"] -->|"Same-origin API"| API["Django"]
  API --> Rank["Regional and NPK models"]
  API --> Monitor["Field monitoring"]
  API --> Account["Accounts and farm records"]
  API --> Bot["KrishiBot"]
  Rank --> Data["CSV datasets and scikit-learn"]
  Monitor --> Earth["Sentinel-2 and provider APIs"]
  Monitor --> Leaf["ONNX leaf model"]
  Account --> DB["SQLite or PostgreSQL"]
  Bot --> Notes["Account lookups and crop notes"]
  Bot -.-> Ollama["Optional local Ollama"]
```

The local launcher uses SQLite and an in-process cache. [Docker Compose](compose.yaml) runs the Django application with Gunicorn, PostgreSQL and Redis. Caddy serves the frontend and forwards API requests to Django.

| Area | Start here |
| --- | --- |
| Dashboard pages and API client | [Pages](frontend/src/pages) · [Services](frontend/src/services) |
| Regional data, training and evaluation | [Regional model](backend/krishiai_backend/predictor/regional) |
| Satellite, soil and disease processing | [Backend services](backend/krishiai_backend/predictor/services) |
| Accounts, history and chat | [Workspace](backend/krishiai_backend/predictor/workspace.py) · [Assistant](backend/krishiai_backend/predictor/assistant.py) |
| Deployment and checks | [Deployment scripts](deploy) · [GitHub Actions](.github/workflows/ci.yml) |

## Optional services

For the local launcher, copy [the backend environment template](backend/krishiai_backend/.env.example) to `backend/krishiai_backend/.env` if you need provider credentials. Compose uses [the root template](.env.example) and a root `.env`. Keep secrets out of the frontend and Git. Restart the relevant server after changes.

| Service | Configuration |
| --- | --- |
| Single Sentinel-2 scenes | Earth Search uses public imagery without a key. A live request sends the selected bounding box to the catalogue. |
| Weekly NDVI trend | Set `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET` for the Copernicus Statistical API. |
| Weather | Set `OPENWEATHER_API_KEY` for current conditions and forecasts. |
| Market prices | Set `DATA_GOV_API_KEY` and `DATA_GOV_RESOURCE_ID` for the daily mandi price resource. |
| Leaf screening | The launcher verifies the ONNX checkpoint. If download fails, restart online to retry. Other local modules remain usable. |
| Optional AI summaries | Start a trusted local Ollama server and set `OLLAMA_MODEL` to an installed model. Override `OLLAMA_URL` if needed. Leave the model blank for retrieval only. |

See the [monitoring guide](MONITORING.md) for supported classes, image preprocessing, model attribution, cloud masking and provider setup.

## Development and deployment

<details>
<summary><strong>Run the frontend and backend separately</strong></summary>

From the repository root, create a Python environment for the backend.

```bash
cd backend
python -m venv .venv
# Linux or macOS
source .venv/bin/activate
# Windows PowerShell uses .\.venv\Scripts\Activate.ps1 instead
python -m pip install -r requirements.txt
cd krishiai_backend
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

In a second terminal, start the frontend from the repository root.

```bash
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Vite proxies `/api/v1` to Django. For manual leaf model installation, follow [MONITORING.md](MONITORING.md).

</details>

<details>
<summary><strong>Run with Docker Compose v2</strong></summary>

1. Copy `.env.example` to `.env` in the repository root. In PowerShell, use `Copy-Item .env.example .env`.
2. Run the following command twice. Use separate outputs for `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD`.

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

3. Start the stack and check the services.

```bash
docker compose up --build -d
docker compose ps
curl http://localhost/api/v1/ready
```

Open [http://localhost](http://localhost). Readiness should return `{"status":"ready"}`. If startup fails, inspect `docker compose logs --tail=100 api web`. The default image downloads the leaf checkpoint during the build. Set `INSTALL_DISEASE_MODEL=false` and rebuild to run without leaf screening.

Stop with `docker compose down`. Adding `-v` removes the database volume.

</details>

<details>
<summary><strong>Configure HTTPS, upgrade or back up an existing installation</strong></summary>

For a single-host deployment, point the domain at the host and allow inbound traffic on ports 80 and 443. Replace the example hostname in the root `.env`.

```dotenv
SITE_ADDRESS=krishiai.example.com
DJANGO_ALLOWED_HOSTS=krishiai.example.com,localhost
DJANGO_SECURE_SSL_REDIRECT=true
CSRF_TRUSTED_ORIGINS=https://krishiai.example.com
```

Caddy handles TLS. The readiness probe uses the first allowed hostname. Keep the backend, Redis and PostgreSQL off public ports. Enable `TRUST_CADDY_PROXY` only when Caddy is the sole route to the backend. The current account flow lacks email verification, password recovery and multi-factor authentication.

Before upgrading, preserve the existing Compose project name, database volume, Django secret and database credentials. Run the backup helper from the existing installation with a new destination path. Use Linux or WSL for these shell scripts.

```bash
mkdir -p "$HOME/secure-backups"
chmod 700 "$HOME/secure-backups"
sh deploy/backup.sh "$HOME/secure-backups/krishiai-before-upgrade.dump"
```

The helper checks the dump’s table of contents and refuses to overwrite an existing file. Protect backups as private data. Keep credentials and configuration separately. Test recovery against a disposable database with its application server stopped.

```bash
docker compose exec -T db sh -c 'createdb -U "$POSTGRES_USER" krishiai_restore_test'
docker compose exec -T db sh -c 'pg_restore --exit-on-error --no-owner --no-acl -U "$POSTGRES_USER" -d krishiai_restore_test' < "$HOME/secure-backups/krishiai-before-upgrade.dump"
```

After updating the source, rebuild the stack, check service health and run `sh deploy/smoke.sh https://your-domain.example`. Confirm account isolation and provider behaviour before public use.

</details>

<details>
<summary><strong>API quick reference</strong></summary>

The base path is `/api/v1`. Browser clients use Django session cookies. Fetch `GET /auth/csrf` first and use the current `csrftoken` cookie value for the `X-CSRFToken` header on writes. Refresh the token after signing in. See the [route definitions](backend/krishiai_backend/predictor/urls.py) for all endpoints.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/ready`, `/health` | Readiness and model metadata |
| POST | `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/password` | Account and session management |
| GET / POST | `/auth/me`, `/farms` | Profile and field records |
| GET | `/regional/options`, `/regional/profile`, `/regional/data.csv` | District choices, historical features and training CSV |
| POST | `/regional/rank`, `/crops/recommend` | Regional ranking and NPK benchmark, respectively |
| GET | `/research`, `/history` | Evaluation results and recent user rankings |
| GET | `/satellite/scene`, `/satellite` | Individual acquisitions and weekly statistics |
| GET | `/disease/status`, `/disease/history` | Leaf model readiness and saved results |
| POST | `/disease/predict` | Multipart fields `image` and `crop` |
| GET | `/weather`, `/soil`, `/market/prices` | Provider data |
| POST | `/assistant` | Question and source-labelled reply |
| POST | `/farms/{id}/tasks`, `/tasks/{id}` | Create tasks or update completion |
| GET / POST | `/farms/{id}/ledger` | Filter ledger entries or add a transaction |
| POST | `/ledger/{id}/delete`, `/farms/{id}/delete` | Delete an owned transaction or field |

Each field supports up to 2,000 ledger entries. Use inclusive `start` and `end` dates in `YYYY-MM-DD` format. For new entries, send `date`, `kind`, `category`, a positive INR `amount` with at most two decimal places, and an optional `note`. See [allowed categories](backend/krishiai_backend/predictor/ledger_core.py). The server blocks deletion of fields with financial records. Export the ledger before removing entries.

For example, send this JSON body to `POST /api/v1/regional/rank` after signing in to rank crops for Nadia using 1,000 mm of seasonal rainfall.

```json
{
  "district": "19_336",
  "season": "Kharif",
  "features": { "rainfall_mm": 1000 }
}
```

</details>

<details>
<summary><strong>Run tests and reproduce results</strong></summary>

From the repository root with the backend Python environment active, run the same application checks as CI.

```bash
cd backend/krishiai_backend
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test predictor
cd ../../frontend
npm ci
npm run build
```

From the repository root, run the following commands to recompute the model reports. They write results to disk. The regional evaluation uses the bundled CSV.

```bash
cd backend/krishiai_backend/predictor
python -m regional.evaluate
python benchmark_models.py
```

[REGIONAL-DATA.md](REGIONAL-DATA.md) explains how to rebuild the CSV from the pinned sources. [PRESENTATION.md](PRESENTATION.md) covers the separate leaf evaluation. The Compose smoke job skips the leaf download and live providers. [VERIFICATION.md](VERIFICATION.md) records earlier checks and deployment limitations.

</details>

## Data and model credits

The regional CSV adapts [priyanshupriyank04’s India District Crop Dataset](https://github.com/priyanshupriyank04/india-district-crop-dataset) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It combines [Government of India crop-area statistics](https://data.gov.in/resource/district-wise-season-wise-crop-production-statistics-1997), [ISRIC SoilGrids 2.0](https://soilgrids.org/) and [NASA POWER](https://power.larc.nasa.gov/). KrishiAI removed tied, incomplete and ambiguous records, selected features and rounded numerical values. See the [data notes](REGIONAL-DATA.md) for exact exclusions and attribution.

The archived vegetation grids contain modified Copernicus Sentinel data from 2026. Leaf screening uses [Wambugu Kinyua’s ONNX Vision Transformer](https://huggingface.co/wambugu71/crop_leaf_diseases_vit_onnx). Review the [checkpoint and dataset terms](MONITORING.md) before redistributing model weights.
