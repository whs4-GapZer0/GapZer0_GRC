-- 0009's guards returned OLD from a BEFORE UPDATE trigger, which makes
-- PostgreSQL keep the old row: every UPDATE of ANY test run or evidence version
-- silently did nothing, not only of snapshot rows.  Snapshot rows still raise;
-- all other rows now receive their update.
CREATE OR REPLACE FUNCTION testing.reject_live_verification_snapshot_subject_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM testing.live_verification_snapshots WHERE test_run_id = OLD.id) THEN
        RAISE EXCEPTION 'a live verification snapshot test run is immutable; collect a new cycle instead';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION evidence.reject_live_verification_snapshot_version_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM testing.live_verification_snapshots WHERE evidence_version_id = OLD.id) THEN
        RAISE EXCEPTION 'a live verification snapshot evidence version is immutable; collect a new cycle instead';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;
