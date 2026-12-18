# KrishiAI 2.6 | Presentation guide

## Rehearse once online

On Windows, install Python 3.12 or 3.13 and Node.js 22.12+ or 24 with npm. In PowerShell, from a fresh project folder containing demo.py, run:

```powershell
py -3.12 demo.py
```

Use `py -3.13 demo.py` if you installed Python 3.13. Open http://127.0.0.1:5173 when Vite starts. Register a local demo account with a unique password. Ctrl+C stops the servers. Run the same command again to restart. On Linux/macOS use `python3 demo.py` with a supported Python version.

The launcher creates a local .demo environment, installs dependencies, downloads a checksum-verified leaf model, runs SQLite migrations and starts Django and Vite on loopback. Keep ports 8000 and 5173 free. After pulling dependency changes run with `--setup`. Use a fresh clone for the presentation, separate from a real deployment. The local server uses development settings. Keep it private.

If Hugging Face is unavailable, the launcher allows the other modules to run. Restart online to retry the model installation. A successful download is required for scans. The map, geocoding and fresh satellite scenes require internet. The two dated scenes, research results, crop ranking, installed leaf model and account lookups work locally.

## Start with the regional crop model

Open Crop Recommendation → Regional model. Select West Bengal → Nadia → Kharif and show the recorded crops. Click Rank crops to fit the forest and KNN on other districts. Click **Analyse farm** to include field observations. Change the second comparison crop, expand its contributions and download the PDF. Explain that the baseline plus estimated SHAP contributions gives the combined score. Live conditions are shown separately because a daily reading cannot replace a seasonal average. Change the season to Rabi and repeat. Use Download CSV for the 34,344-row table. Ask KrishiBot “Why that crop?” to see both component scores.

Choose **With crop history** to compare the two ranking methods. Each combines 300 Random Forest trees with distance-weighted KNN (17 neighbours). For Nadia Kharif, Jute scores 91.09% with geographic comparison and 93.65% with the previous leader included. These are rankings for one scenario.

In **Model evidence**, explain that 81.07% is the random-row accuracy. Unseen districts give 70.95% accuracy and 27.32% macro F1, up from 68.30% accuracy in the prior version. The history-assisted test reached 84.00% for 2012–2014 using records through 2011. Repeating the last leader reached 84.88%, showing the persistence of regional planting patterns. These results concern planted area. Farm suitability and yield need separate validation. See [sources and split definitions](REGIONAL-DATA.md).


## Demonstrate reinforcement learning

1. Choose **Geographic comparison** with the default inputs and click **Rank crops**. For West Bengal → Nadia → Kharif the vote and LinUCB both choose Jute.
2. Change to **Bihar → Saran → Kharif** and rank again. Open **View policy scores**. The vote ranks Maize first. LinUCB chooses Arhar/Tur, second in the original ranking.
3. Click **Compare validation results**. On unseen districts, LinUCB corrected 412 errors and introduced 448. Its 70.84% accuracy fell just below the vote's 70.95%, so the vote remains the default.
4. Explain what the reward means. During training the agent chooses one crop and earns one point for matching the historical planted-area leader. The archive supplies no farmer feedback or evidence of how this decision affects future harvests.

[Training procedure, GitHub dataset source and all five comparisons](REINFORCEMENT-LEARNING.md)

## Other demonstration options

1. **Model evidence** — click Random Forest, then Soft vote. On the random test the vote got one additional case right. Across five folds Random Forest led. On the wettest examples Extra Trees led. Show the error pairs and the shuffled-label check. Explain why the choice of test matters.
2. **Crop Recommendation → NPK benchmark** — choose each ranker with identical example values. Use N 90, P 42, K 43, pH 6.5, temperature 21, humidity 82 and rainfall 200. Treat these as classroom inputs. Open KrishiBot and choose “My latest recommendation” and “Why that crop?” to compare recorded values with benchmark ranges.
3. **Satellite Monitoring** — switch between two saved Sentinel-2 acquisitions. For a live request select a point on the map and click “Retrieve selected area”. The service sends the bounding box to Earth Search and reads public satellite tiles. The older acquisition may be cloudy. Use **Load selected area history** for six weeks of keyless NDVI. Only the optional weekly mosaics need Copernicus credentials. “My last NDVI” in chat uses only a successful live retrieval from this session.
4. **Disease Detection** — confirm “Model ready”, select a supported crop and upload a clear JPEG, PNG or WebP photo you have permission to use. Ask KrishiBot “My leaf scan”. Show the maize failure case in Model evidence and explain the decision to withhold specific disease labels.
5. **West Bengal archive** — choose a district and season at the bottom of Model evidence. These historical data measure planted area. This earlier study uses the same underlying area source. Its observations must not be counted twice. Export the results as JSON for reviewers.

## Reproducibility and limitations

Run these commands from the repository root with the backend dependencies installed. When using the launcher on Windows, substitute `.demo\Scripts\python.exe` for `python`.

```sh
python backend/krishiai_backend/predictor/benchmark_models.py
python backend/krishiai_backend/predictor/district_study.py
```

### Crop ranking

