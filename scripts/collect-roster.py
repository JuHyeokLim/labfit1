#!/usr/bin/env python3
"""Collect source rosters, not recommendation facts. Standard library + curl only.
Run: python3 scripts/collect-roster.py [--refresh]
"""
import argparse
import csv
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/collection'
RAW = OUT / 'raw'
SOURCES = {
    'gsai-fulltime.html': 'https://ai.postech.ac.kr/sub020101/index',
    'gsai-affiliated.html': 'https://ai.postech.ac.kr/sub030104',
    'csrankings.csv': 'https://raw.githubusercontent.com/emeryberger/CSrankings/gh-pages/csrankings.csv',
    'generated-author-info.csv': 'https://raw.githubusercontent.com/emeryberger/CSrankings/gh-pages/generated-author-info.csv',
    'csrankings.js': 'https://raw.githubusercontent.com/emeryberger/CSrankings/gh-pages/csrankings.js',
    'csrankings-faq.html': 'https://csrankings.org/faq.html',
    'postech-cse-faculty.html': 'https://cse.postech.ac.kr/csepostech/people/faculty.do',
    'postech-ee-faculty.html': 'https://ee.postech.ac.kr/faculty-research/professor/',
    'ee-ychung.html': 'https://ee.postech.ac.kr/faculty-research/professor/view.php?id=307',
    'di-professor.html': 'https://di.postech.ac.kr/di/mem/professor.do',
    'pl-members.html': 'https://www.pl-lab.org/members',
    'ee-kimki.html': 'https://ee.postech.ac.kr/faculty-research/professor/view.php?id=9255',
    'ee-jaeho.html': 'https://ee.postech.ac.kr/faculty-research/professor/view.php?id=8765',
    'minseok-syllabus.html': 'https://plms.postech.ac.kr/local/ubion/course/syllabusV.php?id=14875',
}
AREAS = {'ai', 'vision', 'mlmining', 'nlp', 'robotics'}
START_YEAR, END_YEAR = 2022, 2026


class Node:
    def __init__(self, tag='', attrs=(), parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children = []

    def nodes(self):
        for child in self.children:
            if isinstance(child, Node):
                yield child
                yield from child.nodes()

    def text(self):
        return ' '.join(''.join(c.text() if isinstance(c, Node) else c for c in self.children).split())

    def has(self, cls):
        return cls in self.attrs.get('class', '').split()


class Tree(HTMLParser):
    VOID = {'img', 'meta', 'link', 'br', 'input', 'hr', 'source', 'wbr', 'area', 'base', 'embed', 'param', 'col'}

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.current = self.root
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.current)
        self.current.children.append(n)
        if tag not in self.VOID:
            self.current = n

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(Node(tag, attrs, self.current))

    def handle_endtag(self, tag):
        n = self.current
        while n.parent:
            if n.tag == tag:
                self.current = n.parent
                return
            n = n.parent

    def handle_data(self, data):
        self.current.children.append(data)


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def save_csv(path, rows, fields):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        for row in rows:
            w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in row.items()})


def url_key(url):
    u = urlsplit(url.strip())
    # Scheme and trailing slash only. Do not merge by hostname: shared hosting is common.
    return u.netloc.lower().removeprefix('www.') + u.path.rstrip('/') + ('?' + u.query if u.query else '')


