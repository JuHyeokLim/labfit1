#!/usr/bin/env python3
"""Fetch only source-listed homepages; preserve failures for review (no AI inference)."""
import concurrent.futures
import hashlib
import importlib.util
import json
import re
import subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit

spec = importlib.util.spec_from_file_location('collector', __file__.replace('check-roster-links.py','collect-roster.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
OUT = m.OUT
CACHE = m.RAW / 'homepages'
CACHE.mkdir(exist_ok=True)
official = json.loads((OUT/'gsai-faculty.json').read_text())
cs = json.loads((OUT/'csrankings-candidates.json').read_text())
directory = json.loads((OUT/'research-group-directory.json').read_text()) if (OUT/'research-group-directory.json').exists() else []
urls = sorted({r['homepage_url'] for r in official+cs+directory if r['homepage_url']})


def fetch(url):
    key = hashlib.sha256(url.encode()).hexdigest()[:16]
    meta = CACHE/(key+'.json')
    if meta.exists():
        return json.loads(meta.read_text())
    row = {'requested_url': url, 'checked_at': datetime.now(ZoneInfo('Asia/Seoul')).isoformat()}
    if '@' in urlsplit(url).path:
        row.update(status='INVALID_SOURCE_LINK', error='Official homepage attribute contains an email, not a web page')
    else:
        p = CACHE/(key+'.html')
        cmd = ['curl','-fLsS','--connect-timeout','8','--max-time','25','--max-filesize','6000000','-A','Labfit-course-research/1.0','-w','%{url_effective}\n%{http_code}',url,'-o',str(p)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        parts = result.stdout.strip().splitlines()
        row.update(final_url=parts[0] if parts else url, http_status=parts[-1] if len(parts)>1 else '', curl_code=result.returncode)
        if result.returncode:
            row.update(status='FETCH_FAILED', error=result.stderr.strip())
        else:
            html = p.read_text(errors='replace')
            tree = m.Tree(html).root
            title = next((n.text() for n in tree.nodes() if n.tag=='title'), '')
            row.update(status='FETCHED', title=title, snapshot=str(p.relative_to(m.ROOT)), sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            links=[]
            for n in tree.nodes():
                if n.tag=='a' and n.attrs.get('href') and re.search(r'lab|laborator|연구실|research|people|member|professor|faculty|about', n.text()+' '+n.attrs['href'], re.I):
                    links.append({'text':n.text()[:160],'url':m.urljoin(row['final_url'],n.attrs['href'])})
            row['relevant_links']=links[:100]
    m.save_json(meta,row)
    return row


with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    results=[]
    for row in pool.map(fetch,urls):
        results.append(row)
        print(row['status'], row['requested_url'], row.get('title','')[:80], flush=True)
m.save_json(OUT/'homepage-checks.json',results)
