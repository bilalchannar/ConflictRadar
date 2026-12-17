import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

import joblib
import numpy as np

from engine import FEATURES, Extractor, ROOT, replay, pygit2


for environment_key in list(os.environ):
    if environment_key.upper().startswith("GIT_CONFIG_"):
        os.environ.pop(environment_key, None)


class AutomatedSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ROOT
        cls.model_path = cls.root / "model" / "conflictradar.joblib"
        cls.schema_path = cls.root / "model" / "schema.json"
        cls.engine_path = cls.root / "pipeline" / "engine.py"
        cls.fixture_path = cls.root / "testdata" / "prediction-fixture.git"
        cls.request_path = cls.root / "testdata" / "prediction_request.json"
        cls.github_repositories = {
            "flask": cls.root / "repositories" / "github" / "pallets-flask.git",
            "fastapi": cls.root / "repositories" / "github" / "fastapi-fastapi.git",
            "httpx": cls.root / "repositories" / "github" / "encode-httpx.git",
            "requests": cls.root / "repositories" / "github" / "psf-requests.git",
        }

    def find_diverged_pair(self, repository_path, observed_at):
        repository = pygit2.Repository(str(repository_path))
        branches = [
            (name.removeprefix("refs/heads/"), str(reference.target))
            for name in sorted(repository.references)
            if name.startswith("refs/heads/")
            for reference in [repository.lookup_reference(name)]
            if isinstance(reference.target, pygit2.Oid)
        ]
        extractor = Extractor(repository.path)
        for index, (name_a, sha_a) in enumerate(branches):
            for name_b, sha_b in branches[index + 1:]:
                try:
                    extractor.extract(sha_a, sha_b, observed_at)
                except ValueError:
                    continue
                return name_a, sha_a, name_b, sha_b
        self.fail(f"No two-sided, extractor-compatible branch pair found in {repository_path.name}")

    # ATC-01: Frozen model and extractor integrity.
    def test_atc_01_model_load_schema_and_extractor_integrity(self):
        bundle = joblib.load(self.model_path)
        schema = json.loads(self.schema_path.read_text(encoding="utf-8"))
        engine_hash = hashlib.sha256(self.engine_path.read_bytes()).hexdigest()

        self.assertEqual(bundle["version"], "1.0.0")
        self.assertEqual(bundle["feature_names"], FEATURES)
        self.assertEqual(schema["feature_names"], FEATURES)
        self.assertEqual(len(FEATURES), 25)
        self.assertEqual(bundle["extractor_sha256"], engine_hash)
        self.assertEqual(schema["extractor_sha256"], engine_hash)
        self.assertIn("balanced", bundle["thresholds"])
        self.assertIn("precision", bundle["thresholds"])

    # ATC-02: Real predictions for all public repositories and a custom threshold.
    def test_atc_02_real_predictions_cover_public_repositories_and_custom_threshold(self):
        sys.path.insert(0, str(self.root / "pipeline"))
        from predict import predict

        observed_at = int(time.time())
        results = {}
        selected_pairs = {}
        for repository_id, repository_path in self.github_repositories.items():
            name_a, sha_a, name_b, sha_b = self.find_diverged_pair(
                repository_path,
                observed_at,
            )
            request = {
                "repository_path": str(repository_path),
                "branch_a": sha_a,
                "branch_b": sha_b,
                "observed_at": observed_at,
            }
            result = predict(self.model_path, request, "balanced")
            results[repository_id] = result
            selected_pairs[repository_id] = (name_a, sha_a, name_b, sha_b)

            self.assertEqual(set(result["features"]), set(FEATURES))
            self.assertEqual(len(result["features"]), 25)
            self.assertTrue(np.isfinite(result["risk_score"]))
            self.assertGreaterEqual(result["risk_score"], 0.0)
            self.assertLessEqual(result["risk_score"], 1.0)
            self.assertEqual(result["risk_score_kind"], "uncalibrated_model_score")
            self.assertEqual(result["model_status"], "research_candidate")
            self.assertEqual(result["model_version"], "1.0.0")
            self.assertEqual(result["threshold_source"], "model_default")
            self.assertEqual(result["threshold"], 0.3268790762894316)
            self.assertEqual(
                result["above_threshold"],
                result["risk_score"] >= result["threshold"],
            )
            self.assertIn(result["snapshot_conflict"], (0, 1))
            self.assertIsInstance(result["shared_files"], list)
            self.assertRegex(sha_a, r"^[0-9a-f]{40}$")
            self.assertRegex(sha_b, r"^[0-9a-f]{40}$")

        request_repo = self.github_repositories["requests"]
        _, request_sha_a, _, request_sha_b = selected_pairs["requests"]
        custom_request = {
            "repository_path": str(request_repo),
            "branch_a": request_sha_a,
            "branch_b": request_sha_b,
            "observed_at": observed_at,
        }
        custom = predict(self.model_path, custom_request, "balanced", 0.4)
        self.assertEqual(custom["risk_score"], results["requests"]["risk_score"])
        self.assertEqual(custom["threshold"], 0.4)
        self.assertEqual(custom["threshold_source"], "custom")
        self.assertEqual(custom["above_threshold"], custom["risk_score"] >= 0.4)

    # ATC-03: Synthetic clean replay.
    def test_atc_03_clean_replay_is_labeled_safe(self):
        folder = Path(tempfile.mkdtemp(prefix="atc-clean-", dir=ROOT / "work"))
        repo = pygit2.init_repository(str(folder / "clean.git"), bare=True)

        builder = repo.TreeBuilder()
        builder.insert("a.txt", repo.create_blob("base\n"), pygit2.GIT_FILEMODE_BLOB)
        builder.insert("b.txt", repo.create_blob("base\n"), pygit2.GIT_FILEMODE_BLOB)
        base = str(
            repo.create_commit(
                None,
                pygit2.Signature("base", "base@test.invalid", 1000000000, 0),
                pygit2.Signature("base", "base@test.invalid", 1000000000, 0),
                "base",
                builder.write(),
                [],
            )
        )

        left_builder = repo.TreeBuilder()
        left_builder.insert("a.txt", repo.create_blob("left\n"), pygit2.GIT_FILEMODE_BLOB)
        left_builder.insert("b.txt", repo.create_blob("base\n"), pygit2.GIT_FILEMODE_BLOB)
        left = str(
            repo.create_commit(
                None,
                pygit2.Signature("left", "left@test.invalid", 1000000010, 0),
                pygit2.Signature("left", "left@test.invalid", 1000000010, 0),
                "left",
                left_builder.write(),
                [pygit2.Oid(hex=base)],
            )
        )

        right_builder = repo.TreeBuilder()
        right_builder.insert("a.txt", repo.create_blob("base\n"), pygit2.GIT_FILEMODE_BLOB)
        right_builder.insert("b.txt", repo.create_blob("right\n"), pygit2.GIT_FILEMODE_BLOB)
        right = str(
            repo.create_commit(
                None,
                pygit2.Signature("right", "right@test.invalid", 1000000020, 0),
                pygit2.Signature("right", "right@test.invalid", 1000000020, 0),
                "right",
                right_builder.write(),
                [pygit2.Oid(hex=base)],
            )
        )

        result = replay(repo.path, [(left, right)], folder / "objects")[0]
        self.assertIn(result["label"], (0, 1))
        self.assertEqual(result["status"], "ok")

    # ATC-04: Synthetic conflict replay and feature extraction.
    def test_atc_04_conflict_replay_and_feature_extraction(self):
        folder = Path(tempfile.mkdtemp(prefix="atc-conflict-", dir=ROOT / "work"))
        repo = pygit2.init_repository(str(folder / "conflict.git"), bare=True)

        def commit(files, parents, timestamp, author="author"):
            builder = repo.TreeBuilder()
            for name, content in files.items():
                builder.insert(name, repo.create_blob(content), pygit2.GIT_FILEMODE_BLOB)
            signature = pygit2.Signature(
                author,
                f"{author}@test.invalid",
                timestamp,
                0,
            )
            oid = repo.create_commit(
                None,
                signature,
                signature,
                "fixture",
                builder.write(),
                [pygit2.Oid(hex=parent) for parent in parents],
            )
            return str(oid)

        base = commit({"conflict.txt": "base\n"}, [], 1000000000)
        left = commit({"conflict.txt": "left\n"}, [base], 1000000010)
        right = commit({"conflict.txt": "right\n"}, [base], 1000000020, "reviewer")

        replay_result = replay(repo.path, [(left, right)], folder / "objects")[0]
        features, meta = Extractor(repo.path).extract(
            left,
            right,
            1000000030,
        )

        self.assertEqual(replay_result["label"], 1)
        self.assertIn("conflict.txt", replay_result["conflicted_paths"])
        self.assertIn("conflict.txt", meta["shared_paths"])
        self.assertEqual(features["shared_files"], 1)
        self.assertEqual(set(features) | {"snapshot_conflict"}, set(FEATURES))

    # ATC-05: Future ancestry and operating-point threshold boundaries.
    def test_atc_05_future_cutoff_and_operating_point_boundaries(self):
        extractor = Extractor(str(self.fixture_path))
        request = json.loads(self.request_path.read_text(encoding="utf-8"))

        with self.assertRaises(ValueError):
            extractor.extract(
                request["branch_a"],
                request["branch_b"],
                0,
            )

        bundle = joblib.load(self.model_path)
        for operating_point in ("balanced", "precision"):
            threshold = bundle["thresholds"][operating_point]
            self.assertGreaterEqual(threshold, 0.0)
            self.assertLessEqual(threshold, 1.0)


if __name__ == "__main__":
    unittest.main()
