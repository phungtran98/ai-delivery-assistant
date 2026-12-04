-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create document chunks table
CREATE TABLE IF NOT EXISTS document_chunks (
    -- Identity
    id SERIAL PRIMARY KEY,

    -- Document metadata (from manifest.json)
    doc_id VARCHAR(50) NOT NULL,
    project_id VARCHAR(50) NOT NULL,

    -- Chunk metadata
    chunk_index INTEGER NOT NULL DEFAULT 0,

    -- Content
    text TEXT NOT NULL,
    embedding vector(1536) NOT NULL,

    -- Trace
    source_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Constraints
    CONSTRAINT unique_chunk UNIQUE (doc_id, chunk_index)
);

-- Index for vector similarity search (cosine distance)
CREATE INDEX IF NOT EXISTS idx_embedding_cosine
ON document_chunks
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- Index for project filtering (security)
CREATE INDEX IF NOT EXISTS idx_project_id
ON document_chunks(project_id);

-- Composite index for combined query
CREATE INDEX IF NOT EXISTS idx_project_doc
ON document_chunks(project_id, doc_id);