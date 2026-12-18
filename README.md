# KrishiAI

[![KrishiAI CI](https://github.com/Yousuf64-boop/Krishi-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Yousuf64-boop/Krishi-AI/actions/workflows/ci.yml)
[Run locally](#run-locally) · [Try the demo](#try-the-demo) · [Model results](#model-results) · [Download CSV](https://raw.githubusercontent.com/Yousuf64-boop/Krishi-AI/main/backend/krishiai_backend/predictor/regional/india_crops.csv) · [Presentation guide](PRESENTATION.md)

KrishiAI is an agricultural decision support application for India. Choose a district and season, adjust the soil and weather assumptions, and see which crops historically occupied the most planted area under similar conditions. You can also inspect satellite imagery, screen leaf photos and keep field records in one dashboard.

**Version 2.6** uses 34,344 district–year–season observations from 651 districts, covering 59 crop labels and six seasons between 1997 and 2014. The regional model estimates historical planting patterns. A high score does not establish that a crop will thrive on a particular farm.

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

The [launcher](demo.py) creates a Python environment in `.demo/`, installs dependencies, prepares SQLite, downloads and verifies the leaf model, then starts Django and Vite. The launcher checks for dependency changes automatically. Use `py -3.12 demo.py --setup` on Windows to force a refresh. Keep this development setup on your own computer.

## Upgrading an existing installation

Stop the launcher, update the checkout and keep your existing database and private environment file. The new PDF renderer uses ReportLab. No database migration is needed for the 2.6 changes.

```powershell
git pull --ff-only
py -3.12 demo.py --setup
```

For Gemini, add the following lines to **`backend/krishiai_backend/.env`** before starting the launcher. Replace the placeholder locally. Docker Compose users should edit **`.env`** at the repository root and run `docker compose up -d --build`.

```dotenv
GEMINI_API_KEY=your_private_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

Set the model ID to a supported text model available to your project. Never commit your key or put it in a `VITE_` variable. You can leave `OLLAMA_MODEL` blank. Open **API connections → Check all** to see which providers are configured and which respond. The Gemini check reads model metadata. Send a short message in **AI Assistant → Gemini** to test generation and quota.

## Try the demo

1. Open **Crop Recommendation → Regional model**. Select **West Bengal → Nadia → Kharif**. Review the historical crop leaders and leave the seasonal inputs at their medians.
2. Choose **Geographic comparison** and click **Rank crops**. The first request fits the models. Switch to **With crop history** to include the last recorded crop leader. Switch to **Rabi** and repeat using its medians.
3. Ask **KrishiBot** “Why that crop?” to see how the models contributed to your latest ranking.
4. Open **Model evidence** and compare **Random rows**, **Unseen districts** and **With crop history**. Select a crop to inspect its recall. Use **Download CSV** to examine the underlying records.

### One-click analysis

1. Under **Crop Recommendation → Regional model**, choose a district and season. Pick a saved field in that district or use the displayed district reference point. Attach a saved leaf screen if relevant.
2. Click **Analyse farm**. The app saves the ranking with available weather, SoilGrids surface pH, Sentinel-2 history, state market prices and the selected leaf result. The location goes to the relevant data providers. Missing feeds are labelled. Current observations do not replace the historical seasonal inputs.
3. In **Compare ranked crops**, change either crop to compare its combined score, both component models and the recorded years it led. Expand **Show all contributions** for the SHAP breakdown.
4. **Download PDF** saves the ranking and top-crop explanation. An integrated analysis adds a second page of field observations. Re-download from **Farm Workspace → Recommendation history**. Reports use the original saved data. Re-run pre-2.6 rankings to create reports.

For a fast offline demonstration, **Rank crops** skips provider requests. **Satellite Monitoring** includes a separate six-observation West Bengal example. For fresh history, select a point on the map and click **Load selected area history**. No Copernicus credentials are required for this path.

### Voice and chat

Choose **AI Assistant → Gemini** and select English, বাংলা or हिन्दी. Press the microphone, speak, review the transcript and send. Click **Read aloud** on a reply. Use localhost or HTTPS and allow microphone access. Speech recognition, language availability and voices depend on the browser and device. Browser speech services may process audio online. Typing is always available.

Gemini streams replies through Django. Only your question and up to three previous completed Gemini exchanges in the selected language are sent as conversation context. Avoid sensitive details. **Farm records** answers account questions in English using Django, separate from Gemini. Review generated guidance with an agricultural professional.

### Example scores

With **Geographic comparison** and default inputs, Nadia gives these scores.

| Season | First-ranked crop | Random Forest | K-nearest neighbours | Combined score |
| --- | --- | ---: | ---: | ---: |
| Kharif | Jute | 86.64% | 100.00% | **91.09%** |
| Rabi | Rapeseed and mustard | 43.34% | 58.41% | **48.36%** |

The combined score gives Random Forest twice the weight of K-nearest neighbours (KNN). It measures model preference for a crop label. The application makes no estimate of the probability of a successful harvest.

## Model results

### Regional model

Each record identifies the eligible crop with the largest reported planted area in one district, year and season. Both methods start from **12 environmental features plus season**. These include soil properties, elevation, solar radiation, wind, temperature, humidity and rainfall. District IDs, crop years, current planted areas and current crop labels stay out of the predictor matrix.

Both methods use a **300-tree Random Forest and distance-weighted KNN with 17 neighbours**. The combined score weights the forest twice as heavily as KNN. Under **Crop Recommendation → Regional model → Ranking method**, choose one of the following.

- **Geographic comparison** uses the public district reference point and the environmental profile. It excludes the selected district from training. A saved field changes the observation point for external services only.
- **With crop history** uses the last recorded area leader for the district and season, plus historical medians or your scenario adjustments. It includes earlier records from the selected district. The dashboard illustrates a scenario after the archive ends in 2014. Current planting patterns need fresh data.

| Ranking method and test | Correct / tested | Accuracy | Macro F1 | Top 3 |
| --- | ---: | ---: | ---: | ---: |
| Geographic · unseen districts | 24,366 / 34,344 | 70.95% | 27.32% | 90.11% |
| Geographic · unseen states or territories | 18,217 / 34,344 | 53.04% | 12.95% | 77.47% |
| Geographic · random rows | 27,841 / 34,344 | 81.07% | 43.96% | 95.74% |
| Geographic · 2012–2014 with observed weather | 3,728 / 4,968 | 75.04% | 40.43% | 93.20% |
| With crop history · 2012–2014 | 4,173 / 4,968 | 84.00% | 52.13% | 92.91% |

**What the numbers mean.** Accuracy counts first choices. Top 3 counts cases where the actual leader appeared anywhere in the first three suggestions. The 81.07% random-row result allows a district to appear in training and testing. The corresponding unseen-district test scored 70.95%, with 24 of 59 crop labels missed entirely. Macro F1 gives each tested crop equal weight.

**Why compare with a simple rule?** The history model used data through 2011 to predict all 4,968 later observations without seeing their labels or weather. Its 84.00% accuracy was below the 84.88% achieved by repeating the last reported leader, with a training-majority fallback. Neither result measures transfer to new districts. Both tests reuse a historical dataset and need independent validation.

**How the scores are explained.** [Permutation SHAP](backend/krishiai_backend/predictor/regional/explain.py) estimates contributions for the combined vote of both classifiers. It uses 24 reproducible training examples from the same fold, one random feature order and its reverse for each example, and groups season indicators together. The location pair or previous-leader indicators form one additional group. The reference score plus the 14 effects in percentage points equals the scenario score before rounding. Correlated features and the sampled background affect the estimates. A contribution describes model behaviour and cannot establish cause and effect.

The geographic time test uses observed weather. The history test freezes all its inputs at the training cutoff. Neither test measures farm-level outcomes.

[Data preparation and sources](REGIONAL-DATA.md) · [Validation results by crop](backend/krishiai_backend/predictor/regional/validation.json) · [Feature list and checksums](backend/krishiai_backend/predictor/regional/manifest.json)

### Reinforcement learning

The regional dashboard also shows an experimental **LinUCB contextual bandit**. It learns to choose from the top five crops using simulated feedback. It receives one point when its choice matches the crop with the largest recorded planted area. The app uses fixed weights and collects no training feedback from farmers.

| Evaluation | RF + KNN soft vote | LinUCB on the shortlist |
| --- | ---: | ---: |
| Unseen districts | 70.95% | 70.84% |
| 2012–2014 with crop history | 84.00% | 83.84% |

The vote remains the default because it scored higher on all five tests. Try **Bihar → Saran → Kharif → Rank crops** with the default geographic settings to see a disagreement. Open **Model evidence** for correct counts, macro F1 and the effect of changing the training order.

[Experiment, dataset and reproduction steps](REINFORCEMENT-LEARNING.md) · [Learned policy](backend/krishiai_backend/predictor/regional/bandit.py) · [All five results](backend/krishiai_backend/predictor/regional/bandit.json)

### NPK benchmark

The **NPK benchmark** tab keeps the earlier 2,200-row, 22-crop experiment available. Its seven inputs are nitrogen, phosphorus, potassium, pH, temperature, rainfall and humidity. The 300-tree Random Forest correctly classified 437 of 440 held-out examples (99.32%).

The two datasets answer different questions. The regional table lacks phosphorus and potassium, and its nitrogen measurement is total soil nitrogen. The app keeps the datasets separate. The 99.32% result applies only to the smaller [benchmark](backend/krishiai_backend/predictor/model_benchmark.json).

## Explore the dashboard

| Module | What you can do | What to keep in mind |
| --- | --- | --- |
| Satellite Monitoring | Select a location and compare two Sentinel-2 acquisitions using the Normalized Difference Vegetation Index (NDVI). | Grey cells are masked. Greenness alone cannot establish disease, moisture stress or yield. |
| Disease Detection | Upload a single rice, wheat, maize or potato leaf as JPEG, PNG or WebP, up to 5 MB. The Vision Transformer runs locally on the CPU. | Screening has limited class coverage. The app saves results and discards the photo after processing. |
| KrishiBot | Ask about your latest crop ranking, leaf scan, pending tasks or last live satellite scene. | Account lookups run in Django. Gemini supports streamed conversation in three languages. Local summaries are optional. |
| Farm Workspace | Register fields, schedule tasks, compare profit scenarios and export rankings. | Task dates appear in the dashboard. Push reminders are unavailable. |
| Farm Ledger | Record income and expenses in INR, filter by date and export transactions. | Cash flow excludes unpaid amounts, inventory and depreciation. |
| Weather, Soil Health and Market Prices | Inspect forecasts, mapped soil pH and dated market records when providers are available. | Check dates and coverage before using observations. Soil pH is a mapped estimate. |

**Where leaf screening failed.** In a [771-image maize test](backend/krishiai_backend/predictor/leaf_study.json), the model matched all 574 images from supported classes but assigned incorrect labels to all 197 northern leaf blight images. That disease falls outside the model’s classes. KrishiAI therefore withholds specific maize disease names. Possible overlap with training images also limits what this test establishes.

On mobile, open **More** to reach the ledger, monitoring and research pages. Some interface text is available in Bengali and Hindi. The new regional views use English.

For a presentation without reliable internet, rehearse once online. The regional CSV, model evidence, two saved Sentinel-2 scenes, a dated six-week series, installed leaf model and saved account records remain available locally. Fresh satellite imagery, map tiles and provider requests need a connection.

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
  Bot -.-> Gemini["Opt-in Gemini chat"]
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
| Sentinel-2 scenes and six-week history | Earth Search uses public imagery without a key. A live request sends the selected bounding box to the catalogue. |
| Gemini | Set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` on the server. |
| Optional Copernicus weekly mosaics | Set `CDSE_CLIENT_ID` and `CDSE_CLIENT_SECRET` for the Copernicus Statistical API. |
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
| GET | `/satellite/scene`, `/satellite/history` | Public scenes and six-week history. Choose `lat`, `lon`, `radius` in metres or `sample=1` |
| GET | `/satellite` | Optional Copernicus weekly statistics |
| GET | `/reports/{id}.pdf` | Download the signed-in user's saved regional report |
| GET / POST | `/connections` | Configuration flags or an on-demand check using a `service` name |
| POST | `/assistant/stream` | Gemini chat with `question`, `language` and optional alternating `history` strings. Returns newline-delimited JSON |
| GET | `/disease/status`, `/disease/history` | Leaf model readiness and saved results |
| POST | `/disease/predict` | Multipart fields `image` and `crop` |
| GET | `/weather`, `/soil`, `/market/prices` | Provider data |
| POST | `/assistant` | Question and source-labelled reply |
| POST | `/farms/{id}/tasks`, `/tasks/{id}` | Create tasks or update completion |
| GET / POST | `/farms/{id}/ledger` | Filter ledger entries or add a transaction |
| POST | `/ledger/{id}/delete`, `/farms/{id}/delete` | Delete an owned transaction or field |

Each field supports up to 2,000 ledger entries. Use inclusive `start` and `end` dates in `YYYY-MM-DD` format. For new entries, send `date`, `kind`, `category`, a positive INR `amount` with at most two decimal places, and an optional `note`. See [allowed categories](backend/krishiai_backend/predictor/ledger_core.py). The server blocks deletion of fields with financial records. Export the ledger before removing entries.

Use `"mode": "geographic"` (default) or `"mode": "history"` for regional rankings. The server derives the location or prior crop. Add `"analysis": {}` to use the district reference point or `"analysis": {"farm": 3, "scan": 7}` with your own saved IDs for the full report. Omit `analysis` for ranking alone.

Send this JSON body to `POST /api/v1/regional/rank` after signing in to rank crops for Nadia using 1,000 mm of seasonal rainfall.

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
python -m regional.bandit_eval
python benchmark_models.py
```

[REGIONAL-DATA.md](REGIONAL-DATA.md) explains how to rebuild the CSV from the pinned sources. [PRESENTATION.md](PRESENTATION.md) covers the separate leaf evaluation. The Compose smoke job skips the leaf download and live providers. [VERIFICATION.md](VERIFICATION.md) records earlier checks and deployment limitations.

</details>

## Data and model credits

The regional CSV adapts [priyanshupriyank04’s India District Crop Dataset](https://github.com/priyanshupriyank04/india-district-crop-dataset) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It combines [Government of India crop-area statistics](https://data.gov.in/resource/district-wise-season-wise-crop-production-statistics-1997), [ISRIC SoilGrids 2.0](https://soilgrids.org/) and [NASA POWER](https://power.larc.nasa.gov/). KrishiAI removed tied, incomplete and ambiguous records, selected features and rounded numerical values. See the [data notes](REGIONAL-DATA.md) for exact exclusions and attribution.

The archived vegetation grids contain modified Copernicus Sentinel data from 2026. Leaf screening uses [Wambugu Kinyua’s ONNX Vision Transformer](https://huggingface.co/wambugu71/crop_leaf_diseases_vit_onnx). Review the [checkpoint and dataset terms](MONITORING.md) before redistributing model weights.
