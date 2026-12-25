CREATE EXTENSION IF NOT EXISTS vector;


-- Documents table

CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY,
    user_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes BIGINT NOT NULL,

    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN (
            'PENDING', 'PROCESSING', 'READY', 'FAILED'
        )),

    error TEXT,
    page_count INT,
    chunk_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (user_id, sha256)
);


-- chunks table

CREATE TABLE IF NOT EXISTS chunks (
    id BIGSERIAL PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    chunk_index INT NOT NULL,
    content TEXT NOT NULL,
    page INT,
    embedding VECTOR(1024) NOT NULL,
    embedding_model TEXT NOT NULL,
    tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    UNIQUE (document_id, chunk_index)
);

-- Ingestion jobs table

CREATE TABLE IF NOT EXISTS ingestion_jobs (
    id BIGSERIAL PRIMARY KEY,

    document_id UUID NOT NULL
        REFERENCES documents(id) ON DELETE CASCADE,

    status TEXT NOT NULL DEFAULT 'QUEUED'
        CHECK (status IN (
            'QUEUED', 'RUNNING', 'DONE', 'FAILED'
        )),

    attempts INT NOT NULL DEFAULT 0,
    run_after TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    locked_at TIMESTAMPTZ,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- Vector search index

CREATE INDEX IF NOT EXISTS idx_chunks_embedding
ON chunks USING HNSW (embedding vector_cosine_ops);


-- Keyword search index

CREATE INDEX IF NOT EXISTS idx_chunks_tsv
ON chunks USING GIN (tsv);

-- worker queue index

-- Worker queue index

CREATE INDEX IF NOT EXISTS idx_jobs_queue
ON ingestion_jobs (run_after, id)
WHERE status = 'QUEUED';


-- Foreign key lookup index

CREATE INDEX IF NOT EXISTS idx_jobs_document
ON ingestion_jobs (document_id);

-- Every retrieval query filters on user_id + document_id

CREATE INDEX IF NOT EXISTS idx_chunks_user_doc
ON chunks (user_id, document_id);
