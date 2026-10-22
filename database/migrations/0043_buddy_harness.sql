-- AI 비서냥 harness state. Business tables are never written by the buddy:
-- these tables only hold public CVE data and guard decisions.
--
-- * cve_cache: one row per public CVE identifier with the fixed fields the
--   inbound guard extracted from an allowlisted source. No internal data.
-- * guard_events: one row per outbound/inbound guard decision. Only the
--   direction, decision and detector categories are kept, never the text that
--   was inspected, so the log itself cannot leak an internal identifier.
CREATE SCHEMA IF NOT EXISTS buddy;

CREATE TABLE IF NOT EXISTS buddy.cve_cache (
    cve_id text PRIMARY KEY CHECK (cve_id ~ '^CVE-[0-9]{4}-[0-9]{4,7}$'),
    source text NOT NULL CHECK (source IN ('nvd', 'fixture')),
    payload jsonb NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS buddy.guard_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id text REFERENCES iam.users(id),
    direction text NOT NULL CHECK (direction IN ('outbound', 'inbound')),
    decision text NOT NULL CHECK (decision IN ('allowed', 'blocked', 'stripped')),
    categories text[] NOT NULL DEFAULT '{}',
    target_host text CHECK (target_host IS NULL OR target_host ~ '^[a-z0-9.-]{1,253}$'),
    cve_id text CHECK (cve_id IS NULL OR cve_id ~ '^CVE-[0-9]{4}-[0-9]{4,7}$'),
    occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS buddy_guard_events_recent ON buddy.guard_events (occurred_at DESC);
CREATE INDEX IF NOT EXISTS buddy_guard_events_actor_day ON buddy.guard_events (actor_id, occurred_at)
    WHERE direction = 'outbound' AND decision = 'allowed';

-- The optional LLM narration reuses the shared AI usage reservations.
ALTER TABLE ai_assist.requests DROP CONSTRAINT IF EXISTS requests_operation_check;
ALTER TABLE ai_assist.requests ADD CONSTRAINT requests_operation_check
    CHECK (operation IN ('control', 'instance', 'buddy'));
