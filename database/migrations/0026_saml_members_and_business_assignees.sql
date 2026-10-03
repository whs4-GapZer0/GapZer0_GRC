-- One internal company: SAML membership grants global read access. Execution
-- follows persisted business assignees, never these legacy role assignments.
-- Retain historical grants for rollback/audit; do not promote them to owners.
COMMENT ON TABLE iam.global_role_assignments IS 'Legacy grants retained for history; application authorization does not consult this table.';
COMMENT ON TABLE iam.instance_role_assignments IS 'Legacy grants retained for history; execution is determined by business assignees.';
COMMENT ON COLUMN grc.instance_controls.owner_id IS 'Execution assignee; NULL inherits the Instance owner. Explicit assignments override Instance ownership.';
COMMENT ON COLUMN workflow.issues.owner_id IS 'Execution assignee for remediation and retesting; NULL inherits the control assignee.';
COMMENT ON COLUMN evidence.evidence_requests.assignee_id IS 'Only this assignee may submit the requested evidence.';

-- MVP expressly permits self approval. Append-only review history remains.
DROP TRIGGER IF EXISTS trg_evidence_version_reviews_independent ON evidence.evidence_version_reviews;
DROP TRIGGER IF EXISTS trg_mapping_reviews_independent ON catalog.mapping_reviews;

CREATE INDEX IF NOT EXISTS instance_controls_execution_owner ON grc.instance_controls(owner_id);
CREATE INDEX IF NOT EXISTS issues_execution_owner ON workflow.issues(owner_id);
CREATE INDEX IF NOT EXISTS evidence_requests_execution_assignee ON evidence.evidence_requests(assignee_id);

CREATE TABLE IF NOT EXISTS workflow.assignment_events (
    id text PRIMARY KEY,
    resource_type text NOT NULL CHECK (resource_type IN ('instance','control','issue','evidence_request')),
    resource_id text NOT NULL,
    previous_assignee_id text REFERENCES iam.users(id),
    assignee_id text NOT NULL REFERENCES iam.users(id),
    changed_by text NOT NULL REFERENCES iam.users(id),
    changed_at timestamptz NOT NULL DEFAULT now()
);
CREATE OR REPLACE VIEW workflow_api.grc_assignment_events AS SELECT * FROM workflow.assignment_events;