The benchmark checks for non-finite values and duplicate input vectors, then fits six classifiers on identical splits with seed 42. The voting classifier averages aligned probabilities from a 300-tree Random Forest, standardized KNN and standardized logistic regression. Standardization is fitted within each training fold. The optional live vote fits all 2,200 records once per backend worker. Random Forest remains the default.

| Method | Random test | Five-fold mean | Wettest fifth |
| --- | ---: | ---: | ---: |
| Random Forest | 437/440 | 99.55% | 420/440 |
| Extra Trees | 437/440 | 99.27% | 434/440 |
| SVM | 435/440 | 98.82% | 431/440 |
| KNN | 431/440 | 97.14% | 431/440 |
| Logistic regression | 428/440 | 97.09% | 417/440 |
| Soft vote | 438/440 | 99.00% | 429/440 |

Each wet-tail experiment retrains on the other 80 examples per crop. Shuffling training labels only gave Random Forest 3.86% accuracy versus 4.55% expected under uniform guessing. These checks measure sensitivity. They cannot establish independence across farms, seasons or regions. The original dataset lacks those identifiers. Historical test reuse makes this an exploratory comparison. Field trials and a new locked evaluation set are still needed.

### District study

Source: Government of India, Directorate of Economics and Statistics, [district-wise, season-wise crop production statistics](https://data.gov.in/resource/district-wise-season-wise-crop-production-statistics-1997), under [Government Open Data License – India](https://data.gov.in/government-open-data-license-india). The script reads a [checksum-pinned CSV mirror](https://github.com/madanreddy123/r-studio-research-thesis) or a local CSV supplied as its first argument. Derived summaries and changes are ours. No government endorsement is implied.

Of 246,091 source rows, exclude the sparse 2015 year (562 rows). Among 34,902 district-season-year groups, remove 447 ties for largest area. Keep 29,456 training groups through 2011. Exclude 126 future groups without a training history, leaving 4,873 test groups from 2012–2014. A fixed logistic model using district, state-season and district-season categories achieved 75.97% accuracy. Repeating the most recent pre-2012 leader achieved 85.94%. Macro F1 averages classes present in the test labels. Coverage and boundaries can change. The target is the largest reported crop category by area, including aggregate categories. No soil inputs or field suitability labels were inferred.

### Satellite observations

The saved examples contain modified Copernicus Sentinel data (2026) via [Earth Search](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a). The 400 m square centred at 23.185 N, 88.215 E is an illustration, not a surveyed farm. S2C_45QXF_20261214_0_L2A averaged 0.2344 and S2A_45QXF_20261216_0_L2A averaged 0.2854. This difference alone cannot diagnose stress or growth. The JSON contains rounded grids and means computed before rounding.

GET /api/v1/satellite/scene takes lat, lon, radius (half-width 50–500 m) and optional older=1. Use sample=1 for the fixed archive. The authenticated service chooses the latest or previous distinct acquisition date among up to 20 indexed items. It samples B04 and B08 on a 10 m UTM grid, respects the Earth Search BOA offset flag, keeps SCL classes 4 and 5, and masks invalid reflectance. It requires at least 30% usable pixels and five samples. Grey denotes excluded cells. Boundaries, coarse scene classification and neighbouring plots can influence the mean. Cached results can be one hour old. See MONITORING.md for weekly mosaics.

### Leaf experiment

Install pyarrow separately in the evaluation environment. Download [the fixed PlantVillage subset test parquet](https://huggingface.co/datasets/GVJahnavi/Plant_village_subset/resolve/243d37baa0780d93a8305d64f382bc1d41dffe92/data/test-00000-of-00001.parquet). Set DISEASE_MODEL_PATH to the absolute checkpoint path, then run:

```sh
python backend/krishiai_backend/predictor/evaluate_leaves.py /path/to/test-00000-of-00001.parquet
```

The evaluation uses all 771 maize photos in this test split before the display guard. Possible overlap with upstream training data prevents claims of independent accuracy. All 574 in-scope images matched. Of 197 unsupported northern leaf blight photos, 194 were labelled gray leaf spot and 3 common rust. The app now withholds specific maize disease names and alternative scores, including in old scan history. Other unsupported conditions may also be misclassified. No claim of treatment guidance, field validation or performance on other crops.

### KrishiBot

Choose **Gemini** to demonstrate streaming answers in English, Bengali or Hindi. Set the server key in advance and test a real question after checking model access in **API connections**. Try “কম এনডিভিআই মানে কী?” or “कम एनडीवीआई का क्या मतलब है?” Review the transcript before sending. Use **Read aloud** if a matching voice is available. Saved farm details are kept separate from the Gemini conversation.


The default assistant retrieves the signed-in user's latest ranking, benchmark ranges, leaf result, pending tasks or last retrieved session scene. It labels sources and has no write actions. For optional local summaries, start Ollama and set OLLAMA_MODEL to an installed model name before starting Django. OLLAMA_URL defaults to http://127.0.0.1:11434 for local development and http://host.docker.internal:11434 for Docker Desktop. Use only a trusted local server. Only general guide and crop-rule questions go to this service, together with the reference. Private account lookups stay in Django. Review the displayed original reference. If generation is unavailable, the reference remains available. This is a limited assistant, not a general agronomy expert.
