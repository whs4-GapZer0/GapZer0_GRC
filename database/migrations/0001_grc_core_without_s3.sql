-- GapZer0's storage-neutral core. Object bytes belong in S3; this database
-- stores only the business relationships, state, and immutable history.

CREATE SCHEMA IF NOT EXISTS iam;
CREATE SCHEMA IF NOT EXISTS catalog;
CREATE SCHEMA IF NOT EXISTS grc;

CREATE TABLE IF NOT EXISTS iam.users (
    id text PRIMARY KEY,
    email text NOT NULL UNIQUE,
    display_name text NOT NULL,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS iam.roles (
    id text PRIMARY KEY,
    role_key text NOT NULL UNIQUE,
    display_name text NOT NULL,
    description text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS catalog.frameworks (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    framework_key text NOT NULL UNIQUE,
    title text NOT NULL,
    authority text NOT NULL,
    source_license_note text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS catalog.framework_releases (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    framework_id text NOT NULL REFERENCES catalog.frameworks(id),
    version text NOT NULL,
    source_uri text,
    source_published_at date,
    effective_at date,
    content_digest text NOT NULL,
    change_summary text,
    status text NOT NULL CHECK (status IN ('draft', 'review', 'published', 'superseded', 'archived')),
    supersedes_id text REFERENCES catalog.framework_releases(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    UNIQUE (framework_id, version)
);

CREATE UNIQUE INDEX IF NOT EXISTS framework_releases_one_published_per_framework
    ON catalog.framework_releases (framework_id)
    WHERE status = 'published';

CREATE TABLE IF NOT EXISTS catalog.requirements (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    framework_release_id text NOT NULL REFERENCES catalog.framework_releases(id),
    authority text NOT NULL,
    requirement_key text NOT NULL,
    title text,
    statement text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (framework_release_id, authority, requirement_key)
);

CREATE TABLE IF NOT EXISTS catalog.common_controls (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    framework_release_id text NOT NULL REFERENCES catalog.framework_releases(id),
    control_key text NOT NULL,
    legacy_display_key text,
    control_class text NOT NULL CHECK (control_class IN ('common', 'enhancement', 'local')),
    title text NOT NULL,
    status text NOT NULL DEFAULT 'published' CHECK (status IN ('draft', 'approved', 'published', 'retired')),
    supersedes_id text REFERENCES catalog.common_controls(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (framework_release_id, control_key)
);

CREATE TABLE IF NOT EXISTS catalog.common_control_revisions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    common_control_id text NOT NULL REFERENCES catalog.common_controls(id),
    version text NOT NULL,
    domain text NOT NULL,
    objective text NOT NULL,
    statement text NOT NULL,
    scope_statement text,
    responsible_role text NOT NULL,
    stakeholders text,
    implementation_guidance text,
    assessment_question text NOT NULL,
    evidence_requirements text,
    mapped_isms_p_items text[] NOT NULL DEFAULT '{}',
    mapped_csf_items text[] NOT NULL DEFAULT '{}',
    isms_p_limitation text,
    csf_coverage text,
    content_digest text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (common_control_id, version)
);

CREATE TABLE IF NOT EXISTS catalog.control_requirement_mappings (
    common_control_revision_id bigint NOT NULL REFERENCES catalog.common_control_revisions(id),
    requirement_id text NOT NULL REFERENCES catalog.requirements(id),
    mapping_rationale text,
    proposed_by text REFERENCES iam.users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (common_control_revision_id, requirement_id)
);

CREATE TABLE IF NOT EXISTS catalog.mapping_reviews (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    common_control_revision_id bigint NOT NULL,
    requirement_id text NOT NULL,
    reviewer_id text NOT NULL REFERENCES iam.users(id),
    decision text NOT NULL CHECK (decision IN ('approved', 'rejected', 'needs_information')),
    comment text,
    reviewed_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (common_control_revision_id, requirement_id)
        REFERENCES catalog.control_requirement_mappings(common_control_revision_id, requirement_id)
);

CREATE TABLE IF NOT EXISTS grc.instances (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    parent_id text REFERENCES grc.instances(id),
    instance_type text NOT NULL CHECK (instance_type IN ('organization', 'service', 'system')),
    name text NOT NULL,
    owner_id text REFERENCES iam.users(id),
    lifecycle_status text NOT NULL DEFAULT 'active' CHECK (lifecycle_status IN ('active', 'inactive', 'archived')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS grc.instance_closure (
    ancestor_id text NOT NULL REFERENCES grc.instances(id) ON DELETE CASCADE,
    descendant_id text NOT NULL REFERENCES grc.instances(id) ON DELETE CASCADE,
    depth integer NOT NULL CHECK (depth >= 0),
    PRIMARY KEY (ancestor_id, descendant_id)
);

CREATE TABLE IF NOT EXISTS grc.instance_controls (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{12}$'),
    instance_id text NOT NULL REFERENCES grc.instances(id),
    common_control_id text NOT NULL REFERENCES catalog.common_controls(id),
    owner_id text REFERENCES iam.users(id),
    frequency text NOT NULL,
    name text,
    operational_note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (instance_id, common_control_id)
);

CREATE TABLE IF NOT EXISTS grc.applicability_decisions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instance_control_id text NOT NULL REFERENCES grc.instance_controls(id),
    decision text NOT NULL CHECK (decision IN ('applicable', 'not_applicable', 'alternative_control')),
    rationale text NOT NULL,
    decided_by text REFERENCES iam.users(id),
    decided_at timestamptz NOT NULL DEFAULT now()
);
