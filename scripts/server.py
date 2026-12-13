#!/usr/bin/env python3
"""Local catalog API and on-demand detail assessment; keys stay on the server."""
import argparse
import importlib.util
import json
import os
import re
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py')
db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
cache={'time':0,'payload':None}
detail_spec=importlib.util.spec_from_file_location('detail_recommendations',ROOT/'scripts/detail-recommendations.py')
detail_api=importlib.util.module_from_spec(detail_spec);detail_spec.loader.exec_module(detail_api)
access_spec=importlib.util.spec_from_file_location('server_access',ROOT/'scripts/server-access.py')
access=importlib.util.module_from_spec(access_spec);access_spec.loader.exec_module(access)

def load_catalog():
 if cache['payload'] is not None and time.monotonic()-cache['time']<5:return cache['payload']
 raw=db.psql('''SELECT coalesce(json_agg(row_to_json(r)), '[]'::json) FROM (
 SELECT l.*,
   (SELECT json_agg(json_build_object('id',p.professor_id,'name',p.name,'photo',p.photo_url,'research',p.research_text,'group_url',lp.group_url,'sources',p.source_urls) ORDER BY p.professor_id) FROM lab_professors lp JOIN professors p USING(professor_id) WHERE lp.lab_id=l.lab_id) AS faculty,
   (SELECT json_agg(json_build_object('label',t.label,'source_url',lt.source_url,'quote',lt.quote) ORDER BY t.topic_id) FROM lab_topics lt JOIN topic_definitions t USING(topic_id) WHERE lt.lab_id=l.lab_id) AS topics,
   (SELECT json_agg(row_to_json(q)) FROM (SELECT course,accepts_course,evidence_kinds,conditions,required_docs,source_url,quote,checked_at FROM lab_recruitment r WHERE r.lab_id=l.lab_id ORDER BY course) q) AS recruitment,
   (SELECT json_agg(row_to_json(q)) FROM (SELECT e.venue_label AS name,count(*)::int AS count FROM papers p JOIN paper_venue_evidence e USING(paper_id) WHERE NOT p.is_retracted AND e.venue_type='PUBLISHED' AND e.venue_label IS NOT NULL AND EXISTS(SELECT 1 FROM professor_papers pp JOIN lab_professors lp USING(professor_id) WHERE pp.paper_id=p.paper_id AND lp.lab_id=l.lab_id) GROUP BY e.venue_label ORDER BY count(*) DESC,e.venue_label) q) AS venue_counts,
   (SELECT count(*) FROM papers p WHERE NOT p.is_retracted AND EXISTS(SELECT 1 FROM professor_papers pp JOIN lab_professors lp USING(professor_id) WHERE pp.paper_id=p.paper_id AND lp.lab_id=l.lab_id)) AS stored_paper_count,
   (SELECT json_agg(row_to_json(q)) FROM (SELECT p.paper_id,p.title,p.abstract,p.venue,p.pub_year,p.paper_url FROM papers p WHERE NOT p.is_retracted AND p.pub_year BETWEEN l.paper_window_start AND l.paper_window_end AND EXISTS(SELECT 1 FROM professor_papers pp JOIN lab_professors lp USING(professor_id) WHERE pp.paper_id=p.paper_id AND lp.lab_id=l.lab_id) ORDER BY p.pub_year DESC,p.publication_date DESC NULLS LAST,p.title LIMIT 6) q) AS papers,
   (SELECT json_agg(row_to_json(q)) FROM (SELECT p.pub_year AS year,count(*)::int AS count FROM papers p WHERE p.collection_source='OPENALEX' AND NOT p.is_retracted AND p.pub_year BETWEEN l.paper_window_start AND l.paper_window_end AND EXISTS(SELECT 1 FROM professor_papers pp JOIN lab_professors lp USING(professor_id) WHERE pp.paper_id=p.paper_id AND lp.lab_id=l.lab_id) GROUP BY p.pub_year ORDER BY p.pub_year) q) AS yearly,
   (SELECT json_agg(json_build_object('status',q.status,'count',q.n)) FROM (SELECT status,count(*)::int n FROM lab_members m WHERE m.lab_id=l.lab_id AND status<>'ALUMNI' GROUP BY status) q) AS member_groups,
   (SELECT json_agg(json_build_object('track',q.career_track,'count',q.n)) FROM (SELECT career_track,count(*)::int n FROM lab_members m WHERE m.lab_id=l.lab_id AND status='ALUMNI' AND career_track IS NOT NULL GROUP BY career_track) q) AS alumni,
   (SELECT json_agg(row_to_json(q)) FROM (SELECT name,course,source_url FROM lab_members m WHERE m.lab_id=l.lab_id AND member_type='CURRENT' ORDER BY name) q) AS current_members,
   (SELECT json_agg(row_to_json(q)) FROM (SELECT name,grad_year,current_affiliation,career_track,source_url FROM lab_members m WHERE m.lab_id=l.lab_id AND member_type='ALUMNI' ORDER BY grad_year DESC NULLS LAST,name) q) AS career_references,
   (SELECT json_agg(row_to_json(q)) FROM (SELECT DISTINCT ON(e.field_path,e.quote,s.source_url) e.evidence_id,e.field_path,e.quote,s.source_url,(s.fetched_at AT TIME ZONE 'Asia/Seoul')::date AS checked_at FROM lab_fact_evidence e JOIN source_snapshots s USING(snapshot_id) WHERE e.lab_id=l.lab_id AND e.field_path NOT LIKE '/current_members/%%' AND e.field_path NOT LIKE '/alumni/%%' ORDER BY e.field_path,e.quote,s.source_url) q) AS fact_evidence,
   (SELECT json_agg(row_to_json(q)) FROM (SELECT d.doc_id,d.content,s.source_url,s.fetched_at::date AS checked_at FROM documents d JOIN source_snapshots s USING(snapshot_id) WHERE d.lab_id=l.lab_id ORDER BY d.chunk_index,d.doc_id LIMIT 3) q) AS documents
 FROM labs l WHERE l.identity_status='IDENTIFIED' ORDER BY l.lab_id) r;''',tuples=True)
 rows=json.loads(raw);labs=[]
 course_map={'INTERN':'학부 인턴','MS':'석사','MS_PHD':'석박통합','PHD':'박사'}
 for i,r in enumerate(rows):
  faculty=r['faculty'] or [];presentation=r['presentation'] or {};proofs=r['topics'] or []
  name=r['lab_name'];short=presentation.get('short')
  if not short:
   acronyms=re.findall(r'\(([^()]*)\)',name)
   short=next((a for a in acronyms if len(a)<=15),None) or re.sub(r'\s+(?:Laboratory|Lab)\.?$','',name,flags=re.I).strip()
  if len(short)>28:short=''.join(w[0] for w in name.split() if w[0].isascii()) or name
  members=' · '.join(p['name'] for p in faculty)
  research=list(dict.fromkeys(p['research'] for p in faculty if p['research']))
  checked_at=str(r['updated_at'])[:10]
  source_documents=[];seen_proofs=set()
  source_titles={'research_summary':'연구 소개','topics':'연구 분야','research_keywords':'세부 연구','recruitment':'과정 지원','research_style':'연구 성격','industry_partners':'산학 협력'}
  scope_names={'recruitment':'RECRUITMENT','research_style':'ENVIRONMENT','industry_partners':'ENVIRONMENT'}
  for fact in r['fact_evidence'] or []:
   key=(fact['source_url'],fact['quote'])
   if key in seen_proofs:continue
   seen_proofs.add(key);field=fact['field_path'].split('/')[1]
   source_documents.append({'doc_id':fact['evidence_id'],'lab_id':i,'title':source_titles.get(field,'공개 자료'),'content':fact['quote'],'quote':fact['quote'],'scope':scope_names.get(field,'RESEARCH'),'source_url':fact['source_url'],'checked_at':fact['checked_at']})
  if not source_documents:
   source_documents=[{'doc_id':f"topic-{r['lab_id']}-{j}",'lab_id':i,'title':p['label'],'content':p['quote'],'quote':p['quote'],'scope':'RESEARCH','source_url':p['source_url'],'checked_at':checked_at} for j,p in enumerate(proofs)]
  if not source_documents:source_documents=[{'doc_id':r['lab_id']+'-profile','lab_id':i,'title':'공식 연구 분야','content':' · '.join(research),'quote':' · '.join(research),'source_url':r['source_url'],'checked_at':'2026-12-12'}]
  courses={course_map[x['course']]:x['accepts_course'] for x in (r['recruitment'] or [])}
  support_by_course={course:courses.get(course) for course in course_map.values()}
  recruitment=[{'course':course_map[x['course']],'status':x['accepts_course'],'evidenceKinds':x['evidence_kinds'] or [],'requirement':x['conditions'],'requiredDocs':x['required_docs'] or [],'sourceUrl':x['source_url'],'quote':x['quote'],'period':None} for x in r['recruitment'] or []]
  docs=list(dict.fromkeys(doc for item in recruitment for doc in item['requiredDocs']))
  summary=r['research_summary'] or presentation.get('description') or ' · '.join(research)
  keyword_list=r['research_keywords'] or []
  papers=[{'id':p['paper_id'],'title':p['title'],'abstract':p['abstract'],'venue':p['venue'],'year':p['pub_year'],'url':p['paper_url']} for p in (r['papers'] or [])]
  count_complete=r['paper_count_status']=='COMPLETE' and r['paper_window_start']==2025 and r['paper_window_end']==2026
  yearly_counts={row['year']:row['count'] for row in r['yearly'] or []}
  yearly=[{'year':year,'count':yearly_counts.get(year,0)} for year in range(2025,2027)] if count_complete else []
  group_labels={'PHD':'박사','MS_PHD':'석박통합','MS':'석사','INTERN':'인턴','CURRENT':'과정 미확인'}
  member_groups=[{'label':group_labels[g['status']],'count':g['count']} for g in r['member_groups'] or []]
  alumni_counts={g['track']:g['count'] for g in r['alumni'] or []}
  alumni=[{'label':label,'count':sum(alumni_counts.get(t,0) for t in tracks)} for label,tracks in [('기업·AI 연구소',['BIG_TECH']),('스타트업·창업',['STARTUP']),('학계·해외 연구',['ACADEMIA'])]] if alumni_counts else None
  if alumni_counts.get('OTHER'):alumni.append({'label':'기타','count':alumni_counts['OTHER']})
  style_map={'INDUSTRY_APPLIED':'산학·응용 중심','THEORY_ACADEMIC':'원천·이론 중심'}
  styles=[style_map[s] for s in r['research_style'] or [] if s in style_map]
  labs.append({'id':i,'dbId':r['lab_id'],'dataset':'public','slug':presentation.get('slug') or r['lab_id'],
   'short':short,'name':name,'pi':members,'professors':faculty,'dept':'POSTECH',
   'tags':[p['label'] for p in proofs],'summary':summary,'description':summary,
   'keywords':' '.join(keyword_list),'researchKeywords':keyword_list,'industryPartners':r['industry_partners'] or [],
   'labUrl':r['lab_url'],'checkedAt':checked_at,'directoryUrl':r['source_url'],
   'professorPhotoUrl':presentation.get('professorPhotoUrl') or next((p['photo'] for p in faculty if p['photo']),None),
   'professorPhotoSourceUrl':r['source_url'],'professorPhotoAlt':members+' 교수 사진',
   'photoUrl':presentation.get('photoUrl'),'photoSourceUrl':presentation.get('photoSourceUrl'),'photoAlt':name+' 연구실 사진',
   'sourceDocuments':source_documents,'rawDocuments':r['documents'] or [],'color':['blue','mint','violet','orange'][i%4],
   'courseSupportByCourse':support_by_course,'intern':courses.get('학부 인턴'),'recruiting':None,'recruitingByCourse':{c:courses.get(c) for c in ['석사','석박통합','박사']},
   'recruitment':sorted(recruitment,key=lambda x:list(course_map.values()).index(x['course'])),
   'recruitmentUrl':next((x['sourceUrl'] for x in recruitment if x['sourceUrl']),None),'docs':docs,'contactUrl':r['lab_url'],
   'members':r['member_count'],'memberGroups':member_groups,'currentMembers':[{'name':m['name'],'course':course_map.get(m['course']),'sourceUrl':m['source_url']} for m in r['current_members'] or []],
   'memberCountBasis':r['member_count_note'],
   'scale':{'SMALL':'소형','MEDIUM':'중형','LARGE':'대형'}.get(r['lab_scale']),
   'style':' · '.join(styles) if styles else None,'styles':styles,'alumni':alumni,
   'careerReferences':[{'name':m['name'],'year':m['grad_year'],'affiliation':m['current_affiliation'],'track':m['career_track'],'sourceUrl':m['source_url']} for m in r['career_references'] or []],
   'careerKnownCount':sum(alumni_counts.values()),'careerPublicCount':len(r['career_references'] or []),
   'papers':r['recent_paper_count'] if count_complete else None,'paperCollectionStatus':'COMPLETE' if count_complete else 'INCOMPLETE',
   'paperCountBasis':r['paper_count_note'] or '최근 2년 전체 논문 수 미집계 · 활동 점수 제외',
   'publicationUrl':presentation.get('publicationUrl') or r['paper_count_source_url'],'yearly':yearly,
   'paperTotal':r['stored_paper_count'],
   'venueCounts':r['venue_counts'] or [],'venues':[v['name'] for v in r['venue_counts'] or []],'paperExamples':papers,
   'paper':papers[0]['title'] if papers else '','venue':papers[0]['venue'] if papers else ''})
 payload={'labs':labs,'source':'postgresql','labCount':len(labs),'checkedAt':'2026-12-12'}
 cache.update(time=time.monotonic(),payload=payload)
 return payload

