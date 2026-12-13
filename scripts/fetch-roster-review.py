#!/usr/bin/env python3
"""Download targeted official evidence for roster resolution. Does not modify DB."""
import concurrent.futures
import hashlib
import importlib.util
import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/collection/roster-review'
OUT.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py')
db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
URLS={
 'cse-directory':'https://cse.postech.ac.kr/csepostech/people/faculty.do',
 'cv-faculty':'https://cvlab.postech.ac.kr/page/members',
 'cg-team':'https://cg.postech.ac.kr/ourteam',
 'caos-team':'https://www.caos.postech.ac.kr/ourteam',
 'mip-members':'https://mip.postech.ac.kr/members',
 'hwang-official':'https://postech.ac.kr/kor/research-industry-academia/researcher-search.do?id=6b6d785944d0b63e339c6ee33809e6bb&mode=view',
 'cv-home':'https://cvlab.postech.ac.kr/',
 'cv-members':'https://cvlab.postech.ac.kr/members/',
 'mip-home':'https://mip.postech.ac.kr/',
 'cg-home':'https://cg.postech.ac.kr/',
 'cg-people':'https://cg.postech.ac.kr/people/',
 'ml-home':'https://ml.postech.ac.kr/home.html',
 'ml-people':'https://ml.postech.ac.kr/people.html',
 'sangdon':'https://sangdon.github.io/',
 'dongwoo':'https://dongwookim-ml.github.io/',
 'pl-members':'https://www.pl-lab.org/members',
 'caos-home':'https://caos.postech.ac.kr/',
 'caos-people':'https://caos.postech.ac.kr/people',
 'hwang-profile':'https://hjhwang.postech.ac.kr/hjhwang/index.do',
 'hwang-members':'https://hjhwang.postech.ac.kr/hjhwang/mem/member.do',
 'han-profile':'https://wscrony.github.io/',
 'han-team':'https://dslab.postech.ac.kr/team/',
 'ax-directory':'https://ax.postech.ac.kr/ax/res/research_area.do',
 'lst':'https://www.lstlab.org/',
 'lst-people':'https://www.lstlab.org/people/index.html',
 'cnmd':'https://cnmd.postech.ac.kr/',
 'biophotonics':'https://sites.google.com/site/bmoptics5/',
 'jongmin':'https://jkimlab.postech.ac.kr/',
 'sbi':'https://sbi.postech.ac.kr/',
 'sbi-professor':'https://sbi.postech.ac.kr/professor.htm',
 'sbl':'https://sbl.postech.ac.kr/',
 'sds':'https://sds.postech.ac.kr/',
 'logistics':'https://plogistics.postech.ac.kr/',
 'minseok':'https://sites.google.com/view/choiminseok',
 'jaehun':'https://sites.google.com/view/jaehunjung',
}
def fetch(pair):
 name,url=pair;meta=OUT/(name+'.json');path=OUT/(name+'.html')
 if meta.exists():
  cached=json.loads(meta.read_text())
  if cached['status']=='FETCH_FAILED' or path.exists():return cached
 result=subprocess.run(['curl','-fLsS','--connect-timeout','8','--max-time','30','-w','%{url_effective}',url,'-o',str(path)],capture_output=True,text=True)
 record={'key':name,'url':url,'final_url':result.stdout.strip(),'checked_at':datetime.now(ZoneInfo('Asia/Seoul')).isoformat(),'status':'FETCHED' if result.returncode==0 else 'FETCH_FAILED'}
 if result.returncode==0:
  data=path.read_bytes();text=db.readable_html(data.decode('utf-8',errors='replace'))
  (OUT/(name+'.txt')).write_text(text)
  record.update(sha256=hashlib.sha256(data).hexdigest(),local_path=str(path.relative_to(ROOT)),text_path=str((OUT/(name+'.txt')).relative_to(ROOT)))
  tree=db.tree_module().Tree(data.decode('utf-8',errors='replace')).root
  record['links']=[{'text':n.text()[:100],'url':db.tree_module().urljoin(record['final_url'],n.attrs['href'])} for n in tree.nodes() if n.tag=='a' and n.attrs.get('href')]
 else:record['error']=result.stderr.strip()
 meta.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
 return record
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 results=list(pool.map(fetch,URLS.items()))
(OUT/'manifest.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
for r in results:print(r['key'],r['status'],r.get('final_url'))
