#!/usr/bin/env python3
"""Resolve POSTECH faculty identities, collect works, then import to PostgreSQL.
No LLM or paid credentials. Runtime response caches live only under .local/.
"""
import argparse
import concurrent.futures as futures
import csv
import hashlib
import importlib.util
import json
import math
import os
import re
import threading
import time
import subprocess
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py')
db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
DATA=ROOT/'data/collection'
CACHE=ROOT/'.local/openalex'
CACHE.mkdir(exist_ok=True)
INST='https://openalex.org/I123900574'
FROM,TO='2024-01-01','2026-12-12'
NAMES={
 '곽수하':'Suha Kwak','김광인':'Kwang In Kim','김원화':'Won Hwa Kim','김형훈':'Hyounghun Kim',
 '류일우':'Ilwoo Lyu','손진희':'Jeany Son','조성현':'Sunghyun Cho','조은경':'Eunkyung Jo',
 '박은혁':'Eunhyeok Park','서영주':'Young-Joo Suh','전명재':'Myeongjae Jeon','한욱신':'Wook-Shin Han',
 '김동우':'Dongwoo Kim','박상돈':'Sangdon Park','안희갑':'Hee-Kap Ahn','옥정슬':'Jungseul Ok',
 '이남훈':'Namhoon Lee','전광성':'Kwang-Sung Jun','박상현':'Sanghyun Park','백승환':'Seung-Hwan Baek',
 '이승용':'Seungyong Lee','조민수':'Minsu Cho','고성안':'Sungahn Ko','유환조':'Hwanjo Yu',
 '정재훈':'Jae-Hun Jung','김용준':'Yongjune Kim','오은진':'Eunjin Oh','이원열':'Wonyeol Lee',
 '이재호':'Jaeho Lee','최민석':'Minseok Choi','황형주':'Hyung Ju Hwang','강석형':'Seokhyeong Kang',
 '김광선':'Gwangsun Kim','박지성':'Jisung Park','배경민':'Kyungmin Bae','이성진':'Sungjin Lee',
 '정윤영':'Yunyoung Chung','최승문':'Seungmoon Choi','한수희':'Soohee Han','황인석':'Inseok Hwang',
 '고영명':'Young Myoung Ko','이동화':'Donghwa Lee','김기현':'Ki Hean Kim','김종민':'Jongmin Kim',
 '김상욱':'Sanguk Kim','김철홍':'Chulhong Kim','이정욱':'Jeong Wook Lee','채민우':'Minwoo Chae',
 '김병인':'Byung In Kim','김상우':'Sang-Woo Kim','노준석':'Junsuk Rho','박부견':'Poo Gyeon Park',
 '홍원빈':'Wonbin Hong','박성우':'Sungwoo Park',
}
lock=threading.Lock();last_request=0.0
local=threading.local()

def norm(s):return re.sub(r'[^a-z0-9가-힣]','',unicodedata.normalize('NFKD',s or '').lower())
def clean_name(s):return re.sub(r'\s+\d{4}$','',s).strip()
def evidence_text(html):
 text=db.readable_html(html)
 # Google Sites custom embeds hold the visible bibliography in data-code.
 # Parse this HTML as text; never execute embedded scripts.
 tree=db.tree_module().Tree(html).root
 embeds=[db.readable_html(n.attrs['data-code']) for n in tree.nodes() if n.attrs.get('data-code')]
 return '\n'.join([text]+embeds)
def aliases(name):
 parts=name.replace('-',' ').split()
 result={name,' '.join(parts)}
 if len(parts)>2:result.update({''.join(parts[:-1])+' '+parts[-1],'-'.join(parts[:-1])+' '+parts[-1]})
 return result

