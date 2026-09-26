-- Evidence governance records and operational history. No file body, upload
-- session, or connector credential is stored in PostgreSQL.

CREATE SCHEMA IF NOT EXISTS evidence;
CREATE SCHEMA IF NOT EXISTS testing;
CREATE SCHEMA IF NOT EXISTS workflow;
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE IF NOT EXISTS evidence.evidence_assets (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    asset_key text NOT NULL UNIQUE,
    owner_instance_id text NOT NULL REFERENCES grc.instances(id),
    owner_id text REFERENCES iam.users(id),
    title text NOT NULL,
    media_type text,
    source_type text NOT NULL CHECK (source_type IN ('manual_upload', 'connector', 'external_reference')),
    classification text NOT NULL,
    retention_policy_key text,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived', 'quarantined')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS evidence.evidence_versions (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    evidence_asset_id text NOT NULL REFERENCES evidence.evidence_assets(id),
    version_no integer NOT NULL CHECK (version_no > 0),
    storage_reference text,
    original_url text,
    sha256 text,
    content_status text NOT NULL DEFAULT 'pending' CHECK (content_status IN ('pending', 'available', 'quarantined', 'unavailable')),
    submitted_by text REFERENCES iam.users(id),
    collected_by text REFERENCES iam.users(id),
    submitted_at timestamptz NOT NULL DEFAULT now(),
    valid_from date,
    valid_until date,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    CHECK (storage_reference IS NOT NULL OR original_url IS NOT NULL),
    CHECK (valid_until IS NULL OR valid_from IS NULL OR valid_until >= valid_from),
    UNIQUE (evidence_asset_id, version_no)
);

CREATE TABLE IF NOT EXISTS evidence.evidence_version_coverages (
    evidence_version_id text NOT NULL REFERENCES evidence.evidence_versions(id) ON DELETE CASCADE,
    instance_id text NOT NULL REFERENCES grc.instances(id),
    coverage_start date,
    coverage_end date,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (coverage_end IS NULL OR coverage_start IS NULL OR coverage_end >= coverage_start),
    PRIMARY KEY (evidence_version_id, instance_id)
);

CREATE TABLE IF NOT EXISTS evidence.evidence_version_reviews (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    evidence_version_id text NOT NULL REFERENCES evidence.evidence_versions(id),
    reviewer_id text NOT NULL REFERENCES iam.users(id),
    decision text NOT NULL CHECK (decision IN ('accepted', 'rejected', 'needs_information')),
    comment text,
    reviewed_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS evidence.control_evidence_links (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    evidence_asset_id text NOT NULL REFERENCES evidence.evidence_assets(id),
    link_mode text NOT NULL CHECK (link_mode IN ('rolling', 'snapshot')),
    snapshot_version_id text REFERENCES evidence.evidence_versions(id),
    purpose text,
    linked_by text REFERENCES iam.users(id),
    linked_at timestamptz NOT NULL DEFAULT now(),
    unlinked_by text REFERENCES iam.users(id),
    unlinked_at timestamptz,
    CHECK ((link_mode = 'rolling' AND snapshot_version_id IS NULL) OR
           (link_mode = 'snapshot' AND snapshot_version_id IS NOT NULL)),
    CHECK ((unlinked_by IS NULL) = (unlinked_at IS NULL))
);

CREATE UNIQUE INDEX IF NOT EXISTS control_evidence_links_one_active_link
    ON evidence.control_evidence_links (instance_control_id, evidence_asset_id)
    WHERE unlinked_at IS NULL;

CREATE TABLE IF NOT EXISTS evidence.evidence_requests (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    assignee_id text REFERENCES iam.users(id),
    requested_by text REFERENCES iam.users(id),
    title text NOT NULL,
    request_policy text,
    due_at timestamptz,
    target_period_start date,
    target_period_end date,
    state text NOT NULL DEFAULT 'draft' CHECK (state IN ('draft', 'open', 'submitted', 'in_review', 'accepted', 'rejected', 'cancelled')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (target_period_end IS NULL OR target_period_start IS NULL OR target_period_end >= target_period_start)
);

CREATE TABLE IF NOT EXISTS evidence.evidence_request_submissions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id text NOT NULL REFERENCES evidence.evidence_requests(id),
    evidence_version_id text NOT NULL REFERENCES evidence.evidence_versions(id),
    submission_no integer NOT NULL CHECK (submission_no > 0),
    submitted_by text REFERENCES iam.users(id),
    submitted_at timestamptz NOT NULL DEFAULT now(),
    note text,
    UNIQUE (request_id, submission_no)
);

CREATE TABLE IF NOT EXISTS testing.test_definitions (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    common_control_id text NOT NULL REFERENCES catalog.common_controls(id),
    title text NOT NULL,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'retired')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS testing.test_definition_revisions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    test_definition_id text NOT NULL REFERENCES testing.test_definitions(id),
    revision_no integer NOT NULL CHECK (revision_no > 0),
    description text NOT NULL,
    method text NOT NULL,
    sample text,
    pass_criteria text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (test_definition_id, revision_no)
);

