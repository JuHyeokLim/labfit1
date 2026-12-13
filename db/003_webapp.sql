ALTER TABLE labs ADD COLUMN IF NOT EXISTS presentation jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE labs ADD COLUMN IF NOT EXISTS paper_count_status text NOT NULL DEFAULT 'NOT_COLLECTED';
ALTER TABLE labs ADD COLUMN IF NOT EXISTS recent_paper_count integer CHECK (recent_paper_count >= 0);
ALTER TABLE labs ADD COLUMN IF NOT EXISTS paper_window_start integer;
ALTER TABLE labs ADD COLUMN IF NOT EXISTS paper_window_end integer;
ALTER TABLE labs ADD COLUMN IF NOT EXISTS paper_count_source_url text;
ALTER TABLE labs ADD COLUMN IF NOT EXISTS paper_count_note text;
