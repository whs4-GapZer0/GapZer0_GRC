-- IAM-C-01 account-comparison policy saved from the Test & Review screen.
-- Every save appends a new version with its author; collectors read the latest
-- version and fall back to IAM_C_01_POLICY_JSON in the connector secret only
-- while no version exists.  Versions are never edited or deleted.

CREATE TABLE IF NOT EXISTS testing.identity_join_policy_versions (
    control_key text NOT NULL CHECK (control_key = 'IAM-C-01'),
    version integer NOT NULL CHECK (version > 0),
    policy jsonb NOT NULL CHECK (jsonb_typeof(policy) = 'object' AND policy->>'schema' = 'gapzero.iam-c-01/v1'),
    created_by text NOT NULL REFERENCES iam.users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (control_key, version)
);

CREATE OR REPLACE FUNCTION testing.reject_identity_join_policy_version_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'identity join policy versions are append-only; save a new version instead';
END;
$$;

DROP TRIGGER IF EXISTS identity_join_policy_versions_append_only ON testing.identity_join_policy_versions;
CREATE TRIGGER identity_join_policy_versions_append_only
BEFORE UPDATE OR DELETE ON testing.identity_join_policy_versions
FOR EACH ROW EXECUTE FUNCTION testing.reject_identity_join_policy_version_mutation();
