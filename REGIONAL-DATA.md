# KrishiAI 2.5 | India regional crop data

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

The 18 columns comprise four identifiers, season, 12 numeric inputs and the crop label. District key, state, district name and crop year are excluded from model inputs. Neither planted area nor any variable derived from the crop outcome is used as a predictor.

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

The model combines an 80-tree Random Forest (depth up to 16, leaf minimum 5) with a distance-weighted 17-neighbour classifier. The latter fits a standard scaler on each training partition. Soft voting averages their class scores in a 2:1 ratio. These are uncalibrated model scores. The dashboard fits the fold that excludes the selected district and caches one fit per worker. The district name selects the profile and the fold. It never enters the feature matrix.

| Validation of soft voting | Correct | Accuracy | Macro F1 |
| --- | ---: | ---: | ---: |
| Random five-fold | 27,554 / 34,344 | 80.23% | 42.72% |
| District-grouped five-fold | 23,456 / 34,344 | 68.30% | 25.43% |
| State-grouped five-fold | 17,521 / 34,344 | 51.02% | 10.80% |
| Training through 2011, testing 2012–2014 | 3,655 / 4,968 | 73.57% | 39.53% |

Metrics pool all test predictions within a protocol. Each grouped fold holds out whole geographic groups. The time split uses 29,376 training records and 4,968 later records. Macro F1 averages over labels represented in the test set. The time split contains 48 labels, the full cross-validation runs 59. Under district grouping the majority baseline scores 29.68% accuracy, Random Forest 67.58% and KNN 66.18%. Soft voting has zero recall on 25 labels. The dashboard lets you inspect this by crop. The fall in accuracy with geographic separation is why random-split accuracy alone is misleading. Do not compare these numbers directly to the NPK benchmark's 99.32%. It uses a different target and inputs.

From the repository root, use a Python environment with the backend requirements installed. These commands regenerate the supplied snapshots. The first downloads the public sources and verifies their hashes. Neither is needed to launch the app.

```sh
cd backend/krishiai_backend/predictor
python -m regional.data
python -m regional.evaluate
```

For offline preparation, supply the source files with `--joined` and `--crops`. The packaged CSV works offline. The application checks its uncompressed SHA-256 before fitting.

## Dashboard API

Signed-in users can GET `/api/v1/regional/options`, `/api/v1/regional/profile?district=19_336&season=Kharif` and `/api/v1/regional/data.csv`. POST `/api/v1/regional/rank` with a CSRF token and JSON like `{"district":"19_336","season":"Kharif","features":{"rainfall_mm":1000}}`. User overrides are restricted to rainfall, humidity, temperature and soil pH within the dataset bounds. Other features take the district-season median. Farm Workspace saves each result with its inputs and model version. KrishiBot can explain how the two component scores contributed to the leader.

## District reference points

The 2.6 build also writes [centres.json](backend/krishiai_backend/predictor/regional/centres.json) from the same pinned CC BY 4.0 joined dataset by priyanshupriyank04. It takes the first recorded centroid for each retained district and rounds latitude and longitude to five decimals. The points provide approximate sampling locations for optional external observations. They are excluded from model fitting and do not identify individual farms.
