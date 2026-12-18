# KrishiAI 2.6 verification

- Recomputed the geographic validation folds and history backtest on the 34,344-row archive. Verified that future labels and weather cannot enter history-mode predictions. Checked both 300-tree rankings, SHAP sums, PDF downloads, mobile results and the assistant in the regional tests or Chromium. Earlier versioned reports remain readable.

- Repeated the [LinUCB experiment](REINFORCEMENT-LEARNING.md) from scratch. The saved weights and results matched byte for byte in the same environment. Checked the training and test partitions, selected-action feedback, missing or stale policies, and saved decisions scoped to each user.
- In Chromium, checked LinUCB agreement in Nadia and disagreement in Saran, all five validation views, history-mode navigation, the PDF and the KrishiBot answer. Compared the exported JSON with the saved results and checked for horizontal overflow at 390 pixels.
- Django checks, migration drift check and 85 tests passed with Python 3.12. TypeScript and the Vite production build passed. The development cache warning and large bundle warning remain.
- In Chromium, registered a test account, ran the default Nadia Kharif analysis, changed comparison crops, expanded SHAP contributions and downloaded the two-page PDF. Checked history, archived imagery, local assistant queries, API checks and mobile layouts at 390 pixels.
- Live keyless Earth Search returned six usable Sentinel-2 observations for the Nadia reference point and the West Bengal demonstration point. SoilGrids returned a surface pH estimate. Results depend on date, network and cloud cover.
- Tested missing credentials, mock Gemini streams, quota errors, interrupted responses and browser speech controls with simulated recognition and playback for all three language codes. Real Google generation, an actual microphone and installed voices, authenticated weather, mandi and Copernicus requests, and native Windows startup still need device or account verification.

# KrishiAI 2.4 verification

- Installed the backend and frontend dependencies in a fresh local demo environment. Ran SQLite migrations, Django checks, 58 Django tests, TypeScript and the Vite production build. The single-process cache raises a rate-limit warning in development. Vite warns about bundle size.
- Ran demo.py on Linux with Python 3.12 and Node 24. Exercised registration, model selection, archived scene switching, ONNX upload, saved results and assistant queries in Chromium, including a mobile-width evidence page.
- Downloaded the pinned ONNX checkpoint, checked its hash and executed 771 labelled maize images. Retrieved two real Sentinel-2 scenes over the same site. Ran both research scripts. See [PRESENTATION.md](PRESENTATION.md) for limitations.
- Optional Ollama responses and failure handling tested with mocks. Native Windows startup, live Ollama, authenticated weekly Copernicus results, production deployment and field validation require separate verification.

# Historical release notes through 2.3

# Release verification

## Executed successfully in the generation environment

- Retrained the supplied 2,200-row dataset using scikit-learn 1.8.0 / Python 3.13.5: held-out accuracy 0.9932, macro F1 0.9932, 5-fold accuracy mean 0.9955 (SD 0.0032).
- Loaded the freshly regenerated model and encoder; a rice-like input `[90,42,43,6.5,21,200,82]` predicted rice with probability 0.9564; 22 classes; scores sum to 1.
- Parsed all 27 backend Python source files with Python AST.
- Transpiled 96 frontend TypeScript/TSX source files with globally available TypeScript: zero syntax/transpilation errors. This does NOT establish successful full type-checking or bundling.
- Parsed Compose and GitHub Actions YAML successfully. This does NOT establish Docker/Caddy runtime compatibility.
- Removed supplied `.env`, SQLite database and bytecode/cache files; replaced env templates with placeholders.

## Blocked / not verified

- Python dependencies (Django, Redis client etc.) could not be downloaded due to DNS/network restrictions; Django checks, migrations and API integration tests were not executed.
- npm ci failed in the restricted environment; full TypeScript type-check and Vite build were not executed.
- Docker executable unavailable: container image builds, Compose startup, TLS, Postgres and Redis behavior were not verified.
- Live provider API calls, browser interaction and deployment on a real host were not verified.

## Pre-deployment acceptance gate

