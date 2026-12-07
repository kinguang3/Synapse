CREATE INDEX IF NOT EXISTS ix_tasks_project_claim
  ON tasks(project_id, status, available_at, priority DESC, created_at);

CREATE INDEX IF NOT EXISTS ix_relations_project_status
  ON relations(project_id, status, relation_type);

CREATE INDEX IF NOT EXISTS ix_nodes_project_updated
  ON nodes(project_id, status, updated_at DESC);