def load_papers(lab_id,offset):
 # Read stored records only; EXISTS prevents duplicate papers in shared labs.
 condition="NOT p.is_retracted AND EXISTS(SELECT 1 FROM professor_papers pp JOIN lab_professors lp USING(professor_id) WHERE pp.paper_id=p.paper_id AND lp.lab_id="+db.lit(lab_id)+")"
 return json.loads(db.psql("SELECT json_build_object('total',(SELECT count(*) FROM papers p WHERE "+condition+"),'items',(SELECT coalesce(json_agg(row_to_json(q)), '[]'::json) FROM (SELECT p.paper_id AS id,p.title,p.abstract,p.venue,p.pub_year AS year,p.paper_url AS url FROM papers p WHERE "+condition+" ORDER BY p.pub_year DESC,p.publication_date DESC NULLS LAST,p.title,p.paper_id LIMIT 12 OFFSET "+str(offset)+") q))",tuples=True))

def load_collection_info():
 return json.loads(db.psql("""SELECT jsonb_build_object(
  'labs',(SELECT count(*) FROM labs),
  'professors',(SELECT count(*) FROM professors),
  'webPages',(SELECT count(DISTINCT snapshot_id) FROM lab_webpages WHERE status='SAVED'),
  'chunks',(SELECT count(DISTINCT chunk_id) FROM lab_web_chunk_corpus WHERE chunk_version='web-char800-overlap100-token512-v1'),
  'embeddings',(SELECT count(DISTINCT c.content_sha256) FROM lab_web_chunk_corpus c JOIN web_chunk_embeddings e USING(content_sha256) WHERE c.chunk_version='web-char800-overlap100-token512-v1' AND e.model='text-embedding-3-small'),
  'papers',(SELECT count(*) FROM papers),
  'abstracts',(SELECT count(*) FROM papers WHERE nullif(trim(abstract),'') IS NOT NULL),
  'profiles',(SELECT count(DISTINCT lab_id) FROM lab_profile_extractions),
  'sourceEvidence',(SELECT count(*) FROM lab_fact_evidence),
  'collectedAt',(SELECT max(s.fetched_at AT TIME ZONE 'Asia/Seoul')::date FROM source_snapshots s JOIN lab_webpages w USING(snapshot_id) WHERE w.status='SAVED'),
  'example',(SELECT jsonb_build_object('lab',l.lab_name,'course',r.course,'acceptsCourse',r.accepts_course,'conditions',r.conditions,'quote',r.quote,'sourceUrl',r.source_url) FROM labs l JOIN lab_recruitment r USING(lab_id) WHERE l.lab_id='lab-gsai-172' AND r.course='INTERN')
 )""",tuples=True))