1. Rotate any secrets ever included in the original project/archive or committed to Git history.
2. Run GitHub Actions or the equivalent local checks in README; fix any failures before exposing publicly.
3. Run Docker Compose; verify all services healthy and `/api/v1/ready` returns 200.
4. Verify two separate accounts cannot view/delete each other's fields/tasks/history; verify CSRF failure for a missing token; sign out and sign back in.
5. Test registration, profile updates, farm creation/deletion, task completion, crop model results/history and JSON downloads in a browser; verify reload preserves server-side state.
6. Configure provider keys and check actual timestamps, units, freshness and error behavior. Satellite NDVI requires configured Copernicus credentials. Disease inference requires a successfully downloaded ONNX checkpoint; run both feature acceptance tests in MONITORING.md.
7. For public use verify DNS, HTTPS, secure cookies, backup/restore, dependency vulnerability scan, quota/rate-limit behavior under load, data protection and local agricultural validation. Add email verification and password recovery before a broad rollout.

The delivered project is a release candidate with deployment configuration, not a verified live deployment.

## Version 2.1 additional checks

- Nine independent monitoring unit tests passed locally: request construction, coordinate checks, pixel-quality filtering, missing imagery, image normalization, corrupt image rejection, score/crop agreement, abstention and invalid model output. These tests use fixtures, not satellite measurements or trained-model predictions.
- Added Django integration tests for authentication, CSRF, provider response, scan persistence/ownership and missing model. Not executed here because Django dependencies are unavailable.
- Hugging Face DNS resolution failed, so actual ONNX weights are not bundled and real disease inference was not verified. Docker build downloads the fixed-revision model and runs a shape/finite-output smoke check.
- No Copernicus credentials were supplied; actual satellite data retrieval and local agronomic validity remain unverified.

## Version 2.2 additional checks (current release)

- Ran 12 dependency-independent tests: 3 ledger summary tests (including exact decimal sums and negative net flow) and all 9 existing satellite/disease core tests. All passed. The latter use fixture data/synthetic images rather than real provider/model calls.
- Parsed 38 Python source files with AST; transpiled 97 frontend TypeScript/TSX files with zero syntax diagnostics; parsed Compose and CI YAML; shell syntax checked for backup, smoke and entrypoint scripts. These checks do not establish full runtime compatibility or TypeScript type correctness.
- Added 5 Django API test methods for ledger create/filter/delete, date and amount validation, cross-account access, protected farm deletion, password changes, and provider authentication/cache headers. Not run: Django dependencies were unavailable (pip returned no matching distribution in this environment). npm offline install failed because required packages were not cached. Docker executable is unavailable.
- CI now includes Django tests/migration consistency, frontend build, Compose startup, HTTP smoke checks and PostgreSQL dump verification. No CI execution result is claimed. Compose smoke intentionally skips external disease model downloads and live providers.
- No retraining or changes to the previous crop/disease models were made in 2.2. Live Sentinel-2 calls, real leaf inference, browser behavior, actual database migration and backup/restore remain unverified.
- Before deploying: run CI, verify ledger values and date filters in a browser, test another account cannot access the records, verify profile password updates, restore a backup in a disposable database, verify the full provider/model tests in MONITORING.md and review geocoding/map provider quotas and usage policies. New ledger and password pages are English-only; existing language support is retained. This remains a deployment-configured release candidate.

## Version 2.3 — current consolidation checks

- Compared both supplied archives by relative paths and file bytes. Restored the floating assistant and fixed outdated status documentation.
- Executed all 12 independent monitoring and ledger tests: 12 passed.
- Executed five-model stratified five-fold benchmark successfully (see COMPARISON.md and JSON). Production model and dataset unchanged.
- Python AST, TypeScript transpilation, YAML and shell syntax checks passed. Added an assistant authentication/validation integration test, not executed locally.
- Django, ONNX Runtime, Docker and frontend node_modules are unavailable here. Full Django API tests, migration checks, Vite build, real ONNX prediction, live Copernicus queries and deployment remain unverified. Run CI and acceptance tests before public use.
