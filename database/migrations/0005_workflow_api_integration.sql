-- Additive integration with the canonical catalog/grc/workflow schema.
-- workflow_api contains views, not duplicate business tables.
CREATE SCHEMA IF NOT EXISTS workflow_api;
INSERT INTO iam.users(id,email,display_name,status) VALUES ('010000000000','system@invalid.local','System (legacy/import)','inactive') ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS iam.global_role_assignments (
 user_id text REFERENCES iam.users(id), role_id text REFERENCES iam.roles(id),
 assigned_by text REFERENCES iam.users(id), assigned_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(user_id,role_id)
);
ALTER TABLE catalog.frameworks ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT '010000000000' REFERENCES iam.users(id);
ALTER TABLE catalog.frameworks ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE catalog.frameworks ADD COLUMN IF NOT EXISTS updated_by text NOT NULL DEFAULT '010000000000' REFERENCES iam.users(id);
ALTER TABLE catalog.frameworks ADD COLUMN IF NOT EXISTS record_version integer NOT NULL DEFAULT 1;
ALTER TABLE catalog.framework_releases ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT '010000000000' REFERENCES iam.users(id);
ALTER TABLE catalog.framework_releases ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE catalog.framework_releases ADD COLUMN IF NOT EXISTS updated_by text NOT NULL DEFAULT '010000000000' REFERENCES iam.users(id);
ALTER TABLE catalog.framework_releases ADD COLUMN IF NOT EXISTS record_version integer NOT NULL DEFAULT 1;
ALTER TABLE grc.instances DROP CONSTRAINT IF EXISTS instances_instance_type_check;
ALTER TABLE grc.instances ADD CONSTRAINT instances_instance_type_check CHECK(instance_type IN ('organization','legal_entity','business_unit','service','system','data_domain','location'));
ALTER TABLE grc.instances ADD COLUMN IF NOT EXISTS provisioned_count integer NOT NULL DEFAULT 0;
ALTER TABLE grc.instances ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT '010000000000' REFERENCES iam.users(id);
UPDATE grc.instances i SET provisioned_count=(SELECT count(*) FROM grc.instance_controls c WHERE c.instance_id=i.id);
ALTER TABLE grc.instance_controls ALTER COLUMN frequency SET DEFAULT 'ad_hoc';
CREATE TABLE IF NOT EXISTS workflow.verification_alerts (
 id text PRIMARY KEY CHECK(id ~ '^[0-9]{12}$'), instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
 source_type text NOT NULL CHECK(source_type IN ('test_run','evidence_validation')), source_id text NOT NULL,
 source_reference text NOT NULL, title text NOT NULL, finding_summary text NOT NULL,
 detected_at timestamptz NOT NULL, reported_by text NOT NULL REFERENCES iam.users(id), retest_due_at timestamptz,
 resolution_state text NOT NULL DEFAULT 'open' CHECK(resolution_state IN ('open','resolved')),
 resolution_id text REFERENCES workflow.issues(id), UNIQUE(source_type,source_id,instance_control_id)
);
ALTER TABLE workflow.issues ADD COLUMN IF NOT EXISTS alert_id text UNIQUE REFERENCES workflow.verification_alerts(id);
ALTER TABLE workflow.issues ADD COLUMN IF NOT EXISTS severity text NOT NULL DEFAULT 'medium';
ALTER TABLE workflow.issues ADD COLUMN IF NOT EXISTS due_at timestamptz;
ALTER TABLE workflow.issues ADD COLUMN IF NOT EXISTS workstream text NOT NULL DEFAULT 'remediation';
ALTER TABLE workflow.issues ADD COLUMN IF NOT EXISTS created_by text NOT NULL DEFAULT '010000000000' REFERENCES iam.users(id);
ALTER TABLE workflow.issues ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE workflow.issues ADD COLUMN IF NOT EXISTS updated_by text NOT NULL DEFAULT '010000000000' REFERENCES iam.users(id);
ALTER TABLE workflow.issues ADD COLUMN IF NOT EXISTS record_version integer NOT NULL DEFAULT 1;
ALTER TABLE workflow.exceptions ADD COLUMN IF NOT EXISTS exception_type text NOT NULL DEFAULT 'risk_acceptance';
ALTER TABLE workflow.exceptions ADD COLUMN IF NOT EXISTS residual_risk text NOT NULL DEFAULT 'medium';
ALTER TABLE workflow.exceptions ADD COLUMN IF NOT EXISTS review_at timestamptz;
ALTER TABLE workflow.exceptions ADD COLUMN IF NOT EXISTS closure_reason text;
ALTER TABLE workflow.exceptions ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE workflow.exceptions ADD COLUMN IF NOT EXISTS updated_by text NOT NULL DEFAULT '010000000000' REFERENCES iam.users(id);
ALTER TABLE workflow.exceptions ADD COLUMN IF NOT EXISTS record_version integer NOT NULL DEFAULT 1;
-- New API records are serialized under an advisory transaction lock. Existing duplicate
-- exception requests are preserved for manual reconciliation instead of deleting them.
CREATE TABLE IF NOT EXISTS workflow.control_events (
 id text PRIMARY KEY, instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
 type text NOT NULL, subject_type text NOT NULL, subject_id text NOT NULL, summary text NOT NULL,
 occurred_at timestamptz NOT NULL, actor_id text NOT NULL REFERENCES iam.users(id)
);
CREATE TABLE IF NOT EXISTS workflow.idempotency (
 actor_id text REFERENCES iam.users(id), operation text NOT NULL, key text NOT NULL,
 fingerprint text NOT NULL, response text NOT NULL, status integer NOT NULL,
 PRIMARY KEY(actor_id,operation,key)
);
CREATE OR REPLACE VIEW workflow_api.grc_actors AS SELECT id,display_name FROM iam.users;
CREATE OR REPLACE VIEW workflow_api.grc_instances AS SELECT id,name,instance_type AS type,parent_id,owner_id,lifecycle_status AS status,provisioned_count,created_at,created_by FROM grc.instances;
CREATE OR REPLACE VIEW workflow_api.grc_instance_controls AS SELECT id,instance_id,common_control_id,owner_id,created_at FROM grc.instance_controls;
CREATE OR REPLACE VIEW workflow_api.grc_common_controls AS
 SELECT c.id,c.control_key,c.title,r.domain,
 row_number() OVER (PARTITION BY c.framework_release_id ORDER BY c.id)::integer AS display_order,
 CASE WHEN f.status='published' THEN c.status ELSE 'retired' END AS status
 FROM catalog.common_controls c JOIN catalog.framework_releases f ON f.id=c.framework_release_id
 JOIN LATERAL (SELECT domain FROM catalog.common_control_revisions WHERE common_control_id=c.id ORDER BY id DESC LIMIT 1) r ON true;
