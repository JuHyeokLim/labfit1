#!/usr/bin/env python3
"""Project-local PostgreSQL, using psql (no Python driver or external service).
python3 scripts/db.py setup|start|stop|status|import|verify|list|shell|query SQL
"""
import argparse
import getpass
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlsplit,parse_qs,unquote

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/'.local'
PGDATA=LOCAL/'postgres'
SOCKET=Path('/tmp')/('labfit-pg-'+hashlib.sha256(str(ROOT).encode()).hexdigest()[:10])
PORT='55432'
DB='labfit'
DATA=ROOT/'data/collection'
RUNTIME=LOCAL/'pg-runtime'
_postgres=shutil.which('postgres')
KEG=Path(_postgres).resolve().parents[1] if _postgres else None
RUNTIME_BIN=RUNTIME/'Cellar'/KEG.parent.name/KEG.name/'bin' if KEG else Path('/nonexistent/labfit-postgres-bin')

def pgtool(name):
    local=RUNTIME_BIN/name
    return str(local) if local.exists() else name

def prepare_runtime():
    # Relocatable private copy: preserve the installed system and repair its missing
    # compiled share/lib layout only inside this project's ignored runtime folder.
    installed=Path(shutil.which('postgres')).resolve().parents[1]
    share=installed/'share/postgresql'
    if not (share/'postgres.bki').exists():return
    RUNTIME_BIN.mkdir(parents=True,exist_ok=True)
    for name in ['postgres','initdb','pg_ctl','psql']:
        destination=RUNTIME_BIN/name
        if not destination.exists():shutil.copy2(installed/'bin'/name,destination)
    for directory,target in [('share/postgresql@17',share),('lib/postgresql@17',installed/'lib/postgresql')]:
        link=RUNTIME/directory
        link.parent.mkdir(parents=True,exist_ok=True)
        if not link.exists():link.symlink_to(target,target_is_directory=True)

def command(args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)

def connection_env():
    env=os.environ.copy()
    if env.get('DATABASE_URL'):
        value=urlsplit(env['DATABASE_URL'])
        if value.scheme not in {'postgres','postgresql'}:raise ValueError('DATABASE_URL must be PostgreSQL')
        params=parse_qs(value.query)
        env['PGHOST']=params.get('host',[value.hostname or env.get('PGHOST','localhost')])[0]
        env['PGPORT']=params.get('port',[str(value.port or env.get('PGPORT','5432'))])[0]
        env['PGUSER']=params.get('user',[unquote(value.username) if value.username is not None else env.get('PGUSER','postgres')])[0]
        if value.password is not None:env['PGPASSWORD']=unquote(value.password)
        env['PGDATABASE']=unquote(value.path.lstrip('/') or 'postgres')
        names={'sslmode':'PGSSLMODE','sslrootcert':'PGSSLROOTCERT','sslcert':'PGSSLCERT','sslkey':'PGSSLKEY','channel_binding':'PGCHANNELBINDING','connect_timeout':'PGCONNECT_TIMEOUT','options':'PGOPTIONS','target_session_attrs':'PGTARGET_SESSION_ATTRS'}
        for key,name in names.items():
            if key in params:env[name]=params[key][0]
        env.setdefault('PGCONNECT_TIMEOUT','15')
    return env

def connection_args(database=DB):
    if os.environ.get('DATABASE_URL'):return []
    return ['-h',str(SOCKET),'-p',PORT,'-U',getpass.getuser(),'-d',database]

def psql(sql=None, database=DB, tuples=False, interactive=False):
    args=[pgtool('psql'),'-X',*connection_args(database),'-v','ON_ERROR_STOP=1']
    if tuples:args+=['-At']
    if interactive:return command(args,env=connection_env())
    return command(args,input=sql,capture_output=True,env=connection_env()).stdout.strip()

def start():
    if os.environ.get('DATABASE_URL'):
        psql('SELECT 1;',tuples=True)
        return
    if not (PGDATA/'PG_VERSION').exists():
        raise RuntimeError('Run python3 scripts/db.py setup first')
    SOCKET.mkdir(mode=0o700,exist_ok=True)
    SOCKET.chmod(0o700)
    if subprocess.run([pgtool('pg_ctl'),'-D',str(PGDATA),'status'],capture_output=True).returncode:
        command([pgtool('pg_ctl'),'-D',str(PGDATA),'-l',str(LOCAL/'postgres.log'),'-w','-t','30','start'])

