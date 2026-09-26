-- Canonical names after the Scope/ControlInstance terminology was retired.

CREATE TABLE IF NOT EXISTS iam.instance_role_assignments (
    instance_id text NOT NULL REFERENCES grc.instances(id) ON DELETE CASCADE,
    user_id text NOT NULL REFERENCES iam.users(id) ON DELETE CASCADE,
    role_id text NOT NULL REFERENCES iam.roles(id),
    assigned_by text REFERENCES iam.users(id),
    assigned_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (instance_id, user_id, role_id)
);

CREATE TABLE IF NOT EXISTS catalog.release_changes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_release_id text NOT NULL REFERENCES catalog.framework_releases(id),
    to_release_id text NOT NULL REFERENCES catalog.framework_releases(id),
    change_summary text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (from_release_id <> to_release_id)
);

CREATE OR REPLACE FUNCTION catalog.validate_release_change_framework()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    source_framework text;
    target_framework text;
BEGIN
    SELECT framework_id INTO source_framework
    FROM catalog.framework_releases WHERE id = NEW.from_release_id;
    SELECT framework_id INTO target_framework
    FROM catalog.framework_releases WHERE id = NEW.to_release_id;
    IF source_framework IS DISTINCT FROM target_framework THEN
        RAISE EXCEPTION 'release changes must stay within a single framework';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_release_changes_same_framework ON catalog.release_changes;
CREATE TRIGGER trg_release_changes_same_framework
BEFORE INSERT OR UPDATE ON catalog.release_changes
FOR EACH ROW EXECUTE FUNCTION catalog.validate_release_change_framework();

CREATE TABLE IF NOT EXISTS catalog.impact_reviews (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release_change_id bigint NOT NULL REFERENCES catalog.release_changes(id),
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    reviewer_id text REFERENCES iam.users(id),
    decision text NOT NULL CHECK (decision IN ('pending', 'accepted', 'action_required', 'not_applicable')),
    notes text,
    reviewed_at timestamptz,
    UNIQUE (release_change_id, instance_control_id)
);
