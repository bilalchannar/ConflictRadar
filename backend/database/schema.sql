CREATE TABLE IF NOT EXISTS conflict_analyses (
    analysis_id UUID PRIMARY KEY,
    repository_id TEXT NOT NULL,
    branch_a TEXT NOT NULL,
    branch_b TEXT NOT NULL,
    commit_sha_a CHAR(40) NOT NULL CHECK (commit_sha_a ~ '^[0-9a-f]{40}$'),
    commit_sha_b CHAR(40) NOT NULL CHECK (commit_sha_b ~ '^[0-9a-f]{40}$'),
    risk_score DOUBLE PRECISION NOT NULL CHECK (risk_score >= 0 AND risk_score <= 1),
    threshold DOUBLE PRECISION NOT NULL CHECK (threshold >= 0 AND threshold <= 1),
    above_threshold BOOLEAN NOT NULL,
    operating_point TEXT NOT NULL,
    model_status TEXT NOT NULL,
    snapshot_conflict SMALLINT NOT NULL CHECK (snapshot_conflict IN (0, 1)),
    analysis_timestamp TIMESTAMPTZ NOT NULL,
    prediction_details JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS conflict_analyses_timestamp_idx
    ON conflict_analyses (analysis_timestamp DESC);
