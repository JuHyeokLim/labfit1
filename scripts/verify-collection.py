#!/usr/bin/env python3
"""Offline checks across snapshots, extraction, identity decisions, and directory."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
p = root/'data/collection'
def read(name):
    return json.loads((p/name).read_text())

for filename, source in read('sources.json').items():
    assert hashlib.sha256((p/'raw'/filename).read_bytes()).hexdigest() == source['sha256'], filename
official = read('gsai-faculty.json')
candidates = read('faculty-candidates.json')
directory = read('research-group-directory.json')
decisions = read('identity-decisions.json')
csr = read('csrankings-candidates.json')
assert {r['source_id'] for r in official} == {r['source_id'] for r in candidates if r['candidate_id'].startswith('gsai-')}
assert {r['name_en'] for r in csr} == {n for r in candidates for n in r['csrankings_names']}
assert len(directory) == len({r['group_id'] for r in directory})
retained = {r['candidate_id'] for r in candidates if r['status'] in {'OFFICIAL_ROSTER','CURRENT_CSE_ADDITION'}}
assert retained == {r['group_id'] for r in directory}
excluded = {r['candidate_id'] for r in candidates if r['status'].startswith('EXCLUDED_')}
assert not excluded.intersection(r['group_id'] for r in directory)
cse = read('cse-crosscheck.json')
def url_key(url):
    from urllib.parse import urlsplit
    u=urlsplit(url)
    return u.netloc.lower().removeprefix('www.') + u.path.rstrip('/')
for name, d in decisions.items():
    if d.get('method') == 'OFFICIAL_CSE_EXACT_PROFILE_URL':
        card=next(r for r in cse if r['name']==d['name_ko'])
        assert any(url_key(url)==url_key(d['reference_url']) for url in card['links'].values()), name
    if d.get('status')=='EXCLUDED_EMERITUS':
        assert any(r['name']==d['name_ko'] and r['role']=='명예교수' for r in cse), name
summary=read('directory-summary.json')
assert sum(summary['homepage_status_counts'].values())==len(directory)
assert all(check['passed'] for key,check in read('validation.json').items() if key.startswith('gsai-'))
print('PASS: snapshot hashes, official ID coverage, CSRankings candidate coverage, directory retention, exclusion ledger, 17 official URL joins, emeritus evidence, homepage status totals')
