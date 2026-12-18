CREATE TABLE IF NOT EXISTS node_embeddings (
  node_id      TEXT PRIMARY KEY REFERENCES nodes(id) ON DELETE CASCADE,
  project_id   TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  model        TEXT NOT NULL,
  dimensions   INTEGER NOT NULL,
  content_hash TEXT NOT NULL,
  vector       BLOB NOT NULL,
  updated_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_node_embeddings_project_model
  ON node_embeddings(project_id, model);
