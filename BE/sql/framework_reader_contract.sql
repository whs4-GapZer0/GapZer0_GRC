-- Reference schema for development/integration tests, NOT an RDS migration.
-- Existing production DDL is not in this repository. Reconcile its columns and
-- release/revision relations with framework_repository.py before deployment.
CREATE SCHEMA catalog;
CREATE SCHEMA grc;

CREATE TABLE catalog.frameworks (
    id text PRIMARY KEY CHECK (id ~ '^04[0-9]{10}$'),
    organization_id text NOT NULL,
    framework_key text NOT NULL,
    title text NOT NULL,
    authority text NOT NULL,
    source_license_note text,
    created_at timestamptz NOT NULL,
    created_by text NOT NULL,
    updated_at timestamptz NOT NULL,
    updated_by text NOT NULL,
    record_version integer NOT NULL CHECK (record_version > 0),
    UNIQUE (organization_id, id),
    UNIQUE (organization_id, framework_key)
);
CREATE TABLE catalog.framework_releases (
    id text PRIMARY KEY CHECK (id ~ '^05[0-9]{10}$'),
    organization_id text NOT NULL,
    framework_id text NOT NULL,
    version text NOT NULL,
    source_uri text NOT NULL,
    source_published_at date NOT NULL,
    effective_at date NOT NULL,
    content_digest text NOT NULL,
    status text NOT NULL CHECK (status IN ('draft','review','published','superseded','archived')),
    change_summary text,
    supersedes_id text,
    created_at timestamptz NOT NULL,
    created_by text NOT NULL,
    updated_at timestamptz NOT NULL,
    updated_by text NOT NULL,
    record_version integer NOT NULL CHECK (record_version > 0),
    UNIQUE (organization_id, id),
    UNIQUE (organization_id, framework_id, version),
    FOREIGN KEY (organization_id, framework_id) REFERENCES catalog.frameworks(organization_id, id),
    FOREIGN KEY (organization_id, supersedes_id) REFERENCES catalog.framework_releases(organization_id, id)
);
CREATE TABLE catalog.common_controls (
    id text PRIMARY KEY CHECK (id ~ '^08[0-9]{10}$'),
    organization_id text NOT NULL,
    control_key text NOT NULL,
    UNIQUE (organization_id, id),
    UNIQUE (organization_id, control_key)
);
CREATE TABLE catalog.common_control_revisions (
    id text PRIMARY KEY,
    organization_id text NOT NULL,
    framework_release_id text NOT NULL,
    common_control_id text NOT NULL,
    control_class text NOT NULL CHECK (control_class IN ('common','enhancement','local')),
    title text NOT NULL,
    statement text NOT NULL,
    domain text NOT NULL,
    responsible_role text NOT NULL,
    UNIQUE (organization_id, id),
    UNIQUE (organization_id, framework_release_id, common_control_id),
    FOREIGN KEY (organization_id, framework_release_id) REFERENCES catalog.framework_releases(organization_id, id),
    FOREIGN KEY (organization_id, common_control_id) REFERENCES catalog.common_controls(organization_id, id)
);
CREATE TABLE catalog.requirements (
    id text PRIMARY KEY,
    organization_id text NOT NULL,
    framework_key text NOT NULL,
    requirement_key text NOT NULL,
    UNIQUE (organization_id, id)
);
CREATE TABLE catalog.control_requirement_mappings (
    organization_id text NOT NULL,
    common_control_revision_id text NOT NULL,
    requirement_id text NOT NULL,
    PRIMARY KEY (organization_id, common_control_revision_id, requirement_id),
    FOREIGN KEY (organization_id, common_control_revision_id) REFERENCES catalog.common_control_revisions(organization_id, id),
    FOREIGN KEY (organization_id, requirement_id) REFERENCES catalog.requirements(organization_id, id)
);
CREATE TABLE grc.instance_controls (
    id text PRIMARY KEY CHECK (id ~ '^09[0-9]{10}$'),
    organization_id text NOT NULL,
    instance_id text NOT NULL CHECK (instance_id ~ '^03[0-9]{10}$'),
    common_control_revision_id text NOT NULL,
    FOREIGN KEY (organization_id, common_control_revision_id) REFERENCES catalog.common_control_revisions(organization_id, id)
);
CREATE INDEX ON catalog.frameworks(organization_id, id);
CREATE INDEX ON catalog.framework_releases(organization_id, framework_id, source_published_at DESC, id DESC);
CREATE INDEX ON grc.instance_controls(organization_id, common_control_revision_id, instance_id);
