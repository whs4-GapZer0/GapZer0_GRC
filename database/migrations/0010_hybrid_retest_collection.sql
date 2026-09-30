-- Some controls need both an approved human-provided record and an
-- independently collected technical observation. Keep those evidence paths
-- explicit rather than treating either as a substitute for the other.
DO $$
DECLARE
    existing_constraint text;
BEGIN
    SELECT conname
    INTO existing_constraint
    FROM pg_constraint
    WHERE conrelid = 'testing.test_definition_revisions'::regclass
      AND contype = 'c'
      AND pg_get_constraintdef(oid) LIKE '%collection_mode%'
    ORDER BY conname
    LIMIT 1;

    IF existing_constraint IS NOT NULL THEN
        EXECUTE format(
            'ALTER TABLE testing.test_definition_revisions DROP CONSTRAINT %I',
            existing_constraint
        );
    END IF;
END $$;

ALTER TABLE testing.test_definition_revisions
    ADD CONSTRAINT test_definition_revisions_collection_mode_check
    CHECK (collection_mode IN ('manual_upload', 'automated_collection', 'hybrid_collection'));

-- Only change the currently effective revision. Older published revisions
-- remain immutable historical records.
WITH latest_revisions AS (
    SELECT DISTINCT ON (definition.id)
           revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision
      ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key IN ('AST-C-06', 'AST-E-01')
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET collection_mode = 'hybrid_collection'
FROM latest_revisions
WHERE revision.id = latest_revisions.id;
