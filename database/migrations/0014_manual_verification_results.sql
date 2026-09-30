-- A human checklist decision evaluates one immutable Evidence Version.  Keep
-- its selected question IDs alongside the completed Test Run so the displayed
-- count remains reproducible if the published checklist changes later.
CREATE TABLE IF NOT EXISTS testing.manual_verification_results (
    test_run_id text PRIMARY KEY REFERENCES testing.test_runs(id),
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    evidence_version_id text NOT NULL REFERENCES evidence.evidence_versions(id),
    checked_question_ids jsonb NOT NULL,
    checklist_total integer NOT NULL CHECK (checklist_total > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (instance_control_id, evidence_version_id),
    CHECK (jsonb_typeof(checked_question_ids) = 'array')
);

CREATE INDEX IF NOT EXISTS manual_verification_results_control_created
    ON testing.manual_verification_results (instance_control_id, created_at DESC);

CREATE OR REPLACE FUNCTION testing.reject_manual_verification_result_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'manual verification results are immutable; evaluate a new evidence version instead';
END;
$$;

DROP TRIGGER IF EXISTS manual_verification_results_immutable ON testing.manual_verification_results;
CREATE TRIGGER manual_verification_results_immutable
BEFORE UPDATE OR DELETE ON testing.manual_verification_results
FOR EACH ROW EXECUTE FUNCTION testing.reject_manual_verification_result_mutation();

CREATE OR REPLACE FUNCTION testing.reject_manual_verification_test_run_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM testing.manual_verification_results WHERE test_run_id = OLD.id) THEN
        RAISE EXCEPTION 'a manual verification test run is immutable; evaluate a new evidence version instead';
    END IF;
    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS manual_verification_test_runs_immutable ON testing.test_runs;
CREATE TRIGGER manual_verification_test_runs_immutable
BEFORE UPDATE OR DELETE ON testing.test_runs
FOR EACH ROW EXECUTE FUNCTION testing.reject_manual_verification_test_run_mutation();
