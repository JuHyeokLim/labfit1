#!/usr/bin/env python3
"""Check each curated name/relationship against saved official evidence."""
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/collection'
REVIEW=DATA/'roster-review'
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py')
db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)

def verify():
 resolutions=json.loads((DATA/'roster-resolutions.json').read_text())
 professors=json.loads((DATA/'gsai-faculty.json').read_text())
 allowed={'gsai-'+r['source_id'] for r in professors}|{'csr-Sungwoo Park'}
 assigned=[pid for lab in resolutions['labs'] for pid in lab['professor_ids']]
 assert len(assigned)==len(set(assigned))==54
 assert set(assigned)==allowed
 assert len(resolutions['labs'])==44
 all_evidence=[]
 for lab in resolutions['labs']:all_evidence.extend(lab['evidence'])
 for patch in resolutions['professor_overrides'].values():all_evidence.extend(patch['evidence'])
 for patch in resolutions['identity_resolutions'].values():all_evidence.extend(patch['evidence'])
 for e in all_evidence:
  meta=json.loads((REVIEW/(e['snapshot_key']+'.json')).read_text())
  raw=(ROOT/meta['local_path']).read_bytes()
  assert hashlib.sha256(raw).hexdigest()==meta['sha256'],e['snapshot_key']
  html=raw.decode('utf-8',errors='replace')
  text=db.readable_html(html)
  tree=db.tree_module().Tree(html).root
  if e['field']=='title':text=next(n.text() for n in tree.nodes() if n.tag=='title')
  assert all(q in text for q in e['quotes']),e
  if e.get('linked_url'):
   assert any(db.key(db.tree_module().urljoin(meta['final_url'],n.attrs['href']))==db.key(e['linked_url']) for n in tree.nodes() if n.tag=='a' and n.attrs.get('href')),e
 print('PASS: 54 professors assigned exactly once to 44 official lab units; snapshot hashes, source quotes, profile links verified')

if __name__=='__main__':verify()
