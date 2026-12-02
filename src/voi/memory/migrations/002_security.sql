-- Schema version 2 (T05): grants, confirmations, audit, emergency latch and
-- managed processes. Run inside one transaction by voi.memory.database.

CREATE TABLE permission_grants (
    id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks (id),
    record_json TEXT NOT NULL CHECK (json_valid(record_json))
) STRICT;

CREATE TABLE confirmations (
    id TEXT PRIMARY KEY NOT NULL,
    task_id TEXT NOT NULL REFERENCES tasks (id),
    operation_hash TEXT NOT NULL,
    open INTEGER NOT NULL CHECK (open IN (0, 1)),
    record_json TEXT NOT NULL CHECK (json_valid(record_json))
) STRICT;

-- The same operation can have only one usable confirmation.
CREATE UNIQUE INDEX one_open_confirmation
    ON confirmations (operation_hash) WHERE open = 1;

CREATE TABLE audit_log (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at TEXT NOT NULL,
    action TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL,
    task_id TEXT,
    tool TEXT,
    operation_hash TEXT
) STRICT;

CREATE INDEX audit_by_task ON audit_log (task_id, decision);

-- Exactly one row. A missing row counts as engaged.
CREATE TABLE emergency_latch (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    engaged INTEGER NOT NULL CHECK (engaged IN (0, 1)),
    changed_at TEXT NOT NULL
) STRICT;

INSERT INTO emergency_latch (id, engaged, changed_at) VALUES (1, 0, '');

CREATE TABLE managed_processes (
    id TEXT PRIMARY KEY NOT NULL,
    attempt_id TEXT NOT NULL,
    ended INTEGER NOT NULL CHECK (ended IN (0, 1)),
    record_json TEXT NOT NULL CHECK (json_valid(record_json))
) STRICT;

CREATE INDEX managed_processes_by_attempt ON managed_processes (attempt_id);
