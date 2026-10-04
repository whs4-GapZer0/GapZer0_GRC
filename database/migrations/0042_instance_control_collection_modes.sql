-- Expose each Instance Control's effective collection mode on its own.
--
-- The Overview coverage metric excludes controls verified by automated
-- collection, so it needs the same effective mode that
-- grc.instance_control_states (0041) evaluates.  The mode rule moves into
-- grc.instance_control_collection_modes(p_as_of) and instance_control_states
-- reads it from there; its signature, columns and states are unchanged, so
-- grc.v_instance_control_register and the views built on it stay as they are.
--
-- Effective mode, unchanged from 0041: the latest rule snapshot's
-- instance_collection_mode (automated or hybrid), otherwise the published
-- (non-snapshot) definition's mode, otherwise automated_collection when the
-- control has a collector snapshot, otherwise NULL (evidence required).

CREATE OR REPLACE FUNCTION grc.instance_control_collection_modes(p_as_of timestamptz)
RETURNS TABLE (
    instance_control_id text,
    collection_mode text
)
LANGUAGE sql STABLE AS $$
    SELECT
        control.id,
        CASE
            WHEN snapshot_mode.mode IS NOT NULL THEN snapshot_mode.mode
            WHEN published.collection_mode IS NOT NULL THEN published.collection_mode
            WHEN snapshot_mode.has_snapshot THEN 'automated_collection'
        END
    FROM grc.instance_controls AS control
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
        WHERE definition.common_control_id = control.common_control_id
          AND definition.status = 'active'
          AND definition.title <> '자동 Test & Review 스냅샷'
          AND definition_revision.created_at <= p_as_of
        ORDER BY definition_revision.revision_no DESC, definition_revision.id DESC
        LIMIT 1
    ) AS published ON true
$$;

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
        effective_mode.collection_mode,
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
    LEFT JOIN grc.instance_control_collection_modes(p_as_of) AS effective_mode
      ON effective_mode.instance_control_id = control.id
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
