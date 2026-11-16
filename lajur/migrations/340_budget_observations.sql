CREATE TABLE IF NOT EXISTS budget_observations(
 id TEXT PRIMARY KEY,period TEXT NOT NULL,budget_version_id TEXT NOT NULL REFERENCES budget_versions(id),
 sequence INTEGER NOT NULL CHECK(sequence>0 AND typeof(sequence)='integer'),recorded_at TEXT NOT NULL,
 previous_observation_id TEXT REFERENCES budget_observations(id),snapshot_json TEXT NOT NULL,snapshot_sha256 TEXT NOT NULL,
 source_marks_json TEXT NOT NULL,UNIQUE(period,sequence)
);
CREATE INDEX IF NOT EXISTS budget_observation_period_time ON budget_observations(period,recorded_at,sequence);
CREATE TRIGGER IF NOT EXISTS budget_observation_no_update BEFORE UPDATE ON budget_observations BEGIN SELECT RAISE(ABORT,'Budget observation immutable'); END;
CREATE TRIGGER IF NOT EXISTS budget_observation_no_delete BEFORE DELETE ON budget_observations BEGIN SELECT RAISE(ABORT,'Budget observation immutable'); END;
