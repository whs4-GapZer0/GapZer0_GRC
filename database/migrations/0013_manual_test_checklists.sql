-- A manual Test & Review checklist is structured test-definition data, not a
-- frontend fixture.  It is intentionally kept on the published revision so a
-- later revision can change the questions without changing prior test runs.
ALTER TABLE testing.test_definition_revisions
    ADD COLUMN IF NOT EXISTS manual_checklist jsonb NOT NULL DEFAULT '[]'::jsonb;

ALTER TABLE testing.test_definition_revisions
    DROP CONSTRAINT IF EXISTS test_definition_revisions_manual_checklist_array;

ALTER TABLE testing.test_definition_revisions
    ADD CONSTRAINT test_definition_revisions_manual_checklist_array
    CHECK (jsonb_typeof(manual_checklist) = 'array');
