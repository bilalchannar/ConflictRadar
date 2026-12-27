const fs = require("node:fs/promises");
const path = require("node:path");
const { ApiError } = require("../errors");

const featureGroups = [
  {
    id: "file-overlap",
    label: "File overlap",
    names: ["files_a", "files_b", "shared_files", "file_jaccard", "file_type_count", "binary_files"],
  },
  {
    id: "line-overlap",
    label: "Line overlap and trial-merge signal",
    names: ["overlap_hunk_pairs", "line_overlap_files", "snapshot_conflict"],
  },
  {
    id: "churn",
    label: "Changes and commit activity",
    names: [
      "net_added_a", "net_deleted_a", "net_added_b", "net_deleted_b",
      "shared_net_churn", "commits_a", "commits_b", "commit_churn_a",
      "commit_churn_b", "shared_commit_touches",
    ],
  },
  {
    id: "authors",
    label: "Authors",
    names: ["authors_a", "authors_b", "shared_authors", "author_jaccard"],
  },
  {
    id: "timing",
    label: "Timing",
    names: ["divergence_hours", "last_commit_gap_hours"],
  },
];

const featureLabels = {
  files_a: "Changed files · Branch A",
  files_b: "Changed files · Branch B",
  shared_files: "Files changed on both branches",
  file_jaccard: "File overlap ratio",
  overlap_hunk_pairs: "Overlapping edit sections",
  line_overlap_files: "Files with overlapping line edits",
  net_added_a: "Lines added · Branch A",
  net_deleted_a: "Lines removed · Branch A",
  net_added_b: "Lines added · Branch B",
  net_deleted_b: "Lines removed · Branch B",
  shared_net_churn: "Line changes in shared files",
  commits_a: "Commits unique to Branch A",
  commits_b: "Commits unique to Branch B",
  authors_a: "Authors · Branch A",
  authors_b: "Authors · Branch B",
  shared_authors: "Authors on both branches",
  author_jaccard: "Author overlap ratio",
  commit_churn_a: "Commit changes · Branch A",
  commit_churn_b: "Commit changes · Branch B",
  shared_commit_touches: "Commits touching shared files",
  file_type_count: "Different file types changed",
  binary_files: "Binary file changes",
  divergence_hours: "Hours since common base",
  last_commit_gap_hours: "Time between latest branch commits",
  snapshot_conflict: "Trial merge found a conflict",
};

// v4 history signals, grouped as described in the feature dictionary.
function extendedFeatureGroups(dictionary, schema) {
  const used = new Set(schema.extended_feature_names || []);
  const groups = new Map();
  for (const feature of dictionary.extended_features || []) {
    if (!used.has(feature.name)) continue;
    if (!groups.has(feature.group)) groups.set(feature.group, []);
    groups.get(feature.group).push({
      name: feature.name,
      label: feature.name.replaceAll("_", " "),
      description: feature.meaning,
    });
  }
  return [...groups].map(([label, features]) => ({
    id: label.toLowerCase().replace(/[^a-z]+/g, "-"),
    label,
    features,
  }));
}

async function readJson(filePath) {
  try {
    return JSON.parse(await fs.readFile(filePath, "utf8"));
  } catch (error) {
    throw new ApiError(
      503,
      "model_evaluation_unavailable",
      "Saved model performance data could not be loaded.",
      error,
    );
  }
}

function performanceRow(key, label, kind, metrics) {
  const matrix = metrics?.confusion_matrix;
  if (
    !metrics ||
    !Array.isArray(matrix) || matrix.length !== 2 ||
    !Array.isArray(matrix[0]) || matrix[0].length !== 2 ||
    !Array.isArray(matrix[1]) || matrix[1].length !== 2
  ) {
    throw new ApiError(
      503,
      "model_evaluation_invalid",
      "Saved model performance data has an invalid format.",
    );
  }
  return {
    key,
    label,
    kind,
    threshold: metrics.threshold,
    cases: metrics.n,
    conflicts: metrics.conflicts,
    conflict_precision: metrics.conflict.precision,
    conflict_recall: metrics.conflict.recall,
    conflict_f1: metrics.conflict.f1,
    conflict_roc_auc: metrics.conflict.roc_auc,
    confusion_matrix: {
      true_clean: matrix[0][0],
      false_conflict: matrix[0][1],
      missed_conflict: matrix[1][0],
      true_conflict: matrix[1][1],
    },
  };
}

async function getModelPerformance(settings) {
  const root = settings.projectRoot;
  const [schema, dictionary, fresh, frozen, validation, development, examples] = await Promise.all([
    readJson(path.join(root, "model", "schema.json")),
    readJson(path.join(root, "pipeline", "feature_dictionary.json")),
    readJson(path.join(root, "evaluation", "fresh_evaluation.json")),
    readJson(path.join(root, "evaluation", "frozen_model.json")),
    readJson(path.join(root, "evaluation", "data_validation.json")),
    readJson(path.join(root, "evaluation", "development_evaluation.json")),
    readJson(path.join(root, "model", "example_responses.json")),
  ]);

  const dictionaryByName = new Map(
    dictionary.ordered_features.map((feature) => [feature.name, feature]),
  );
  const groupedNames = featureGroups.flatMap((group) => group.names);
  if (
    schema.feature_names.length !== 25 ||
    groupedNames.length !== schema.feature_names.length ||
    new Set(groupedNames).size !== schema.feature_names.length ||
    schema.feature_names.some((name) => !groupedNames.includes(name)) ||
    schema.feature_names.some((name) => !dictionaryByName.has(name))
  ) {
    throw new ApiError(
      503,
      "model_features_invalid",
      "Saved model feature metadata does not match the frozen 25-feature schema.",
    );
  }

  const operatingRows = [
    performanceRow("balanced", "Model · Balanced", "model", fresh.overall.v4_balanced),
    performanceRow("precision", "Model · Precision", "model", fresh.overall.v4_precision),
  ];
  const baselineRows = [
    performanceRow("same-files", "Same-files rule", "baseline", fresh.overall.file_overlap),
    performanceRow("same-lines", "Same-lines rule", "baseline", fresh.overall.file_line_overlap),
    performanceRow("trial-merge", "Git trial-merge rule", "baseline", fresh.overall.snapshot_trial_merge),
  ];

  return {
    model: {
      type: "Gradient-boosted trees + logistic regression",
      library: "scikit-learn",
      version: schema.model_version || examples.default?.feature_version || "Unavailable",
      status: fresh.status,
      feature_count: schema.feature_names.length + (schema.extended_feature_names?.length || 0),
      default_operating_point: schema.default_operating_point,
      thresholds: schema.thresholds,
      parameters: development.selected_parameters,
      feature_groups: [
        ...featureGroups.map((group) => ({
          id: group.id,
          label: group.label,
          features: group.names.map((name) => ({
            name,
            label: featureLabels[name] || name,
            description: dictionaryByName.get(name).meaning,
          })),
        })),
        ...extendedFeatureGroups(dictionary, schema),
      ],
    },
    fresh_evaluation: {
      status: fresh.status,
      cases: fresh.cases,
      conflicts: fresh.conflicts,
      clean_cases: fresh.cases - fresh.conflicts,
      repository_families: fresh.repositories,
      protocol: fresh.fresh_protocol,
      model_hash_verified: validation.model_freeze_hash_verified === true &&
        validation.model_sha256 === frozen.model_sha256 &&
        fresh.model_sha256 === frozen.model_sha256,
      limitations: fresh.limitations,
      model_rows: operatingRows,
      baseline_rows: baselineRows,
    },
  };
}

module.exports = { getModelPerformance };
