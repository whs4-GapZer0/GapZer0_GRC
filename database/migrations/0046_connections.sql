-- 연동 설정: who changed or tested which connection, and the AWS role confirmation value.
--
-- 1. The values themselves stay where the collectors already read them: the two
--    Secrets Manager JSON objects. PostgreSQL keeps only the history: which keys a
--    person set or cleared, a short hint for secrets (never the value), which hosts a
--    connection test reached, and when.
--    The history is append-only so it can serve as change evidence.
-- 2. The AWS External ID is generated once by GapZer0 (a third party must create it,
--    not the customer) and never changes, so a role created from the one-click link
--    keeps working.

CREATE SCHEMA IF NOT EXISTS connections;

CREATE TABLE IF NOT EXISTS connections.setting_events (
    id bigserial PRIMARY KEY,
    system text NOT NULL CHECK (system ~ '^[a-z_]{2,40}$'),
    action text NOT NULL CHECK (action IN ('save', 'test')),
    changed_keys text[] NOT NULL DEFAULT '{}',
    cleared_keys text[] NOT NULL DEFAULT '{}',
    secret_keys text[] NOT NULL DEFAULT '{}',
    hints jsonb NOT NULL DEFAULT '{}'::jsonb,
    outcome text CHECK (outcome IS NULL OR outcome IN ('ok', 'warn', 'fail')),
    -- For a test: the hosts it sent requests to (host names only, never paths or values).
    targets text[] NOT NULL DEFAULT '{}',
    actor_id text NOT NULL REFERENCES iam.users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (cardinality(changed_keys) <= 40 AND cardinality(cleared_keys) <= 40 AND cardinality(secret_keys) <= 40),
    CHECK (cardinality(targets) <= 10)
);
CREATE INDEX IF NOT EXISTS setting_events_system ON connections.setting_events (system, created_at DESC);

CREATE TABLE IF NOT EXISTS connections.aws_external_id (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    external_id text NOT NULL CHECK (external_id ~ '^gz-[0-9a-f]{32}$'),
    created_by text NOT NULL REFERENCES iam.users(id),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION connections.reject_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'connection history and the AWS external id are immutable' USING ERRCODE = '55000';
END;
$$;

DROP TRIGGER IF EXISTS setting_events_append_only ON connections.setting_events;
CREATE TRIGGER setting_events_append_only BEFORE UPDATE OR DELETE ON connections.setting_events
    FOR EACH ROW EXECUTE FUNCTION connections.reject_mutation();
DROP TRIGGER IF EXISTS aws_external_id_immutable ON connections.aws_external_id;
CREATE TRIGGER aws_external_id_immutable BEFORE UPDATE OR DELETE ON connections.aws_external_id
    FOR EACH ROW EXECUTE FUNCTION connections.reject_mutation();