def setup():
    if os.environ.get('DATABASE_URL'):
        for migration in sorted((ROOT/'db').glob('[0-9]*.sql')):psql(migration.read_text())
        print('Remote schema ready')
        return
    LOCAL.mkdir(exist_ok=True)
    prepare_runtime()
    if not (PGDATA/'PG_VERSION').exists():
        args=[pgtool('initdb'),'-D',str(PGDATA),'--encoding=UTF8','--locale=C','--auth-local=trust','--auth-host=scram-sha-256']
        # Some Homebrew layouts keep resources inside the keg instead of the compiled sharedir.
        share=Path(shutil.which('initdb')).resolve().parents[1]/'share/postgresql'
        if (share/'postgres.bki').exists():args+=['-L',str(share)]
        command(args)
        with (PGDATA/'postgresql.conf').open('a') as f:
            f.write(f"\n# Labfit project-local cluster (private Unix socket, no TCP).\nlisten_addresses = ''\nport = {PORT}\nunix_socket_directories = '{SOCKET}'\nunix_socket_permissions = 0700\n")
    start()
    if psql("SELECT 1 FROM pg_database WHERE datname='labfit'",database='postgres',tuples=True)!='1':
        psql('CREATE DATABASE labfit;',database='postgres')
    for migration in sorted((ROOT/'db').glob('[0-9]*.sql')):
        psql(migration.read_text())
    print('Schema ready:',DB,'socket:',SOCKET)

def read(name):return json.loads((DATA/name).read_text())
def lit(value):
    if value is None:return 'NULL'
    if isinstance(value,bool):return 'TRUE' if value else 'FALSE'
    if isinstance(value,int):return str(value)
    if isinstance(value,(dict,list)):return "'"+json.dumps(value,ensure_ascii=False).replace("'","''")+"'::jsonb"
    if '\x00' in value:raise ValueError('NUL in SQL text')
    return "'"+str(value).replace("'","''")+"'"

def upsert(table,key,record):
    columns=list(record)
    updates=', '.join(f'{c}=EXCLUDED.{c}' for c in columns if c!=key)
    return f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join(lit(record[c]) for c in columns)}) ON CONFLICT ({key}) DO UPDATE SET {updates};"

