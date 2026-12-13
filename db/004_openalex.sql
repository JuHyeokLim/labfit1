ALTER TABLE professors ADD COLUMN IF NOT EXISTS openalex_author_id text;
ALTER TABLE professors ADD COLUMN IF NOT EXISTS openalex_status text NOT NULL DEFAULT 'NOT_COLLECTED';
ALTER TABLE professors ADD COLUMN IF NOT EXISTS openalex_evidence jsonb;
ALTER TABLE papers ADD COLUMN IF NOT EXISTS publication_date date;
ALTER TABLE papers ADD COLUMN IF NOT EXISTS work_type text;
ALTER TABLE papers ADD COLUMN IF NOT EXISTS collection_source text NOT NULL DEFAULT 'MANUAL';
ALTER TABLE papers ADD COLUMN IF NOT EXISTS is_retracted boolean NOT NULL DEFAULT false;
ALTER TABLE papers ADD COLUMN IF NOT EXISTS venue_source_id text;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS paper_id text REFERENCES papers(paper_id);
ALTER TABLE source_snapshots DROP CONSTRAINT IF EXISTS source_snapshots_source_kind_check;
ALTER TABLE source_snapshots ADD CONSTRAINT source_snapshots_source_kind_check
 CHECK (source_kind IN ('OFFICIAL_DIRECTORY','LINKED_HOMEPAGE','PAPER_METADATA'));
CREATE TABLE IF NOT EXISTS professor_openalex_authors (
 professor_id text REFERENCES professors(professor_id),
 author_id text NOT NULL,
 is_primary boolean NOT NULL DEFAULT false,
 evidence jsonb NOT NULL,
 PRIMARY KEY (professor_id,author_id)
);
CREATE TABLE IF NOT EXISTS professor_papers (
 professor_id text REFERENCES professors(professor_id),
 paper_id text REFERENCES papers(paper_id),
 affiliation_status text NOT NULL CHECK (affiliation_status IN ('POSTECH','OTHER_INSTITUTION','UNCONFIRMED')),
 source_url text NOT NULL,
 PRIMARY KEY (professor_id,paper_id)
);
CREATE TABLE IF NOT EXISTS paper_collection_runs (
 professor_id text PRIMARY KEY REFERENCES professors(professor_id),
 status text NOT NULL CHECK (status IN ('COMPLETE','PARTIAL','REVIEW','NOT_FOUND','FAILED')),
 from_date date NOT NULL,
 to_date date NOT NULL,
 expected_works integer,
 fetched_works integer,
 matched_papers integer,
 detail jsonb NOT NULL,
 checked_at timestamptz NOT NULL DEFAULT now()
);
