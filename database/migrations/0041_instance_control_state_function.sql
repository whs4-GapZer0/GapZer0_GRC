-- Single source of an Instance Control's operational state (보강안 §2).
--
-- grc.instance_control_states(p_as_of) returns exactly one row per Instance
-- Control with one of seven states, evaluated in this priority order (the
-- first matching rule wins):
--   1. exception_active  an approved exception (status 'active') that has not
--                         expired at p_as_of; an exception without an expiry is
--                         not counted, the same rule as the compliance metric
--   2. retest_due        an Issue handed over for retest (stored 'resolved')
--                         without a passing retest, whose verification alert's
--                         retest_due_at is earlier than p_as_of
--   3. issue_open        a remediation Issue that is open or in_progress
--   4. evidence_due      manual-upload control without usable evidence whose
--                         linked version was rejected or has expired, or with an
--                         overdue evidence request
--   5. not_ready         no completed test and no test in progress
--   6. under_review      a test in progress; the latest test blocked,
--                         inconclusive or failed (and not yet an open Issue);
--                         or an Issue waiting for its retest before the due date
--   7. operating         latest test passed and evidence satisfied
-- A passed manual-upload control without usable evidence and without a
-- rejected/expired version or overdue request matches none of the rules above;
-- it is reported as evidence_due.
--
-- Evidence is satisfied by usable evidence (accepted, within its validity) for
-- manual_upload controls, and by the passed test itself for
-- automated_collection and hybrid_collection controls.  The effective mode is
-- the latest rule snapshot's instance_collection_mode, otherwise the published
-- (non-snapshot) definition's mode -- the same rule as
-- snapshots.effective_collection_mode.  A control with neither a rule mode nor
-- a published definition but with a live snapshot is collector-verified:
-- effective_collection_mode returns no mode for it and the verification API
-- does not treat it as manual, so it counts as automated_collection.  Without
-- any of these, evidence is required.
--
-- The latest test is the latest completed run (passed, failed, blocked or
-- inconclusive) ordered like the compliance metric (completed_at, id).
-- Rows created after p_as_of are ignored where the tables record when they
-- were created; Issue and exception status are their current values.

CREATE OR REPLACE FUNCTION evidence.usable_versions_at(p_as_of timestamptz)
RETURNS TABLE (
    evidence_version_id text,
    evidence_asset_id text,
    version_no integer,
    storage_reference text,
    sha256 text,
    valid_from date,
    valid_until date,
    review_status text
)
LANGUAGE sql STABLE AS $$
    SELECT DISTINCT ON (version.evidence_asset_id)
        version.id,
        version.evidence_asset_id,
        version.version_no,
        version.storage_reference,
        version.sha256,
        version.valid_from,
        version.valid_until,
        review.decision
    FROM evidence.evidence_versions AS version
    JOIN LATERAL (
        SELECT decision
        FROM evidence.evidence_version_reviews
        WHERE evidence_version_id = version.id
          AND reviewed_at <= p_as_of
        ORDER BY reviewed_at DESC, id DESC
        LIMIT 1
    ) AS review ON true
    WHERE version.content_status = 'available'
      AND version.submitted_at <= p_as_of
      AND review.decision = 'accepted'
      AND (version.valid_from IS NULL OR version.valid_from <= (p_as_of AT TIME ZONE 'Asia/Seoul')::date)
      AND (version.valid_until IS NULL OR version.valid_until >= (p_as_of AT TIME ZONE 'Asia/Seoul')::date)
    ORDER BY version.evidence_asset_id, version.version_no DESC
$$;

CREATE OR REPLACE VIEW evidence.v_usable_versions AS
SELECT evidence_version_id, evidence_asset_id, version_no, storage_reference, sha256, valid_from, valid_until, review_status
FROM evidence.usable_versions_at(now());

