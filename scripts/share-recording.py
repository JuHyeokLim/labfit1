#!/usr/bin/env python3
"""Team-only recording gateway. Serves built app; never forwards paid analysis requests."""
import argparse,copy,gzip,hashlib,http.client,importlib.util,json,re,secrets
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs,unquote,urlsplit
ROOT=Path(__file__).resolve().parents[1];LOCAL=ROOT/'.local/share';LOCAL.mkdir(parents=True,exist_ok=True)
JOB=ROOT/'.local/detail-recommendations/jobs/56f58c33816ac2654c50fe9e770d6766f828ceaabc6153581da414743af0c20f.json'
spec=importlib.util.spec_from_file_location('details',ROOT/'scripts/detail-recommendations.py');detail=importlib.util.module_from_spec(spec);spec.loader.exec_module(detail)
TOKEN_FILE=LOCAL/'access-token'
if not TOKEN_FILE.exists():TOKEN_FILE.write_text(secrets.token_urlsafe(24));TOKEN_FILE.chmod(0o600)
TOKEN=TOKEN_FILE.read_text().strip()
RAG='RAG로 외부 지식을 검색하고, 도구를 호출하는 AI Agent를 구현하는 연구에 관심이 있습니다.'
LABELS=['컴퓨터비전·3D','자연어처리·LLM','멀티모달','생성모델','AI 시스템·경량화','로보틱스·Embodied AI','의료·바이오 AI','강화학습·의사결정','데이터마이닝·추천·그래프','AI 신뢰성·안전성','음성·오디오','머신러닝·학습이론']

def load_replay():
 if not JOB.exists():raise RuntimeError('Saved recording assessment missing')
 job=json.loads(JOB.read_text())
 assert job['status']=='completed' and not job['errors']
 expected=[{'field':'topics:자연어처리·LLM','selection':'자연어처리·LLM','input':RAG}]
 rows=job['results'];assert len(rows)==44
 assert all([{k:a[k] for k in ('field','selection','input')} for a in row['assessments']]==expected for row in rows)
 # Recheck every quoted chunk against the current DB; do not replay stale invented evidence.
 documents={d['doc_id']:d for row in rows for d in row['documents']}
 source=detail.x.read_json('SELECT coalesce(jsonb_agg(q),\'[]\') FROM (SELECT chunk_id,content FROM web_document_chunks WHERE chunk_id IN ('+','.join(detail.x.db.lit(d) for d in documents)+'))q')
 actual={d['chunk_id']:d['content'] for d in source}
 assert all(actual.get(key)==doc['content'] for key,doc in documents.items())
 for row in rows:
  contexts={a['field']:row['documents'] for a in row['assessments']}
  checked=detail.validate_assessments({'assessments':row['assessments']},expected,contexts)
  assert [a['verdict'] for a in checked]==[a['verdict'] for a in row['assessments']]
 replay=copy.deepcopy(job);replay['cached']=True;replay['original_cost']=replay.get('cost');replay['cost']={'total_usd':0,'estimated_krw':0}
 return expected,replay

