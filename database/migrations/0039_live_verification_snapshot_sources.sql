-- 사내 관리 lists the connector sources behind Test & Review snapshots (AWS IAM
-- Credential Report, Trivy, Prowler …) next to Drive documents.  The provider
-- names only exist inside each snapshot's stored JSON, and a snapshot's evidence
-- version is immutable (0009/0011), so the sources are indexed in append-only
-- side tables instead of being written back to the version metadata.
--
-- * live_verification_snapshot_sources: one row per (snapshot, source) with the
--   aggregate judgment of that source's observations.
-- * live_verification_snapshot_source_scans: marks a snapshot as indexed, also
--   when it had no observations, so the worker's backfill of older snapshots
--   does not reread the same object forever.  ``unavailable`` records a stored
--   object that is missing, fails its SHA-256 check or is not a snapshot.

CREATE TABLE IF NOT EXISTS testing.live_verification_snapshot_source_scans (
    test_run_id text PRIMARY KEY REFERENCES testing.live_verification_snapshots(test_run_id),
    status text NOT NULL CHECK (status IN ('indexed', 'unavailable')),
    scanned_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS testing.live_verification_snapshot_sources (
    test_run_id text NOT NULL REFERENCES testing.live_verification_snapshot_source_scans(test_run_id),
    source text NOT NULL CHECK (length(btrim(source)) BETWEEN 1 AND 200),
    judgment text NOT NULL CHECK (judgment IN ('passed', 'failed', 'inconclusive')),
    observation_count integer NOT NULL CHECK (observation_count > 0),
    unconnected_count integer NOT NULL DEFAULT 0 CHECK (unconnected_count BETWEEN 0 AND observation_count),
    PRIMARY KEY (test_run_id, source)
);

CREATE INDEX IF NOT EXISTS live_verification_snapshot_sources_source
    ON testing.live_verification_snapshot_sources (source);

CREATE OR REPLACE FUNCTION testing.reject_live_verification_snapshot_source_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'snapshot source index rows are append-only; they describe an immutable snapshot';
END;
$$;

DROP TRIGGER IF EXISTS live_verification_snapshot_source_scans_immutable ON testing.live_verification_snapshot_source_scans;
CREATE TRIGGER live_verification_snapshot_source_scans_immutable
BEFORE UPDATE OR DELETE ON testing.live_verification_snapshot_source_scans
FOR EACH ROW EXECUTE FUNCTION testing.reject_live_verification_snapshot_source_mutation();

DROP TRIGGER IF EXISTS live_verification_snapshot_sources_immutable ON testing.live_verification_snapshot_sources;
CREATE TRIGGER live_verification_snapshot_sources_immutable
BEFORE UPDATE OR DELETE ON testing.live_verification_snapshot_sources
FOR EACH ROW EXECUTE FUNCTION testing.reject_live_verification_snapshot_source_mutation();
