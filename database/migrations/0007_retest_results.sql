-- Immutable retest records are separate from the test-run event that supplies
-- the control's new effective judgment.  0007 intentionally follows the
-- externally-owned 0006 collection migration.
CREATE TABLE IF NOT EXISTS workflow.retests (
    id text PRIMARY KEY CHECK (id ~ '^21[0-9]{10}$'),
    issue_id text NOT NULL REFERENCES workflow.issues(id),
    test_run_id text NOT NULL UNIQUE REFERENCES testing.test_runs(id),
    test_definition_id text NOT NULL REFERENCES testing.test_definitions(id),
    outcome text NOT NULL CHECK (outcome IN ('passed', 'failed', 'inconclusive')),
    executed_at timestamptz NOT NULL,
    executed_by text NOT NULL REFERENCES iam.users(id),
    conclusion text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    created_by text NOT NULL REFERENCES iam.users(id)
);

CREATE INDEX IF NOT EXISTS retests_issue_executed_at
    ON workflow.retests(issue_id, executed_at DESC, id DESC);

-- A revision declares how the retest evidence is obtained. Existing definitions
-- stay manual-upload by default; `method` is descriptive text and must not be
-- used to infer it.
ALTER TABLE testing.test_definition_revisions
    ADD COLUMN IF NOT EXISTS collection_mode text NOT NULL DEFAULT 'manual_upload'
    CHECK (collection_mode IN ('manual_upload', 'automated_collection'));

-- Each common control has exactly one active test template. A retest inherits
-- this configuration through its Issue's Instance Control; it is not chosen by
-- the person recording the retest.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_test_definition_per_common_control
    ON testing.test_definitions(common_control_id)
    WHERE status = 'active';

-- An automated retest request is intentionally not a workflow.retests row:
-- it has not produced an outcome yet.  The connector/evaluator will complete
-- the linked planned test run and create the immutable terminal Retest later.
CREATE TABLE IF NOT EXISTS workflow.automated_retest_requests (
    test_run_id text PRIMARY KEY REFERENCES testing.test_runs(id),
    issue_id text NOT NULL REFERENCES workflow.issues(id),
    test_definition_id text NOT NULL REFERENCES testing.test_definitions(id),
    status text NOT NULL CHECK (status IN ('pending_automation', 'dispatched', 'failed')),
    requested_at timestamptz NOT NULL DEFAULT now(),
    requested_by text NOT NULL REFERENCES iam.users(id)
);

CREATE UNIQUE INDEX IF NOT EXISTS automated_retest_one_pending_per_issue
    ON workflow.automated_retest_requests(issue_id)
    WHERE status = 'pending_automation';

CREATE INDEX IF NOT EXISTS automated_retest_requests_issue_requested_at
    ON workflow.automated_retest_requests(issue_id, requested_at DESC, test_run_id DESC);
