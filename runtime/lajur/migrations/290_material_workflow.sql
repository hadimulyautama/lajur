CREATE TABLE IF NOT EXISTS material_request_events(
 id TEXT PRIMARY KEY,request_id TEXT NOT NULL REFERENCES inventory_material_requests(id),
 revision INTEGER NOT NULL CHECK(revision>0),action TEXT NOT NULL CHECK(action IN('create','edit','submit','cancel')),
 state TEXT NOT NULL CHECK(state IN('draft','submitted','cancelled')),effective_date TEXT NOT NULL,
 warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),snapshot_json TEXT NOT NULL,
 actor_id TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,UNIQUE(request_id,revision)
);
CREATE TABLE IF NOT EXISTS material_request_event_lines(
 event_id TEXT NOT NULL REFERENCES material_request_events(id),line_id TEXT NOT NULL REFERENCES inventory_material_request_lines(id),
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0 AND typeof(quantity_milli)='integer'),
 product_snapshot_json TEXT NOT NULL,sequence INTEGER NOT NULL CHECK(sequence>0),
 PRIMARY KEY(event_id,line_id),UNIQUE(event_id,sequence)
);
CREATE TABLE IF NOT EXISTS material_request_event_tags(
 event_id TEXT NOT NULL REFERENCES material_request_events(id),tag_id TEXT NOT NULL REFERENCES configuration_records(id),
 name_snapshot TEXT NOT NULL,PRIMARY KEY(event_id,tag_id)
);
CREATE TRIGGER IF NOT EXISTS material_request_event_no_update BEFORE UPDATE ON material_request_events BEGIN SELECT RAISE(ABORT,'Material event immutable'); END;
CREATE TRIGGER IF NOT EXISTS material_request_event_no_delete BEFORE DELETE ON material_request_events BEGIN SELECT RAISE(ABORT,'Material event immutable'); END;
CREATE TRIGGER IF NOT EXISTS material_request_event_lines_no_update BEFORE UPDATE ON material_request_event_lines BEGIN SELECT RAISE(ABORT,'Material event lines immutable'); END;
CREATE TRIGGER IF NOT EXISTS material_request_event_lines_no_delete BEFORE DELETE ON material_request_event_lines BEGIN SELECT RAISE(ABORT,'Material event lines immutable'); END;
CREATE TRIGGER IF NOT EXISTS material_request_event_tags_no_update BEFORE UPDATE ON material_request_event_tags BEGIN SELECT RAISE(ABORT,'Material event tags immutable'); END;
CREATE TRIGGER IF NOT EXISTS material_request_event_tags_no_delete BEFORE DELETE ON material_request_event_tags BEGIN SELECT RAISE(ABORT,'Material event tags immutable'); END;
CREATE TABLE IF NOT EXISTS material_issue_request_versions(
 operation_id TEXT PRIMARY KEY REFERENCES inventory_material_issues(operation_id),
 event_id TEXT REFERENCES material_request_events(id)
);
CREATE TRIGGER IF NOT EXISTS material_issue_version_no_update BEFORE UPDATE ON material_issue_request_versions BEGIN SELECT RAISE(ABORT,'Issued request version immutable'); END;
CREATE TRIGGER IF NOT EXISTS material_issue_version_no_delete BEFORE DELETE ON material_issue_request_versions BEGIN SELECT RAISE(ABORT,'Issued request version immutable'); END;
