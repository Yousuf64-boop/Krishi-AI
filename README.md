# KrishiAI 2.2 — Farm intelligence platform

An upgraded version of the supplied KrishiAI React/Django project. The crop model is trained on the included 2,200-row, 22-class dataset. The platform adds account-backed farm operations, task scheduling (due-date tracking, not push notifications), persisted ML recommendations, report exports, a profit scenario calculator and honest external-data integrations.

## Quick start (Docker Desktop / Docker Compose v2)

1. Copy `.env.example` to `.env` in the repository root.
2. Generate two independent random secrets (run twice):
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   Replace `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD` in `.env`. Never commit it.
3. Start:
   ```bash
   docker compose up --build -d
   docker compose ps
   docker compose logs -f api web
   ```
4. Open **http://localhost**. Register a new account, open Farm Workspace, add a field and task, and run a Crop Recommendation. History appears automatically. No external API keys are needed for these core functions. The default API image downloads and smoke-tests the disease checkpoint during build; see MONITORING.md.
5. `curl http://localhost/api/v1/ready` should return `{"status":"ready"}`. Stop with `docker compose down` (keeps database volume). Never use `down -v` unless intentionally deleting your data.

Windows PowerShell: `Copy-Item .env.example .env`. For local HTTP only, keep SSL redirect false; do not expose this configuration publicly.

## Public deployment (Linux VPS, Docker Compose)

Use a VM with at least 2 vCPUs / 4 GB RAM as a starting point; benchmark real demand. Install Docker Engine + Compose v2, clone/upload this repository, point your domain A/AAAA records to the VM, allow inbound 80/443 and restrict SSH. No database/Redis ports are exposed by Compose.

Set the following in `.env` along with unique generated secrets and optional provider keys:

```dotenv
SITE_ADDRESS=krishiai.example.com
DJANGO_ALLOWED_HOSTS=krishiai.example.com,localhost
DJANGO_SECURE_SSL_REDIRECT=true
CSRF_TRUSTED_ORIGINS=https://krishiai.example.com
```

The internal readiness probe uses the first explicit hostname in `DJANGO_ALLOWED_HOSTS`; do not use wildcard hosts. Caddy manages TLS certificates when public DNS and ports are reachable. Run `docker compose up --build -d` and check `docker compose ps`. Open your actual HTTPS domain and smoke-test registration, logout, farm ownership, tasks, recommendations and provider panels. Use the same-origin proxy; cross-site frontend/API hosting is not supported by default. Keep secrets out of images and Git history. For updates, back up the DB, pull code, rebuild and monitor health/logs. The Compose stack is a single-host deployment, not a high-availability cluster.

### Backups

```bash
sh deploy/backup.sh /secure/path/krishiai-backup.dump
```

Store encrypted copies outside the server and test restore against a separate database. Keep the Postgres password stable between deployments; changing the env var alone does not rotate an existing DB user's password. Periodically run `docker compose exec api python manage.py clearsessions`. Review account recovery/email verification requirements before a public rollout (not implemented in this version).

## Local development without Docker