def tree_module():
    spec=importlib.util.spec_from_file_location('collector',ROOT/'scripts/collect-roster.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def readable_html(html):
    m=tree_module();tree=m.Tree(html).root
    skip={'head','script','style','noscript','svg','nav','header','footer'}
    blocks={'h1','h2','h3','h4','p','li','tr','div','section','article','br'}
    def walk(n):
        if n.tag in skip:return ''
        text=' '.join(walk(c) if isinstance(c,m.Node) else c for c in n.children)
        return ('\n'+text+'\n') if n.tag in blocks else text
    nodes=list(tree.nodes())
    main=next((n for n in nodes if n.tag=='main'),None) or next((n for n in nodes if n.tag=='body'),tree)
    extracted=walk(main)
    # Some legacy pages place substantive sections after a premature </body>.
    # Preserve that source text rather than dropping it with the empty body.
    if len(extracted.strip())<100:
        fallback=walk(tree)
        if len(fallback.strip())>len(extracted.strip()):extracted=fallback
    lines=[' '.join(line.split()) for line in extracted.splitlines()]
    # PostgreSQL text cannot contain NUL; original HTML/hash remains unchanged on disk.
    return '\n'.join(line for line in lines if line).replace('\x00','')

def chunks(text,size=800,overlap=100):
    position=0
    while position<len(text):
        end=min(position+size,len(text))
        if end<len(text):
            boundary=text.rfind('\n',position+400,end)
            if boundary>position:end=boundary
        value=text[position:end].strip()
        if value:yield value
        if end==len(text):break
        position=end-overlap

def key(url):
    u=urlsplit(url);return u.netloc.lower().removeprefix('www.')+u.path.rstrip('/')

def build_payload():
    registry=read('research-group-directory.json');reviews=read('review-items.json')
    by_name={r['pi_name']:r for r in registry}
    mappings={};taken=set()
    for review in reviews:
        if review['issue']!='SHARED_LAB_OR_GROUP_REVIEW':continue
        group=[by_name[name.strip()] for name in review['name'].split(' · ')]
        assert all(r['lab_name'] for r in group)
        assert len({r['lab_name'] for r in group})==1
        mappings['lab-'+review['id']]={'rows':group,'status':'REVIEW_REQUIRED'}
        taken.update(r['group_id'] for r in group)
    for r in registry:
        if r['group_id'] not in taken and r['lab_name']:
            mappings['lab-'+r['group_id']]={'rows':[r],'status':'IDENTIFIED'}
    resolutions=read('roster-resolutions.json') if (DATA/'roster-resolutions.json').exists() else None
    if resolutions:
        indexed={r['group_id']:r for r in registry}
        mappings={lab['lab_id']:{'rows':[indexed[pid] for pid in lab['professor_ids']],
            'status':lab['identity_status'],'resolved':lab} for lab in resolutions['labs']}
    # A candidate with no official lab name remains in the professor/candidate tables.
    manifests=read('sources.json')
    checks={key(r['requested_url']):r for r in read('homepage-checks.json')}
    review_meta={}
    if resolutions:
        review_meta={r['key']:r for r in json.loads((DATA/'roster-review/manifest.json').read_text()) if r['status']=='FETCHED'}
        for r in review_meta.values():
            value={**r,'snapshot':r['local_path']}
            checks.setdefault(key(r['url']),value)
            checks.setdefault(key(r['final_url']),value)
    sql=['BEGIN;','SET LOCAL standard_conforming_strings = on;']
    if resolutions:
        # Membership changes are limited to this explicit, evidence-reviewed roster.
        ids=','.join(lit(r['group_id']) for r in registry)
        sql.append(f'DELETE FROM lab_professors WHERE professor_id IN ({ids});')
    for r in registry:
        sql.append(upsert('professors','professor_id',{
            'professor_id':r['group_id'],'name':r['pi_name'],'roles':r['roles'],'categories':r['categories'],
            'photo_url':r['professor_photo_url'],'research_text':r['research_text'],
            'source_urls':r['source_urls'],'identity_evidence':r['identity_evidence']}))
        sql.append(upsert('research_group_candidates','professor_id',{
            'professor_id':r['group_id'],'homepage_url':r['homepage_url'],'homepage_status':r['homepage_status'],
            'lab_name':r['lab_name'],'raw_record':r}))
    for lab_id,mapping in mappings.items():
        r=mapping['rows'][0]
        resolved=mapping.get('resolved',{})
        sql.append(upsert('labs','lab_id',{'lab_id':lab_id,'lab_name':resolved.get('lab_name',r['lab_name']),'lab_url':resolved.get('lab_url',r['homepage_url']),
            'source_url':resolved.get('source_url',r['lab_name_source_url']),'identity_status':mapping['status']}))
        for p in mapping['rows']:
            sql.append(f"INSERT INTO lab_professors(lab_id,professor_id,relation_status,source_url,evidence,group_url) VALUES ({lit(lab_id)},{lit(p['group_id'])},{lit('REVIEW_REQUIRED' if mapping['status']=='REVIEW_REQUIRED' else 'OFFICIAL_LINK')},{lit(resolved.get('source_url',p['lab_name_source_url']))},{lit(resolved.get('evidence',[]))},{lit(p['homepage_url'])}) ON CONFLICT(lab_id,professor_id) DO UPDATE SET relation_status=EXCLUDED.relation_status,source_url=EXCLUDED.source_url,evidence=EXCLUDED.evidence,group_url=EXCLUDED.group_url;")
    if resolutions:
        for old,new in resolutions.get('superseded_lab_ids',{}).items():
            # Do not discard later manually curated facts. Stop for an explicit data migration instead.
            predicates=' OR '.join(f'EXISTS(SELECT 1 FROM {table} WHERE lab_id={lit(old)})' for table in ['lab_topics','lab_members','lab_papers','lab_recruitment'])
            sql.append(f"DO $$ BEGIN IF {predicates} THEN RAISE EXCEPTION 'Structured facts exist in superseded lab; migration required'; END IF; END $$;")
            sql.append(f'UPDATE documents SET lab_id={lit(new)} WHERE lab_id={lit(old)};')
            sql.append(f'DELETE FROM labs WHERE lab_id={lit(old)};')
    topic_text=(ROOT/'src/taxonomy.js').read_text()
    topics=re.findall(r"\['([^']+)','([^']+)'\]",topic_text)
    assert len(topics)==12
    for i,(label,description) in enumerate(topics,1):
        sql.append(upsert('topic_definitions','topic_id',{'topic_id':i,'label':label,'description':description}))
    for r in read('faculty-candidates.json'):
        sql.append(upsert('collection_audit','candidate_id',{'candidate_id':r['candidate_id'],'inclusion_status':r['status'],'raw_record':r}))
    for r in reviews:
        row={'review_id':r['id'],'issue':r['issue'],'names':r['name'],'detail':r['detail'],'status':r.get('status','OPEN')}
        if r.get('resolution'):
            row.update(resolution=r['resolution'],resolved_at=resolutions['checked_date']+'T00:00:00+09:00')
        sql.append(upsert('collection_review','review_id',row))
    snapshots={};doc_count=0;missing=[];empty=[]
    def add_snapshot(url,path,stamp,sha,kind):
        path=ROOT/path
        if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError(f'Source changed: {path.name}')
        sid=hashlib.sha256((url+'|'+sha).encode()).hexdigest()
        text=readable_html(path.read_text(errors='replace'))
        tree=tree_module().Tree(path.read_text(errors='replace')).root
        title=next((n.text() for n in tree.nodes() if n.tag=='title'),None)
        if sid not in snapshots:
            snapshots[sid]=text
            sql.append(upsert('source_snapshots','snapshot_id',{'snapshot_id':sid,'source_url':url,'fetched_at':stamp,
                'sha256':sha,'local_path':str(path.relative_to(ROOT)),'content':text,'source_kind':kind,'title':title}))
        return sid,text
    # Official reference pages only; do not ingest CSRankings publication data as lab facts.
    for filename,meta in manifests.items():
        if filename.endswith('.html') and not filename.startswith('csrankings'):
            add_snapshot(meta['url'],Path('data/collection/raw')/filename,meta['retrieved_at'],meta['sha256'],'OFFICIAL_DIRECTORY')
    for r in registry:
        check=checks.get(key(r['homepage_url']),{})
        if check.get('status')!='FETCHED':missing.append(r['pi_name']);continue
        sid,text=add_snapshot(check.get('final_url') or check['requested_url'],Path(check['snapshot']),check['checked_at'],check['sha256'],'LINKED_HOMEPAGE')
        if not text:
            empty.append(r['pi_name'])
            continue
        # Raw page chunks stay attached to the source professor, not an unverified shared lab.
        for index,chunk in enumerate(chunks(text)):
            doc_id=hashlib.sha256((r['group_id']+'|'+sid+'|'+str(index)).encode()).hexdigest()
            sql.append(upsert('documents','doc_id',{'doc_id':doc_id,'professor_id':r['group_id'],
                'snapshot_id':sid,'chunk_index':index,'chunk_type':'WEBPAGE_BODY','content':chunk}))
            doc_count+=1
    if resolutions:
        # Store only evidence pages used by the resolution, not failed URL guesses.
        evidence=[]
        for lab in resolutions['labs']:evidence.extend(lab['evidence'])
        for patch in resolutions['professor_overrides'].values():evidence.extend(patch['evidence'])
        for patch in resolutions['identity_resolutions'].values():evidence.extend(patch['evidence'])
        for source_key in sorted({e['snapshot_key'] for e in evidence}):
            meta=review_meta[source_key]
            kind='OFFICIAL_DIRECTORY' if source_key in {'ax-directory','cse-directory','hwang-official'} else 'LINKED_HOMEPAGE'
            add_snapshot(meta['final_url'],Path(meta['local_path']),meta['checked_at'],meta['sha256'],kind)
        # Relationship is now verified. Subgroup pages remain attributable to their source professor.
        sql.append('UPDATE documents d SET lab_id=lp.lab_id FROM lab_professors lp WHERE d.professor_id=lp.professor_id AND lp.relation_status=\'OFFICIAL_LINK\';')
    sql.append('COMMIT;')
    summary={'professors':len(registry),'labs':len(mappings),'lab_professors':sum(len(m['rows']) for m in mappings.values()),
        'identified_labs':sum(m['status']=='IDENTIFIED' for m in mappings.values()),
        'review_required_labs':sum(m['status']=='REVIEW_REQUIRED' for m in mappings.values()),
        'unmapped_professors':sum(not r['lab_name'] for r in registry),'source_snapshots':len(snapshots),
        'documents':doc_count,'homepage_missing':missing,'empty_body':empty,'topic_definitions':len(topics),'review_items':len(reviews),
        'open_review_items':sum(r.get('status','OPEN')=='OPEN' for r in reviews)}
    return '\n'.join(sql),summary

def import_data():
    start()
    command([sys.executable,str(ROOT/'scripts/verify-collection.py')])
    if (DATA/'roster-resolutions.json').exists():
        command([sys.executable,str(ROOT/'scripts/verify-roster-resolutions.py')])
    sql,summary=build_payload()
    psql(sql)
    LOCAL.mkdir(exist_ok=True)
    (LOCAL/'db-import-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(summary,ensure_ascii=False,indent=2))

def verify():
    expected=json.loads((LOCAL/'db-import-summary.json').read_text())
    for table in ['professors','labs','lab_professors','topic_definitions']:
        actual=int(psql(f'SELECT count(*) FROM {table}',tuples=True));assert actual==expected[table],(table,actual,expected[table])
    assert int(psql("SELECT count(*) FROM source_snapshots WHERE source_kind<>'PAPER_METADATA'",tuples=True))>=expected['source_snapshots']
    assert int(psql("SELECT count(*) FROM documents WHERE chunk_type<>'PAPER_ABSTRACT'",tuples=True))==expected['documents']
    actual=int(psql('SELECT count(*) FROM candidate_directory WHERE lab_id IS NULL',tuples=True))
    assert actual==expected['unmapped_professors']
    # All stored chunks must literally occur in their source snapshot.
    assert psql("SELECT count(*) FROM documents d JOIN source_snapshots s USING(snapshot_id) WHERE strpos(s.content,d.content)=0",tuples=True)=='0'
    # Validate collected facts without assuming the database must stay empty forever.
    assert psql("SELECT count(*) FROM lab_recruitment WHERE is_recruiting IS NOT NULL AND (source_url IS NULL OR quote IS NULL OR quote='')",tuples=True)=='0'
    assert psql("SELECT count(*) FROM lab_topics WHERE quote='' OR source_url=''",tuples=True)=='0'
    if psql("SELECT to_regclass('public.lab_profile_extractions') IS NOT NULL",tuples=True)=='t':
        assert psql("SELECT count(*) FROM lab_recruitment WHERE accepts_course IS NOT NULL AND (source_url IS NULL OR quote IS NULL OR quote='' OR evidence_kinds IS NULL OR cardinality(evidence_kinds)=0)",tuples=True)=='0'
        assert psql("SELECT count(*) FROM lab_fact_evidence e JOIN source_snapshots s USING(snapshot_id) WHERE coalesce(strpos(s.cleaned_content,e.quote),0)=0",tuples=True)=='0'
        assert psql("SELECT count(*) FROM lab_fact_evidence e WHERE NOT EXISTS(SELECT 1 FROM lab_webpages w WHERE w.lab_id=e.lab_id AND w.snapshot_id=e.snapshot_id)",tuples=True)=='0'
        assert psql("SELECT count(*) FROM lab_members WHERE (member_type='CURRENT' AND status<>coalesce(course,'CURRENT')) OR (member_type='ALUMNI' AND status<>'ALUMNI')",tuples=True)=='0'
    assert psql("SELECT count(*) FROM collection_audit WHERE inclusion_status LIKE 'EXCLUDED_%'",tuples=True)=='4'
    if (DATA/'roster-resolutions.json').exists():
        assert psql("SELECT count(*) FROM collection_review WHERE status='OPEN'",tuples=True)=='0'
        assert psql("SELECT count(*) FROM labs WHERE identity_status='REVIEW_REQUIRED'",tuples=True)=='0'
        assert psql("SELECT count(*) FROM documents WHERE lab_id IS NULL AND chunk_type<>'PAPER_ABSTRACT'",tuples=True)=='0'
        assert psql('SELECT count(*) FROM professors p LEFT JOIN lab_professors lp USING(professor_id) WHERE lp.lab_id IS NULL',tuples=True)=='0'
    print('PASS: database counts, unmapped candidates preserved, exact source/chunk provenance, unknown facts remain unknown, exclusions preserved')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['setup','start','stop','status','import','verify','list','shell','query','backup'])
    parser.add_argument('sql',nargs='?')
    a=parser.parse_args()
    if a.action=='setup':setup()
    elif a.action=='start':start()
    elif a.action=='stop':command([pgtool('pg_ctl'),'-D',str(PGDATA),'-m','fast','-w','stop'])
    elif a.action=='status':command([pgtool('pg_ctl'),'-D',str(PGDATA),'status'])
    elif a.action=='import':import_data()
    elif a.action=='verify':verify()
    elif a.action=='list':print(psql('SELECT name,lab_name,identity_status FROM candidate_directory ORDER BY name'))
    elif a.action=='shell':psql(interactive=True)
    elif a.action=='backup':
        target=LOCAL/'backups'/datetime.now(ZoneInfo('Asia/Seoul')).strftime('labfit-%Y%m%d-%H%M%S.dump')
        target.parent.mkdir(exist_ok=True)
        command([pgtool('pg_dump'),*connection_args(),'-Fc','--no-owner','--no-acl','-f',str(target)],env=connection_env())
        print('Backup saved:',target)
    elif a.action=='query':
        if not a.sql:parser.error('query requires SQL')
        print(psql(a.sql))

if __name__=='__main__':
    try:main()
    except subprocess.CalledProcessError as e:
        print(e.stderr or str(e),file=sys.stderr);sys.exit(1)