def api(endpoint,params):
 global last_request
 key=hashlib.sha256(json.dumps([endpoint,params],sort_keys=True).encode()).hexdigest()
 target=CACHE/(key+'.json')
 if target.exists():return json.loads(target.read_text())
 if not hasattr(local,'session'):local.session=requests.Session()
 options=dict(params)
 token=os.getenv('OPENALEX_API_KEY')
 headers={'User-Agent':'Labfit-course-research/1.0'}
 if token:headers['Authorization']='Bearer '+token
 for attempt in range(4):
  with lock:
   delay=.14-(time.monotonic()-last_request)
   if delay>0:time.sleep(delay)
   last_request=time.monotonic()
  r=local.session.get('https://api.openalex.org/'+endpoint,params=options,headers=headers,timeout=45)
  if r.status_code==429:
   body=r.json()
   if 'budget' in json.dumps(body).lower() or 'credit' in json.dumps(body).lower():raise RuntimeError('OpenAlex anonymous daily budget exhausted')
   time.sleep(min(2**attempt,8));continue
  if r.status_code>=500:time.sleep(1+attempt);continue
  if r.status_code!=200:raise RuntimeError(f'OpenAlex {endpoint}: HTTP {r.status_code}: '+r.text[:200])
  value=r.json();tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False));tmp.replace(target)
  return value
 raise RuntimeError('OpenAlex request retries exhausted')

def pages(endpoint,params):
 first=api(endpoint,{**params,'per_page':100,'page':1})
 count=first['meta']['count']
 if count>10000:raise RuntimeError('Query too broad; split author batches')
 results=list(first['results'])
 rest=range(2,math.ceil(count/100)+1)
 with futures.ThreadPoolExecutor(max_workers=4) as pool:
  for page in pool.map(lambda n:api(endpoint,{**params,'per_page':100,'page':n}),rest):results.extend(page['results'])
 if len(results)!=count:raise RuntimeError(f'Pagination mismatch {len(results)} != {count}')
 return results

def sources():
 rows=db.read('research-group-directory.json')
 metadata={r['name']:r for r in csv.DictReader((DATA/'raw/csrankings.csv').open())}
 checks=[r for r in db.read('homepage-checks.json') if r['status']=='FETCHED']
 review=json.loads((DATA/'roster-review/manifest.json').read_text())
 text_cache={}
 def body(path):
  if path not in text_cache:text_cache[path]=evidence_text((ROOT/path).read_text(errors='replace'))
  return text_cache[path]
 for row in rows:
  name=NAMES[row['pi_name']]
  row['names']=set(aliases(name))
  row['reference_orcids']=set()
  personal=set()
  card=next((c for c in db.read('cse-crosscheck.json') if c['name']==row['pi_name']),None)
  if card and card['links'].get('교수 소개 홈페이지'):personal.add(db.key(card['links']['교수 소개 홈페이지']))
  for en in row['csrankings_names']:
   row['names'].update(aliases(clean_name(en)))
   m=metadata.get(en,{})
   orcid=m.get('orcid','')
   if orcid and orcid!='0000-0000-0000-0000':row['reference_orcids'].add(orcid)
   if m.get('homepage'):personal.add(db.key(m['homepage']))
  for en,m in metadata.items():
   if m.get('affiliation')=='POSTECH' and norm(clean_name(en)) in {norm(n) for n in row['names']}:
    if m.get('orcid') and m['orcid']!='0000-0000-0000-0000':row['reference_orcids'].add(m['orcid'])
    if m.get('homepage'):personal.add(db.key(m['homepage']))
  row['personal_urls']=list(personal)
  extras={'박상현':['Sang Hyun Park','Sang-Hyun Park'],'정윤영':['Yoonyoung Chung','Yoon-Young Chung','Yoon Young Chung'],'김상욱':['Sang Uk Kim','Sang-Uk Kim']}
  row['names'].update(extras.get(row['pi_name'],[]))
  for e in row['identity_evidence']:
   if e.get('reference_url'):personal.add(db.key(e['reference_url']))
  urls=personal|{db.key(row['homepage_url'])}
  row['source_bodies']=[];row['official_orcids']=set()
  for c in checks:
   if db.key(c['requested_url']) not in urls:continue
   txt=body(c['snapshot']);row['source_bodies'].append({'url':c['requested_url'],'normal':norm(txt)})
   if db.key(c['requested_url']) in personal:
    raw=(ROOT/c['snapshot']).read_text(errors='replace')
    found=set(re.findall(r'orcid\.org/(\d{4}-\d{4}-\d{4}-\d{3}[\dX])',raw,re.I))
    if len(found)==1:row['official_orcids'].update(found)
  for c in review:
   if c['status']=='FETCHED' and db.key(c['url']) in urls:
    txt=body(c['local_path']);row['source_bodies'].append({'url':c['url'],'normal':norm(txt)})
 return rows