Backend uses SQLite and in-process cache in development only.

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cd krishiai_backend
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/v1` to Django. Use Python 3.13 and Node 22.12+ (Docker uses Node 22). For provider credentials copy `backend/krishiai_backend/.env.example` to `.env` in that directory. Do not use Django development server for production.

## Data and ML

| Module | Implementation and limitations |
| --- | --- |
| Crop AI | Random Forest, 300 trees, seven numeric features (N, P, K, pH, temperature, rainfall, humidity), 22 crop classes. Scores are model probabilities, not calibrated field-success probabilities. Season and soil type UI choices are contextual only, not model features. Existing rule metadata for yield/sowing/duration/profitability is indicative, not validated forecasts. |
| Model evaluation | Retrained using scikit-learn 1.8.0: held-out accuracy 99.32%, macro F1 99.32%, five-fold mean accuracy 99.55%, SD 0.32 percentage points. Final artifact trained on all rows after evaluation. This dataset result does not establish real-world field accuracy. |
| Weather | Set `OPENWEATHER_API_KEY`. Uses real current conditions and 3-hour / approximately five-day forecasts; cache 10 minutes. UV/AQI unavailable. No invented fallback. |
| Soil | SoilGrids modeled pH, cached one hour. No fake NPK or fertilizer dose. Provider failure returns unavailable; use laboratory results. |
| Market | Configure `DATA_GOV_API_KEY` and `DATA_GOV_RESOURCE_ID` for the data.gov.in daily mandi modal-price resource. Up to 100 source records, optional state filter, source arrival dates shown. No fake history or prices. Provider schemas/availability must be verified during setup. |
| Satellite | Sentinel-2 L2A NDVI via Copernicus Statistical API. OAuth credentials required; six weekly intervals, cloud and invalid land masking, quality filtering and map sampling area. No simulated fallback. |
| Disease | Published ViT ONNX model for rice, wheat, maize and potato; 13 classes including Invalid. Local CPU inference, 70% score and 15-point margin heuristics, crop agreement and private scan history. Not a validated field diagnosis. |
| Assistant | Server-side rule-based agronomy guidance; not an LLM or an expert diagnosis. |
| Legacy live prediction | Disabled because short-term forecast rainfall is not equivalent to training data rainfall. Manual recommendations remain supported. |

Retrain: from repository root, `python backend/krishiai_backend/predictor/train_model.py`. Only load trusted model pickle files. Verify dataset license and provenance before commercial distribution.

## Architecture

```mermaid
flowchart LR
  Browser[React / TypeScript SPA] -->|HTTPS same origin| Caddy[Caddy TLS + static files]
  Caddy -->|/api/v1| API[Django / Gunicorn]
  API --> DB[(PostgreSQL accounts, fields, tasks, history)]
  API --> Redis[(Redis cache and rate limits)]
  API --> ML[Random Forest inference]
  API --> External[OpenWeather / SoilGrids / data.gov.in / Copernicus]
  API --> Vision[ViT ONNX CPU inference]
```

Authentication uses hashed Django passwords, server-side sessions, HttpOnly session cookies and CSRF tokens; registration/login are rate-limited. Farm/task/history queries are scoped to the authenticated owner. The API never trusts client-provided inference results. No API/database/cache ports are exposed in the deployment. `TRUST_CADDY_PROXY` must only be enabled when requests can reach the backend exclusively through Caddy. Weather, soil, market and satellite endpoints require a session and have per-account quotas. Legacy inference remains public and IP-limited; geocoding remains public and IP-limited for the landing page. For public rollout consider a gateway quota and signup-abuse protections. Redis is cache-only; sessions and farm records are PostgreSQL-backed.

## API overview

All paths below begin `/api/v1`. For browser writes first GET `/auth/csrf` and send the returned cookie's value as `X-CSRFToken` alongside session cookies. Use the updated CSRF cookie after login/registration.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/ready`, `/health` | Readiness and ML metadata |
| GET | `/auth/csrf`, `/auth/me` | CSRF setup, current user |
| POST | `/auth/register`, `/auth/login`, `/auth/logout` | Account lifecycle |
| POST | `/auth/me` | Update display name and phone |
| GET / POST | `/farms` | List or create fields (`name`, `area` acres, `latitude`, `longitude`) |
| POST | `/farms/{id}/delete` | Delete own field and tasks |
| POST | `/farms/{id}/tasks` | Create task (`title`, `due` ISO date) |
| POST | `/tasks/{id}` | Update completion (`done` boolean) or delete (`delete: true`) |
| POST | `/crops/recommend` | Rank crops from seven inputs; saves authenticated requests |
| GET | `/history` | Latest 100 own recommendations |
| GET | `/weather`, `/soil`, `/satellite` | Location-based providers (`lat`, `lon`) |
| GET | `/market/prices` | Reported market records (optional `state`) |
| POST | `/assistant` | Rule-based guidance (`question`) |

## Verification

```bash
cd backend/krishiai_backend
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test predictor
# separate terminal, frontend directory
npm ci
npm run build
```

GitHub Actions contains backend checks/tests and frontend build. In the generation environment, network/DNS prevented dependency installation; Docker is not available. Therefore Django integration tests, full frontend build, Docker deployment and external-provider calls have **not been executed successfully here**. Python syntax, TypeScript transpilation syntax, configuration parsing and retrained-model inference were checked independently; see `VERIFICATION.md`. Treat this as a deployment-configured release candidate rather than a certified production deployment.

