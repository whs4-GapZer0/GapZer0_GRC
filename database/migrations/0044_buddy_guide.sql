-- 비서냥 길잡이 (remediation guide for every control).
--
-- 1. Snapshot finding index. A snapshot's "why" lives only in its stored JSON
--    (live_observations); test runs keep a count. The failed and inconclusive
--    observations are indexed once per snapshot in append-only side tables, the
--    same way 0039 indexes sources, so the guide, the feed and drafts can say
--    what failed without reading object storage. ``cause`` is the classified
--    reason (real violation, missing settings, missing permission …) and
--    ``setup_keys`` the setting names a collector asked for. Rows describe an
--    immutable snapshot and are never updated.
-- 2. Organization fix-location edits. The default map is reviewed content in
--    the code (playbooks/fix_locations_seed.json). Each instance's owners can
--    override, add or retire locations for their instance; every save appends
--    a version, so the history of "where we fix this" is kept.
-- 3. Public reference cache and guard log identifier. Lookups by public
--    identifier (GHSA via OSV, CWE via MITRE, Prowler check via Prowler Hub)
--    are cached like CVEs, and the guard log records which identifier left.

CREATE TABLE IF NOT EXISTS testing.live_verification_snapshot_finding_scans (
    test_run_id text PRIMARY KEY REFERENCES testing.live_verification_snapshots(test_run_id),
    status text NOT NULL CHECK (status IN ('indexed', 'unavailable')),
    finding_count integer NOT NULL DEFAULT 0 CHECK (finding_count >= 0),
    omitted_count integer NOT NULL DEFAULT 0 CHECK (omitted_count >= 0),
    scanned_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS testing.live_verification_snapshot_findings (
    test_run_id text NOT NULL REFERENCES testing.live_verification_snapshot_finding_scans(test_run_id),
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    source text NOT NULL CHECK (length(btrim(source)) BETWEEN 1 AND 200),
    judgment text NOT NULL CHECK (judgment IN ('failed', 'inconclusive')),
    cause text NOT NULL CHECK (cause IN (
        'violation', 'config_missing', 'permission_denied', 'network_unreachable', 'source_stale',
        'source_absent', 'evidence_missing', 'format_error', 'scope_incomplete', 'unknown')),
    target text NOT NULL CHECK (length(target) <= 500),
    reference text NOT NULL CHECK (length(reference) <= 1000),
    summary text NOT NULL CHECK (length(summary) <= 2000),
    kind text CHECK (kind IS NULL OR length(kind) <= 80),
    finding_id text CHECK (finding_id IS NULL OR length(finding_id) <= 300),
    connection_state text CHECK (connection_state IS NULL OR length(connection_state) <= 40),
    severity text CHECK (severity IS NULL OR length(severity) <= 40),
    setup_keys text[] NOT NULL DEFAULT '{}',
    PRIMARY KEY (test_run_id, ordinal)
);

CREATE INDEX IF NOT EXISTS live_verification_snapshot_findings_cause
    ON testing.live_verification_snapshot_findings (cause);

CREATE OR REPLACE FUNCTION testing.reject_live_verification_snapshot_finding_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'snapshot finding index rows are append-only; they describe an immutable snapshot';
END;
$$;

DROP TRIGGER IF EXISTS live_verification_snapshot_finding_scans_immutable ON testing.live_verification_snapshot_finding_scans;
CREATE TRIGGER live_verification_snapshot_finding_scans_immutable
BEFORE UPDATE OR DELETE ON testing.live_verification_snapshot_finding_scans
FOR EACH ROW EXECUTE FUNCTION testing.reject_live_verification_snapshot_finding_mutation();

DROP TRIGGER IF EXISTS live_verification_snapshot_findings_immutable ON testing.live_verification_snapshot_findings;
CREATE TRIGGER live_verification_snapshot_findings_immutable
BEFORE UPDATE OR DELETE ON testing.live_verification_snapshot_findings
FOR EACH ROW EXECUTE FUNCTION testing.reject_live_verification_snapshot_finding_mutation();

CREATE TABLE IF NOT EXISTS buddy.fix_location_versions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    location_key text NOT NULL CHECK (location_key ~ '^[a-z0-9][a-z0-9.-]{2,80}$'),
    instance_id text NOT NULL REFERENCES grc.instances(id),
    version integer NOT NULL CHECK (version > 0),
    control_key text NOT NULL CHECK (control_key ~ '^[A-Z]{3}-[CEL]-[0-9]{2}$'),
    match jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(match) = 'object'),
    kind text NOT NULL CHECK (kind IN ('iac', 'app_ci', 'repo_governance', 'ledger', 'external', 'grc_setting', 'procedure')),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 80),
    pointer jsonb NOT NULL CHECK (jsonb_typeof(pointer) = 'object'),
    change text NOT NULL CHECK (length(btrim(change)) BETWEEN 1 AND 240),
    route text CHECK (route IS NULL OR length(route) <= 160),
    asset text CHECK (asset IS NULL OR asset ~ '^A-[0-9]{2}$'),
    note text CHECK (note IS NULL OR length(note) <= 240),
    status text NOT NULL CHECK (status IN ('active', 'retired')),
    based_on text CHECK (based_on IS NULL OR based_on ~ '^[0-9a-f]{40}$'),
    created_by text NOT NULL REFERENCES iam.users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (location_key, instance_id, version)
);
CREATE INDEX IF NOT EXISTS buddy_fix_location_versions_lookup
    ON buddy.fix_location_versions (instance_id, control_key, location_key, version DESC);

CREATE OR REPLACE FUNCTION buddy.reject_fix_location_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'fix-location versions are append-only; save a new version instead';
END;
$$;
DROP TRIGGER IF EXISTS fix_location_versions_immutable ON buddy.fix_location_versions;
CREATE TRIGGER fix_location_versions_immutable
BEFORE UPDATE OR DELETE ON buddy.fix_location_versions
FOR EACH ROW EXECUTE FUNCTION buddy.reject_fix_location_mutation();

CREATE TABLE IF NOT EXISTS buddy.reference_cache (
    kind text NOT NULL CHECK (kind IN ('ghsa', 'cwe', 'prowler')),
    identifier text NOT NULL CHECK (identifier ~ '^[A-Za-z0-9_:.-]{2,140}$'),
    source text NOT NULL CHECK (source IN ('osv', 'mitre', 'prowler_hub', 'fixture')),
    payload jsonb NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (kind, identifier)
);

ALTER TABLE buddy.guard_events ADD COLUMN IF NOT EXISTS identifier text
    CHECK (identifier IS NULL OR identifier ~ '^[A-Za-z0-9_:.-]{2,140}$');
