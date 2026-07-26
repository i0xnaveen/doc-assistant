-- Vector similarity support
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
  id           BIGSERIAL PRIMARY KEY,
  path         TEXT UNIQUE NOT NULL,
  filename     TEXT NOT NULL,
  filetype     TEXT,
  size_bytes   BIGINT,
  content_hash TEXT,
  status       TEXT NOT NULL DEFAULT 'indexed',
  indexed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chunks (
  id           BIGSERIAL PRIMARY KEY,
  document_id  BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  chunk_index  INT NOT NULL,
  content      TEXT NOT NULL,
  -- Gemini gemini-embedding-001 requested at 768 dims (see config.js).
  embedding    vector(768),
  metadata     JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS chunks_document_id_idx ON chunks (document_id);

-- Approximate nearest-neighbour index for cosine distance (pgvector >= 0.5.0).
CREATE INDEX IF NOT EXISTS chunks_embedding_idx
  ON chunks USING hnsw (embedding vector_cosine_ops);
