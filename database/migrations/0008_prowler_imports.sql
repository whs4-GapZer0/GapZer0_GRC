-- Immutable imports of user-supplied Prowler JSON/OCSF result files.
--
-- This migration is additive.  It neither changes existing data nor makes a
-- cloud/API connection; source bytes remain in the existing evidence store.

CREATE SCHEMA IF NOT EXISTS prowler;

-- These indexes let the new composite foreign keys prove that an import's
-- control and evidence version are in its one selected instance.  They add
-- constraints to new relationships only; existing rows are untouched.
CREATE UNIQUE INDEX IF NOT EXISTS instance_controls_instance_id_id_unique
    ON grc.instance_controls (instance_id, id);
CREATE UNIQUE INDEX IF NOT EXISTS evidence_assets_owner_instance_id_id_unique
    ON evidence.evidence_assets (owner_instance_id, id);
CREATE UNIQUE INDEX IF NOT EXISTS evidence_versions_asset_id_id_unique
    ON evidence.evidence_versions (evidence_asset_id, id);

CREATE TABLE IF NOT EXISTS prowler.imports (
    id uuid PRIMARY KEY,
    -- The current platform has a single internal tenant namespace.  Store the
    -- namespace nevertheless so every future read can tenant-filter explicitly.
    tenant_id text NOT NULL CHECK (tenant_id ~ '^[0-9]{4}$'),
    source_evidence_asset_id text NOT NULL,
    source_evidence_version_id text NOT NULL,
    instance_id text NOT NULL,
    instance_control_id text NOT NULL,
    test_definition_revision_id bigint NOT NULL REFERENCES testing.test_definition_revisions(id),
    source_format text CHECK (source_format IN ('prowler_json', 'ocsf_json')),
    status text NOT NULL CHECK (status IN ('completed', 'rejected')),
    finding_count integer NOT NULL CHECK (finding_count >= 0),
    source_collected_at timestamptz,
    imported_by text NOT NULL REFERENCES iam.users(id),
    imported_at timestamptz NOT NULL DEFAULT now(),
    validation_error_code text,
    CHECK ((status = 'completed' AND source_format IS NOT NULL AND validation_error_code IS NULL)
        OR (status = 'rejected' AND source_format IS NULL AND finding_count = 0 AND validation_error_code IS NOT NULL)),
    UNIQUE (id, tenant_id, instance_id),
    UNIQUE (id, tenant_id, instance_id, instance_control_id),
    FOREIGN KEY (instance_id, instance_control_id)
        REFERENCES grc.instance_controls(instance_id, id),
    FOREIGN KEY (instance_id, source_evidence_asset_id)
        REFERENCES evidence.evidence_assets(owner_instance_id, id),
    FOREIGN KEY (source_evidence_asset_id, source_evidence_version_id)
        REFERENCES evidence.evidence_versions(evidence_asset_id, id)
);

CREATE TABLE IF NOT EXISTS prowler.import_findings (
    id uuid PRIMARY KEY,
    import_id uuid NOT NULL REFERENCES prowler.imports(id),
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    tenant_id text NOT NULL CHECK (tenant_id ~ '^[0-9]{4}$'),
    instance_id text NOT NULL,
    instance_control_id text,
    mapping_state text NOT NULL CHECK (mapping_state IN ('unmapped', 'materialized')),
    source_finding_id text NOT NULL,
    provider text NOT NULL,
    account_identifier text,
    resource_identifier text,
    check_id text NOT NULL,
    source_status text NOT NULL,
    judgment text NOT NULL CHECK (judgment IN ('passed', 'failed', 'inconclusive')),
    severity text NOT NULL,
    collected_at timestamptz NOT NULL,
    finding_title text,
    test_run_id text UNIQUE REFERENCES testing.test_runs(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (account_identifier IS NOT NULL OR resource_identifier IS NOT NULL),
    CHECK ((mapping_state = 'unmapped' AND instance_control_id IS NULL AND test_run_id IS NULL)
        OR (mapping_state = 'materialized' AND instance_control_id IS NOT NULL AND test_run_id IS NOT NULL)),
    UNIQUE (import_id, ordinal),
    FOREIGN KEY (import_id, tenant_id, instance_id)
        REFERENCES prowler.imports(id, tenant_id, instance_id),
    FOREIGN KEY (import_id, tenant_id, instance_id, instance_control_id)
        REFERENCES prowler.imports(id, tenant_id, instance_id, instance_control_id)
);

CREATE INDEX IF NOT EXISTS prowler_imports_scope_idx
    ON prowler.imports (tenant_id, instance_id, instance_control_id, imported_at DESC);
CREATE INDEX IF NOT EXISTS prowler_import_findings_scope_idx
    ON prowler.import_findings (tenant_id, instance_id, instance_control_id, collected_at, id);

-- A revision belongs to a common control, not directly to an instance control,
-- so this last same-control assertion cannot be represented by a simple FK.
CREATE OR REPLACE FUNCTION prowler.validate_import_test_definition_scope()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM grc.instance_controls AS control
        JOIN testing.test_definitions AS definition
          ON definition.common_control_id = control.common_control_id
        JOIN testing.test_definition_revisions AS revision
          ON revision.test_definition_id = definition.id
        WHERE control.id = NEW.instance_control_id
          AND control.instance_id = NEW.instance_id
          AND revision.id = NEW.test_definition_revision_id
          AND definition.status = 'active'
    ) THEN
        RAISE EXCEPTION 'Prowler import test definition is outside the instance control scope';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER prowler_import_test_definition_scope
    BEFORE INSERT OR UPDATE OF instance_id, instance_control_id, test_definition_revision_id
    ON prowler.imports
    FOR EACH ROW EXECUTE FUNCTION prowler.validate_import_test_definition_scope();

-- Completed/rejected import rows and their source finding records are evidence
-- history, not mutable current API observations.  Corrections require a new
-- evidence version and a new import, preserving the audit trail.
CREATE OR REPLACE FUNCTION prowler.reject_immutable_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Prowler import records are immutable; create a new import instead';
END $$;

CREATE TRIGGER prowler_imports_immutable
    BEFORE UPDATE OR DELETE ON prowler.imports
    FOR EACH ROW EXECUTE FUNCTION prowler.reject_immutable_mutation();

CREATE TRIGGER prowler_import_findings_immutable
    BEFORE UPDATE OR DELETE ON prowler.import_findings
    FOR EACH ROW EXECUTE FUNCTION prowler.reject_immutable_mutation();
