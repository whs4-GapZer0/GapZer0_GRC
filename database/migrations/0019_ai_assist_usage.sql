-- Shared reservations only: no prompt, model output, secret or business mutation.
CREATE SCHEMA IF NOT EXISTS ai_assist;
CREATE TABLE IF NOT EXISTS ai_assist.requests (
    actor_id text NOT NULL REFERENCES iam.users(id),
    request_key uuid NOT NULL,
    operation text NOT NULL CHECK (operation IN ('control', 'instance')),
    target_id text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now(),
    lease_until timestamptz NOT NULL,
    state text NOT NULL CHECK (state IN ('running', 'complete', 'failed')),
    reserved_tokens bigint NOT NULL CHECK (reserved_tokens > 0),
    reserved_micro_usd bigint NOT NULL CHECK (reserved_micro_usd > 0),
    PRIMARY KEY (actor_id, request_key)
);
CREATE INDEX IF NOT EXISTS ai_requests_day ON ai_assist.requests(started_at);
CREATE INDEX IF NOT EXISTS ai_requests_running ON ai_assist.requests(actor_id, operation, target_id, lease_until)
    WHERE state = 'running';
