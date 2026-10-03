-- The same relational DDL is used by PostgreSQL and the explicit local SQLite adapter.
CREATE TABLE IF NOT EXISTS grc_assignment_events (
 id TEXT PRIMARY KEY, resource_type TEXT NOT NULL, resource_id TEXT NOT NULL,
 previous_assignee_id TEXT, assignee_id TEXT NOT NULL, changed_by TEXT NOT NULL,
 changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS grc_actors (
 id TEXT PRIMARY KEY, display_name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS grc_common_controls (
 id TEXT PRIMARY KEY, control_key TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
 domain TEXT NOT NULL, display_order INTEGER NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('draft','published','retired'))
);
-- Which Common Controls a new Instance of each type is provisioned with.
CREATE TABLE IF NOT EXISTS grc_common_control_instance_types (
 common_control_id TEXT NOT NULL REFERENCES grc_common_controls(id),
 instance_type TEXT NOT NULL CHECK(instance_type IN ('legal_entity','service','system')),
 PRIMARY KEY(common_control_id, instance_type)
);
CREATE TABLE IF NOT EXISTS grc_instances (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, type TEXT NOT NULL,
 parent_id TEXT REFERENCES grc_instances(id), owner_id TEXT NOT NULL REFERENCES grc_actors(id),
 status TEXT NOT NULL DEFAULT 'active', provisioned_count INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES grc_actors(id)
);
CREATE TABLE IF NOT EXISTS grc_instance_controls (
 id TEXT PRIMARY KEY, instance_id TEXT NOT NULL REFERENCES grc_instances(id),
 common_control_id TEXT NOT NULL REFERENCES grc_common_controls(id),
 owner_id TEXT NOT NULL REFERENCES grc_actors(id), created_at TEXT NOT NULL,
 frequency TEXT NOT NULL DEFAULT 'ad_hoc',
 UNIQUE(instance_id, common_control_id)
);
-- Read-side integration table: the testing owner publishes effective results here.
CREATE TABLE IF NOT EXISTS grc_test_results (
 id TEXT PRIMARY KEY, instance_control_id TEXT NOT NULL REFERENCES grc_instance_controls(id),
 judgment TEXT NOT NULL CHECK(judgment IN ('passed','failed','blocked','inconclusive')),
 tested_at TEXT NOT NULL, priority INTEGER NOT NULL DEFAULT 5
);
CREATE TABLE IF NOT EXISTS grc_verification_alerts (
 id TEXT PRIMARY KEY, instance_control_id TEXT NOT NULL REFERENCES grc_instance_controls(id),
 source_type TEXT NOT NULL CHECK(source_type IN ('evidence_validation','test_run')),
 source_id TEXT NOT NULL, source_reference TEXT NOT NULL, title TEXT NOT NULL,
 finding_summary TEXT NOT NULL, detected_at TEXT NOT NULL,
 reported_by TEXT NOT NULL REFERENCES grc_actors(id), retest_due_at TEXT,
 resolution_state TEXT NOT NULL DEFAULT 'open' CHECK(resolution_state IN ('open','resolved')),
 resolution_id TEXT, UNIQUE(source_type, source_id, instance_control_id)
);
CREATE TABLE IF NOT EXISTS grc_issues (
 id TEXT PRIMARY KEY, instance_control_id TEXT NOT NULL REFERENCES grc_instance_controls(id),
 alert_id TEXT NOT NULL UNIQUE REFERENCES grc_verification_alerts(id),
 severity TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL,
 owner_id TEXT NOT NULL REFERENCES grc_actors(id), due_at TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'open', workstream TEXT NOT NULL DEFAULT 'remediation',
 created_at TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES grc_actors(id),
 updated_at TEXT NOT NULL, updated_by TEXT NOT NULL REFERENCES grc_actors(id), record_version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS grc_exceptions (
 id TEXT PRIMARY KEY, issue_id TEXT NOT NULL REFERENCES grc_issues(id),
 instance_control_id TEXT NOT NULL REFERENCES grc_instance_controls(id),
 exception_type TEXT NOT NULL, risk_rationale TEXT NOT NULL,
 compensating_controls TEXT NOT NULL, residual_risk TEXT NOT NULL,
 expiry_at TEXT NOT NULL, review_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', closure_reason TEXT,
 created_at TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES grc_actors(id),
 updated_at TEXT NOT NULL, updated_by TEXT NOT NULL REFERENCES grc_actors(id), record_version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS grc_timeline (
 id TEXT PRIMARY KEY, instance_control_id TEXT NOT NULL REFERENCES grc_instance_controls(id),
 type TEXT NOT NULL, subject_type TEXT NOT NULL, subject_id TEXT NOT NULL,
 summary TEXT NOT NULL, occurred_at TEXT NOT NULL,
 actor_id TEXT NOT NULL REFERENCES grc_actors(id)
);
CREATE TABLE IF NOT EXISTS grc_idempotency (
 actor_id TEXT NOT NULL REFERENCES grc_actors(id), operation TEXT NOT NULL,
 key TEXT NOT NULL, fingerprint TEXT NOT NULL, response TEXT NOT NULL,
 status INTEGER NOT NULL, PRIMARY KEY(actor_id, operation, key)
);
CREATE INDEX IF NOT EXISTS grc_tests_latest ON grc_test_results(instance_control_id, tested_at, id);
CREATE INDEX IF NOT EXISTS grc_alerts_control ON grc_verification_alerts(instance_control_id, id);
CREATE INDEX IF NOT EXISTS grc_issues_control ON grc_issues(instance_control_id, id);
CREATE INDEX IF NOT EXISTS grc_exceptions_control ON grc_exceptions(instance_control_id, expiry_at);
CREATE INDEX IF NOT EXISTS grc_timeline_control ON grc_timeline(instance_control_id, occurred_at, id);

CREATE UNIQUE INDEX IF NOT EXISTS grc_one_live_exception ON grc_exceptions(issue_id) WHERE status IN ('open','active');