def enrich_sources(rows):
 checks=[r for r in db.read('homepage-checks.json') if r['status']=='FETCHED']
 metadata={c['name']:c for c in db.read('cse-crosscheck.json')}
 tasks=[]
 for row in rows:
  urls=[]
  card=metadata.get(row['pi_name'])
  if card and card['links'].get('교수 소개 홈페이지'):urls.append(card['links']['교수 소개 홈페이지'])
  for check in checks:
   if db.key(check['requested_url'])!=db.key(row['homepage_url']):continue
   tree=db.tree_module().Tree((ROOT/check['snapshot']).read_text(errors='replace')).root
   found=[]
   for n in tree.nodes():
    if n.tag!='a' or not n.attrs.get('href'):continue
    url=db.tree_module().urljoin(check.get('final_url') or check['requested_url'],n.attrs['href'])
    label=(n.text()+' '+url).lower()
    if not url.startswith(('https://','http://')) or url.lower().endswith('.pdf'):continue
    priority=0 if 'international-journal' in label else 1 if any(t in label for t in ['publications','publication','papers']) else 2 if any(t in label for t in ['professor','principal-investigator']) else 9
    if priority<9:found.append((priority,url))
   urls.extend(u for _,u in sorted(set(found))[:3])
  for url in dict.fromkeys(urls):tasks.append((row,url))
 def fetch(task):
  row,url=task;path=CACHE/('profile-'+hashlib.sha256(url.encode()).hexdigest()+'.json')
  if path.exists():value=json.loads(path.read_text())
  else:
   r=subprocess.run(['curl','-fLsS','--connect-timeout','6','--max-time','15','--max-filesize','5000000',url],capture_output=True)
   if r.returncode:return
   html=r.stdout.decode('utf-8',errors='replace');text=evidence_text(html)
   found=set(re.findall(r'orcid\.org/(\d{4}-\d{4}-\d{4}-\d{3}[\dX])',html,re.I))
   value={'url':url,'text':text,'orcids':list(found)};path.write_text(json.dumps(value,ensure_ascii=False))
  row['source_bodies'].append({'url':url,'normal':norm(value['text'])})
  if db.key(url) in row['personal_urls'] and len(value['orcids'])==1:row['official_orcids'].update(value['orcids'])
 with futures.ThreadPoolExecutor(max_workers=5) as ex:list(ex.map(fetch,tasks))
 print('Additional official profile/publication pages checked:',len(tasks),flush=True)

def expand_candidates(rows):
 for row in rows:
  existing={a['id']:a for a in row['candidates']}
  wanted={norm(n) for n in row['names']}
  for orcid in row['official_orcids']|row['reference_orcids']:
   try:a=api('authors/https://orcid.org/'+orcid,{})
   except RuntimeError:continue
   if norm(a.get('display_name','')) in wanted:existing[a['id']]=a
  # Search also when exact-name candidates exist: API names may use Unicode hyphens.
  values=api('authors',{'search':NAMES[row['pi_name']],'per_page':50})['results']
  for a in values:
   if norm(a['display_name']) in wanted and (recent_postech(a) or (a.get('orcid') or '').rsplit('/',1)[-1] in row['official_orcids']|row['reference_orcids']):existing[a['id']]=a
  row['candidates']=list(existing.values())

def recent_postech(author):
 return any(a['institution']['id']==INST and any(y>=2023 for y in a.get('years',[])) for a in author.get('affiliations',[]))

