-- 0014's guard returned OLD from a BEFORE UPDATE trigger, the same defect 0011
-- fixed for the snapshot guards: PostgreSQL keeps the old row, so every UPDATE
-- of ANY test run silently did nothing.  Test runs that carry a manual
-- verification result still raise; all other rows now receive their update.
CREATE OR REPLACE FUNCTION testing.reject_manual_verification_test_run_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM testing.manual_verification_results WHERE test_run_id = OLD.id) THEN
        RAISE EXCEPTION 'a manual verification test run is immutable; evaluate a new evidence version instead';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;
