-- Schema version 4: indexes for the questions that Voi asks all the time. No data
-- changes. Run inside one transaction by voi.memory.database.

-- The newest tasks, for the panel.
CREATE INDEX tasks_by_age ON tasks (created_at DESC, id);

-- Tasks whose execution may be alive, and tasks that are not over. Both are few, however
-- long the history gets.
CREATE INDEX tasks_live ON tasks (created_at) WHERE active_attempt_id IS NOT NULL;
CREATE INDEX tasks_unfinished ON tasks (created_at)
    WHERE status NOT IN ('failed', 'completed', 'cancelled');

CREATE INDEX confirmations_open ON confirmations (open) WHERE open = 1;
CREATE INDEX confirmations_open_by_task ON confirmations (task_id) WHERE open = 1;

-- Counting a task's allowed operations now needs the index only.
DROP INDEX audit_by_task;
CREATE INDEX audit_by_task ON audit_log (task_id, decision, action);

-- One month's sums need the index only, and one task's entries come in order.
DROP INDEX spending_by_month;
CREATE INDEX spending_by_month ON spending (month, cost, reserved);
DROP INDEX spending_by_task;
CREATE INDEX spending_by_task ON spending (task_id, started_at);
