#!/usr/bin/env python3
"""Start the real app against hosted PostgreSQL. No recording-only gateway."""
import importlib.util,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py');db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
def main():
 if not os.environ.get('DATABASE_URL'):raise RuntimeError('Set DATABASE_URL in the cloud service environment')
 if not os.environ.get('OPENAI_API_KEY'):raise RuntimeError('Set OPENAI_API_KEY in the cloud service environment')
 if not os.environ.get('LABFIT_ACCESS_PASSWORD') and os.environ.get('LABFIT_ALLOW_PUBLIC_ACCESS')!='1':raise RuntimeError('Set LABFIT_ACCESS_PASSWORD for team access')
 for attempt in range(20):
  try:db.psql('SELECT 1;',tuples=True);break
  except Exception:
   if attempt==19:raise RuntimeError('Cloud PostgreSQL is not reachable') from None
   time.sleep(2)
 exists=db.psql("SELECT to_regclass('public.labs') IS NOT NULL",tuples=True)=='t'
 if not exists:
  if os.environ.get('LABFIT_RESTORE_ON_START')!='1':raise RuntimeError('Empty DB: restore deploy/data/labfit.dump first, or set LABFIT_RESTORE_ON_START=1')
  subprocess.run([sys.executable,str(ROOT/'scripts/restore-cloud-data.py')],check=True)
 required=db.psql("SELECT extname FROM pg_extension WHERE extname='vector'",tuples=True)
 if required!='vector':raise RuntimeError('pgvector extension is required')
 (ROOT/'.local').mkdir(exist_ok=True)
 port=os.environ.get('PORT','8000')
 os.execv(sys.executable,[sys.executable,str(ROOT/'scripts/server.py'),'--host','0.0.0.0','--port',port])
if __name__=='__main__':main()
