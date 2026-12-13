#!/usr/bin/env python3
"""Restore publication venues from cached metadata and own-lab publication entries. No network/LLM."""
import argparse,importlib.util,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.local/crawler-deps'))
from bs4 import BeautifulSoup
spec=importlib.util.spec_from_file_location('db',ROOT/'scripts/db.py');db=importlib.util.module_from_spec(spec);spec.loader.exec_module(db)
ALIASES={
 'CVPR':['Computer Vision and Pattern Recognition'],
 'ICCV':['International Conference on Computer Vision'],
 'ECCV':['European Conference on Computer Vision'],
 'NeurIPS':['Neural Information Processing Systems'],
 'ICML':['International Conference on Machine Learning'],
 'ICLR':['International Conference on Learning Representations'],
 'ACL':['Annual Meeting of the Association for Computational Linguistics','Proceedings of the conference - Association for Computational Linguistics. Meeting'],
 'EMNLP':['Conference on Empirical Methods in Natural Language Processing'],
 'NAACL':['North American Chapter of the Association for Computational Linguistics'],
 'AAAI':['AAAI Conference on Artificial Intelligence'],
 'WACV':['Winter Conference on Applications of Computer Vision'],
 'KDD':['Knowledge Discovery and Data Mining'],
 'SIGIR':['Research and Development in Information Retrieval'],
 'CHI':['CHI Conference on Human Factors in Computing Systems'],
 'ICRA':['International Conference on Robotics and Automation'],
 'IROS':['International Conference on Intelligent Robots and Systems'],
 'CoRL':['Conference on Robot Learning'],
 'AISTATS':['Artificial Intelligence and Statistics'],
 'JMLR':['Journal of Machine Learning Research'],
 'TMLR':['Transactions on Machine Learning Research'],
 'IMWUT':['Interactive Mobile Wearable and Ubiquitous Technologies'],
 'ICDE':['International Conference on Data Engineering'],
 'VLDB':['Proceedings of the VLDB Endowment'],
 'ICDM':['International Conference on Data Mining']}
def norm(s):return re.sub(r'[^a-z0-9가-힣]','',str(s).lower())
def label(name):
 if norm(name) in {'lecturenotesincomputerscience','leibnizinternationalproceedingsininformatics'}:return None
 # Findings and workshops are distinct venues, never inflate main-conference counts.
 if re.search(r'findings|workshop|companion',name,re.I):return name
 for short,names in ALIASES.items():
  if re.search(r'(?<!\w)'+re.escape(short)+r'(?!\w)',name,re.I) or any(norm(n) in norm(name) for n in names):return short
 return name

def resolve_location(work):
 candidates=[]
 for loc in [work.get('primary_location') or {},*(work.get('locations')or[])]:
  src=loc.get('source')or{}
  if src.get('type') in {'journal','conference'} and not re.search(r'arxiv|biorxiv|medrxiv|ssrn|research\s*square',src.get('display_name',''),re.I):
   candidates.append((loc.get('version')=='publishedVersion',loc.get('is_published') is True,src,loc))
 if not candidates:return None
 _,_,src,loc=max(candidates,key=lambda x:x[:2])
 return {'venue':src['display_name'],'type':'PUBLISHED','method':'OPENALEX_LOCATION','source':loc.get('landing_page_url')or work['id'],'quote':src['display_name'],'source_id':src.get('id')}

