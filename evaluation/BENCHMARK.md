# ConflictRadar v3: expanded development and fresh evaluation

Development: 7,046 distinct 50% snapshot cases across 38 repository families. Added 2,597 development cases.

Eight preassigned repository families, never used for model or threshold selection; native replay labels generated after model freeze.

Fresh primary evaluation: 2,047 cases, 423 conflicts, 7 repositories with eligible data.

## Fresh primary comparison

| Model or baseline | Precision | Recall | F1 | ROC-AUC | False positives | False negatives |
|---|---:|---:|---:|---:|---:|---:|
| v1_balanced | 0.4365 | 0.8132 | 0.5681 | 0.8436 | 444 | 79 |
| v2_balanced | 0.5193 | 0.6667 | 0.5839 | 0.8511 | 261 | 141 |
| v3_balanced | 0.5045 | 0.6690 | 0.5752 | 0.8514 | 278 | 140 |
| v3_precision | 0.7304 | 0.3972 | 0.5145 | 0.8514 | 62 | 255 |
| file_overlap | 0.3949 | 0.7376 | 0.5144 | 0.7216 | 478 | 111 |
| file_line_overlap | 0.5492 | 0.4752 | 0.5095 | 0.6868 | 165 | 222 |
| snapshot_trial_merge | 0.6124 | 0.4444 | 0.5151 | 0.6856 | 119 | 235 |

## Future conflicts among currently clean pairs

| Model or baseline | Cases | Conflicts | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| v1_balanced | 1740 | 235 | 0.3029 | 0.6638 | 0.4160 |
| v2_balanced | 1740 | 235 | 0.3447 | 0.4298 | 0.3826 |
| v3_balanced | 1740 | 235 | 0.3424 | 0.4298 | 0.3811 |
| v3_precision | 1740 | 235 | 0.2667 | 0.0170 | 0.0320 |
| file_overlap | 1740 | 235 | 0.2592 | 0.5404 | 0.3503 |
| file_line_overlap | 1740 | 235 | 0.3165 | 0.1064 | 0.1592 |
| snapshot_trial_merge | 1740 | 235 | 0.0000 | 0.0000 | 0.0000 |

## Scope and reproducibility

- Small number of fresh repository families; convenience sample, not representative of GitHub.
- Historical native Git replays, not independently verified historical developer outcomes.
- No automatic deployment. Model scores remain uncalibrated. Snapshot and branch-size eligibility rules remain unchanged.

The balanced F1 threshold is the v3 default; strict precision mode is optional. The selection objective equally weights overall and currently-clean average precision. Nested development folds and frozen thresholds are in development_evaluation.json. Per-repository metrics, fixed-model 25%/75% snapshot checks and exploratory family-bootstrap intervals are in fresh_evaluation.json.

All files live on D:. Existing v1/v2 artifacts and the original 42-repository manifest remain preserved. Expansion selection, provenance, ancestry audits and mining exclusions are in expansion-v3/, including its pre-training supplement/. Data-volume targets are not automatically satisfied by adding repositories.
