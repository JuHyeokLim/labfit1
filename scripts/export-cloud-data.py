#!/usr/bin/env python3
"""Export all DB tables/vectors and referenced source files. Never export .env or API keys."""
import argparse,hashlib,importlib.util,json,os,tarfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py');db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
def counts():
 tables=json.loads(db.psql("SELECT json_agg(tablename ORDER BY tablename) FROM pg_tables WHERE schemaname='public'",tuples=True))
 return {table:int(db.psql('SELECT count(*) FROM public."'+table.replace('"','""')+'"',tuples=True)) for table in tables}
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=ROOT/'deploy/data');args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
 before=counts();temporary=out/'labfit.dump.tmp';target=out/'labfit.dump'
 db.command([db.pgtool('pg_dump'),*db.connection_args(),'-Fc','--no-owner','--no-acl','-f',str(temporary)],env=db.connection_env());temporary.replace(target)
 paths=json.loads(db.psql("SELECT coalesce(json_agg(DISTINCT local_path),'[]') FROM source_snapshots WHERE local_path IS NOT NULL",tuples=True))
 missing=[];included=[]
 with tarfile.open(out/'source-files.tar.gz','w:gz') as archive:
  for value in sorted(paths):
   file=(ROOT/value).resolve()
   if not file.is_relative_to(ROOT) or file.name.startswith('.env'):raise ValueError('Unsafe source path')
   if not file.is_file():missing.append(value);continue
   relative=file.relative_to(ROOT).as_posix();archive.add(file,arcname=relative,recursive=False);included.append(relative)
 after=counts();assert before==after,'DB changed during export; rerun'
 manifest={'exported_at':datetime.now(ZoneInfo('Asia/Seoul')).isoformat(),'postgres_version':db.psql('SHOW server_version',tuples=True),'vector_version':db.psql("SELECT extversion FROM pg_extension WHERE extname='vector'",tuples=True),'tables':after,'source_files':len(included),'missing_source_files':missing,'files':{name:{'bytes':(out/name).stat().st_size,'sha256':hashlib.sha256((out/name).read_bytes()).hexdigest()} for name in ['labfit.dump','source-files.tar.gz']}}
 (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'output':str(out),'tables':len(after),'labs':after['labs'],'papers':after['papers'],'vectors':after['web_chunk_embeddings'],'source_files':len(included),'missing_source_files':len(missing),'archive_bytes':sum(item['bytes'] for item in manifest['files'].values())},ensure_ascii=False))
if __name__=='__main__':main()