CREATE TABLE IF NOT EXISTS testing.test_runs (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    test_definition_revision_id bigint NOT NULL REFERENCES testing.test_definition_revisions(id),
    executed_by text REFERENCES iam.users(id),
    status text NOT NULL CHECK (status IN ('planned', 'running', 'passed', 'failed', 'blocked', 'inconclusive')),
    finding_summary text,
    started_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (completed_at IS NULL OR started_at IS NULL OR completed_at >= started_at)
);

CREATE TABLE IF NOT EXISTS testing.test_run_evidence (
    test_run_id text NOT NULL REFERENCES testing.test_runs(id) ON DELETE CASCADE,
    evidence_version_id text NOT NULL REFERENCES evidence.evidence_versions(id),
    purpose text,
    PRIMARY KEY (test_run_id, evidence_version_id)
);

CREATE TABLE IF NOT EXISTS testing.failure_assessments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    test_run_id text NOT NULL UNIQUE REFERENCES testing.test_runs(id),
    assessed_by text REFERENCES iam.users(id),
    outcome text NOT NULL CHECK (outcome IN ('remediation', 'exception', 'no_follow_up')),
    rationale text NOT NULL,
    assessed_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workflow.issues (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    source_test_run_id text REFERENCES testing.test_runs(id),
    title text NOT NULL,
    description text,
    status text NOT NULL CHECK (status IN ('open', 'in_progress', 'resolved', 'closed')),
    owner_id text REFERENCES iam.users(id),
    opened_at timestamptz NOT NULL DEFAULT now(),
    closed_at timestamptz
);

CREATE TABLE IF NOT EXISTS workflow.remediations (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    issue_id text NOT NULL REFERENCES workflow.issues(id),
    owner_id text REFERENCES iam.users(id),
    plan text NOT NULL,
    due_at timestamptz,
    status text NOT NULL CHECK (status IN ('planned', 'in_progress', 'implemented', 'verified', 'cancelled')),
    created_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz
);

