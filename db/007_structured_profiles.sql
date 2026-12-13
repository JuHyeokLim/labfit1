-- Course participation/support is different from an active recruitment opening.
ALTER TABLE lab_recruitment ADD COLUMN IF NOT EXISTS accepts_course boolean;
ALTER TABLE lab_recruitment ADD COLUMN IF NOT EXISTS evidence_kinds text[];
ALTER TABLE lab_recruitment ADD COLUMN IF NOT EXISTS conditions text;
ALTER TABLE lab_recruitment ADD COLUMN IF NOT EXISTS required_docs text[];
DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='lab_recruitment_support_evidence_check') THEN
  ALTER TABLE lab_recruitment ADD CONSTRAINT lab_recruitment_support_evidence_check
   CHECK(accepts_course IS NULL OR
    (source_url IS NOT NULL AND quote IS NOT NULL AND length(quote)>0
     AND evidence_kinds IS NOT NULL AND cardinality(evidence_kinds)>0));
 END IF;
END $$;

ALTER TABLE labs ADD COLUMN IF NOT EXISTS research_keywords text[];
ALTER TABLE labs ADD COLUMN IF NOT EXISTS member_count integer CHECK(member_count >= 0);
ALTER TABLE labs ADD COLUMN IF NOT EXISTS member_count_note text;
ALTER TABLE labs ADD COLUMN IF NOT EXISTS profile_status text NOT NULL DEFAULT 'NOT_PROCESSED';

-- CURRENT permits a known current student whose degree course is unpublished.
ALTER TABLE lab_members DROP CONSTRAINT IF EXISTS lab_members_status_check;
ALTER TABLE lab_members ADD CONSTRAINT lab_members_status_check
 CHECK(status IN ('PHD','MS_PHD','MS','INTERN','ALUMNI','CURRENT'));
ALTER TABLE lab_members ADD COLUMN IF NOT EXISTS member_type text
 CHECK(member_type IN ('CURRENT','ALUMNI'));
ALTER TABLE lab_members ADD COLUMN IF NOT EXISTS course text
 CHECK(course IN ('PHD','MS_PHD','MS','INTERN'));
UPDATE lab_members SET member_type=CASE WHEN status='ALUMNI' THEN 'ALUMNI' ELSE 'CURRENT' END
 WHERE member_type IS NULL;
ALTER TABLE lab_members ALTER COLUMN member_type SET NOT NULL;
UPDATE lab_members SET course=status WHERE status IN ('PHD','MS_PHD','MS','INTERN') AND course IS NULL;

CREATE TABLE IF NOT EXISTS lab_profile_extractions (
 run_id text PRIMARY KEY,
 lab_id text NOT NULL REFERENCES labs(lab_id),
 model text NOT NULL,
 policy_version text NOT NULL,
 raw_result jsonb NOT NULL,
 accepted_result jsonb NOT NULL,
 validation jsonb NOT NULL,
 source_documents jsonb NOT NULL,
 usage jsonb NOT NULL,
 cost jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS profile_extractions_lab_idx ON lab_profile_extractions(lab_id);
ALTER TABLE lab_members ADD COLUMN IF NOT EXISTS extraction_run_id text REFERENCES lab_profile_extractions(run_id);
CREATE TABLE IF NOT EXISTS lab_fact_evidence (
 evidence_id text PRIMARY KEY,
 run_id text NOT NULL REFERENCES lab_profile_extractions(run_id),
 lab_id text NOT NULL REFERENCES labs(lab_id),
 field_path text NOT NULL,
 snapshot_id text NOT NULL REFERENCES source_snapshots(snapshot_id),
 quote text NOT NULL CHECK(length(quote)>0)
);
CREATE INDEX IF NOT EXISTS lab_fact_evidence_lab_idx ON lab_fact_evidence(lab_id,field_path);
