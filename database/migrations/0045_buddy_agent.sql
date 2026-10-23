-- 비서냥 agent: conversations, runs with their visible steps, and AI queue orders.
--
-- 1. Threads and messages are the person's conversation memory. Messages are
--    append-only; a new conversation starts a new thread.
-- 2. A run is one request to the agent. Its steps (plan, each tool call, the
--    answer) are appended as they happen so the screen can show progress, and
--    they are kept afterwards as the record of what the agent read and proposed.
--    Steps store what was shown to the person, never what was sent to the model.
-- 3. Queue orders cache the model's ordering of a person's feed per fingerprint.

CREATE TABLE IF NOT EXISTS buddy.agent_threads (
    id text PRIMARY KEY CHECK (id ~ '^thr_[0-9a-f]{20}$'),
    actor_id text NOT NULL REFERENCES iam.users(id),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS agent_threads_actor ON buddy.agent_threads (actor_id, created_at DESC);

CREATE TABLE IF NOT EXISTS buddy.agent_runs (
    id text PRIMARY KEY CHECK (id ~ '^run_[0-9a-f]{20}$'),
    thread_id text NOT NULL REFERENCES buddy.agent_threads(id),
    actor_id text NOT NULL REFERENCES iam.users(id),
    question text NOT NULL CHECK (length(question) BETWEEN 1 AND 1000),
    page_context jsonb NOT NULL DEFAULT '{}'::jsonb,
    mode text NOT NULL CHECK (mode IN ('llm', 'rules')),
    status text NOT NULL CHECK (status IN ('running', 'done', 'failed')),
    answer jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);
CREATE INDEX IF NOT EXISTS agent_runs_thread ON buddy.agent_runs (thread_id, created_at);
CREATE INDEX IF NOT EXISTS agent_runs_actor ON buddy.agent_runs (actor_id, created_at DESC);

CREATE TABLE IF NOT EXISTS buddy.agent_steps (
    run_id text NOT NULL REFERENCES buddy.agent_runs(id),
    ordinal integer NOT NULL CHECK (ordinal BETWEEN 0 AND 40),
    kind text NOT NULL CHECK (kind IN ('plan', 'tool', 'answer', 'note')),
    label text NOT NULL CHECK (length(label) BETWEEN 1 AND 300),
    tool text CHECK (tool IS NULL OR tool ~ '^[a-z_]{2,40}$'),
    detail jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, ordinal)
);

CREATE TABLE IF NOT EXISTS buddy.agent_messages (
    id bigserial PRIMARY KEY,
    thread_id text NOT NULL REFERENCES buddy.agent_threads(id),
    run_id text REFERENCES buddy.agent_runs(id),
    role text NOT NULL CHECK (role IN ('person', 'agent')),
    content text NOT NULL CHECK (length(content) BETWEEN 1 AND 4000),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS agent_messages_thread ON buddy.agent_messages (thread_id, id);

CREATE OR REPLACE FUNCTION buddy.reject_agent_record_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'buddy agent steps and messages are append-only' USING ERRCODE = '55000';
END;
$$;

DROP TRIGGER IF EXISTS agent_steps_append_only ON buddy.agent_steps;
CREATE TRIGGER agent_steps_append_only BEFORE UPDATE OR DELETE ON buddy.agent_steps
    FOR EACH ROW EXECUTE FUNCTION buddy.reject_agent_record_mutation();
DROP TRIGGER IF EXISTS agent_messages_append_only ON buddy.agent_messages;
CREATE TRIGGER agent_messages_append_only BEFORE UPDATE OR DELETE ON buddy.agent_messages
    FOR EACH ROW EXECUTE FUNCTION buddy.reject_agent_record_mutation();

CREATE TABLE IF NOT EXISTS buddy.queue_orders (
    actor_id text NOT NULL REFERENCES iam.users(id),
    scope text NOT NULL CHECK (scope IN ('mine', 'all')),
    fingerprint text NOT NULL CHECK (fingerprint ~ '^[0-9a-f]{32}$'),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (actor_id, scope, fingerprint)
);

ALTER TABLE ai_assist.requests DROP CONSTRAINT IF EXISTS requests_operation_check;
ALTER TABLE ai_assist.requests ADD CONSTRAINT requests_operation_check
    CHECK (operation IN ('control', 'instance', 'buddy', 'buddy_agent', 'buddy_queue'));
