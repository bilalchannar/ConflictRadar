# v5 candidate (not used by the app)

v5 was meant to replace v4. It did not pass its sealed test, so the app still serves v4. The results and the reasons are in `evaluation/BENCHMARK.md`.

| File | Purpose |
|---|---|
| `reproduce.py` | Run this one. Rebuilds v5 from `data/v5_development.npz`, compares it with the published candidate and repeats the sealed comparison of v3, v4 and v5. |
| `train_v5.py`, `evaluate_v5.py`, `settings.json`, `operating_settings.json` | Frozen before the sealed test. Their hashes are in `evaluation/frozen_model_v5.json`. |
| `candidate/` | The v5 model, its feature code, and a version of `predict.py` that can serve it, with reasons, risk levels and v4 as a fallback. |
| `research/` | Scripts that built the tables from more than 120 cloned repositories. Kept as a record. They expect their own working folder and do not run from here. |

To try the candidate on a request file:

```powershell
.\.venv\Scripts\python.exe training_v5\candidate\predict_v5.py --model training_v5\candidate\conflictradar_v5.joblib --request model\example_request.json
```
