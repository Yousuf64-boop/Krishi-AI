# KrishiAI 2.6 | India regional crop data

[Download the 34,344-row CSV](https://raw.githubusercontent.com/Yousuf64-boop/Krishi-AI/main/backend/krishiai_backend/predictor/regional/india_crops.csv) · [Source checksums](backend/krishiai_backend/predictor/regional/manifest.json) · [Validation and class recall](backend/krishiai_backend/predictor/regional/validation.json)

## What one observation means

One row represents one district, crop year and season. The target is the eligible crop with the largest reported planted area. It measures a historical planting pattern. A district can have several valid crops. Local irrigation, market access, policy and variety choice can all influence what farmers grow. No yield, profitability or individual farm suitability is inferred.

The dataset covers 651 district identifiers and 34 state or territory labels across 1997–2014, with six seasons and 59 target labels. Some groups have little data. Administrative names follow the source crosswalk rather than a single historical census. The records are aggregates. There are no synthetic copies or interpolated extra observation rows.

## Sources and reuse

The CSV adapts [priyanshupriyank04, India District Crop Dataset (1997–2015), v1.0.0](https://github.com/priyanshupriyank04/india-district-crop-dataset/tree/50bcbc77cf0f0a47ab7c71d4398d33527c8d3fc6), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The derived table is shared under CC BY 4.0. Retain the credit, source links and changes below when sharing it. This release uses the public data tables and our own preprocessing and model code.

- Government of India, Directorate of Economics and Statistics, [District-wise, season-wise crop production statistics](https://data.gov.in/resource/district-wise-season-wise-crop-production-statistics-1997), Government Open Data License – India. Reported planted areas supply the labels. No government endorsement is implied.
- ISRIC [SoilGrids 2.0](https://soilgrids.org/), [Poggio et al. 2021](https://doi.org/10.5194/soil-7-217-2021), CC BY 4.0. The source averages modelled soil properties over district polygons and weights depths within 0–30 cm. These are static spatial estimates. They are not annual soil laboratory tests.
- [NASA POWER](https://power.larc.nasa.gov/) provides historical weather estimates aggregated at representative points. Retrospective seasonal weather is unavailable before sowing. Live scenarios use historical medians or manual assumptions.
- The upstream [district crosswalk](https://github.com/priyanshupriyank04/india-district-crop-dataset/blob/50bcbc77cf0f0a47ab7c71d4398d33527c8d3fc6/data/processed/district_crosswalk.csv) uses [2020 polygons](https://github.com/abhatia08/india_shp_2020). Spelling matches and remapped boundaries, including Bardhaman, introduce uncertainty.

## Rebuilding the table

The area table has 246,091 source rows, often several crops for the same season. A comparison of the seven original source columns against the 2.4 district-study CSV matched after trimming the season and crop text. These source rows overlap the previous study. Do not add their counts to the new training set.

We re-derived the maximum area from eligible positive-area records using the upstream exclusion flag and checked that each unique winner agreed with the joined label after mapping Paddy to Rice. We selected the features below, rounded continuous features to four decimals, removed ambiguous observations and verified there were no missing values, repeated keys or repeated model input vectors.

| Processing stage | Removed | Remaining |
| --- | ---: | ---: |
| District × year × season join | — | 34,903 |
| Tied largest area | 459 | 34,444 |
| Sparse 2015 reporting | 97 | 34,347 |
| Borrowed soil profile | 1 | 34,346 |
| Mixed categories, Jute & mesta and Cond-spcs other | 2 | 34,344 |

The 18 columns comprise four identifiers, season, 12 numeric inputs and the crop label. District key, state, district name and crop year are excluded from model inputs. The current area and current crop label never enter the predictors. The history variant uses an earlier leader for the same district and season.

| Numeric predictors | Unit |
| --- | --- |
| Soil pH in water | pH |
| Total soil nitrogen and organic carbon | g/kg |
| Cation exchange capacity | cmol(+)/kg |
| Clay and sand | % |
| Elevation | m |
| Solar radiation | MJ/m²/day |
| Wind speed | m/s |
| Mean temperature | °C |
| Mean relative humidity | % |
| Seasonal rainfall | mm |

Season is encoded as six binary indicators. SoilGrids total nitrogen differs from available nitrogen. The regional table contains no P or K. The NPK benchmark remains a separate mode with its own 2,200 rows and 22 labels.

## Evaluating the model

Both ranking methods average the probabilities from a 300-tree Random Forest (maximum depth 16, minimum five observations per leaf, seed 42) and distance-weighted KNN (17 neighbours) in a 2:1 ratio. The resulting scores describe historical planting patterns. They are uncalibrated. The server caches one fit per worker. Both methods add one feature group to the base 12 measurements and six season indicators.

### Geographic comparison

Append the two coordinates from the public district centroid table. KNN standardizes the first 18 columns within each training fold and leaves the coordinates in degrees. A difference of one degree carries one unit of distance. This approximates proximity and ignores variation in the length of a degree of longitude. The dashboard fits the fold excluding the entire selected district. Its scenario uses district-season medians unless the user adjusts inputs. Tests score the actual records with observed conditions.

### With crop history

For each training observation, sort by year within district and season. Shift the leader and numeric columns by one record before taking the most recent leader and expanding medians of earlier conditions. Encode the previous leader as one binary column per training crop. If local history is absent, use training-wide medians and an all-zero leader vector. Standardize the resulting columns for KNN using training data only. Neither coordinates nor district IDs are in this matrix.

Train on 29,376 observations through 2011. Freeze the training archive and read only district and season keys from every later record for input construction. The same district-season gets the same inputs across all test years. The 125 test records without local history remain in the denominator. Repeating the last leader (falling back to the training majority) got 4,217 of 4,968 correct, 84.88% accuracy and 61.55% macro F1. This simple rule outperformed the history ensemble by 44 correct predictions. On the dashboard, the analogous model trains on the entire archive through 2014 to explore a subsequent season.

### Evaluation

| Ranking method and test | Correct / tested | Accuracy | Macro F1 | Top 3 |
| --- | ---: | ---: | ---: | ---: |
| Geographic · unseen districts | 24,366 / 34,344 | 70.95% | 27.32% | 90.11% |
| Geographic · unseen states or territories | 18,217 / 34,344 | 53.04% | 12.95% | 77.47% |
| Geographic · random rows | 27,841 / 34,344 | 81.07% | 43.96% | 95.74% |
| Geographic · 2012–2014 with observed weather | 3,728 / 4,968 | 75.04% | 40.43% | 93.20% |
| With crop history · 2012–2014 | 4,173 / 4,968 | 84.00% | 52.13% | 92.91% |

Each geographic cross-validation run pools five folds. The two time tests use the same 4,968 later records spanning 48 labels. Accuracy uses only first choices. Top 3 uses up to three positive scores per record, with stable class ordering on ties. Macro F1 averages over classes represented in the test data. The unseen-district majority baseline scored 29.68%, Random Forest 70.31%, KNN 68.30% and soft voting 70.95%. The latter missed all examples of 24 classes.

The prior 80-tree version scored 68.30% on the same district folds. Raising the tree count alone gave 68.39% (23,489 correct). Adding public centroid coordinates and keeping degrees unscaled in KNN raised that to 70.95% (24,366 correct). We compared spatial variants on these same folds, so the improvement is exploratory. Revalidate with independent locations and more recent seasons before field use. The separate NPK experiment has different inputs and labels.

From the repository root, use a Python environment with the backend requirements installed. These commands regenerate the supplied snapshots. The first downloads the public sources and verifies their hashes. The second evaluates the classifiers. The third trains and evaluates the [LinUCB contextual bandit](REINFORCEMENT-LEARNING.md) using the same outer partitions. The app can launch with the bundled files.

```sh
cd backend/krishiai_backend/predictor
python -m regional.data
python -m regional.evaluate
python -m regional.bandit_eval
```

For offline preparation, supply the source files with `--joined` and `--crops`. The packaged CSV works offline. The application checks its uncompressed SHA-256 before fitting.

## Dashboard API

Signed-in users can GET `/api/v1/regional/options`, `/api/v1/regional/profile?district=19_336&season=Kharif` and `/api/v1/regional/data.csv`. POST `/api/v1/regional/rank` with a CSRF token and JSON like `{"district":"19_336","season":"Kharif","features":{"rainfall_mm":1000}}`. Use the optional field `"mode": "history"` to switch from the default `geographic` model. User overrides are restricted to rainfall, humidity, temperature and soil pH within the dataset bounds. Other features take the district-season median. Farm Workspace saves each result with its inputs and model version. KrishiBot can explain how the two component scores contributed to the leader.

## District reference points

The 2.6 build also writes [centres.json](backend/krishiai_backend/predictor/regional/centres.json) from the same pinned CC BY 4.0 joined dataset by priyanshupriyank04. It takes the first recorded centroid for each retained district and rounds latitude and longitude to five decimals. These public centroids serve as geographic model inputs and default sampling points for optional external observations. Private farm coordinates stay outside both models.
