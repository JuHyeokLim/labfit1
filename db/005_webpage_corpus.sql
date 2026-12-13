ALTER TABLE source_snapshots ADD COLUMN IF NOT EXISTS cleaned_content text;
ALTER TABLE source_snapshots ADD COLUMN IF NOT EXISTS content_sha256 text;
ALTER TABLE source_snapshots ADD COLUMN IF NOT EXISTS media_type text;
CREATE TABLE IF NOT EXISTS lab_webpages (
 lab_id text NOT NULL REFERENCES labs(lab_id),
 url text NOT NULL,
 final_url text,
 snapshot_id text REFERENCES source_snapshots(snapshot_id),
 categories text[] NOT NULL DEFAULT '{}',
 professor_ids text[] NOT NULL DEFAULT '{}',
 discovered_from text,
 status text NOT NULL CHECK (status IN ('SAVED','TEXT_EMPTY','RENDER_REQUIRED','FETCH_FAILED','NON_TEXT')),
 http_status integer,
 error text,
 checked_at timestamptz NOT NULL,
 PRIMARY KEY (lab_id,url)
);
CREATE INDEX IF NOT EXISTS lab_webpages_snapshot_idx ON lab_webpages(snapshot_id);
CREATE TABLE IF NOT EXISTS lab_web_collection (
 lab_id text PRIMARY KEY REFERENCES labs(lab_id),
 status text NOT NULL,
 saved_pages integer NOT NULL,
 failed_pages integer NOT NULL,
 unresolved_pages integer NOT NULL,
 pending_links integer NOT NULL,
 max_depth integer NOT NULL,
 max_pages integer NOT NULL,
 checked_at timestamptz NOT NULL
);
