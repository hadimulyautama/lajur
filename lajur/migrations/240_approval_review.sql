CREATE TABLE IF NOT EXISTS approval_review_snapshots(
 request_id TEXT PRIMARY KEY REFERENCES approval_requests(id),
 payload_json TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS approval_review_no_update BEFORE UPDATE ON approval_review_snapshots BEGIN SELECT RAISE(ABORT,'Snapshot review approval immutable'); END;
CREATE TRIGGER IF NOT EXISTS approval_review_no_delete BEFORE DELETE ON approval_review_snapshots BEGIN SELECT RAISE(ABORT,'Snapshot review approval tidak dihapus'); END;
