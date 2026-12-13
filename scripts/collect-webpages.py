#!/usr/bin/env python3
"""Collect full webpage text and raw originals. No LLM, embeddings, or fact extraction."""
import argparse
import concurrent.futures as futures
import hashlib
import heapq
import importlib.util
import io
import json
import logging
import re
import subprocess
import sys
import threading
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlunsplit,parse_qsl,urlencode
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.local/crawler-deps'))
from bs4 import BeautifulSoup
import trafilatura
from pypdf import PdfReader
logging.getLogger('trafilatura').setLevel(logging.ERROR)
logging.getLogger('pypdf').setLevel(logging.ERROR)
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py')
db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
CACHE=ROOT/'.local/web-pages'
RAW=CACHE/'raw'
RAW.mkdir(parents=True,exist_ok=True)
host_locks=defaultdict(lambda:threading.Semaphore(2))
url_locks=defaultdict(threading.Lock)
db_lock=threading.Lock()
PATTERNS={
 'RECRUITMENT':r'join|recruit|opening|open.position|opportunit|prospective|admission|participat|\bintern(?:s|ship|ships)?\b|모집|지원|연구참여|채용',
 'RESEARCH':r'research|project|what.we.do|연구|프로젝트',
 'MEMBERS':r'member|people|ourteam|our.team|faculty|student|구성원|연구원',
 'ALUMNI':r'alumni|former|졸업|동문',
 'PUBLICATIONS':r'publication|\bpub\b|papers?|논문|연구실적',
 'NOTICE':r'notice|news|공지|소식',
 'PROFILE':r'about|professor|principal.investigator|소개|교수',
 'CONTACT':r'contact|연락|찾아오',
}
PRIORITY={'HOME':0,'RECRUITMENT':1,'RESEARCH':2,'MEMBERS':2,'ALUMNI':2,'PROFILE':3,'CONTACT':4,'PUBLICATIONS':5,'NOTICE':6}