def main():
 args=argparse.ArgumentParser();args.add_argument('--dry-run',action='store_true');dry=args.parse_args().dry_run
 if not dry:db.psql((ROOT/'db/008_paper_venues.sql').read_text())
 papers=json.loads(db.psql("SELECT coalesce(json_agg(q),'[]') FROM (SELECT p.*, (SELECT json_agg(DISTINCT lp.lab_id) FROM professor_papers pp JOIN lab_professors lp USING(professor_id) WHERE pp.paper_id=p.paper_id) AS labs FROM papers p)q",tuples=True))
 pages=json.loads(db.psql("SELECT json_agg(q) FROM (SELECT s.snapshot_id,s.source_url,s.local_path,json_agg(DISTINCT w.lab_id) labs FROM source_snapshots s JOIN lab_webpages w USING(snapshot_id) WHERE w.status='SAVED' GROUP BY s.snapshot_id)q",tuples=True))
 state=json.loads((ROOT/'.local/openalex/state.json').read_text());works=state['works']
 titles={norm(p['title']) for p in papers if len(norm(p['title']))>25}
 journal_names={((w.get('primary_location')or{}).get('source')or{}).get('display_name') for w in works.values() if ((w.get('primary_location')or{}).get('source')or{}).get('type')=='journal'}
 journal_names={n for n in journal_names if n and len(norm(n))>15 and not re.search(r'arxiv|ssrn|biorxiv|medrxiv',n,re.I)}
 parsed={};updates=[];counts={};examples=[]
 for paper in papers:
  work=works.get(paper.get('openalex_id'),{})
  found=resolve_location(work) if work else None
  old=paper['venue']or''
  repository=((work.get('primary_location')or{}).get('source')or{}).get('type')=='repository'
  if not found and (work or not old):
   title=norm(paper['title'])
   matches=[]
   for page in pages:
    if not set(page['labs']).intersection(paper['labs']or[]):continue
    key=page['snapshot_id']
    if key not in parsed:
     file=ROOT/(page['local_path']or'')
     if not file.is_file() or file.suffix.lower()not in {'.html','.htm'}:parsed[key]=[];continue
     soup=BeautifulSoup(file.read_text(errors='replace'),'lxml')
     for tag in soup(['script','style','nav','header','footer']):tag.decompose()
     parsed[key]=[(node, norm(str(node))) for node in soup.find_all(string=True) if str(node).strip()]
    for node,node_text in parsed[key]:
     if len(title)<26 or title not in node_text:continue
     for element in list(node.parents)[:5]:
      if element.name not in {'p','li','tr','article','div'}:continue
      text=element.get_text(' ',strip=True);nt=norm(text)
      if len(text)>1600 or sum(t in nt for t in titles)>1:break
      # Ignore under-review entries and workshops even if they mention a main conference.
      if re.search(r'\breferences\b|under review|submitted|preprint|workshop|companion|@|"[^"]+".{0,100}"[^"]+"|\bat\s+(?:NeurIPS|ICML|ICLR)|\b(?:NeurIPS|ICML|ICLR)\s+workshop',text,re.I):continue
      # Remove the paper title so venue names mentioned by the title cannot count as evidence.
      chars=[(c,i) for i,c in enumerate(text.lower()) if re.match('[a-z0-9가-힣]',c)]
      start=nt.find(title)
      if start<0:continue
      rest=text[:chars[start][1]]+' '+text[chars[start+len(title)-1][1]+1:]
      venues={short for short,names in ALIASES.items() if re.search(r'(?<!\w)'+re.escape(short)+r'(?!\w)',rest,re.I) or any(norm(n) in norm(rest) for n in names)}
      venues.update(label(name) for name in journal_names if norm(name) in norm(rest))
      venues.discard(None)
      # Findings must never become ACL/EMNLP main-conference records.
      if re.search(r'\bfindings\b',rest,re.I):venues={v for v in venues if v not in {'ACL','EMNLP','NAACL'}}
      if len(venues)==1:matches.append({'venue':next(iter(venues)),'type':'PUBLISHED','method':'OFFICIAL_PUBLICATION_ENTRY','source':page['source_url'],'quote':text,'source_id':None});break
   if matches and len({m['venue'] for m in matches})==1:found=matches[0]
  if not found:
   if not work and old and not re.search(r'arxiv|biorxiv|medrxiv|ssrn',old,re.I):
    found={'venue':old,'type':'PUBLISHED','method':'EXISTING_CURATED','source':paper['source_url'],'quote':old,'source_id':paper.get('venue_source_id')}
   else:
    kind='PREPRINT' if re.search(r'arxiv|biorxiv|medrxiv|ssrn',old,re.I) else 'REPOSITORY' if repository else 'UNKNOWN'
    found={'venue':old or None,'type':kind,'method':'OPENALEX_UNRESOLVED','source':paper['source_url'],'quote':old,'source_id':paper.get('venue_source_id')}
  counts[found['type']]=counts.get(found['type'],0)+1
  if found['type']=='PUBLISHED' and found['venue']!=old:
   updates.append('UPDATE papers SET venue='+db.lit(found['venue'])+',venue_source_id='+db.lit(found['source_id'])+' WHERE paper_id='+db.lit(paper['paper_id'])+';')
   examples.append({'title':paper['title'],'before':old,'after':found['venue'],'method':found['method'],'source':found['source'],'quote':found['quote']})
  updates.append(db.upsert('paper_venue_evidence','paper_id',{'paper_id':paper['paper_id'],'original_venue':old,'venue_label':label(found['venue']) if found['type']=='PUBLISHED' else None,'venue_type':found['type'],'method':found['method'],'source_url':found['source'],'quote':found['quote']}).replace('original_venue=EXCLUDED.original_venue','original_venue=paper_venue_evidence.original_venue'))
 if not dry:db.psql('BEGIN;\n'+'\n'.join(updates)+'\nCOMMIT;')
 print(json.dumps({'classified':counts,'restored':len(examples),'examples':examples},ensure_ascii=False))
if __name__=='__main__':main()
