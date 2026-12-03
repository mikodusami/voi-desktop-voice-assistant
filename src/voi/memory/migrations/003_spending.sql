-- Schema version 3 (T18): what background work and conversations cost. Run inside one
-- transaction by voi.memory.database. Amounts are millionths of a dollar.

CREATE TABLE spending (
    id TEXT PRIMARY KEY NOT NULL,
    month TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('job', 'research', 'conversation')),
    task_id TEXT REFERENCES tasks (id),
    started_at TEXT NOT NULL,
    models TEXT NOT NULL,
    tokens INTEGER NOT NULL CHECK (tokens >= 0),
    -- Held back until the cost is known, and counted for good if it never is.
    reserved INTEGER NOT NULL CHECK (reserved >= 0),
    cost INTEGER CHECK (cost >= 0)
) STRICT;

CREATE INDEX spending_by_month ON spending (month);
CREATE INDEX spending_by_task ON spending (task_id);