def extract_official(filename, role):
    html = (RAW / filename).read_text()
    tree = Tree(html).root
    rows = []
    category = ''
    for n in tree.nodes():
        if n.tag == 'h2' and n.has('title1'):
            category = n.text()
        if n.tag != 'a' or not n.attrs.get('id', '').isdigit():
            continue
        names = [c for c in n.nodes() if c.has('name')]
        if not names:
            continue
        home = next((c.attrs.get('href', '') for c in n.nodes() if c.has('homepage_class')), '')
        image = next((c.attrs.get('style', '') for c in n.nodes() if c.has('list-img')), '')
        photo = re.search(r'url\([\'"]?([^\)\'"]+)', image)
        topic = next((c.text().removeprefix('연구분야').strip() for c in n.nodes() if c.has('list-txt2')), '')
        valid_home = home.startswith(('http://', 'https://')) and '@' not in home
        rows.append({'source_id': n.attrs['id'], 'name_ko': names[0].text(), 'role': role,
                     'category': category, 'homepage_url': urljoin(SOURCES[filename], home) if home else '',
                     'homepage_raw': home, 'homepage_valid': valid_home,
                     'photo_url': urljoin(SOURCES[filename], photo[1]) if photo else '',
                     'research_text': topic, 'source_url': SOURCES[filename]})
    # Independent lexical inventory of every numeric anchor ID, separate from tree extraction.
    source_ids = re.findall(r'<a\b[^>]*\bid\s*=\s*[\'"](\d+)[\'"]', html, re.I)
    extracted = [r['source_id'] for r in rows]
    assert source_ids and sorted(source_ids) == sorted(extracted), f'{filename}: source/extraction ID mismatch'
    assert len(extracted) == len(set(extracted)), f'{filename}: duplicate IDs'
    assert all(r['name_ko'] for r in rows)
    return rows, {'source_items': len(source_ids), 'extracted_items': len(rows), 'missing_ids': sorted(set(source_ids)-set(extracted)), 'passed': True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--refresh', action='store_true', help='Download all source snapshots again')
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    previous = json.loads((OUT/'sources.json').read_text()) if (OUT/'sources.json').exists() else {}
    manifests = {}
    for filename, url in SOURCES.items():
        path = RAW / filename
        if args.refresh or not path.exists():
            tmp = path.with_suffix(path.suffix+'.tmp')
            subprocess.run(['curl', '-fLsS', '--retry', '2', '--max-time', '120', url, '-o', str(tmp)], check=True)
            tmp.replace(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        old = previous.get(filename, {})
        manifests[filename] = {'url': url, 'sha256': digest, 'bytes': path.stat().st_size,
            'retrieved_at': old.get('retrieved_at') if not args.refresh and old.get('sha256') == digest else datetime.fromtimestamp(path.stat().st_mtime, ZoneInfo('Asia/Seoul')).isoformat()}
    save_json(OUT/'sources.json', manifests)

    official, checks = [], {}
    for file, role in [('gsai-fulltime.html', '전임'), ('gsai-affiliated.html', '참여')]:
        rows, check = extract_official(file, role)
        official.extend(rows)
        checks[file] = check
    save_json(OUT/'gsai-faculty.json', official)
    save_csv(OUT/'gsai-faculty.csv', official, list(official[0]))

    cse = []
    for n in Tree((RAW/'postech-cse-faculty.html').read_text()).root.nodes():
        if not n.has('faculty-box'):
            continue
        ns = list(n.nodes())
        links = {c.text(): c.attrs['href'] for c in ns if c.tag == 'a' and c.attrs.get('href')}
        info = next((c.text() for c in ns if c.tag == 'li' and c.text().startswith('연구실')), '')
        cse.append({'name': next(c.text() for c in ns if c.has('txt02')),
                    'role': next(c.text() for c in ns if c.has('txt01')), 'lab_name': info.removeprefix('연구실').strip(),
                    'text': n.text(), 'links': links, 'source_url': SOURCES['postech-cse-faculty.html']})
    save_json(OUT/'cse-crosscheck.json', cse)
    ee = []
    for n in Tree((RAW/'postech-ee-faculty.html').read_text()).root.nodes():
        if not n.has('faculty-card'):
            continue
        ns = list(n.nodes())
        ee.append({'name':next(c.text() for c in ns if c.has('faculty-name')),
            'lab_name':next((c.text().removeprefix('연구실').strip() for c in ns if c.has('fc-text') and c.text().startswith('연구실')), ''),
            'profile_url':urljoin(SOURCES['postech-ee-faculty.html'],n.attrs['href']), 'text':n.text(),
            'source_url':SOURCES['postech-ee-faculty.html']})
    save_json(OUT/'ee-crosscheck.json', ee)

    js = (RAW/'csrankings.js').read_text()
    block = re.search(r'CSRankings.parentMap\s*=\s*\{(.*?)\};', js, re.S)[1]
    parent = dict(re.findall(r"'([^']+)'\s*:\s*'([^']+)'", block))
    venues = sorted(k for k, v in parent.items() if v in AREAS)
    assert len(venues) == 15, f'Area mapping changed: {venues}'
    faculty = list(csv.DictReader((RAW/'csrankings.csv').open(newline='')))
    postech = {r['name']: r for r in faculty if r['affiliation'] == 'POSTECH'}
    selected, independent_names = [], set()
    with (RAW/'generated-author-info.csv').open(newline='') as f:
        for row in csv.DictReader(f):
            if row['dept'] == 'POSTECH' and START_YEAR <= int(row['year']) <= END_YEAR and row['area'] in venues and float(row['count']) > 0:
                selected.append(row)
                independent_names.add(row['name'])
    by_author = defaultdict(list)
    for r in selected:
        by_author[r['name']].append(r)
    candidates = []
    for name, pubs in sorted(by_author.items()):
        meta = postech.get(name, {})
        candidates.append({'name_en': name, 'homepage_url': meta.get('homepage', ''), 'scholar_id': meta.get('scholarid', ''),
            'orcid': meta.get('orcid', ''), 'areas': sorted({parent[p['area']] for p in pubs}),
            'years': sorted({int(p['year']) for p in pubs}), 'matched_rows': len(pubs),
            'metadata_found': bool(meta)})
    assert independent_names == {r['name_en'] for r in candidates}
    save_json(OUT/'csrankings-candidates.json', candidates)
    save_csv(OUT/'csrankings-candidates.csv', candidates, list(candidates[0]))
    # Keep the row-level candidate discovery reference local; never ship it in the app bundle.
    save_csv(OUT/'csrankings-matched-rows.csv', selected, list(selected[0]))

    official_by_id = {}
    for row in official:
        if row['source_id'] not in official_by_id:
            official_by_id[row['source_id']] = {**row, 'roles': [row['role']], 'categories': [row['category']]}
        else:
            official_by_id[row['source_id']]['roles'].append(row['role'])
            official_by_id[row['source_id']]['categories'].append(row['category'])
    records = [{**r, 'candidate_id': 'gsai-'+sid, 'csrankings_names': [], 'status': 'OFFICIAL_ROSTER',
                'lab_status': 'LINK_UNVERIFIED' if r['homepage_url'] else 'MISSING_LINK'} for sid,r in official_by_id.items()]
    decisions = json.loads((OUT/'identity-decisions.json').read_text()) if (OUT/'identity-decisions.json').exists() else {}
    for cs in candidates:
        exact = [r for r in records if r['homepage_url'] and url_key(r['homepage_url']) == url_key(cs['homepage_url'])]
        decision = decisions.get(cs['name_en'], {})
        match = next((r for r in records if r['candidate_id'] == decision.get('gsai_id')), None)
        if decision.get('gsai_id'):
            assert match, f'Identity decision target missing: {cs["name_en"]}'
        # A shared lab URL alone cannot prove professor identity. Require explicit reviewed decision.
        if match:
            match['csrankings_names'].append(cs['name_en'])
            match.setdefault('identity_evidence', []).append(decision)
        else:
            records.append({'candidate_id': 'csr-'+cs['name_en'], 'name_ko': '', **cs,
                'csrankings_names': [cs['name_en']], 'status': decision.get('status', 'IDENTITY_REVIEW'),
                'possible_gsai_matches': [r['candidate_id'] for r in exact],
                'lab_status': 'LINK_UNVERIFIED', 'decision': decision})
    assert set(independent_names) == {n for r in records for n in r['csrankings_names']}
    assert set(official_by_id) == {r['source_id'] for r in records if r['candidate_id'].startswith('gsai-')}
    save_json(OUT/'faculty-candidates.json', records)
    save_csv(OUT/'faculty-candidates.csv', records, ['candidate_id','name_ko','name_en','roles','categories','homepage_url','research_text','csrankings_names','status','lab_status','possible_gsai_matches'])
    save_json(OUT/'identity-review.json', [r for r in records if r['status']=='IDENTITY_REVIEW'])
    checks['csrankings'] = {'institution': 'POSTECH', 'years': [START_YEAR,END_YEAR], 'areas': sorted(AREAS), 'venues': venues,
        'matched_rows': len(selected), 'unique_author_names': len(candidates), 'missing_metadata': [r['name_en'] for r in candidates if not r['metadata_found']], 'all_candidates_preserved': True}
    checks['summary'] = {'official_source_rows': len(official), 'official_unique_ids': len(official_by_id),
        'csrankings_author_names': len(candidates), 'candidate_records': len(records),
        'identity_review': sum(r['status']=='IDENTITY_REVIEW' for r in records),
        'source_snapshot_coverage': 'PASS', 'lab_mapping_complete': False}
    resolution_path=OUT/'roster-resolutions.json'
    if resolution_path.exists():
        resolution=json.loads(resolution_path.read_text())
        assigned={pid for lab in resolution['labs'] for pid in lab['professor_ids']}
        retained={r['candidate_id'] for r in records if r['status'] in {'OFFICIAL_ROSTER','CURRENT_CSE_ADDITION'}}
        checks['summary']['lab_mapping_complete']=assigned==retained
        checks['summary']['resolved_labs']=len(resolution['labs'])
    save_json(OUT/'validation.json', checks)
    print(json.dumps(checks, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