def discover(rows):
 all_names=sorted({n for r in rows for n in r['names']})
 pool={}
 for i in range(0,len(all_names),35):
  names=all_names[i:i+35]
  expression='|'.join('"'+n+'"' for n in names)
  found=pages('authors',{'filter':'display_name:'+expression+',affiliations.institution.id:'+INST})
  pool.update({a['id']:a for a in found})
  print('Author batch',i//35+1,'candidates',len(pool),flush=True)
 for row in rows:
  norms={norm(n) for n in row['names']}
  row['candidates']=[a for a in pool.values() if norm(a['display_name']) in norms and recent_postech(a)]
 # Only unresolved spelling variants need the more expensive search endpoint.
 missing=[r for r in rows if not r['candidates']]
 def search(row):
  found=api('authors',{'search':NAMES[row['pi_name']],'filter':'affiliations.institution.id:'+INST,'per_page':25})['results']
  norms={norm(n) for n in row['names']}
  row['candidates']=[a for a in found if recent_postech(a) and (norm(a['display_name']) in norms or any(norm(n) in norms for n in a.get('display_name_alternatives',[])))]
  return row
 with futures.ThreadPoolExecutor(max_workers=3) as ex:list(ex.map(search,missing))
 print('Identity candidates:',sum(bool(r['candidates']) for r in rows),'/',len(rows),flush=True)
 return rows

FIELDS='id,doi,title,publication_year,publication_date,type,is_retracted,authorships,primary_location,locations,abstract_inverted_index,primary_topic'
def collect_works(rows):
 ids=sorted({a['id'].rsplit('/',1)[-1] for r in rows for a in r['candidates']})
 works={};covered=set();groups=defaultdict(dict)
 # Recover completed batches from response caches, including interrupted prior runs.
 for path in CACHE.glob('*.json'):
  if not re.fullmatch(r'[a-f0-9]{64}\.json',path.name):continue
  j=json.loads(path.read_text());meta=j.get('meta',{});url=meta.get('x_query',{}).get('url','')
  if not url.startswith('/works') or '2024-01-01' not in url or '2026-12-12' not in url:continue
  batch=tuple(sorted(set(re.findall(r'A\d+',url))))
  if not batch:continue
  groups[batch][meta['page']]=j
 for batch,pageset in groups.items():
  first=pageset.get(1)
  if not first:continue
  count=first['meta']['count'];expected=set(range(1,math.ceil(count/100)+1)) or {1}
  if not expected.issubset(pageset):continue
  data=[w for p in expected for w in pageset[p]['results']]
  if len(data)!=count:continue
  covered.update(batch);works.update({w['id']:w for w in data})
 ids=[a for a in ids if a not in covered]
 # Fetch every candidate's works once. Matching official titles disambiguates identities.
 for i in range(0,len(ids),20):
  batch=ids[i:i+20]
  found=pages('works',{'filter':'authorships.author.id:'+'|'.join(batch)+',from_publication_date:'+FROM+',to_publication_date:'+TO,'select':FIELDS,'sort':'publication_date:desc'})
  works.update({w['id']:w for w in found})
  print('Works batch',i//20+1,'unique records',len(works),flush=True)
 return works

def identify(rows,works):
 by_author=defaultdict(list)
 for work in works.values():
  for a in work['authorships']:by_author[a['author']['id']].append(work)
 for row in rows:
  candidates=[]
  for a in row['candidates']:
   orcid=(a.get('orcid') or '').rsplit('/',1)[-1]
   matches=[]
   for w in by_author[a['id']]:
    title=norm(w.get('title',''))
    if len(title)<30:continue
    source=next((s['url'] for s in row['source_bodies'] if title in s['normal']),None)
    if source:matches.append({'work_id':w['id'],'title':w['title'],'source_url':source})
   official_orcid=bool(orcid and orcid in row['official_orcids'])
   reference_orcid=bool(orcid and orcid in row['reference_orcids'])
   score=1000*official_orcid+100*len(matches)+20*reference_orcid
   candidates.append({'author':a,'matches':matches,'official_orcid':official_orcid,'reference_orcid':reference_orcid,'score':score})
  candidates.sort(key=lambda c:(c['score'],c['author']['works_count']),reverse=True)
  approved=[]
  if candidates:
   strongest=candidates[0]
   # Never use popularity/works_count alone as identity proof.
   unique_postech=len(candidates)==1 and any(a['institution']['id']==INST for a in strongest['author'].get('affiliations',[]))
   if strongest['official_orcid'] or strongest['matches'] or strongest['reference_orcid'] or unique_postech:
    approved.append(strongest)
    for c in candidates[1:]:
     # Split IDs need their own official-publication evidence or the same verified ORCID.
     if c['matches'] or (c['author'].get('orcid') and c['author'].get('orcid')==strongest['author'].get('orcid')):
      if c['author'].get('orcid') and strongest['author'].get('orcid') and c['author']['orcid']!=strongest['author']['orcid']:continue
      approved.append(c)
  row['approved']=approved
  row['identity_status']='VERIFIED' if approved else 'REVIEW' if candidates else 'NOT_FOUND'
  row['identity_detail']=[{'id':c['author']['id'],'name':c['author']['display_name'],'orcid':c['author'].get('orcid'),'works_count':c['author']['works_count'],'official_orcid':c['official_orcid'],'reference_orcid':c['reference_orcid'],'official_title_matches':c['matches'][:8]} for c in candidates]
  print(row['pi_name'],row['identity_status'],[(c['author']['id'].split('/')[-1],len(c['matches']),c['reference_orcid']) for c in approved] or [(c['author']['id'].split('/')[-1],c['author']['works_count']) for c in candidates[:3]],flush=True)
 return rows,by_author

def abstract_text(index):
 if not index:return None
 words={}
 for word,positions in index.items():
  for position in positions:
   if not isinstance(position,int) or position<0 or position>100000:return None
   if position in words and words[position]!=word:return None
   words[position]=word
 return ' '.join(words.get(i,'') for i in range(max(words)+1)).strip() if words else None

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--discover-only',action='store_true');parser.add_argument('--import-only',action='store_true');parser.add_argument('--refresh',action='store_true');args=parser.parse_args()
 # Demo scope is frozen to the checked author IDs unless refresh is explicitly requested.
 if args.import_only or ((CACHE/'state.json').exists() and not args.refresh and not args.discover_only):
  state=json.loads((CACHE/'state.json').read_text());rows=state['rows'];works=state['works'];by_author=defaultdict(list)
  for w in works.values():
   for a in w['authorships']:by_author[a['author']['id']].append(w)
  return import_data(rows,works,by_author)
 rows=discover(sources())
 works=collect_works(rows)
 rows,by_author=identify(rows,works)
 pending=[r for r in rows if not r['approved']]
 if pending:
  enrich_sources(pending)
  expand_candidates(pending)
  works.update(collect_works(rows))
  rows,by_author=identify(rows,works)
 # Operational checkpoint, not a report; permits safe retry without network repetition.
 state={'rows':rows,'works':works}
 (CACHE/'state.json').write_text(json.dumps(state,ensure_ascii=False,default=lambda v:list(v) if isinstance(v,set) else str(v)))
 if not args.discover_only:import_data(rows,works,by_author)

def publication_location(work):
 locations=[work.get('primary_location') or {},*(work.get('locations')or[])]
 published=[loc for loc in locations if (loc.get('source')or{}).get('type') in {'journal','conference'} and not re.search(r'arxiv|biorxiv|medrxiv|ssrn',(loc.get('source')or{}).get('display_name',''),re.I)]
 return max(published,key=lambda loc:(loc.get('version')=='publishedVersion',loc.get('is_published')is True)) if published else locations[0]

def import_data(rows,works,by_author):
 approved_ids={c['author']['id'] for r in rows for c in r['approved']}
 selected={wid:w for wid,w in works.items() if any(a['author']['id'] in approved_ids for a in w['authorships'])}
 def research_work(w):
  if w['type'] in {'article','review','preprint','proceedings-article'}:return True
  source=(w.get('primary_location') or {}).get('source') or {}
  return w['type']=='book-chapter' and ('proceedings' in source.get('display_name','').lower() or source.get('type')=='conference')
 selected={wid:w for wid,w in selected.items() if research_work(w)}
 parents={wid:wid for wid in selected}
 def find(x):
  while parents[x]!=x:parents[x]=parents[parents[x]];x=parents[x]
  return x
 def unite(a,b):parents[find(b)]=find(a)
 def doi(w):return (w.get('doi') or '').lower().removeprefix('https://doi.org/').removeprefix('http://doi.org/')
 doi_seen={};title_seen=defaultdict(list)
 for wid,w in sorted(selected.items()):
  d=doi(w);title=norm(w.get('title',''))
  if d:
   if d in doi_seen:unite(wid,doi_seen[d])
   else:doi_seen[d]=wid
  if len(title)>=35:
   authors={a['author']['id'] for a in w['authorships']}
   for prev in title_seen[title]:
    old=selected[prev];old_d=doi(old)
    # Distinct final published DOIs are distinct publications. Merge repository versions only.
    final_conflict=d and old_d and d!=old_d and 'arxiv' not in d and 'arxiv' not in old_d and w['type']!='preprint' and old['type']!='preprint'
    if not final_conflict and authors.intersection(a['author']['id'] for a in old['authorships']):unite(wid,prev)
   title_seen[title].append(wid)
 groups=defaultdict(list)
 for wid in selected:groups[find(wid)].append(selected[wid])
 existing=json.loads(db.psql("SELECT coalesce(json_agg(p), '[]'::json) FROM papers p",tuples=True))
 verified_venues={}
 if db.psql("SELECT to_regclass('paper_venue_evidence') IS NOT NULL",tuples=True)=='t':
  verified_venues={row['paper_id']:row for row in json.loads(db.psql("SELECT coalesce(json_agg(e),'[]') FROM paper_venue_evidence e WHERE venue_type='PUBLISHED' AND method='OFFICIAL_PUBLICATION_ENTRY'",tuples=True))}
 by_doi={p['doi'].lower().removeprefix('https://doi.org/'):p['paper_id'] for p in existing if p.get('doi')}
 by_id={p['openalex_id']:p['paper_id'] for p in existing if p.get('openalex_id')}
 manual_titles={norm(p['title']):p['paper_id'] for p in existing if p.get('collection_source')=='MANUAL'}
 def priority(w):
  source=(w.get('primary_location') or {}).get('source') or {}
  final=bool(doi(w) and 'arxiv' not in doi(w))
  return (final,source.get('type') in {'journal','conference'},w['type']!='preprint',bool(w.get('abstract_inverted_index')),w['publication_date'],w['id'])
 canonical={};work_to_paper={};versions={}
 for group in groups.values():
  w=max(group,key=priority)
  pid=next((by_id[x['id']] for x in group if x['id'] in by_id),None)
  pid=pid or next((by_doi[doi(x)] for x in group if doi(x) in by_doi),None)
  pid=pid or manual_titles.get(norm(w['title'])) or 'openalex-'+w['id'].rsplit('/',1)[-1]
  assert pid not in canonical,'Canonical collision needs explicit merge'
  canonical[pid]=w;versions[pid]=group
  for x in group:work_to_paper[x['id']]=pid
 sql=['BEGIN;','SET LOCAL standard_conforming_strings = on;']
 stamp=datetime.now(ZoneInfo('Asia/Seoul')).isoformat()
 registry={r['group_id']:r for r in db.read('research-group-directory.json')}
 professor_links={};lab_links=set();doc_owners=defaultdict(dict);outcomes={}
 for row in rows:
  pid=row['group_id'];primary=row['approved'][0] if row['approved'] else None
  details={'candidates':row['identity_detail'],'source_names':list(row['names']),'checked_at':stamp}
  sql.append(f"UPDATE professors SET openalex_author_id={db.lit(primary['author']['id'] if primary else None)},openalex_status={db.lit(row['identity_status'])},openalex_evidence={db.lit(details)} WHERE professor_id={db.lit(pid)};")
  for c in row['approved']:
   evidence={'method':'OFFICIAL_ORCID' if c['official_orcid'] else 'OFFICIAL_PUBLICATION' if c['matches'] else 'REFERENCE_ORCID_AND_INSTITUTION' if c['reference_orcid'] else 'UNIQUE_NAME_AND_RECENT_POSTECH',
       'name':c['author']['display_name'],'orcid':c['author'].get('orcid'),'official_title_matches':c['matches'][:12]}
   sql.append(f"INSERT INTO professor_openalex_authors VALUES ({db.lit(pid)},{db.lit(c['author']['id'])},{db.lit(c is primary)},{db.lit(evidence)}) ON CONFLICT(professor_id,author_id) DO UPDATE SET is_primary=EXCLUDED.is_primary,evidence=EXCLUDED.evidence;")
  aids={c['author']['id'] for c in row['approved']}
  raw={w['id']:w for aid in aids for w in by_author[aid]}
  mapped={}
  for wid,w in raw.items():
   if wid not in work_to_paper:continue
   memberships=[a for a in w['authorships'] if a['author']['id'] in aids]
   def affiliation(a):
    if any(i['id']==INST or INST in i.get('lineage',[]) for i in a.get('institutions',[])):return 'POSTECH'
    if any(re.search(r'postech|pohang.{0,35}(science|technology)|포항공과',s,re.I) for s in a.get('raw_affiliation_strings',[])):return 'POSTECH'
    return 'OTHER_INSTITUTION' if a.get('institutions') else 'UNCONFIRMED'
   statuses=[affiliation(a) for a in memberships]
   status='POSTECH' if 'POSTECH' in statuses else 'UNCONFIRMED' if 'UNCONFIRMED' in statuses else 'OTHER_INSTITUTION'
   paper_id=work_to_paper[wid]
   order={'POSTECH':2,'UNCONFIRMED':1,'OTHER_INSTITUTION':0}
   if paper_id not in mapped or order[status]>order[mapped[paper_id]]:mapped[paper_id]=status
  lab_id=registry[pid]['resolved_lab_id']
  for paper_id,status in mapped.items():
   professor_links[(pid,paper_id)]=status
   if status=='POSTECH':lab_links.add((lab_id,paper_id))
   # Abstracts from prior institutions are stored with professor context, not as current lab evidence.
   owner_key=lab_id if status=='POSTECH' else 'professor:'+pid
   owner=(pid,lab_id if status=='POSTECH' else None)
   if owner_key not in doc_owners[paper_id] or pid<doc_owners[paper_id][owner_key][0]:doc_owners[paper_id][owner_key]=owner
  candidates=row['candidates'];approved={c['author']['id'] for c in row['approved']}
  primary_orcid=primary['author'].get('orcid') if primary else None
  # A different nonempty ORCID is a different identity; an unverified split ID remains unresolved.
  uncertain=[a['id'] for a in candidates if a['id'] not in approved and not (primary_orcid and a.get('orcid') and a['orcid']!=primary_orcid)]
  known_dois={doi(w) for w in raw.values() if doi(w)}
  # A split profile with no new works in the target period cannot reduce collection coverage.
  coverage_pending=[aid for aid in uncertain if any(research_work(w) and w['id'] not in raw and (not doi(w) or doi(w) not in known_dois) for w in by_author[aid])]
  unknown=sum(s=='UNCONFIRMED' for s in mapped.values())
  # Demo scope: completion means all pages for verified author IDs were fetched.
  # Missing affiliation fields and possible extra IDs remain quality notes, not blockers.
  status='REVIEW' if not primary and candidates else 'NOT_FOUND' if not primary else 'COMPLETE'
  outcomes[pid]={'status':status,'unknown_affiliations':unknown,'unverified_split_ids':uncertain,'mapped':len(mapped),'raw':len(raw)}
  detail={'identity':row['identity_status'],'unverified_split_ids':uncertain,'coverage_pending_author_ids':coverage_pending,'unknown_affiliations':unknown,'completion_basis':'DEMO_VERIFIED_AUTHOR_IDS_ALL_PAGES','quality_notes_nonblocking':True,'pagination':'all fetched pages matched API meta.count','types':'article/review/preprint; conference book-chapter','deduplication':'DOI; identical title with author overlap for repository versions','source':'OpenAlex core corpus; completeness means fetched source coverage, not all real-world publications'}
  sql.append(db.upsert('paper_collection_runs','professor_id',{'professor_id':pid,'status':status,'from_date':FROM,'to_date':TO,
      'expected_works':len(raw) if primary else None,'fetched_works':len(raw) if primary else None,'matched_papers':len(mapped) if primary else None,'detail':detail,'checked_at':stamp}))
 snapshots=0;doc_count=0
 for paper_id,w in canonical.items():
  abstract_work=w
  abstract=abstract_text(w.get('abstract_inverted_index'))
  # Keep a full abstract from an alternate version if the published version lacks it.
  if not abstract:
   abstract_work=next((v for v in versions[paper_id] if v.get('abstract_inverted_index')),w)
   abstract=abstract_text(abstract_work.get('abstract_inverted_index'))
  location=publication_location(w);source=location.get('source') or {}
  record={'paper_id':paper_id,'title':w['title'],'abstract':abstract,'venue':source.get('display_name'),
    'pub_year':w['publication_year'],'doi':w.get('doi'),'openalex_id':w['id'],
    'paper_url':w.get('doi') or location.get('landing_page_url') or w['id'],
    'source_url':'https://api.openalex.org/works/'+w['id'].rsplit('/',1)[-1],
    'publication_date':w['publication_date'],'work_type':w['type'],'collection_source':'OPENALEX',
    'is_retracted':bool(w.get('is_retracted')),'venue_source_id':source.get('id')}
  if source.get('type') not in {'journal','conference'} and paper_id in verified_venues:
   record['venue']=verified_venues[paper_id]['venue_label']
   record['venue_source_id']=None
  sql.append(db.upsert('papers','paper_id',record))
  if not abstract:continue
  payload=json.dumps(abstract_work,ensure_ascii=False,sort_keys=True);sha=hashlib.sha256(payload.encode()).hexdigest()
  path=CACHE/('work-'+abstract_work['id'].rsplit('/',1)[-1]+'-'+sha[:16]+'.json');path.write_text(payload)
  sid=hashlib.sha256(('openalex|'+abstract_work['id']+'|'+sha).encode()).hexdigest();snapshots+=1
  abstract_url='https://api.openalex.org/works/'+abstract_work['id'].rsplit('/',1)[-1]
  sql.append(db.upsert('source_snapshots','snapshot_id',{'snapshot_id':sid,'source_url':abstract_url,'fetched_at':stamp,
      'sha256':sha,'local_path':str(path.relative_to(ROOT)),'content':abstract,'source_kind':'PAPER_METADATA','title':abstract_work['title']}))
  for owner,lab in doc_owners[paper_id].values():
   for index,content in enumerate(db.chunks(abstract)):
    did=hashlib.sha256((owner+'|'+paper_id+'|'+str(index)).encode()).hexdigest()
    sql.append(db.upsert('documents','doc_id',{'doc_id':did,'professor_id':owner,'lab_id':lab,'snapshot_id':sid,'chunk_index':index,'chunk_type':'PAPER_ABSTRACT','content':content,'paper_id':paper_id}));doc_count+=1
 for (pid,paper_id),status in professor_links.items():
  source='https://api.openalex.org/works/'+canonical[paper_id]['id'].rsplit('/',1)[-1]
  sql.append(f"INSERT INTO professor_papers VALUES ({db.lit(pid)},{db.lit(paper_id)},{db.lit(status)},{db.lit(source)}) ON CONFLICT(professor_id,paper_id) DO UPDATE SET affiliation_status=EXCLUDED.affiliation_status,source_url=EXCLUDED.source_url;")
 for lab_id,paper_id in lab_links:sql.append(f'INSERT INTO lab_papers VALUES ({db.lit(lab_id)},{db.lit(paper_id)}) ON CONFLICT DO NOTHING;')
 for lab in db.read('resolved-labs.json'):
  members=lab['professor_ids'];complete=all(outcomes[pid]['status']=='COMPLETE' for pid in members)
  # Zero accepted papers with unresolved identity fragments is incomplete, not a network failure.
  collection='COMPLETE' if complete else 'PARTIAL'
  sql.append(f"UPDATE labs SET paper_collection_status={db.lit(collection)} WHERE lab_id={db.lit(lab['lab_id'])};")
  if complete:
   note='시연 기준: 현재 소속 교수들의 확인된 저자 ID에 등록된 2025–2026년 논문 수. 논문의 당시 소속이 미상 또는 타기관이어도 포함하며 중복·철회 논문은 제외. 미검증 추가 저자 ID는 수집 범위에서 제외.'
   source='https://api.openalex.org/works?filter=authorships.author.id:'+'|'.join(c['author']['id'].rsplit('/',1)[-1] for row in rows if row['group_id'] in members for c in row['approved'])+',from_publication_date:2025-01-01,to_publication_date:'+TO
   sql.append(f"UPDATE labs SET recent_paper_count=(SELECT count(DISTINCT p.paper_id) FROM professor_papers pp JOIN lab_professors lp ON lp.professor_id=pp.professor_id JOIN papers p USING(paper_id) WHERE lp.lab_id={db.lit(lab['lab_id'])} AND p.collection_source='OPENALEX' AND p.pub_year BETWEEN 2025 AND 2026 AND NOT p.is_retracted),paper_count_status='COMPLETE',paper_window_start=2025,paper_window_end=2026,paper_count_source_url={db.lit(source)},paper_count_note={db.lit(note)} WHERE lab_id={db.lit(lab['lab_id'])};")
 # Discard unused generated abstract snapshots after version reconciliation; preserve webpage history.
 sql.append("DELETE FROM source_snapshots s WHERE s.source_kind='PAPER_METADATA' AND NOT EXISTS(SELECT 1 FROM documents d WHERE d.snapshot_id=s.snapshot_id);")
 sql.append('COMMIT;')
 db.psql('\n'.join(sql))
 print(db.psql("SELECT openalex_status,count(*) FROM professors GROUP BY openalex_status; SELECT count(*) AS papers,count(abstract) AS abstracts FROM papers WHERE collection_source='OPENALEX'; SELECT status,count(*) FROM paper_collection_runs GROUP BY status; SELECT count(*) AS abstract_chunks FROM documents WHERE chunk_type='PAPER_ABSTRACT';"))

if __name__=='__main__':main()
