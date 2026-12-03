-- Schema version 5 (T12): news that the user may not have heard yet. Run inside one
-- transaction by voi.memory.database.

CREATE TABLE notices (
    task_id TEXT PRIMARY KEY NOT NULL REFERENCES tasks (id),
    sequence INTEGER NOT NULL,
    told INTEGER NOT NULL CHECK (told IN (0, 1))
) STRICT;

CREATE INDEX notices_untold ON notices (sequence) WHERE told = 0;

-- Exactly one row: the last event that was looked at. Old jobs are old news.
CREATE TABLE notice_cursor (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    sequence INTEGER NOT NULL
) STRICT;

INSERT INTO notice_cursor (id, sequence)
    SELECT 1, COALESCE(MAX(sequence), 0) FROM events;
