# Comparison of the two supplied projects

Base: `Krishi-AI-main (4).zip` (172 files). Original: `Krishi-AI-main (5).zip` (155 files). Compared paths and byte contents across both extracted archives. Archive 4 includes the full 2.2 source and an outdated partial-integration status file. Archive 5 is the original app with placeholders and older hosting configuration.

| Module | Archive 5 | Archive 4 / retained in 2.3 |
|---|---|---|
| Accounts | Placeholder | Session-based Django auth |
| Crop model | Random Forest | Retrained Random Forest |
| Satellite | Simulated data | Sentinel-2 NDVI statistics integration |
| Disease | Placeholder | ONNX ViT inference integration |
| Weather/soil/market | Some simulated readings | Provider-backed endpoints with explicit unavailable states |
| Farm workspace and ledger | Not persistent | Account-owned DB records, tasks, transactions |
| Deployment | Legacy Procfile | Docker Compose, PostgreSQL, Redis, Caddy, CI |
| Floating assistant | Mounted but placeholder | Restored in 2.3, connected to authenticated assistant endpoint |

## Decisions

- Retained archive 4 as the base; no old model binaries, secrets, SQLite file, caches or build artifacts imported. The old notification toggles were nonfunctional, so they were not restored. The older Procfile is not restored because it does not fit the same-origin deployment and database requirements; Docker remains the supported deployment path.
- Restored the original floating chatbot UI with real rule-based API requests, a loading state, error handling, length limits and server throttling. No LLM or live forecast generation is claimed.
- Corrected stale partial-release warning and documented benchmark. Existing model files and dataset remain unchanged.

## Reproducible crop classification benchmark

Same 2,200 cleaned records, 22 classes, seven inputs, fixed stratified five-fold split (seed 42), scikit-learn 1.8.0. Scaling is fit inside each fold where needed.

| Classifier | Mean accuracy | Mean macro F1 | Accuracy SD |
|---|---:|---:|---:|
| Random Forest | 99.55% | 99.54% | 0.32 pp |
| Extra Trees | 99.27% | 99.27% | 0.33 pp |
| SVM (RBF) | 98.82% | 98.81% | 0.36 pp |
| KNN | 97.14% | 97.12% | 0.68 pp |
| Logistic Regression | 97.09% | 97.07% | 0.22 pp |

Random Forest has the highest mean score among these configurations, so it remains deployed. This comparison is exploratory, not an independent model-selection holdout or proof of field accuracy. Both archives have the same dataset; no new records were acquired. Full per-fold scores are in model_benchmark.json.