CREATE TABLE IF NOT EXISTS workflow.exceptions (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    issue_id text REFERENCES workflow.issues(id),
    rationale text NOT NULL,
    compensating_control text,
    requested_by text REFERENCES iam.users(id),
    status text NOT NULL CHECK (status IN ('draft', 'pending_approval', 'active', 'rejected', 'expired', 'cancelled')),
    expires_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workflow.exception_decisions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    exception_id text NOT NULL REFERENCES workflow.exceptions(id),
    approver_id text NOT NULL REFERENCES iam.users(id),
    decision text NOT NULL CHECK (decision IN ('approved', 'rejected', 'revoked')),
    comment text,
    decided_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workflow.issue_evidence_links (
    issue_id text NOT NULL REFERENCES workflow.issues(id) ON DELETE CASCADE,
    evidence_version_id text NOT NULL REFERENCES evidence.evidence_versions(id),
    purpose text NOT NULL CHECK (purpose IN ('cause', 'remediation', 'exception')),
    linked_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (issue_id, evidence_version_id, purpose)
);

CREATE TABLE IF NOT EXISTS audit.audit_streams (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instance_id text NOT NULL UNIQUE REFERENCES grc.instances(id),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit.audit_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    audit_stream_id bigint NOT NULL REFERENCES audit.audit_streams(id),
    actor_id text REFERENCES iam.users(id),
    event_type text NOT NULL,
    subject_type text NOT NULL,
    subject_id text NOT NULL,
    before_state jsonb,
    after_state jsonb,
    occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit.audit_packages (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    instance_id text NOT NULL REFERENCES grc.instances(id),
    as_of_at timestamptz NOT NULL,
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'sealed')),
    manifest_hash text,
    sealed_by text REFERENCES iam.users(id),
    sealed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((status = 'open' AND manifest_hash IS NULL AND sealed_by IS NULL AND sealed_at IS NULL) OR
           (status = 'sealed' AND manifest_hash IS NOT NULL AND sealed_by IS NOT NULL AND sealed_at IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS audit.audit_package_control_items (
    audit_package_id text NOT NULL REFERENCES audit.audit_packages(id) ON DELETE CASCADE,
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    snapshot jsonb NOT NULL,
    PRIMARY KEY (audit_package_id, instance_control_id)
);

CREATE TABLE IF NOT EXISTS audit.audit_package_evidence_versions (
    audit_package_id text NOT NULL REFERENCES audit.audit_packages(id) ON DELETE CASCADE,
    evidence_version_id text NOT NULL REFERENCES evidence.evidence_versions(id),
    snapshot jsonb NOT NULL,
    PRIMARY KEY (audit_package_id, evidence_version_id)
);

CREATE TABLE IF NOT EXISTS audit.audit_package_test_runs (
    audit_package_id text NOT NULL REFERENCES audit.audit_packages(id) ON DELETE CASCADE,
    test_run_id text NOT NULL REFERENCES testing.test_runs(id),
    snapshot jsonb NOT NULL,
    PRIMARY KEY (audit_package_id, test_run_id)
);

CREATE TABLE IF NOT EXISTS grc.instance_coverage_snapshots (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instance_id text NOT NULL REFERENCES grc.instances(id),
    as_of_at timestamptz NOT NULL,
    total_controls integer NOT NULL CHECK (total_controls >= 0),
    passed_controls integer NOT NULL CHECK (passed_controls >= 0),
    failed_controls integer NOT NULL CHECK (failed_controls >= 0),
    untested_controls integer NOT NULL CHECK (untested_controls >= 0),
    blocked_controls integer NOT NULL CHECK (blocked_controls >= 0),
    usable_evidence_controls integer NOT NULL CHECK (usable_evidence_controls >= 0),
    compliance_percent numeric(5,2) NOT NULL CHECK (compliance_percent BETWEEN 0 AND 100),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (instance_id, as_of_at)
);

CREATE TABLE IF NOT EXISTS grc.instance_domain_coverage_snapshots (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instance_coverage_snapshot_id bigint NOT NULL REFERENCES grc.instance_coverage_snapshots(id) ON DELETE CASCADE,
    domain text NOT NULL,
    total_controls integer NOT NULL CHECK (total_controls >= 0),
    passed_controls integer NOT NULL CHECK (passed_controls >= 0),
    compliance_percent numeric(5,2) NOT NULL CHECK (compliance_percent BETWEEN 0 AND 100),
    UNIQUE (instance_coverage_snapshot_id, domain)
);

CREATE OR REPLACE FUNCTION evidence.validate_independent_evidence_review()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    submitter text;
    collector text;
BEGIN
    SELECT submitted_by, collected_by INTO submitter, collector
    FROM evidence.evidence_versions WHERE id = NEW.evidence_version_id;
    IF NEW.reviewer_id = submitter OR NEW.reviewer_id = collector THEN
        RAISE EXCEPTION 'an evidence submitter or collector cannot review the same version';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_evidence_version_reviews_independent ON evidence.evidence_version_reviews;
CREATE TRIGGER trg_evidence_version_reviews_independent
BEFORE INSERT ON evidence.evidence_version_reviews
FOR EACH ROW EXECUTE FUNCTION evidence.validate_independent_evidence_review();

CREATE OR REPLACE FUNCTION evidence.validate_snapshot_asset()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    version_asset text;
BEGIN
    IF NEW.snapshot_version_id IS NULL THEN
        RETURN NEW;
    END IF;
    SELECT evidence_asset_id INTO version_asset
    FROM evidence.evidence_versions WHERE id = NEW.snapshot_version_id;
    IF version_asset IS DISTINCT FROM NEW.evidence_asset_id THEN
        RAISE EXCEPTION 'snapshot version must belong to the linked evidence asset';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_control_evidence_links_snapshot_asset ON evidence.control_evidence_links;
CREATE TRIGGER trg_control_evidence_links_snapshot_asset
BEFORE INSERT OR UPDATE ON evidence.control_evidence_links
FOR EACH ROW EXECUTE FUNCTION evidence.validate_snapshot_asset();

CREATE OR REPLACE FUNCTION evidence.prevent_link_rewrite()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.instance_control_id IS DISTINCT FROM NEW.instance_control_id
       OR OLD.evidence_asset_id IS DISTINCT FROM NEW.evidence_asset_id
       OR OLD.link_mode IS DISTINCT FROM NEW.link_mode
       OR OLD.snapshot_version_id IS DISTINCT FROM NEW.snapshot_version_id
       OR OLD.linked_by IS DISTINCT FROM NEW.linked_by
       OR OLD.linked_at IS DISTINCT FROM NEW.linked_at
       OR OLD.unlinked_at IS NOT NULL THEN
        RAISE EXCEPTION 'evidence links are immutable except for one unlink event';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_control_evidence_links_unlink_only ON evidence.control_evidence_links;
CREATE TRIGGER trg_control_evidence_links_unlink_only
BEFORE UPDATE ON evidence.control_evidence_links
FOR EACH ROW EXECUTE FUNCTION evidence.prevent_link_rewrite();

CREATE OR REPLACE FUNCTION catalog.validate_independent_mapping_review()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    proposer text;
BEGIN
    SELECT proposed_by INTO proposer
    FROM catalog.control_requirement_mappings
    WHERE common_control_revision_id = NEW.common_control_revision_id
      AND requirement_id = NEW.requirement_id;
    IF NEW.reviewer_id = proposer THEN
        RAISE EXCEPTION 'a mapping proposer cannot review the same mapping';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_mapping_reviews_independent ON catalog.mapping_reviews;
CREATE TRIGGER trg_mapping_reviews_independent
BEFORE INSERT ON catalog.mapping_reviews
FOR EACH ROW EXECUTE FUNCTION catalog.validate_independent_mapping_review();

CREATE OR REPLACE VIEW evidence.v_usable_versions AS
SELECT DISTINCT ON (version.evidence_asset_id)
    version.id AS evidence_version_id,
    version.evidence_asset_id,
    version.version_no,
    version.storage_reference,
    version.sha256,
    version.valid_from,
    version.valid_until,
    review.decision AS review_status
FROM evidence.evidence_versions AS version
JOIN LATERAL (
    SELECT decision
    FROM evidence.evidence_version_reviews
    WHERE evidence_version_id = version.id
    ORDER BY reviewed_at DESC, id DESC
    LIMIT 1
) AS review ON true
WHERE version.content_status = 'available'
  AND review.decision = 'accepted'
  AND (version.valid_from IS NULL OR version.valid_from <= current_date)
  AND (version.valid_until IS NULL OR version.valid_until >= current_date)
ORDER BY version.evidence_asset_id, version.version_no DESC;

CREATE OR REPLACE VIEW evidence.v_asset_current_status AS
SELECT
    asset.id AS evidence_asset_id,
    asset.asset_key,
    asset.title,
    latest.id AS latest_version_id,
    usable.evidence_version_id AS usable_version_id,
    asset.status
FROM evidence.evidence_assets AS asset
LEFT JOIN LATERAL (
    SELECT id
    FROM evidence.evidence_versions
    WHERE evidence_asset_id = asset.id
    ORDER BY version_no DESC
    LIMIT 1
) AS latest ON true
LEFT JOIN evidence.v_usable_versions AS usable ON usable.evidence_asset_id = asset.id;

CREATE OR REPLACE VIEW evidence.v_request_current_submission AS
SELECT
    request.id AS evidence_request_id,
    request.state,
    request.due_at,
    (request.due_at IS NOT NULL AND request.due_at < now()
        AND request.state NOT IN ('accepted', 'cancelled')) AS is_overdue,
    submission.evidence_version_id,
    submission.submitted_at,
    submission.submission_no
FROM evidence.evidence_requests AS request
LEFT JOIN LATERAL (
    SELECT evidence_version_id, submitted_at, submission_no
    FROM evidence.evidence_request_submissions
    WHERE request_id = request.id
    ORDER BY submission_no DESC
    LIMIT 1
) AS submission ON true;

CREATE OR REPLACE VIEW grc.v_instance_control_register AS
SELECT
    control.id AS instance_control_id,
    control.instance_id,
    common.id AS common_control_id,
    common.control_key,
    common.title,
    revision.domain,
    control.owner_id,
    latest_test.status AS latest_judgment,
    latest_test.completed_at AS latest_tested_at,
    COALESCE(usable_evidence.count, 0) AS usable_evidence_count,
    CASE
        WHEN latest_test.status = 'failed' THEN 'issue_open'
        WHEN COALESCE(usable_evidence.count, 0) = 0 THEN 'evidence_due'
        WHEN latest_test.status IS NULL THEN 'not_ready'
        WHEN latest_test.status = 'blocked' THEN 'under_review'
        ELSE 'operating'
    END AS operational_state
FROM grc.instance_controls AS control
JOIN catalog.common_controls AS common ON common.id = control.common_control_id
JOIN LATERAL (
    SELECT * FROM catalog.common_control_revisions
    WHERE common_control_id = common.id
    ORDER BY id DESC LIMIT 1
) AS revision ON true
LEFT JOIN LATERAL (
    SELECT status, completed_at
    FROM testing.test_runs
    WHERE instance_control_id = control.id
    ORDER BY completed_at DESC NULLS LAST, created_at DESC
    LIMIT 1
) AS latest_test ON true
LEFT JOIN LATERAL (
    SELECT count(*) AS count
    FROM evidence.control_evidence_links AS link
    JOIN evidence.v_usable_versions AS usable
      ON usable.evidence_asset_id = link.evidence_asset_id
    WHERE link.instance_control_id = control.id
      AND link.unlinked_at IS NULL
) AS usable_evidence ON true;

CREATE OR REPLACE VIEW grc.v_instance_coverage AS
SELECT
    instance_id,
    count(*) AS total_controls,
    count(*) FILTER (WHERE latest_judgment = 'passed') AS passed_controls,
    count(*) FILTER (WHERE latest_judgment = 'failed') AS failed_controls,
    count(*) FILTER (WHERE latest_judgment IS NULL) AS untested_controls,
    count(*) FILTER (WHERE latest_judgment = 'blocked') AS blocked_controls,
    count(*) FILTER (WHERE usable_evidence_count > 0) AS usable_evidence_controls,
    ROUND(
        100.0 * count(*) FILTER (WHERE latest_judgment = 'passed') / NULLIF(count(*), 0), 2
    ) AS compliance_percent
FROM grc.v_instance_control_register
GROUP BY instance_id;

CREATE OR REPLACE VIEW grc.v_instance_domain_coverage AS
SELECT
    instance_id,
    domain,
    count(*) AS total_controls,
    count(*) FILTER (WHERE latest_judgment = 'passed') AS passed_controls,
    ROUND(
        100.0 * count(*) FILTER (WHERE latest_judgment = 'passed') / NULLIF(count(*), 0), 2
    ) AS compliance_percent
FROM grc.v_instance_control_register
GROUP BY instance_id, domain;

CREATE OR REPLACE VIEW workflow.v_issue_closure_eligibility AS
SELECT
    issue.id AS issue_id,
    issue.instance_control_id,
    EXISTS (
        SELECT 1 FROM workflow.remediations
        WHERE issue_id = issue.id AND status = 'verified'
    ) AS has_verified_remediation,
    EXISTS (
        SELECT 1 FROM testing.test_runs
        WHERE instance_control_id = issue.instance_control_id AND status = 'passed'
    ) AS has_passing_retest,
    (
        EXISTS (SELECT 1 FROM workflow.remediations WHERE issue_id = issue.id AND status = 'verified')
        AND EXISTS (
            SELECT 1 FROM testing.test_runs
            WHERE instance_control_id = issue.instance_control_id AND status = 'passed'
        )
    ) AS can_close
FROM workflow.issues AS issue;

CREATE OR REPLACE VIEW audit.v_instance_timeline AS
SELECT
    stream.instance_id,
    event.id AS audit_event_id,
    event.actor_id,
    event.event_type,
    event.subject_type,
    event.subject_id,
    event.before_state,
    event.after_state,
    event.occurred_at
FROM audit.audit_events AS event
JOIN audit.audit_streams AS stream ON stream.id = event.audit_stream_id;