CREATE OR REPLACE VIEW workflow_api.grc_test_results AS SELECT id,instance_control_id,status AS judgment,completed_at AS tested_at,1 AS priority FROM testing.test_runs WHERE status IN ('passed','failed') AND completed_at IS NOT NULL;
CREATE OR REPLACE VIEW workflow_api.grc_verification_alerts AS SELECT * FROM workflow.verification_alerts;
CREATE OR REPLACE VIEW workflow_api.grc_issues AS SELECT id,instance_control_id,alert_id,severity,title,description,owner_id,due_at,status,workstream,opened_at AS created_at,created_by,updated_at,updated_by,record_version,source_test_run_id,closed_at FROM workflow.issues;
CREATE OR REPLACE VIEW workflow_api.grc_exceptions AS SELECT id,issue_id,instance_control_id,exception_type,rationale AS risk_rationale,compensating_control AS compensating_controls,residual_risk,expires_at AS expiry_at,review_at,status,closure_reason,created_at,requested_by AS created_by,updated_at,updated_by,record_version FROM workflow.exceptions;
CREATE OR REPLACE VIEW workflow_api.grc_timeline AS SELECT * FROM workflow.control_events;
CREATE OR REPLACE VIEW workflow_api.grc_idempotency AS SELECT * FROM workflow.idempotency;
CREATE INDEX IF NOT EXISTS verification_alerts_control ON workflow.verification_alerts(instance_control_id,id);
CREATE INDEX IF NOT EXISTS control_events_control ON workflow.control_events(instance_control_id,occurred_at,id);
-- Failure warnings come from actual completed test runs. Repeated updates cannot
-- reset an already handled alert. Evidence-validation producers use the same table.
CREATE OR REPLACE FUNCTION workflow.capture_test_failure() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.status='failed' AND NEW.completed_at IS NOT NULL THEN
  INSERT INTO workflow.verification_alerts(id,instance_control_id,source_type,source_id,source_reference,title,finding_summary,detected_at,reported_by)
  VALUES(NEW.id,NEW.instance_control_id,'test_run',NEW.id,'Test '||NEW.id,'Failed test '||NEW.id,COALESCE(NEW.finding_summary,'Failed test'),NEW.completed_at,COALESCE(NEW.executed_by,'010000000000'))
  ON CONFLICT DO NOTHING;
 END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS capture_test_failure ON testing.test_runs;
CREATE TRIGGER capture_test_failure AFTER INSERT OR UPDATE ON testing.test_runs FOR EACH ROW EXECUTE FUNCTION workflow.capture_test_failure();
INSERT INTO workflow.verification_alerts(id,instance_control_id,source_type,source_id,source_reference,title,finding_summary,detected_at,reported_by)
 SELECT id,instance_control_id,'test_run',id,'Test '||id,'Failed test '||id,COALESCE(finding_summary,'Failed test'),completed_at,COALESCE(executed_by,'010000000000') FROM testing.test_runs WHERE status='failed' AND completed_at IS NOT NULL ON CONFLICT DO NOTHING;

-- Link pre-existing test-sourced issues without creating or deleting any issue.
WITH chosen AS (
 SELECT DISTINCT ON (source_test_run_id) id,source_test_run_id FROM workflow.issues
 WHERE source_test_run_id IS NOT NULL ORDER BY source_test_run_id,opened_at DESC,id DESC
)
UPDATE workflow.verification_alerts a SET resolution_state='resolved',resolution_id=c.id
FROM chosen c WHERE a.source_type='test_run' AND a.source_id=c.source_test_run_id;
UPDATE workflow.issues i SET alert_id=a.id FROM workflow.verification_alerts a
WHERE a.resolution_id=i.id AND i.alert_id IS NULL;
UPDATE workflow.issues i SET workstream='exception_review'
WHERE EXISTS(SELECT 1 FROM workflow.exceptions e WHERE e.issue_id=i.id AND e.status IN ('pending_approval','active'));
