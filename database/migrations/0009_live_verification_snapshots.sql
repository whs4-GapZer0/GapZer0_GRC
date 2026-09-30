-- Scheduled Test & Review snapshots are append-only links between an immutable
-- evidence version and the completed test run that evaluated it.  The source
-- JSON itself remains in the evidence object store under a new, never-reused
-- key for each cycle.

CREATE TABLE IF NOT EXISTS testing.live_verification_snapshots (
    test_run_id text PRIMARY KEY REFERENCES testing.test_runs(id),
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    evidence_version_id text NOT NULL UNIQUE REFERENCES evidence.evidence_versions(id),
    scheduled_for timestamptz NOT NULL,
    collected_at timestamptz NOT NULL,
    snapshot_sha256 text NOT NULL CHECK (snapshot_sha256 ~ '^sha256:[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (instance_control_id, scheduled_for)
);

CREATE INDEX IF NOT EXISTS live_verification_snapshots_control_collected
    ON testing.live_verification_snapshots (instance_control_id, collected_at DESC);

CREATE OR REPLACE FUNCTION testing.reject_live_verification_snapshot_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'live verification snapshots are immutable; collect a new cycle instead';
END;
$$;

DROP TRIGGER IF EXISTS live_verification_snapshots_immutable ON testing.live_verification_snapshots;
CREATE TRIGGER live_verification_snapshots_immutable
BEFORE UPDATE OR DELETE ON testing.live_verification_snapshots
FOR EACH ROW EXECUTE FUNCTION testing.reject_live_verification_snapshot_mutation();

CREATE OR REPLACE FUNCTION testing.reject_live_verification_snapshot_subject_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM testing.live_verification_snapshots WHERE test_run_id = OLD.id) THEN
        RAISE EXCEPTION 'a live verification snapshot test run is immutable; collect a new cycle instead';
    END IF;
    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS live_verification_snapshot_test_runs_immutable ON testing.test_runs;
CREATE TRIGGER live_verification_snapshot_test_runs_immutable
BEFORE UPDATE OR DELETE ON testing.test_runs
FOR EACH ROW EXECUTE FUNCTION testing.reject_live_verification_snapshot_subject_mutation();

CREATE OR REPLACE FUNCTION evidence.reject_live_verification_snapshot_version_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM testing.live_verification_snapshots WHERE evidence_version_id = OLD.id) THEN
        RAISE EXCEPTION 'a live verification snapshot evidence version is immutable; collect a new cycle instead';
    END IF;
    RETURN OLD;
END;
$$;

DROP TRIGGER IF EXISTS live_verification_snapshot_versions_immutable ON evidence.evidence_versions;
CREATE TRIGGER live_verification_snapshot_versions_immutable
BEFORE UPDATE OR DELETE ON evidence.evidence_versions
FOR EACH ROW EXECUTE FUNCTION evidence.reject_live_verification_snapshot_version_mutation();
