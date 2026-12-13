CREATE EXTENSION IF NOT EXISTS vector;

-- New corpus only: legacy webpage chunks and paper abstracts remain untouched.
CREATE TABLE IF NOT EXISTS web_document_chunks (
  chunk_id text PRIMARY KEY,
  snapshot_id text NOT NULL REFERENCES source_snapshots(snapshot_id),
  chunk_version text NOT NULL,
  chunk_index integer NOT NULL,
  start_char integer NOT NULL CHECK (start_char >= 0),
  end_char integer NOT NULL CHECK (end_char > start_char),
  content text NOT NULL CHECK (length(content) > 0),
  content_sha256 text NOT NULL,
  token_count integer NOT NULL CHECK (token_count BETWEEN 1 AND 512),
  UNIQUE(snapshot_id, chunk_version, chunk_index),
  CHECK (length(content) = end_char - start_char)
);
CREATE INDEX IF NOT EXISTS web_chunks_content_idx ON web_document_chunks(content_sha256);

-- Identical input text is embedded once and shared across pages and labs.
CREATE TABLE IF NOT EXISTS web_chunk_embeddings (
  content_sha256 text NOT NULL,
  model text NOT NULL CHECK (model = 'text-embedding-3-small'),
  dimensions integer NOT NULL CHECK (dimensions = 1536),
  embedding vector(1536) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(content_sha256, model)
);

CREATE OR REPLACE VIEW lab_web_chunk_corpus AS
SELECT DISTINCT w.lab_id, c.chunk_id, c.snapshot_id, c.chunk_index,
       c.content, c.content_sha256, c.token_count,
       s.source_url, s.title, c.chunk_version
FROM lab_webpages w
JOIN source_snapshots s USING(snapshot_id)
JOIN web_document_chunks c USING(snapshot_id)
WHERE w.status = 'SAVED';