class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT/'dist'),**kwargs)
 def authenticate(self):
  if access.authorized(self.headers.get('Authorization')):return True
  self.send_response(401);self.send_header('WWW-Authenticate','Basic realm="Labfit team"');self.send_header('Content-Length','0');self.end_headers();return False
 def do_HEAD(self):
  if not self.authenticate():return
  return super().do_HEAD()
 def do_GET(self):
  if urlsplit(self.path).path=='/healthz':return self.reply(200,{'status':'ok'})
  if not self.authenticate():return
  path=urlsplit(self.path).path
  if path.startswith('/api/'):
   try:
    if path=='/api/health':
     db.psql('SELECT 1;',tuples=True);value={'status':'ok','database':'postgresql'}
    elif path=='/api/collection':value=load_collection_info()
    elif path.startswith('/api/recommendations/'):
     value=detail_api.get(path.rsplit('/',1)[-1])
     if value is None:return self.reply(404,{'error':'분석 요청 없음 · 다시 분석'})
    elif path=='/api/labs':value=load_catalog()
    elif path.startswith('/api/labs/') and path.endswith('/papers'):
     slug=path[len('/api/labs/'):-len('/papers')]
     lab=next((r for r in load_catalog()['labs'] if r['slug']==slug or r['dbId']==slug),None)
     if lab is None:return self.reply(404,{'error':'연구실 없음'})
     try:
      offset=int(parse_qs(urlsplit(self.path).query).get('offset',['0'])[0])
      if not 0<=offset<=100000:raise ValueError()
     except ValueError:return self.reply(400,{'error':'조회 범위 확인 필요'})
     value=load_papers(lab['dbId'],offset)
    elif path.startswith('/api/labs/'):
     slug=path[len('/api/labs/'):]
     value=next((r for r in load_catalog()['labs'] if r['slug']==slug or r['dbId']==slug),None)
     if value is None:return self.reply(404,{'error':'연구실 없음'})
    else:return self.reply(404,{'error':'경로 없음'})
    return self.reply(200,value)
   except Exception:
    import traceback;traceback.print_exc()
    return self.reply(503,{'error':'DB 연결 확인 필요','hint':'python3 scripts/db.py start'})
  return super().do_GET()
 def do_POST(self):
  if not self.authenticate():return
  if urlsplit(self.path).path!='/api/recommendations':return self.reply(404,{'error':'경로 없음'})
  if self.headers.get('Content-Type','').split(';')[0].strip()!='application/json':return self.reply(415,{'error':'JSON 요청 필요'})
  origin=self.headers.get('Origin')
  if not access.allowed_origin(origin,self.headers.get('Host')):return self.reply(403,{'error':'요청 출처 확인'})
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=65536:return self.reply(413,{'error':'요청 크기 확인 필요'})
   body=json.loads(self.rfile.read(size))
   if not isinstance(body,dict):raise ValueError('추천 조건 형식 확인 필요')
   value=detail_api.start(body.get('profile'),load_catalog())
   return self.reply(200 if value['status']=='completed' else 202,value)
  except (ValueError,UnicodeDecodeError) as error:return self.reply(400,{'error':str(error)})
  except Exception:return self.reply(503,{'error':'상세 분석 준비 실패 · DB 연결 확인'})
 def reply(self,status,value):
  data=json.dumps(value,ensure_ascii=False).encode()
  self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8')
  self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=int(os.environ.get('PORT','8000')));parser.add_argument('--host',default=os.environ.get('HOST','127.0.0.1'));args=parser.parse_args()
 print(f'Labfit: http://127.0.0.1:{args.port}',flush=True)
 ThreadingHTTPServer((args.host,args.port),Handler).serve_forever()
