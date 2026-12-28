CREATE EXTENSION IF NOT EXISTS vector;

-- Structured rows: answer "how many" questions with SQL, not with the LLM.
CREATE TABLE IF NOT EXISTS service_requests (
    case_id       text PRIMARY KEY,
    opened_at     timestamp NOT NULL,
    closed_at     timestamp,
    status        text,
    request_type  text,
    neighborhood  text,
    street        text,
    latitude      double precision,
    longitude     double precision,
    resource_id   text NOT NULL,              -- provenance: which city file it came from
    ingested_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sr_hood_opened_lower ON service_requests (LOWER(neighborhood), opened_at);

-- Searchable text from any source (311 today; meeting minutes and PDFs later).
CREATE TABLE IF NOT EXISTS chunks (
    id            bigserial PRIMARY KEY,
    source        text NOT NULL,
    source_id     text NOT NULL,
    chunk_index   int  NOT NULL DEFAULT 0,
    content       text NOT NULL,
    content_hash  text NOT NULL,              -- unchanged text is not embedded again
    neighborhood  text,
    url           text,
    embedding     vector(384) NOT NULL,       -- must match the embedding model
    tsv           tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    UNIQUE (source, source_id, chunk_index)
);
CREATE INDEX IF NOT EXISTS chunks_tsv ON chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_vec ON chunks USING hnsw (embedding vector_cosine_ops);
