-- Open with: python3 scripts/db.py shell

-- All 54 professors, including unresolved lab names.
SELECT name, lab_name, homepage_url, identity_status
FROM candidate_directory ORDER BY name;

-- 44 official lab units; shared groups are counted once.
SELECT * FROM lab_directory ORDER BY identity_status, lab_name;

-- Unmapped professors (currently zero after roster resolution).
SELECT name, homepage_url FROM candidate_directory
WHERE lab_id IS NULL ORDER BY name;

-- Original text with its source URL (before LLM interpretation).
SELECT p.name, s.source_url, d.chunk_index, left(d.content, 200) AS excerpt
FROM documents d
JOIN professors p USING (professor_id)
JOIN source_snapshots s USING (snapshot_id)
WHERE p.name = '김형훈'
ORDER BY d.chunk_index LIMIT 5;

-- What still needs review (currently zero; historical records are RESOLVED).
SELECT names, issue, detail FROM collection_review WHERE status='OPEN';

-- Missing recruitment is unknown, not FALSE.
SELECT l.lab_name, r.course, r.is_recruiting
FROM labs l LEFT JOIN lab_recruitment r USING (lab_id);
