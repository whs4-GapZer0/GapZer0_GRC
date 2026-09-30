-- A hybrid_collection retest passes only when BOTH its manual evidence review
-- and its automated collection pass.  Each half is recorded here first; the
-- terminal workflow.retests row is created only once the pair is decided
-- (both passed, or either one failed/inconclusive).  retest_id links the
-- components a terminal retest consumed, so a later retest cycle starts empty.
CREATE TABLE IF NOT EXISTS workflow.retest_components (
    test_run_id text PRIMARY KEY REFERENCES testing.test_runs(id),
    issue_id text NOT NULL REFERENCES workflow.issues(id),
    test_definition_id text NOT NULL REFERENCES testing.test_definitions(id),
    component text NOT NULL CHECK (component IN ('manual', 'automated')),
    outcome text NOT NULL CHECK (outcome IN ('passed', 'failed', 'inconclusive')),
    executed_at timestamptz NOT NULL,
    executed_by text NOT NULL REFERENCES iam.users(id),
    conclusion text NOT NULL,
    retest_id text REFERENCES workflow.retests(id),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS retest_components_open_by_issue
    ON workflow.retest_components(issue_id, component)
    WHERE retest_id IS NULL;

-- The evaluator now completes requests, and a decided hybrid retest cancels
-- the other half's still-pending request.
DO $$
DECLARE
    existing_constraint text;
BEGIN
    SELECT conname
    INTO existing_constraint
    FROM pg_constraint
    WHERE conrelid = 'workflow.automated_retest_requests'::regclass
      AND contype = 'c'
      AND pg_get_constraintdef(oid) LIKE '%status%'
    ORDER BY conname
    LIMIT 1;

    IF existing_constraint IS NOT NULL THEN
        EXECUTE format(
            'ALTER TABLE workflow.automated_retest_requests DROP CONSTRAINT %I',
            existing_constraint
        );
    END IF;
END $$;

ALTER TABLE workflow.automated_retest_requests
    ADD CONSTRAINT automated_retest_requests_status_check
    CHECK (status IN ('pending_automation', 'dispatched', 'failed', 'completed', 'cancelled'));