## New monitoring modules

See [MONITORING.md](MONITORING.md) for the model source, satellite credentials, API contracts, limitations and acceptance tests.

## Version 2.2 — Farm cashbook and operational hardening

- **Farm Ledger:** open `/dashboard/ledger` (mobile: More → Farm Ledger). Choose a registered field, record actual sales/expenses in INR, filter by date, view monthly totals and export every matching transaction in JSON. Amounts are validated and stored as decimal currency; server sums are exact. The chart is a display approximation. Net cash flow is not accounting profit; inventory, depreciation and unpaid receivables are excluded. The ledger holds at most 2,000 entries per field; export before removing records. A field with financial entries cannot be deleted until those entries are removed. The profit scenario calculator remains separate.
- **Account security:** change your password from Profile (current password required). Other Django sessions using the old password hash become invalid. Provider endpoints require a signed-in account; geocoding remains available on the landing page with IP throttling. API responses use private/no-store cache headers. Password reset by email, verification and MFA are not included.
- **Mobile navigation:** More menu exposes the previously hidden farm, ledger, soil, satellite, disease, market, settings and profile routes. New modules use English UI copy; full Bengali/Hindi translations are not yet complete.
- **Operations:** corrected readiness hostname handling for domain-only deployments, no HSTS for local HTTP, removed duplicate external Leaflet stylesheet, added smoke and backup scripts and a Compose smoke job in CI. Smoke CI intentionally disables model download and does not test live providers.

### New endpoints (session + CSRF for writes)

| Method | Path | Contract |
|---|---|---|
| GET | `/api/v1/farms/<id>/ledger?start=YYYY-MM-DD&end=YYYY-MM-DD` | All matching transactions, totals and monthly rollup; optional inclusive dates |
| POST | `/api/v1/farms/<id>/ledger` | `date`, `kind` (`income`/`expense`), `category`, `amount` (decimal string), `note` |
| POST | `/api/v1/ledger/<id>/delete` | Delete an owned transaction |
| POST | `/api/v1/auth/password` | `current_password`, `new_password` |

Income categories: `crop_sales`, `other_income`. Expense categories: `seeds`, `fertilizer`, `labor`, `irrigation`, `equipment`, `transport`, `other_expense`. Future dates, invalid category/type combinations, zero, negative and excess-precision amounts are rejected.

### Upgrade from 2.1

Back up the **existing** deployment first. Use the same Compose project name and PostgreSQL volume (do not assume an extracted folder of a different name will reuse the old database). Keep your existing `.env`, database credentials and Django secret. Run commands from the existing project root, then replace source files with 2.2, keeping the environment and named volumes. Example on Linux:

```sh
mkdir -p "$HOME/secure-backups"
chmod 700 "$HOME/secure-backups"
sh deploy/backup.sh "$HOME/secure-backups/krishiai-before-2.2.dump" # script is supplied in 2.2; copy it first
# After replacing source, using the existing Compose project:
docker compose up --build -d
docker compose ps
sh deploy/smoke.sh http://localhost # or https://your-domain.example
```

The new migration creates the ledger table without intentionally changing existing farm, task, account or scan records. Migration execution and restore have not been tested locally. Never use `docker compose down -v` on a real deployment. A different directory may use a different Compose project name; use `docker compose -p EXISTING_PROJECT ...` consistently or set `COMPOSE_PROJECT_NAME` in `.env` before running the helper scripts.

The backup script creates a new PostgreSQL custom-format dump, verifies its table of contents, refuses overwrite and uses restrictive permissions. It contains personal data: encrypt/offsite-copy according to your policy. It does not back up secrets, model artifacts or external provider data. To rehearse restoring to a separate empty database on a disposable test deployment, with its API stopped:

```sh
docker compose exec -T db sh -c 'createdb -U "$POSTGRES_USER" krishiai_restore_test'
docker compose exec -T db sh -c 'pg_restore --exit-on-error --no-owner --no-acl -U "$POSTGRES_USER" -d krishiai_restore_test' < /secure/path/backup.dump
```

Verify restored data and migration status separately before replacing any live database. The backup script uses local Docker/Unix shell commands; on Windows, run it in a WSL environment with Docker integration.
