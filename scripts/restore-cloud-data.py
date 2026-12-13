#!/usr/bin/env python3
"""Restore into an EMPTY PostgreSQL database and verify every table count and vector dimension."""
import argparse,hashlib,importlib.util,json,os,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py');db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
def verify(manifest):
 actual={table:int(db.psql('SELECT count(*) FROM public."'+table.replace('"','""')+'"',tuples=True)) for table in manifest['tables']}
 assert actual==manifest['tables'],'Restored table counts differ from export'
 assert db.psql('SELECT count(*) FROM web_chunk_embeddings WHERE vector_dims(embedding)<>1536',tuples=True)=='0','Embedding dimension mismatch'
 assert db.psql('SELECT count(*) FROM web_document_chunks c JOIN source_snapshots s USING(snapshot_id) WHERE substring(s.cleaned_content FROM c.start_char+1 FOR c.end_char-c.start_char)<>c.content',tuples=True)=='0','Chunk/source mismatch'
 return actual

def restore(folder,verify_only=False,source_root=ROOT):
 if not os.environ.get('DATABASE_URL'):raise RuntimeError('DATABASE_URL is required; never restores over the local default DB')
 manifest=json.loads((folder/'manifest.json').read_text())
 for name,info in manifest['files'].items():
  if name not in {'labfit.dump','source-files.tar.gz'}:raise ValueError('Unexpected export file')
  assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==info['sha256'],'Export checksum mismatch'
 if not verify_only:
  existing=int(db.psql("SELECT count(*) FROM pg_tables WHERE schemaname='public'",tuples=True))
  if existing:raise RuntimeError('Target database is not empty; restore into a new empty database')
  # pg_restore receives only the database name in argv; credentials stay in env.
  env=db.connection_env()
  db.command([db.pgtool('pg_restore'),'--no-owner','--no-acl','--single-transaction','--exit-on-error','--dbname',env['PGDATABASE'],str(folder/'labfit.dump')],env=env,capture_output=True)
  with tarfile.open(folder/'source-files.tar.gz','r:gz') as archive:
   for member in archive.getmembers():
    target=(source_root/member.name).resolve()
    if not member.isfile() or not target.is_relative_to(source_root.resolve()) or target.name.startswith('.env'):raise ValueError('Unsafe source archive')
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(archive.extractfile(member).read())
 result=verify(manifest)
 print(json.dumps({'verified_tables':len(result),'labs':result['labs'],'papers':result['papers'],'vectors':result['web_chunk_embeddings'],'chunks_verified':True},ensure_ascii=False))

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--input',type=Path,default=ROOT/'deploy/data');parser.add_argument('--verify-only',action='store_true');parser.add_argument('--source-root',type=Path,default=ROOT);args=parser.parse_args();restore(args.input,args.verify_only,args.source_root.resolve())
if __name__=='__main__':main()
