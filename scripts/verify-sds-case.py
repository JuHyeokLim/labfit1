#!/usr/bin/env python3
"""Verify SDS against the saved official member page; --apply fills explicit course headings."""
import argparse,hashlib,importlib.util,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'.local/crawler-deps'))
from bs4 import BeautifulSoup
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py');db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
LAB='lab-gsai-172';URL='https://sds.postech.ac.kr/student.html'
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
 source=json.loads(db.psql('SELECT row_to_json(q) FROM (SELECT s.* FROM source_snapshots s JOIN lab_webpages w USING(snapshot_id) WHERE w.lab_id='+db.lit(LAB)+' AND s.source_url='+db.lit(URL)+' ORDER BY s.fetched_at DESC LIMIT 1)q',tuples=True))
 content=BeautifulSoup((ROOT/source['local_path']).read_text(),'lxml').select_one('#layout-content')
 current=False;course=None;members=[]
 for element in content.find_all(['h2','h3','table'],recursive=False):
  text=element.get_text(' ',strip=True)
  if element.name=='h2':
   if text=='Alumni':break
   current=text=='Current Members'
  elif current and element.name=='h3':course={'Ph.D. Students':'PHD','M.S. Students':'MS'}.get(text)
  elif current and element.name=='table':
   name=element.select_one('b')
   if name:
    assert course,'Unknown degree heading'
    name=name.get_text(' ',strip=True)
    heading={'PHD':'Ph.D. Students','MS':'M.S. Students'}[course]
    begin=source['cleaned_content'].index(heading);end=source['cleaned_content'].index(name,begin)+len(name)
    members.append({'name':name,'course':course,'evidence':[{'doc_id':source['snapshot_id'],'quote':source['cleaned_content'][begin:end]}]})
 stored=json.loads(db.psql("SELECT json_agg(m) FROM lab_members m WHERE lab_id="+db.lit(LAB)+" AND member_type='CURRENT'",tuples=True))
 assert len(members)==9 and len({m['name'] for m in members})==9
 assert {m['name'] for m in stored}=={m['name'] for m in members},'Member names differ; review before updating'
 assert sum(m['course']=='PHD' for m in members)==4 and sum(m['course']=='MS' for m in members)==5
 changes=[m['name'] for m in members if next(s['course'] for s in stored if s['name']==m['name'])!=m['course']]
 if args.apply and changes:
  run_id='sds-dom-'+hashlib.sha256(source['sha256'].encode()).hexdigest()[:24]
  accepted={'current_members':members,'method':'Official Current Members section and explicit Ph.D./M.S. headings'}
  sql=['BEGIN;',db.upsert('lab_profile_extractions','run_id',{'run_id':run_id,'lab_id':LAB,'model':'deterministic-dom','policy_version':'sds-current-members-v1','raw_result':accepted,'accepted_result':accepted,'validation':{'names_match':True,'current_only':True,'phd':4,'ms':5},'source_documents':[{'doc_id':source['snapshot_id'],'source_url':URL,'content':source['cleaned_content']}],'usage':{},'cost':{'total_usd':0}})]
  for member in members:
   sql.append('UPDATE lab_members SET status='+db.lit(member['course'])+',course='+db.lit(member['course'])+',extraction_run_id='+db.lit(run_id)+' WHERE lab_id='+db.lit(LAB)+" AND member_type='CURRENT' AND name="+db.lit(member['name'])+';')
   sql.append(db.upsert('lab_fact_evidence','evidence_id',{'evidence_id':run_id+'-'+hashlib.sha256(member['name'].encode()).hexdigest()[:16],'run_id':run_id,'lab_id':LAB,'field_path':'/current_members/'+member['name']+'/course','snapshot_id':source['snapshot_id'],'quote':member['evidence'][0]['quote']}))
  sql+=['COMMIT;'];db.psql('\n'.join(sql))
 print(json.dumps({'lab_id':LAB,'official_url':URL,'current':9,'phd':4,'ms':5,'names_match':True,'course_fields_corrected':len(changes) if args.apply else 0,'course_fields_needing_review':0 if args.apply else len(changes)},ensure_ascii=False))
if __name__=='__main__':main()
