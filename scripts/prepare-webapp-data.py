#!/usr/bin/env python3
"""Prepare evidence-backed starter data for the live DB UI, without model calls.
Unclassified labs remain browsable; missing facts never become zero/false.
"""
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py')
db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
rows=db.read('research-group-directory.json')
resolution=db.read('roster-resolutions.json')
lab_by_prof={pid:l['lab_id'] for l in resolution['labs'] for pid in l['professor_ids']}
# Conservative curation of the official faculty research descriptions.
# Keys are existing source professor IDs; values are the service's 1-based topic IDs.
assignments={
 'gsai-2':[1,12], 'gsai-153':[1,12], 'gsai-117':[1,7,12], 'gsai-201':[2,3],
 'gsai-182':[1,7], 'gsai-208':[1,12], 'gsai-26':[1], 'gsai-207':[7],
 'gsai-109':[5], 'gsai-1':[5], 'gsai-186':[5], 'gsai-27':[9],
 'gsai-45':[12], 'gsai-158':[10,12], 'gsai-22':[8,12], 'gsai-133':[12],
 'gsai-215':[12], 'gsai-216':[7], 'gsai-175':[1,6], 'gsai-24':[1], 'gsai-25':[1,12],
 'gsai-202':[3,9,12], 'gsai-23':[9,12], 'gsai-116':[9,12], 'gsai-143':[12],
 'gsai-205':[12], 'gsai-135':[12], 'gsai-187':[12], 'gsai-50':[5],
 'gsai-155':[5], 'gsai-169':[6], 'gsai-99':[8], 'gsai-167':[5],
 'gsai-56':[1,7], 'gsai-58':[7,9], 'gsai-61':[7], 'gsai-172':[12], 'gsai-108':[1],
}
sql=['BEGIN;']
tags={}
for row in rows:
 lab_id=lab_by_prof[row['group_id']]
 for topic in assignments.get(row['group_id'],[]):
  # Directly extracted official research description; no generated quote.
  tags.setdefault((lab_id,topic),{'source_url':row['source_urls'][0],'quote':row['research_text']})
for (lab_id,topic),evidence in tags.items():
 sql.append(f"INSERT INTO lab_topics(lab_id,topic_id,source_url,quote) VALUES ({db.lit(lab_id)},{topic},{db.lit(evidence['source_url'])},{db.lit(evidence['quote'])}) ON CONFLICT(lab_id,topic_id) DO UPDATE SET source_url=EXCLUDED.source_url,quote=EXCLUDED.quote;")
pilot=json.loads((ROOT/'src/collected/postech-pilot.json').read_text())
extra_topics={
 'ECo':(lab_by_prof['gsai-109'],[2,5],'eco-research'),
 'MLV':(lab_by_prof['gsai-153'],[2],'mlv-research'),
 'CV':(lab_by_prof['gsai-2'],[6],'cv-robot'),
 'ML':(lab_by_prof['gsai-45'],[9],'dw-research'),
}
for p in pilot['labs']:
 if p['short'] not in extra_topics:continue
 lab_id,topic_ids,doc_id=extra_topics[p['short']]
 proof=next(d for d in p['sourceDocuments'] if d['doc_id']==doc_id)
 for topic in topic_ids:
  sql.append(f"INSERT INTO lab_topics(lab_id,topic_id,source_url,quote) VALUES ({db.lit(lab_id)},{topic},{db.lit(proof['source_url'])},{db.lit(proof['quote'])}) ON CONFLICT(lab_id,topic_id) DO NOTHING;")
targets={'LIL':lab_by_prof['gsai-201'],'MLV':lab_by_prof['gsai-153'],'CV':lab_by_prof['gsai-2']}
for p in pilot['labs']:
 if p['short'] not in targets:continue
 lab_id=targets[p['short']]
 # These are the pre-existing manually checked public snapshots, not fictional data.
 presentation={k:p.get(k) for k in ['short','slug','description','summary','keywords','photoUrl','photoSourceUrl','professorPhotoUrl','professorPhotoSourceUrl','publicationUrl','recruitmentUrl','docs','paperCountBasis','yearly']}
 presentation['sourceDocuments']=p['sourceDocuments']
 sql.append(f"UPDATE labs SET presentation={db.lit(presentation)},research_summary={db.lit(p['description'])} WHERE lab_id={db.lit(lab_id)};")
 # Only these two snapshots counted the full lab's 2025–2026 publication list.
 if p['short'] in {'LIL','MLV'}:
  sql.append(f"UPDATE labs SET recent_paper_count={p['papers']},paper_count_status='COMPLETE',paper_window_start=2025,paper_window_end=2026,paper_count_source_url={db.lit(p['publicationUrl'])},paper_count_note={db.lit(p['paperCountBasis'])} WHERE lab_id={db.lit(lab_id)};")
 # Do not generalize a professor subgroup's recruitment to an entire merged lab.
 for course,status in [('INTERN',p['intern']),('MS',p.get('recruitingByCourse',{}).get('석사')),('MS_PHD',p.get('recruitingByCourse',{}).get('석박통합')),('PHD',p.get('recruitingByCourse',{}).get('박사'))]:
  if status is not True:continue
  proof=next((d for d in p['sourceDocuments'] if d['scope']=='RECRUITMENT'),None)
  if not proof:continue
  sql.append(f"INSERT INTO lab_recruitment(lab_id,course,is_recruiting,source_url,quote,checked_at) VALUES ({db.lit(lab_id)},{db.lit(course)},TRUE,{db.lit(proof['source_url'])},{db.lit(proof['quote'])},'2026-12-12T00:00:00+09:00') ON CONFLICT(lab_id,course) DO UPDATE SET is_recruiting=EXCLUDED.is_recruiting,source_url=EXCLUDED.source_url,quote=EXCLUDED.quote,checked_at=EXCLUDED.checked_at;")
 for paper in p['paperExamples']:
  record={'paper_id':paper['id'],'title':paper['title'],'abstract':None,'venue':paper['venue'],'pub_year':paper['year'],'paper_url':paper['url'],'source_url':p['publicationUrl']}
  sql.append(db.upsert('papers','paper_id',record))
  sql.append(f"INSERT INTO lab_papers VALUES ({db.lit(lab_id)},{db.lit(paper['id'])}) ON CONFLICT DO NOTHING;")
 sql.append(f"UPDATE labs SET paper_collection_status='PARTIAL' WHERE lab_id={db.lit(lab_id)};")
sql.append('COMMIT;')
db.psql('\n'.join(sql))
print(db.psql("SELECT count(*) AS topic_links,count(DISTINCT lab_id) AS classified_labs FROM lab_topics; SELECT count(*) AS recruitment_facts FROM lab_recruitment; SELECT count(*) AS representative_papers FROM papers;"))
