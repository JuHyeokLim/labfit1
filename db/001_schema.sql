-- Initial collection database. Unknown facts remain NULL; no fabricated scores.
CREATE TABLE IF NOT EXISTS professors (
  professor_id text PRIMARY KEY,
  name text NOT NULL,
  roles jsonb NOT NULL,
  categories jsonb NOT NULL,
  photo_url text,
  research_text text,
  source_urls jsonb NOT NULL,
  identity_evidence jsonb NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS labs (
  lab_id text PRIMARY KEY,
  lab_name text NOT NULL,
  lab_url text NOT NULL,
  source_url text NOT NULL,
  identity_status text NOT NULL CHECK (identity_status IN ('IDENTIFIED','REVIEW_REQUIRED')),
  research_summary text,
  lab_scale text CHECK (lab_scale IN ('SMALL','MEDIUM','LARGE')),
  research_style text[],
  industry_partners text[],
  paper_collection_status text NOT NULL DEFAULT 'NOT_COLLECTED'
    CHECK (paper_collection_status IN ('NOT_COLLECTED','PARTIAL','COMPLETE','FAILED')),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS lab_professors (
  lab_id text REFERENCES labs(lab_id),
  professor_id text REFERENCES professors(professor_id),
  relation_status text NOT NULL CHECK (relation_status IN ('OFFICIAL_LINK','REVIEW_REQUIRED')),
  source_url text NOT NULL,
  PRIMARY KEY (lab_id, professor_id)
);

CREATE TABLE IF NOT EXISTS research_group_candidates (
  professor_id text PRIMARY KEY REFERENCES professors(professor_id),
  homepage_url text NOT NULL,
  homepage_status text NOT NULL,
  lab_name text,
  raw_record jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS topic_definitions (
  topic_id integer PRIMARY KEY CHECK (topic_id BETWEEN 1 AND 12),
  label text NOT NULL UNIQUE,
  description text NOT NULL
);
CREATE TABLE IF NOT EXISTS lab_topics (
  lab_id text REFERENCES labs(lab_id),
  topic_id integer REFERENCES topic_definitions(topic_id),
  source_url text NOT NULL,
  quote text NOT NULL,
  PRIMARY KEY (lab_id, topic_id)
);

CREATE TABLE IF NOT EXISTS lab_recruitment (
  lab_id text REFERENCES labs(lab_id),
  course text CHECK (course IN ('INTERN','MS','MS_PHD','PHD')),
  is_recruiting boolean,
  source_url text,
  quote text,
  checked_at timestamptz,
  PRIMARY KEY (lab_id,course),
  CHECK (is_recruiting IS NULL OR (source_url IS NOT NULL AND quote IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS lab_members (
  member_id text PRIMARY KEY,
  lab_id text NOT NULL REFERENCES labs(lab_id),
  name text,
  status text NOT NULL CHECK (status IN ('PHD','MS_PHD','MS','INTERN','ALUMNI')),
  grad_year integer,
  career_track text CHECK (career_track IN ('BIG_TECH','STARTUP','ACADEMIA','OTHER')),
  current_affiliation text,
  source_url text NOT NULL
);
CREATE TABLE IF NOT EXISTS papers (
  paper_id text PRIMARY KEY,
  title text NOT NULL,
  abstract text,
  venue text,
  pub_year integer NOT NULL,
  doi text UNIQUE,
  openalex_id text UNIQUE,
  paper_url text,
  source_url text NOT NULL
);
CREATE TABLE IF NOT EXISTS lab_papers (
  lab_id text REFERENCES labs(lab_id),
  paper_id text REFERENCES papers(paper_id),
  PRIMARY KEY (lab_id,paper_id)
);

CREATE TABLE IF NOT EXISTS source_snapshots (
  snapshot_id text PRIMARY KEY,
  source_url text NOT NULL,
  fetched_at timestamptz NOT NULL,
  sha256 text NOT NULL,
  local_path text NOT NULL,
  content text NOT NULL,
  source_kind text NOT NULL CHECK (source_kind IN ('OFFICIAL_DIRECTORY','LINKED_HOMEPAGE'))
);
CREATE TABLE IF NOT EXISTS documents (
  doc_id text PRIMARY KEY,
  professor_id text NOT NULL REFERENCES professors(professor_id),
  lab_id text REFERENCES labs(lab_id),
  snapshot_id text NOT NULL REFERENCES source_snapshots(snapshot_id),
  chunk_index integer NOT NULL,
  chunk_type text NOT NULL DEFAULT 'WEBPAGE_BODY',
  content text NOT NULL CHECK (length(content)>0),
  UNIQUE (professor_id,snapshot_id,chunk_index)
  -- Embeddings will be added with pgvector when a model is selected.
);
CREATE INDEX IF NOT EXISTS documents_professor_idx ON documents(professor_id);
CREATE INDEX IF NOT EXISTS documents_lab_idx ON documents(lab_id);

CREATE TABLE IF NOT EXISTS collection_review (
  review_id text PRIMARY KEY,
  issue text NOT NULL,
  names text NOT NULL,
  detail text NOT NULL,
  status text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','RESOLVED'))
);
CREATE TABLE IF NOT EXISTS collection_audit (
  candidate_id text PRIMARY KEY,
  inclusion_status text NOT NULL,
  raw_record jsonb NOT NULL
);

CREATE OR REPLACE VIEW lab_directory AS
SELECT l.lab_id,l.lab_name,l.lab_url,l.identity_status,
       string_agg(p.name,' · ' ORDER BY p.professor_id) AS professors,
       count(p.professor_id)::integer AS professor_count,
       l.paper_collection_status
FROM labs l
JOIN lab_professors lp ON lp.lab_id=l.lab_id
JOIN professors p ON p.professor_id=lp.professor_id
GROUP BY l.lab_id;

CREATE OR REPLACE VIEW candidate_directory AS
SELECT p.professor_id,p.name,c.lab_name,c.homepage_url,c.homepage_status,
       lp.lab_id,lp.relation_status,l.identity_status
FROM professors p
JOIN research_group_candidates c USING (professor_id)
LEFT JOIN lab_professors lp USING (professor_id)
LEFT JOIN labs l USING (lab_id);
