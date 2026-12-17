# Expansion v3

All artifacts are under `D:\ConflictRadar-Corpus`. The original 42-repository selection, v1 model and v2 model remain preserved.

This round adds 18 new owner families across six ecosystems. Twelve are development repositories; six are a fresh evaluation set fixed in `protocol.json` before acquisition. Public repository identities are recorded in `metadata/`; full-history bare clones and pinned indexes use the existing repositories/ and indexes/ directories.

Each repository contributes at most 3,000 deduplicated parent pairs, selected by the hash of the parent pair without using outcome labels. The entire cloned history remains available. All histories are checked for shared ancestry before mining; a collision stops the run instead of allowing train/test contamination.

Sequence:

1. `python pipeline/expand_v3.py collect`
2. `python pipeline/expand_v3.py dev`
3. `python pipeline/train_v3.py train`
4. `python pipeline/expand_v3.py fresh` (requires the frozen model hash)
5. `python pipeline/train_v3.py evaluate` (one-time fresh evaluation)

Training combines original training/validation cases with new development cases. Original test repositories remain excluded. Nested grouped validation uses the mean of overall and currently-clean average precision for model selection. The default threshold maximizes development F1; the stricter precision setting remains optional. No fresh-test outcome selects a model, threshold, feature, or repository.

No corpus-size or quality guarantee follows from the added repository count. The benchmark must report eligible cases, conflict counts, repository coverage, exclusions, false positives, false negatives and currently-clean performance. No live deployment is performed.

Check progress with `python pipeline/status_v3.py`.

## Pre-training supplement

Raw acquisition revealed only 237 merge candidates for Hugo and 19 for Checkstyle. Before v3 training or any fresh conflict-label generation, `supplement/protocol.json` registered containerd/containerd and jenkinsci/jenkins as two additional fresh families. The original six remain included. This brings the planned corpus to 62 repositories: 12 new development and 8 fresh-evaluation families. The supplement decision uses unlabeled history counts, not model outcomes.

Run `python pipeline/supplement_v3.py collect` and require its ancestry audit before training. After model freeze, run both `expand_v3.py fresh` and `supplement_v3.py fresh` before the one-time `train_v3.py evaluate`. Finish with `audit_v3.py` and `finalize_v3.py`. The two protocols and all original v1/v2 artifacts remain preserved.
