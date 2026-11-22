-- No backfill: existing/imported history retains unknown original party identity.
CREATE TABLE IF NOT EXISTS document_logo_blobs(
 sha256 TEXT PRIMARY KEY, content_base64 TEXT NOT NULL,
 content_type TEXT NOT NULL CHECK(content_type IN ('image/png','image/jpeg')),
 byte_length INTEGER NOT NULL CHECK(byte_length>0 AND byte_length<=1048576),
 width INTEGER NOT NULL CHECK(width>0 AND width<=3000), height INTEGER NOT NULL CHECK(height>0 AND height<=3000),
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ledger_company_profile_versions(
 payload_sha256 TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK(revision>=0),
 profile_version_id TEXT, profile_json TEXT NOT NULL,
 logo_sha256 TEXT REFERENCES document_logo_blobs(sha256), captured_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ledger_company_profile_projection(
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), revision INTEGER NOT NULL CHECK(revision>=0),
 version_sha256 TEXT NOT NULL REFERENCES ledger_company_profile_versions(payload_sha256), updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS financial_document_parties(
 document_id TEXT PRIMARY KEY REFERENCES documents(id),
 identity_json TEXT NOT NULL, identity_sha256 TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('captured_at_creation','legacy_unknown')),
 profile_version_sha256 TEXT REFERENCES ledger_company_profile_versions(payload_sha256),
 logo_sha256 TEXT REFERENCES document_logo_blobs(sha256), captured_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trade_document_parties(
 trade_document_id TEXT PRIMARY KEY REFERENCES trade_documents(id),
 identity_json TEXT NOT NULL, identity_sha256 TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('captured_at_creation','legacy_unknown')),
 profile_version_sha256 TEXT REFERENCES ledger_company_profile_versions(payload_sha256),
 logo_sha256 TEXT REFERENCES document_logo_blobs(sha256), captured_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS document_logo_no_update BEFORE UPDATE ON document_logo_blobs BEGIN SELECT RAISE(ABORT,'Logo dokumen immutable'); END;
CREATE TRIGGER IF NOT EXISTS document_logo_no_delete BEFORE DELETE ON document_logo_blobs BEGIN SELECT RAISE(ABORT,'Logo historis tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS ledger_profile_version_no_update BEFORE UPDATE ON ledger_company_profile_versions BEGIN SELECT RAISE(ABORT,'Snapshot profil perusahaan immutable'); END;
CREATE TRIGGER IF NOT EXISTS ledger_profile_version_no_delete BEFORE DELETE ON ledger_company_profile_versions BEGIN SELECT RAISE(ABORT,'Versi profil historis tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS financial_parties_no_update BEFORE UPDATE ON financial_document_parties BEGIN SELECT RAISE(ABORT,'Identitas dokumen keuangan immutable'); END;
CREATE TRIGGER IF NOT EXISTS financial_parties_no_delete BEFORE DELETE ON financial_document_parties BEGIN SELECT RAISE(ABORT,'Identitas historis dokumen tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS trade_parties_no_update BEFORE UPDATE ON trade_document_parties BEGIN SELECT RAISE(ABORT,'Identitas dokumen perdagangan immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_parties_no_delete BEFORE DELETE ON trade_document_parties BEGIN SELECT RAISE(ABORT,'Identitas historis perdagangan tidak dapat dihapus'); END;