class Handler(BaseHTTPRequestHandler):
 replay=None;expected=None;upstream=8000
 def log_message(self,fmt,*args):pass # Access query contains an invitation; do not log it.
 def reply(self,status,body,kind='application/json; charset=utf-8',headers=None):
  payload=json.dumps(body,ensure_ascii=False).encode() if kind.startswith('application/json') else body.encode()
  compressed='gzip' in self.headers.get('Accept-Encoding','') and len(payload)>1024
  if compressed:payload=gzip.compress(payload)
  self.send_response(status)
  if compressed:self.send_header('Content-Encoding','gzip');self.send_header('Vary','Accept-Encoding')
  self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(payload)));self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Robots-Tag','noindex, nofollow')
  for key,value in (headers or {}).items():self.send_header(key,value)
  self.end_headers();self.wfile.write(payload)
 def authorized(self):
  try:
   cookie=SimpleCookie(self.headers.get('Cookie',''));value=cookie.get('labfit_team');return value is not None and secrets.compare_digest(value.value,TOKEN)
  except Exception:return False
 def do_GET(self):
  parsed=urlsplit(self.path);query=parse_qs(parsed.query)
  access=query.get('access',[''])[0]
  if parsed.path=='/' and access and secrets.compare_digest(access,TOKEN):
   case=query.get('case',['sds'])[0];case=case if case in {'sds','rag'} else 'sds'
   return self.reply(303,'','text/plain',{'Location':'/?case='+case+'#/','Set-Cookie':'labfit_team='+TOKEN+'; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=86400'})
  if not self.authorized():return self.reply(403,'팀원에게 전달받은 촬영 링크로 접속해 주세요.','text/plain; charset=utf-8')
  path=unquote(parsed.path)
  if path=='/api/recommendations/'+self.replay['job_id']:return self.reply(200,self.replay)
  allowed=path in {'/','/index.html','/api/health','/api/labs','/api/collection'} or re.fullmatch(r'/api/labs/[A-Za-z0-9-]+(?:/papers)?',path) or (path.startswith(('/assets/','/images/')) and '..'not in path.split('/') and not any(part.startswith('.') for part in path.split('/') if part))
  if not allowed:return self.reply(404,{'error':'페이지 없음'})
  upstream=http.client.HTTPConnection('127.0.0.1',self.upstream,timeout=30)
  try:
   upstream.request('GET',self.path,headers={'Host':'127.0.0.1:'+str(self.upstream)})
   response=upstream.getresponse();payload=response.read()
   if path=='/api/labs' and response.status==200:
    catalog=json.loads(payload)
    for lab in catalog['labs']:
     lab['detailsDeferred']=True
     lab['sourceDocuments']=lab['sourceDocuments'][:1]
     lab['rawDocuments']=[];lab['currentMembers']=[];lab['careerReferences']=[]
     lab['paperExamples']=[{k:v for k,v in paper.items() if k!='abstract'} for paper in lab['paperExamples']]
    payload=json.dumps(catalog,ensure_ascii=False).encode()
   compressed='gzip' in self.headers.get('Accept-Encoding','') and len(payload)>1024
   if compressed:payload=gzip.compress(payload)
   self.send_response(response.status)
   if compressed:self.send_header('Content-Encoding','gzip');self.send_header('Vary','Accept-Encoding')
   self.send_header('Cache-Control','private, max-age=3600' if path.startswith('/assets/') else 'no-store')
   self.send_header('Content-Type',response.getheader('Content-Type','application/octet-stream'));self.send_header('Content-Length',str(len(payload)));self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Robots-Tag','noindex, nofollow');self.end_headers();self.wfile.write(payload)
  except OSError:self.reply(503,{'error':'서버 연결 확인'})
  finally:upstream.close()
 def do_POST(self):
  if not self.authorized():return self.reply(403,{'error':'촬영 링크로 접속 필요'})
  if urlsplit(self.path).path!='/api/recommendations':return self.reply(405,{'error':'허용되지 않는 요청'})
  origin=self.headers.get('Origin')
  if origin and urlsplit(origin).netloc!=self.headers.get('Host'):return self.reply(403,{'error':'요청 출처 확인'})
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=65536:raise ValueError('입력 크기 확인')
   if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('JSON 요청 필요')
   profile=json.loads(self.rfile.read(size)).get('profile');items=detail.detail_inputs(profile,LABELS)
   if not items:return self.reply(200,{'status':'completed','job_id':'0'*64,'total':0,'completed':0,'errors':0,'results':[],'cached':True})
   if profile['course']!='학부 인턴' or items!=self.expected:return self.reply(422,{'error':'촬영용 링크에서는 준비된 RAG 상세 입력 사용'})
   return self.reply(200,self.replay)
  except (ValueError,AttributeError,TypeError,UnicodeDecodeError):return self.reply(400,{'error':'입력 형식 확인'})

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8001);parser.add_argument('--upstream',type=int,default=8000);args=parser.parse_args()
 Handler.expected,Handler.replay=load_replay();Handler.upstream=args.upstream
 print('Recording gateway: http://127.0.0.1:'+str(args.port),flush=True)
 ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
if __name__=='__main__':main()
