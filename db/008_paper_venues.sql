CREATE TABLE IF NOT EXISTS paper_venue_evidence (
 paper_id text PRIMARY KEY REFERENCES papers(paper_id) ON DELETE CASCADE,
 original_venue text,
 venue_label text,
 venue_type text NOT NULL CHECK (venue_type IN ('PUBLISHED','PREPRINT','REPOSITORY','UNKNOWN')),
 method text NOT NULL,
 source_url text,
 quote text,
 checked_at timestamptz NOT NULL DEFAULT now()
);