def canonical(url):
 u=urlsplit(url)
 if u.scheme not in {'http','https'}:return None
 query=[(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in {'fbclid','gclid'}]
 return urlunsplit((u.scheme,u.netloc.lower(),u.path or '/',urlencode(query),''))

def categories(label):return [k for k,v in PATTERNS.items() if re.search(v,label,re.I)]

def scope(url):
 u=urlsplit(url);path=u.path
 if u.netloc.endswith('sites.google.com'):
  p=path.strip('/').split('/');prefix='/'+('/'.join(p[:2]))+'/'
 elif path.endswith(('.do','.html','.htm','.php')):prefix=path.rsplit('/',1)[0]+'/'
 elif path in {'','/'}:prefix='/'
 else:prefix=path.rstrip('/')+'/'
 return (u.netloc.lower().removeprefix('www.'),prefix)

def in_scope(url,roots):
 u=urlsplit(url);host=u.netloc.lower().removeprefix('www.');path=u.path.rstrip('/')+'/'
 return any(host==h and (prefix=='/' or path.startswith(prefix)) for h,prefix in roots)

def clean(s):return '\n'.join(line for raw in s.splitlines() if (line:=' '.join(raw.replace('\x00','').split())))

def extract_html(raw,url):
 soup=BeautifulSoup(raw,'lxml')
 title=clean(soup.title.get_text(' ',strip=True)) if soup.title else ''
 links=[(urljoin(url,a['href']),a.get_text(' ',strip=True)) for a in soup.find_all('a',href=True)]
 # Literal jQuery HTML fragments and standard frames are fetched as separate sources.
 fragments=[urljoin(url,path.split()[0]) for script in soup.find_all('script') for path in re.findall(r'\.load\(\s*[\'"]([^\'"]+)[\'"]',script.get_text()) if path and not path.startswith(('javascript:','data:'))]
 frames=[urljoin(url,f.get('src','')) for f in soup.find_all(['iframe','frame']) if f.get('src')]
 refresh=soup.find('meta',attrs={'http-equiv':re.compile('refresh',re.I)})
 if refresh:
  match=re.search(r'url\s*=\s*[\'"]?([^\'";]+)',refresh.get('content',''),re.I)
  if match:fragments.append(urljoin(url,match[1].strip()))
 embedded=[]
 for node in soup.find_all(attrs={'data-code':True}):
  embedded.append(BeautifulSoup(node['data-code'],'lxml'))
 for node in soup.find_all('iframe',srcdoc=True):embedded.append(BeautifulSoup(node['srcdoc'],'lxml'))
 for part in embedded:
  links.extend((urljoin(url,a['href']),a.get_text(' ',strip=True)) for a in part.find_all('a',href=True))
 for part in [soup]+embedded:
  for node in part.find_all(['script','style','noscript','svg','template']):node.decompose()
  for row in part.find_all('tr'):
   for cell in row.find_all(['td','th'],recursive=False):cell.append(' | ')
  for br in part.find_all('br'):br.replace_with('\n')
 # Keep all visible text, including menus/footer, as a loss-minimizing original-text layer.
 # Full HTML is retained separately. Cleaner main content is an additional layer only.
 for node in soup.find_all('head'):node.decompose()
 parts=[clean(part.get_text('\n',strip=True)) for part in [soup]+embedded]
 full=clean('\n\n'.join(dict.fromkeys(t for t in parts if t)))
 decoded=str(soup)
 try:main=trafilatura.extract(decoded,url=url,fast=True,favor_recall=True,include_comments=False,include_tables=True,deduplicate=False) or ''
 except Exception:main=''
 for part in embedded:main+='\n'+part.get_text('\n',strip=True)
 main=clean(main) or full
 return {'title':title,'content':full,'cleaned_content':main,'links':links,'fragments':fragments,'frames':frames}

def existing_cache():
 out={}
 for r in db.read('homepage-checks.json'):
  if r['status']=='FETCHED':
   value={'url':r['requested_url'],'final_url':r.get('final_url') or r['requested_url'],'raw_path':r['snapshot'],'checked_at':r['checked_at'],'http_status':200,'media_type':'text/html'}
   out[canonical(r['requested_url'])]=value;out.setdefault(canonical(value['final_url']),value)
 for r in json.loads((ROOT/'data/collection/roster-review/manifest.json').read_text()):
  if r['status']=='FETCHED':
   value={'url':r['url'],'final_url':r['final_url'],'raw_path':r['local_path'],'checked_at':r['checked_at'],'http_status':200,'media_type':'text/html'}
   out[canonical(r['url'])]=value;out.setdefault(canonical(r['final_url']),value)
 return out
EXISTING=existing_cache()

def fetch(url):
 ident=hashlib.sha256(url.encode()).hexdigest();meta=CACHE/(ident+'.json')
 with url_locks[url]:
  if meta.exists():
   value=json.loads(meta.read_text())
   if value.get('raw_path') and (ROOT/value['raw_path']).exists():return value
   if value.get('error'):return value
  if url in EXISTING and (ROOT/EXISTING[url]['raw_path']).exists():return dict(EXISTING[url])
  temp=RAW/(ident+'.download')
  with host_locks[urlsplit(url).netloc.lower().removeprefix('www.')]:
   result=subprocess.run(['curl','-fLsS','--connect-timeout','6','--max-time','22','--max-filesize','12000000',
     '-A','Labfit-academic-source-collection/1.0','-w','%{url_effective}\n%{http_code}\n%{content_type}',url,'-o',str(temp)],capture_output=True,text=True)
  fields=result.stdout.strip().splitlines()
  value={'url':url,'final_url':fields[0] if fields else url,'http_status':int(fields[1]) if len(fields)>1 and fields[1].isdigit() else None,
     'media_type':fields[2].split(';')[0].strip() if len(fields)>2 else '', 'checked_at':datetime.now(ZoneInfo('Asia/Seoul')).isoformat()}
  if result.returncode:
   value['error']=result.stderr.strip()[:1000]
   if temp.exists():temp.unlink()
  else:
   raw=temp.read_bytes();sha=hashlib.sha256(raw).hexdigest();suffix='.pdf' if raw.startswith(b'%PDF') else '.html'
   target=RAW/(ident+'-'+sha[:16]+suffix);temp.replace(target)
   value.update(raw_path=str(target.relative_to(ROOT)),sha256=sha)
  meta.write_text(json.dumps(value,ensure_ascii=False))
  return value

def parse_page(result):
 raw=(ROOT/result['raw_path']).read_bytes()
 if raw.startswith(b'%PDF'):
  try:
   pdf=PdfReader(io.BytesIO(raw));text=clean('\n\n'.join(page.extract_text() or '' for page in pdf.pages))
   return {'title':str((pdf.metadata or {}).get('/Title','')),'content':text,'cleaned_content':text,'links':[],'fragments':[],'frames':[]},'application/pdf'
  except Exception as e:return {'title':'','content':'','cleaned_content':'','links':[],'fragments':[],'frames':[],'error':str(e)},'application/pdf'
 media=result.get('media_type','')
 if media and 'html' not in media and media not in {'text/plain','application/xhtml+xml'}:return None,media
 return extract_html(raw,result['final_url']),'text/html'

def crawl_lab(lab,professors,pilots,max_pages,max_depth):
 lab_id=lab['lab_id'];roots=set();queue=[];scheduled=set();records=[];sequence=0
 def push(url,label,depth,origin,owners,forced=False):
  nonlocal sequence
  url=canonical(url)
  if not url or url in scheduled:return
  if re.search(r'\.(?:png|jpe?g|gif|webp|svg|zip|gz|bib|mp4|pptx?|docx?)$',urlsplit(url).path,re.I):return
  labels=categories(label+' '+url)
  if forced:roots.add(scope(url));labels=labels or ['HOME']
  elif not in_scope(url,roots):return
  if not labels:return
  if url.lower().split('?')[0].endswith('.pdf') and 'RECRUITMENT' not in labels:return
  if any(w in url.lower() for w in ['wp-login','wp-admin','/feed/','/tag/','/category/','accounts.google.com','calendar.google','youtube.com']):return
  scheduled.add(url);sequence+=1
  heapq.heappush(queue,(min(PRIORITY.get(k,8) for k in labels),depth,sequence,url,labels,origin,owners))
 push(lab['lab_url'],'HOME',0,None,lab['professor_ids'],True)
 for p in professors:push(p['homepage_url'],'HOME',0,None,[p['group_id']],True)
 for p in pilots:
  push(p['labUrl'],'HOME',0,None,lab['professor_ids'],True)
  for source in p['sourceDocuments']:push(source['source_url'],source['scope'],0,p['labUrl'],lab['professor_ids'],True)
 while queue and len(records)<max_pages:
  _,depth,_,url,labels,origin,owners=heapq.heappop(queue)
  result=fetch(url)
  if result.get('error') and url.startswith('http://'):
   upgraded=fetch('https://'+url[len('http://'):])
   if not upgraded.get('error'):result=upgraded
  record={'lab_id':lab_id,'url':url,'final_url':result.get('final_url',url),'categories':labels,'professor_ids':owners,
     'discovered_from':origin,'checked_at':result['checked_at'],'http_status':result.get('http_status'),'error':result.get('error')}
  if result.get('error'):record['status']='FETCH_FAILED';records.append(record);continue
  if depth==0:roots.add(scope(result['final_url']))
  if any(h in urlsplit(result['final_url']).netloc for h in ['accounts.google.com','login.microsoftonline.com']):
   record.update(status='FETCH_FAILED',error='Login required');records.append(record);continue
  parsed,media=parse_page(result)
  if parsed is None:record.update(status='NON_TEXT',error='Non-text response');records.append(record);continue
  record.update(status='SAVED' if parsed['content'] else 'TEXT_EMPTY',parsed=parsed,raw_path=result['raw_path'],media_type=media)
  raw=(ROOT/result['raw_path']).read_bytes();record['sha256']=hashlib.sha256(raw).hexdigest()
  sid=hashlib.sha256(('web-corpus-v1|'+result['final_url']+'|'+record['sha256']).encode()).hexdigest();record['snapshot_id']=sid
  if not parsed['content'] and re.search(r'__NEXT_DATA__|id=[\'"](?:root|app)[\'"]',raw.decode('utf-8',errors='ignore')):record['status']='RENDER_REQUIRED'
  if parsed.get('error'):record['error']=parsed['error']
  records.append(record)
  if depth<max_depth:
   for target,label in parsed['links']:push(target,label,depth+1,url,owners)
   for target in parsed['fragments']:push(target,'HOME '+target,depth+1,url,owners,False)
   for target in parsed['frames']:
    if in_scope(target,roots):push(target,'HOME '+target,depth+1,url,owners,False)
  # Literal fragment files have no semantic URL sometimes (home.html); keep them as source pages.
  for target in parsed['fragments']:
   target=canonical(target)
   if target and target not in scheduled and in_scope(target,roots) and depth<max_depth:
    scheduled.add(target);sequence+=1;heapq.heappush(queue,(1,depth+1,sequence,target,categories(target) or ['HOME'],url,owners))
 return records,len(queue)

def persist(lab,records,pending,max_pages,max_depth):
 sql=['BEGIN;']
 for r in records:
  if r.get('snapshot_id'):
   p=r['parsed'];snapshot={'snapshot_id':r['snapshot_id'],'source_url':r['final_url'],'fetched_at':r['checked_at'],
    'sha256':r['sha256'],'local_path':r['raw_path'],'content':p['content'],'source_kind':'LINKED_HOMEPAGE','title':p['title'],
    'cleaned_content':p['cleaned_content'],'content_sha256':hashlib.sha256(p['content'].encode()).hexdigest(),'media_type':r['media_type']}
   sql.append(db.upsert('source_snapshots','snapshot_id',snapshot))
  values={k:r.get(k) for k in ['lab_id','url','final_url','snapshot_id','discovered_from','status','http_status','error','checked_at']}
  cats='ARRAY['+','.join(db.lit(k) for k in r['categories'])+']::text[]'
  owners='ARRAY['+','.join(db.lit(k) for k in r['professor_ids'])+']::text[]'
  columns=list(values)+['categories','professor_ids']
  literals=[db.lit(v) for v in values.values()]+[cats,owners]
  updates=','.join(f'{k}=EXCLUDED.{k}' for k in columns if k not in {'lab_id','url'})
  sql.append(f"INSERT INTO lab_webpages({','.join(columns)}) VALUES ({','.join(literals)}) ON CONFLICT(lab_id,url) DO UPDATE SET {updates};")
 saved=sum(r['status']=='SAVED' for r in records);failed=sum(r['status']=='FETCH_FAILED' for r in records);unresolved=sum(r['status'] in {'TEXT_EMPTY','RENDER_REQUIRED'} for r in records)
 status='COLLECTED' if not failed and not unresolved and not pending else 'COLLECTED_WITH_NOTES'
 sql.append(db.upsert('lab_web_collection','lab_id',{'lab_id':lab['lab_id'],'status':status,'saved_pages':saved,'failed_pages':failed,
   'unresolved_pages':unresolved,'pending_links':pending,'max_depth':max_depth,'max_pages':max_pages,'checked_at':datetime.now(ZoneInfo('Asia/Seoul')).isoformat()}))
 sql.append('COMMIT;')
 with db_lock:db.psql('\n'.join(sql))
 return {'lab':lab['lab_name'],'saved':saved,'failed':failed,'needs_render_or_text':unresolved,'pending':pending}

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--max-pages',type=int,default=24);parser.add_argument('--max-depth',type=int,default=2);parser.add_argument('--lab');args=parser.parse_args()
 labs=db.read('resolved-labs.json');registry=db.read('research-group-directory.json')
 pilot=json.loads((ROOT/'src/collected/postech-pilot.json').read_text())['labs']
 def run(lab):
  professors=[p for p in registry if p['group_id'] in lab['professor_ids']]
  names={p['pi_name'] for p in professors}
  pilots=[p for p in pilot if any(n in p['pi'] for n in names)]
  records,pending=crawl_lab(lab,professors,pilots,args.max_pages,args.max_depth)
  return persist(lab,records,pending,args.max_pages,args.max_depth)
 selected=[l for l in labs if not args.lab or args.lab in (l['lab_id'],l['lab_name'])]
 with futures.ThreadPoolExecutor(max_workers=6) as pool:
  jobs={pool.submit(run,l):l for l in selected}
  for future in futures.as_completed(jobs):
   lab=jobs[future]
   try:print(json.dumps(future.result(),ensure_ascii=False),flush=True)
   except Exception as e:print(json.dumps({'lab':lab['lab_name'],'error':str(e)},ensure_ascii=False),flush=True);raise
 print(db.psql("SELECT count(DISTINCT lab_id) AS labs,count(*) AS attempted_pages,count(*) FILTER(WHERE status='SAVED') AS saved_pages FROM lab_webpages;"))

if __name__=='__main__':main()
