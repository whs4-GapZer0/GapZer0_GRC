-- The "test" service Instance was created while trying out Instance creation
-- and is not a real GapZer0 scope.  Archive it instead of deleting it: its
-- provisioned Instance Controls, evidence and audit history stay intact, the
-- Instance management list hides archived Instances (BE/domain_service.py),
-- and the automated verification workers already skip non-active Instances.
--
-- Only an unambiguous match is archived; any other count leaves every
-- Instance unchanged.  Restore with lifecycle_status = 'active'.
DO $$
DECLARE
    matches integer;
BEGIN
    SELECT COUNT(*) INTO matches
    FROM grc.instances
    WHERE name = 'test'
      AND instance_type = 'service'
      AND lifecycle_status = 'active';

    IF matches = 1 THEN
        UPDATE grc.instances
        SET lifecycle_status = 'archived',
            updated_at = now()
        WHERE name = 'test'
          AND instance_type = 'service'
          AND lifecycle_status = 'active';
    ELSE
        RAISE NOTICE 'Left the test service Instance unchanged: % active matches', matches;
    END IF;
END $$;
