-- Schema version 1 (T03): tasks, attempts, artifacts, events and command dedup.
-- voi.memory.database runs this file inside one transaction; it must not
-- contain BEGIN, COMMIT or ROLLBACK. Never edit a released migration; add a new
-- one. Grants (T05), context (T10) and other tables arrive with their tasks.

CREATE TABLE tasks (
    id TEXT PRIMARY KEY NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'queued', 'running', 'blocked', 'cancelling',
        'cancelled', 'completed', 'failed', 'interrupted'
    )),
    revision INTEGER NOT NULL CHECK (revision >= 1),
    state_version INTEGER NOT NULL CHECK (state_version >= 1),
    active_attempt_id TEXT,
    created_at TEXT NOT NULL,
    record_json TEXT NOT NULL CHECK (json_valid(record_json)),
    CHECK (status NOT IN ('running', 'cancelling') OR active_attempt_id IS NOT NULL),
    CHECK (
        status NOT IN ('queued', 'cancelled', 'completed', 'failed')
        OR active_attempt_id IS NULL
    ),
    FOREIGN KEY (active_attempt_id, id) REFERENCES execution_attempts (id, task_id)
        DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE INDEX tasks_by_status ON tasks (status, created_at);

CREATE TABLE execution_attempts (
    id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks (id),
    task_revision INTEGER NOT NULL CHECK (task_revision >= 1),
    attempt_number INTEGER NOT NULL CHECK (attempt_number >= 1),
    status TEXT NOT NULL CHECK (status IN (
        'running', 'succeeded', 'failed', 'cancelled', 'interrupted'
    )),
    record_json TEXT NOT NULL CHECK (json_valid(record_json)),
    UNIQUE (task_id, attempt_number),
    UNIQUE (id, task_id)
) STRICT;

-- At most one execution of a task can be alive.
CREATE UNIQUE INDEX one_running_attempt_per_task
    ON execution_attempts (task_id) WHERE status = 'running';

CREATE TABLE artifacts (
    id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    record_json TEXT NOT NULL CHECK (json_valid(record_json)),
    FOREIGN KEY (attempt_id, task_id) REFERENCES execution_attempts (id, task_id)
) STRICT;

CREATE INDEX artifacts_by_task ON artifacts (task_id, created_at);

CREATE TABLE events (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    task_id TEXT NOT NULL REFERENCES tasks (id),
    record_json TEXT NOT NULL CHECK (json_valid(record_json))
) STRICT;

CREATE TABLE processed_commands (
    id TEXT PRIMARY KEY NOT NULL,
    request_hash TEXT NOT NULL,
    response_json TEXT NOT NULL CHECK (json_valid(response_json)),
    processed_at TEXT NOT NULL
) STRICT;
