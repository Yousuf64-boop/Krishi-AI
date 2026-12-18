# Can reinforcement learning improve the regional crop ranking?

We tested whether a one-step reinforcement learning method, **LinUCB**, could choose a better first crop from the Random Forest and KNN shortlist. On unseen districts, it made 36 fewer correct choices than the fixed vote across 34,344 records. The app keeps the vote as its main ranking and shows the learned choice alongside it.

## Try it in the app

[Launch KrishiAI](README.md#run-locally), then open **Crop Recommendation → Regional model**. Keep **Geographic comparison** and the default seasonal conditions. Click **Rank crops** after each selection.

| State | District | Season | Soft vote | LinUCB |
| --- | --- | --- | --- | --- |
| West Bengal | Nadia | Kharif | Jute | Jute |
| Bihar | Saran | Kharif | Maize | Arhar/Tur |

In Saran the vote gives Maize 39.05% and Arhar/Tur 38.30%. Open **View policy scores** to see how LinUCB reverses those two. The linear scores can fall outside the range 0 to 1. Use them only to compare candidates for the same request. SHAP explains the original vote. These scenarios use median conditions and have no observed outcome to judge the winner.

Open **Compare validation results** to review the matching test. The **Model evidence** page includes five tests and a JSON export. Download a regional PDF or ask KrishiBot “What did LinUCB choose?” to review a saved comparison.

## Dataset and reward

The [India District Crop Dataset on GitHub](https://github.com/priyanshupriyank04/india-district-crop-dataset/tree/50bcbc77cf0f0a47ab7c71d4398d33527c8d3fc6) by priyanshupriyank04 is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Our [derived CSV](backend/krishiai_backend/predictor/regional/india_crops.csv) contains 34,344 district–year–season observations, 651 districts and 59 crop labels for 1997–2014. [Data preparation](REGIONAL-DATA.md) documents the source tables, transformations and checksums.

We use the largest reported planted area as the target. The archive provides an answer for each record but lacks a sequence of farm decisions and their consequences. We therefore simulate **contextual bandit feedback**. Each round ends after one choice. The study cannot estimate yields, returns, changes in soil quality or the effects of crop rotation.

1. A 300-tree Random Forest and scaled, distance-weighted KNN with 17 neighbours produce scores. The fixed vote is `(2 × forest + KNN) / 3`.
2. Each action selects one of the five highest-ranked crops with positive scores, or fewer when fewer qualify. The policy cannot recover a crop omitted from this shortlist.
3. Each candidate has 19 inputs. They comprise a constant, two model scores, their product, three indicators for which model ranked the crop first or whether both did, and 12 interactions between the scores and the six seasons.
4. During training, LinUCB balances estimated reward with uncertainty. After it chooses, the simulator returns **1** if the choice matches the recorded leader and **0** otherwise. Only the selected candidate contributes to the update.
5. Testing and dashboard requests use fixed weights. They have no exploration bonus and never update the policy from user activity.

The [policy code](backend/krishiai_backend/predictor/regional/bandit.py) adapts the linear upper confidence bound method of Li, Chu, Langford and Schapire, [A Contextual-Bandit Approach to Personalized News Article Recommendation](https://arxiv.org/abs/1003.0146), WWW 2010. One parameter vector is shared across crops. Starting with `A = I` and `b = 0`, compute `θ = A⁻¹b`. Training maximizes `xᵀθ + √(xᵀA⁻¹x)` with exploration coefficient 1. After observing reward `r`, update `A ← A + xxᵀ` and `b ← b + rx`. Inference maximizes `xᵀθ` with ties resolved by the vote order.

## How we kept test labels out of training

The [experiment](backend/krishiai_backend/predictor/regional/bandit_eval.py) reuses the [baseline splits](backend/krishiai_backend/predictor/regional/evaluate.py). Within each training partition, the first stage fits the classifiers on one subset and generates candidate lists on a separate subset reserved for simulated feedback.

- **Unseen districts and unseen states.** Five outer folds keep each geographic group together. Within each training fold, the first split of a second five-fold group partition reserves about one fifth of the rows for feedback.
- **Random rows.** The same nested procedure uses shuffled rows. A district may occur on both sides of a split.
- **Later years and crop history.** The initial classifiers train through 2008. The 5,616 observations in 2009–2011 supply feedback. The geographic experiment uses observed seasonal weather. The history experiment uses only information available at each training cutoff.

After learning the policy we refit both classifiers on all outer training rows. Both methods receive the same candidate scores for each held-out record. Time tests cover 2012–2014. The evaluator checks the baseline counts, accuracy and macro F1 against the saved validation file. It rejects overlapping partitions and duplicated test rows.

## Measured results

The primary run uses seed 42. Seeds 43–46 change only the order of feedback during training. The range shows sensitivity to that order. It is not a confidence interval. Each row below represents a separate test on the same archive.

| Test | Vote accuracy | LinUCB correct / tested | LinUCB accuracy | LinUCB macro F1 | Five-seed accuracy range |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unseen districts | 70.95% | 24,330 / 34,344 | 70.84% | 27.15% | 70.70–70.86% |
| Unseen states or territories | 53.04% | 17,516 / 34,344 | 51.00% | 11.32% | 50.39–51.32% |
| Later years, observed weather | 75.04% | 3,710 / 4,968 | 74.68% | 40.33% | 74.54–74.96% |
| Later years, crop history | 84.00% | 4,165 / 4,968 | 83.84% | 50.22% | 83.82–83.94% |
| Random rows | 81.07% | 27,804 / 34,344 | 80.96% | 43.79% | 80.94–80.96% |

On unseen districts, LinUCB changed 1,354 choices. It corrected 412 mistakes, turned 448 correct choices into errors, and chose a different incorrect crop in the other 494 cases. Its biggest drop came on unseen states, with 701 fewer correct answers. In the history test, the simple rule of repeating the previous leader scored 84.88%, ahead of both models. All comparisons are exploratory because this archive has been used during development.

## Reproduce and inspect

The app includes [trained weights, fold counts and all five seeds](backend/krishiai_backend/predictor/regional/bandit.json) and [baseline results](backend/krishiai_backend/predictor/regional/validation.json). No API key, GPU or training step is required to view them.

After running the launcher once, stop it and use PowerShell from the repository root to repeat training on the bundled CSV.

```powershell
Set-Location backend/krishiai_backend/predictor
..\..\..\.demo\Scripts\python.exe -m regional.bandit_eval
```

With a backend Python environment active, the equivalent command from that directory is `python -m regional.bandit_eval`. If you change the data or classifiers, first rebuild the matching baseline with `python -m regional.evaluate`. Restart the server after regenerating results.

The geographic dashboard uses the policy for the fold that excluded the requested district. In history mode the policy stays frozen at 2011 while the dashboard classifiers use the full archive through 2014 for a hypothetical later scenario. The evaluation uses only records through 2011 to train those classifiers. The two settings serve different purposes.

For signed-in requests, `POST /api/v1/regional/rank` returns the decision in `inputs.bandit`. The list of policy values follows the soft-vote ordering. `GET /api/v1/research` returns the study results in `regional.bandit`. Missing or incompatible policy files leave the standard ranking available.
