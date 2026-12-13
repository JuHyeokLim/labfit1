#!/usr/bin/env python3
"""Build a reviewable professor/research-group directory from collected sources.
Does not ingest into the app or database; shared websites are NOT automatic lab merges.
"""
import hashlib
import importlib.util
import json
from collections import Counter, defaultdict
from pathlib import Path

spec = importlib.util.spec_from_file_location('collector', __file__.replace('build-roster-directory.py','collect-roster.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
OUT = m.OUT
records = json.loads((OUT/'faculty-candidates.json').read_text())
cse = {r['name']: r for r in json.loads((OUT/'cse-crosscheck.json').read_text())}
ee = {r['name']: r for r in json.loads((OUT/'ee-crosscheck.json').read_text())}
checks = {m.url_key(r['requested_url']):r for r in json.loads((OUT/'homepage-checks.json').read_text())}
registry, review = [], []
for r in records:
    if r['status'].startswith('EXCLUDED_'):
        continue
    if r['status'] == 'IDENTITY_REVIEW':
        review.append({'id':r['candidate_id'],'name':r.get('name_en',''),'issue':'IDENTITY_REVIEW','detail':'Unresolved CSRankings candidate; retained outside confirmed GSAI/CSE candidate set'})
        continue
    name = r.get('name_ko') or r.get('decision',{}).get('name_ko','')
    card = cse.get(name, {})
    ee_card = ee.get(name,{})
    homepage = card.get('links',{}).get('연구실 홈페이지') or r.get('homepage_url','')
    homepage_source = card.get('source_url') if card.get('links',{}).get('연구실 홈페이지') else r.get('source_url')
    if name == '정윤영':
        # Extract the explicitly labelled homepage from this professor's official EE detail page.
        tree = m.Tree((m.RAW/'ee-ychung.html').read_text()).root
        homepage = next(n.attrs['href'] for n in tree.nodes() if n.tag=='a' and n.text()=='홈페이지 방문')
        homepage_source = m.SOURCES['ee-ychung.html']
    if name == '최민석':
        tree = m.Tree((m.RAW/'minseok-syllabus.html').read_text()).root
        assert '최민석' in tree.text() and 'mchoi@postech.ac.kr' in tree.text()
        homepage = next(n.attrs['href'] for n in tree.nodes() if n.tag=='a' and 'sites.google.com/view/choiminseok' in n.attrs.get('href',''))
        homepage_source = m.SOURCES['minseok-syllabus.html']
    check = checks.get(m.url_key(homepage),{}) if homepage else {}
    if not homepage:
        link_status = 'MISSING_LINK'
    elif '@' in homepage:
        link_status = 'INVALID_SOURCE_LINK'
    else:
        link_status = check.get('status','NOT_CHECKED')
    group = {
        'group_id':r['candidate_id'], 'unit':'PROFESSOR_RESEARCH_GROUP_CANDIDATE', 'pi_name':name,
        'roles':r.get('roles',[card.get('role','교수')]), 'categories':r.get('categories',[]),
        'lab_name':card.get('lab_name') or ee_card.get('lab_name') or None,
        'lab_name_source_url':card.get('source_url') if card.get('lab_name') else ee_card.get('source_url') if ee_card.get('lab_name') else None,
        'homepage_title':check.get('title') or None, 'homepage_url':homepage,
        'homepage_source_url':homepage_source,
        'homepage_status':link_status, 'research_text':r.get('research_text') or card.get('text',''),
        'professor_photo_url':r.get('photo_url') or None,
        'csrankings_names':r.get('csrankings_names',[]), 'identity_evidence':r.get('identity_evidence',[]),
        'source_urls':list(dict.fromkeys(u for u in [r.get('source_url'),card.get('source_url'),ee_card.get('source_url'),homepage_source,r.get('decision',{}).get('source_url')] if u)),
        'shared_site_group':m.url_key(homepage) if homepage and '@' not in homepage else None,
        'lab_entity_status':'GROUP_CANDIDATE_NOT_DEDUPLICATED_LAB',
    }
    registry.append(group)
    for evidence in group['identity_evidence']:
        if evidence.get('review_recommended'):
            review.append({'id':group['group_id'],'name':name,'issue':'LEGACY_IDENTITY_LINK_REVIEW',
                'detail':evidence.get('note','')})
    if link_status != 'FETCHED':
        review.append({'id':group['group_id'],'name':name,'issue':link_status,'detail':homepage or 'No homepage listed in official roster'})

shared = defaultdict(list)
for row in registry:
    if row['shared_site_group']:
        key = row['shared_site_group']
        # Explicit official lab names + site roots identify these shared lab families;
        # keep professor subgroups separate even here (no automatic entity merge).
        if row['lab_name']=='Computer Vision Lab' and key.startswith('cvlab.postech.ac.kr'):
            key='cvlab.postech.ac.kr [official Computer Vision Lab]'
        if row['lab_name']=='Programming Languages Lab' and key.startswith('pl-lab.org'):
            key='pl-lab.org [official Programming Languages Lab]'
        shared[key].append(row)
shared = {url:rs for url,rs in shared.items() if len(rs)>1}
for url, rows in shared.items():
    review.append({'id':'shared-'+hashlib.sha256(url.encode()).hexdigest()[:10], 'name':' · '.join(r['pi_name'] for r in rows),
        'issue':'SHARED_LAB_OR_GROUP_REVIEW', 'detail':'Shared official lab URL: '+url+'. Preserve professor groups until joint-lab/subgroup scope is decided.'})

# Curated resolution is authoritative over URL heuristics. Original attributes remain in raw records.
resolution_path=OUT/'roster-resolutions.json'
resolved_labs=[]
if resolution_path.exists():
    resolutions=json.loads(resolution_path.read_text())
    resolved_labs=resolutions['labs']
    by_professor={pid:lab for lab in resolved_labs for pid in lab['professor_ids']}
    assert set(by_professor)=={r['group_id'] for r in registry}
    for row in registry:
        row['collected_lab_name']=row['lab_name']
        row['collected_homepage_url']=row['homepage_url']
        patch=resolutions['professor_overrides'].get(row['group_id'],{})
        for field in ['lab_name','lab_name_source_url','homepage_url','homepage_status']:
            if field in patch:row[field]=patch[field]
        lab=by_professor[row['group_id']]
        row.update(lab_name=lab['lab_name'],resolved_lab_id=lab['lab_id'],resolved_lab_url=lab['lab_url'],
                   lab_entity_status='OFFICIAL_LAB_IDENTIFIED',resolution_evidence=lab['evidence'] or patch.get('evidence',[]))
        row['lab_name_source_url']=lab['source_url']
        row['source_urls']=list(dict.fromkeys(row['source_urls']+[lab['source_url']]))
        identity=resolutions['identity_resolutions'].get(row['group_id'])
        if identity:
            for evidence in row['identity_evidence']:
                evidence['review_recommended']=False
                evidence['review_resolution']=identity
    for item in review:
        decision=resolutions['review_resolutions'].get(item['id'])
        if decision:item.update(decision)
    m.save_json(OUT/'resolved-labs.json',resolved_labs)
    lab_rows=[{**lab,'professors':' · '.join(next(r['pi_name'] for r in registry if r['group_id']==pid) for pid in lab['professor_ids'])} for lab in resolved_labs]
    m.save_csv(OUT/'resolved-labs.csv',lab_rows,['lab_id','lab_name','professors','lab_url','source_url','identity_status'])
assert len(registry)==len({r['group_id'] for r in registry})
m.save_json(OUT/'research-group-directory.json',registry)
m.save_csv(OUT/'research-group-directory.csv',registry,['group_id','pi_name','roles','categories','lab_name','homepage_title','homepage_url','homepage_status','resolved_lab_id','resolved_lab_url','research_text','csrankings_names','lab_entity_status'])
m.save_json(OUT/'review-items.json',review)
m.save_csv(OUT/'review-items.csv',review,['id','name','issue','detail','status','resolution'])
summary={'professor_group_candidates':len(registry), 'excluded_candidates':sum(r['status'].startswith('EXCLUDED_') for r in records),
    'homepage_status_counts':dict(Counter(r['homepage_status'] for r in registry)),
    'official_department_lab_names':sum(bool(r['lab_name']) for r in registry),
    'shared_site_sets':len(shared), 'review_items':len(review),
    'resolved_lab_count':len(resolved_labs),
    'open_review_items':sum(r.get('status','OPEN')=='OPEN' for r in review),
    'excluded':[{ 'name':r['name_en'], 'reason':r['status'], 'decision':r['decision']} for r in records if r['status'].startswith('EXCLUDED_')]}
m.save_json(OUT/'directory-summary.json',summary)
print(json.dumps(summary,ensure_ascii=False,indent=2))