CREATE OR REPLACE FUNCTION grc.instance_control_states(p_as_of timestamptz)
RETURNS TABLE (
    instance_control_id text,
    instance_id text,
    common_control_id text,
    control_key text,
    title text,
    domain text,
    owner_id text,
    latest_judgment text,
    latest_tested_at timestamptz,
    usable_evidence_count bigint,
    operational_state text,
    state_group text
)
LANGUAGE sql STABLE AS $$
WITH usable AS (
    SELECT usable.evidence_asset_id
    FROM evidence.usable_versions_at(p_as_of) AS usable
), facts AS (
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
            WHEN snapshot_mode.mode IS NOT NULL THEN snapshot_mode.mode
            WHEN published.collection_mode IS NOT NULL THEN published.collection_mode
            WHEN snapshot_mode.has_snapshot THEN 'automated_collection'
        END AS collection_mode,
        EXISTS (
            SELECT 1
            FROM workflow.exceptions AS exception
            WHERE exception.instance_control_id = control.id
              AND exception.status = 'active'
              AND exception.created_at <= p_as_of
              AND exception.expires_at IS NOT NULL
              AND exception.expires_at > p_as_of
        ) AS exception_active,
        EXISTS (
            SELECT 1
            FROM workflow.issues AS issue
            JOIN workflow.verification_alerts AS alert ON alert.id = issue.alert_id
            WHERE issue.instance_control_id = control.id
              AND issue.status = 'resolved'
              AND issue.opened_at <= p_as_of
              AND alert.retest_due_at < p_as_of
              AND NOT EXISTS (
                  SELECT 1 FROM workflow.retests AS retest
                  WHERE retest.issue_id = issue.id AND retest.outcome = 'passed' AND retest.executed_at <= p_as_of
              )
        ) AS retest_overdue,
        EXISTS (
            SELECT 1
            FROM workflow.issues AS issue
            LEFT JOIN workflow.verification_alerts AS alert ON alert.id = issue.alert_id
            WHERE issue.instance_control_id = control.id
              AND issue.status = 'resolved'
              AND issue.opened_at <= p_as_of
              AND (alert.retest_due_at IS NULL OR alert.retest_due_at >= p_as_of)
              AND NOT EXISTS (
                  SELECT 1 FROM workflow.retests AS retest
                  WHERE retest.issue_id = issue.id AND retest.outcome = 'passed' AND retest.executed_at <= p_as_of
              )
        ) AS retest_waiting,
        EXISTS (
            SELECT 1
            FROM workflow.issues AS issue
            WHERE issue.instance_control_id = control.id
              AND issue.status IN ('open', 'in_progress')
              AND issue.workstream = 'remediation'
              AND issue.opened_at <= p_as_of
        ) AS issue_open,
        (
            EXISTS (
                SELECT 1
                FROM evidence.control_evidence_links AS link
                JOIN evidence.evidence_versions AS version
                  ON version.evidence_asset_id = link.evidence_asset_id
                 AND (link.link_mode = 'rolling' OR version.id = link.snapshot_version_id)
                JOIN LATERAL (
                    SELECT decision
                    FROM evidence.evidence_version_reviews
                    WHERE evidence_version_id = version.id AND reviewed_at <= p_as_of
                    ORDER BY reviewed_at DESC, id DESC
                    LIMIT 1
                ) AS review ON true
                WHERE link.instance_control_id = control.id
                  AND link.linked_at <= p_as_of
                  AND (link.unlinked_at IS NULL OR link.unlinked_at > p_as_of)
                  AND version.submitted_at <= p_as_of
                  AND (
                      review.decision = 'rejected'
                      OR (review.decision = 'accepted' AND version.valid_until < (p_as_of AT TIME ZONE 'Asia/Seoul')::date)
                  )
            )
            OR EXISTS (
                SELECT 1
                FROM evidence.evidence_requests AS request
                LEFT JOIN LATERAL (
                    SELECT submission.evidence_version_id
                    FROM evidence.evidence_request_submissions AS submission
                    WHERE submission.request_id = request.id AND submission.submitted_at <= p_as_of
                    ORDER BY submission.submission_no DESC
                    LIMIT 1
                ) AS current_submission ON true
                LEFT JOIN LATERAL (
                    SELECT decision
                    FROM evidence.evidence_version_reviews
                    WHERE evidence_version_id = current_submission.evidence_version_id AND reviewed_at <= p_as_of
                    ORDER BY reviewed_at DESC, id DESC
                    LIMIT 1
                ) AS current_review ON true
                WHERE request.instance_control_id = control.id
                  AND request.state NOT IN ('draft', 'cancelled')
                  AND request.created_at <= p_as_of
                  AND request.due_at < p_as_of
                  AND (current_submission.evidence_version_id IS NULL OR current_review.decision = 'rejected')
            )
        ) AS evidence_problem,
        EXISTS (
            SELECT 1
            FROM testing.test_runs AS run
            WHERE run.instance_control_id = control.id
              AND run.created_at <= p_as_of
              AND (run.status IN ('planned', 'running') OR run.completed_at > p_as_of)
        ) AS run_in_progress
    FROM grc.instance_controls AS control
    JOIN catalog.common_controls AS common ON common.id = control.common_control_id
    JOIN LATERAL (
        SELECT domain
        FROM catalog.common_control_revisions
        WHERE common_control_id = common.id
        ORDER BY id DESC
        LIMIT 1
    ) AS revision ON true
    LEFT JOIN LATERAL (
        SELECT run.status, run.completed_at
        FROM testing.test_runs AS run
        WHERE run.instance_control_id = control.id
          AND run.status IN ('passed', 'failed', 'blocked', 'inconclusive')
          AND run.completed_at IS NOT NULL
          AND run.completed_at <= p_as_of
        ORDER BY run.completed_at DESC, run.id DESC
        LIMIT 1
    ) AS latest_test ON true
    LEFT JOIN LATERAL (
        SELECT count(*) AS count
        FROM evidence.control_evidence_links AS link
        JOIN usable ON usable.evidence_asset_id = link.evidence_asset_id
        WHERE link.instance_control_id = control.id
          AND link.linked_at <= p_as_of
          AND (link.unlinked_at IS NULL OR link.unlinked_at > p_as_of)
    ) AS usable_evidence ON true
    LEFT JOIN LATERAL (
        SELECT CASE
                   WHEN version.metadata->>'instance_collection_mode' IN ('automated_collection', 'hybrid_collection')
                   THEN version.metadata->>'instance_collection_mode'
               END AS mode,
               true AS has_snapshot
        FROM testing.live_verification_snapshots AS snapshot
        JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
        WHERE snapshot.instance_control_id = control.id
          AND snapshot.collected_at <= p_as_of
        ORDER BY snapshot.collected_at DESC, snapshot.test_run_id DESC
        LIMIT 1
    ) AS snapshot_mode ON true
    LEFT JOIN LATERAL (
        SELECT definition_revision.collection_mode
        FROM testing.test_definitions AS definition
        JOIN testing.test_definition_revisions AS definition_revision
          ON definition_revision.test_definition_id = definition.id
        WHERE definition.common_control_id = common.id
          AND definition.status = 'active'
          AND definition.title <> '자동 Test & Review 스냅샷'
          AND definition_revision.created_at <= p_as_of
        ORDER BY definition_revision.revision_no DESC, definition_revision.id DESC
        LIMIT 1
    ) AS published ON true
), states AS (
    SELECT
        facts.*,
        CASE
            WHEN facts.exception_active THEN 'exception_active'
            WHEN facts.retest_overdue THEN 'retest_due'
            WHEN facts.issue_open THEN 'issue_open'
            WHEN facts.collection_mode IS DISTINCT FROM 'automated_collection'
             AND facts.collection_mode IS DISTINCT FROM 'hybrid_collection'
             AND facts.usable_evidence_count = 0
             AND facts.evidence_problem THEN 'evidence_due'
            WHEN facts.latest_judgment IS NULL AND NOT facts.run_in_progress THEN 'not_ready'
            WHEN facts.run_in_progress
              OR facts.latest_judgment IN ('failed', 'blocked', 'inconclusive')
              OR facts.retest_waiting THEN 'under_review'
            WHEN facts.latest_judgment = 'passed'
             AND (facts.collection_mode IN ('automated_collection', 'hybrid_collection') OR facts.usable_evidence_count > 0)
            THEN 'operating'
            ELSE 'evidence_due'
        END AS operational_state
    FROM facts
)
SELECT
    states.instance_control_id,
    states.instance_id,
    states.common_control_id,
    states.control_key,
    states.title,
    states.domain,
    states.owner_id,
    states.latest_judgment,
    states.latest_tested_at,
    states.usable_evidence_count,
    states.operational_state,
    CASE states.operational_state
        WHEN 'operating' THEN 'healthy'
        WHEN 'under_review' THEN 'testing'
        ELSE 'needs_attention'
    END AS state_group
FROM states
$$;

-- Same columns, names and order as 0003; v_instance_coverage,
-- v_instance_domain_coverage and the framework repository keep reading it.
CREATE OR REPLACE VIEW grc.v_instance_control_register AS
SELECT
    instance_control_id,
    instance_id,
    common_control_id,
    control_key,
    title,
    domain,
    owner_id,
    latest_judgment,
    latest_tested_at,
    usable_evidence_count,
    operational_state
FROM grc.instance_control_states(now());
