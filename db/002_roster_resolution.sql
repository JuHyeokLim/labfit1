-- Preserve source evidence and review outcomes alongside resolved lab relations.
ALTER TABLE lab_professors ADD COLUMN IF NOT EXISTS evidence jsonb NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE lab_professors ADD COLUMN IF NOT EXISTS group_url text;
ALTER TABLE source_snapshots ADD COLUMN IF NOT EXISTS title text;
ALTER TABLE collection_review ADD COLUMN IF NOT EXISTS resolution jsonb;
ALTER TABLE collection_review ADD COLUMN IF NOT EXISTS resolved_at timestamptz;
