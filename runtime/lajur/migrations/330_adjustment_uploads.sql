CREATE TABLE IF NOT EXISTS adjustment_uploads(
 id TEXT PRIMARY KEY,owner_user_id TEXT NOT NULL REFERENCES users(id),intent_sha256 TEXT NOT NULL,
 filename TEXT NOT NULL,content_type TEXT NOT NULL,content_sha256 TEXT NOT NULL,byte_length INTEGER NOT NULL CHECK(byte_length BETWEEN 1 AND 10485760),
 content_bytes BLOB NOT NULL CHECK(length(content_bytes)=byte_length),created_at TEXT NOT NULL,
 UNIQUE(owner_user_id,intent_sha256,filename,content_sha256)
);
CREATE TABLE IF NOT EXISTS adjustment_batch_proofs(
 upload_id TEXT PRIMARY KEY REFERENCES adjustment_uploads(id),batch_id TEXT NOT NULL REFERENCES inventory_adjustment_batches(id),created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS adjustment_upload_no_update BEFORE UPDATE ON adjustment_uploads BEGIN SELECT RAISE(ABORT,'Adjustment proof immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_upload_no_delete BEFORE DELETE ON adjustment_uploads BEGIN SELECT RAISE(ABORT,'Adjustment proof immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_proof_no_update BEFORE UPDATE ON adjustment_batch_proofs BEGIN SELECT RAISE(ABORT,'Adjustment proof link immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_proof_no_delete BEFORE DELETE ON adjustment_batch_proofs BEGIN SELECT RAISE(ABORT,'Adjustment proof link immutable'); END;
