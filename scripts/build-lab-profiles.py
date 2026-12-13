#!/usr/bin/env python3
"""Extract homepage-backed structured profiles and import them transactionally.

Resumable cache; no new crawling, no paper embedding, no frontend deployment.
"""
import argparse
import concurrent.futures as futures
import copy
import hashlib
import importlib.util
import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('extract', ROOT / 'scripts/test-extract-lab.py')
x = importlib.util.module_from_spec(spec)
spec.loader.exec_module(x)
db = x.db
POLICY = 'course-support-v2-scale10-20'
CACHE = ROOT / '.local/lab-profile-build'
DB_LOCK = threading.Lock()


def sha(value):
    return hashlib.sha256(value.encode()).hexdigest()


def exact_quote(quote, text):
    if not quote or not quote.strip():
        return None
    if quote in text:
        return quote
    # Recover only whitespace differences, never paraphrases or partial matches.
    pattern = r'\s+'.join(re.escape(p) for p in quote.split())
    match = re.search(pattern, text)
    return match.group(0) if match else None


def clean_result(raw, documents, lab):
    """Omit unsupported facts; keep originals and corrections in the extraction record."""
    result = copy.deepcopy(raw)
    sources = {d['doc_id']: d for d in documents}
    corrections = []

    def verified(node, path):
        proofs = []
        for proof in node.get('evidence', []):
            source = sources.get(proof['doc_id'])
            quote = exact_quote(proof['quote'], source['cleaned_content']) if source else None
            if quote:
                proofs.append({'doc_id': proof['doc_id'], 'quote': quote})
                if quote != proof['quote']:
                    corrections.append({'field': path, 'action': 'Restored exact source whitespace'})
            else:
                corrections.append({'field': path, 'action': 'Dropped invalid citation'})
        node['evidence'] = proofs
        return bool(proofs)

    if not verified(result['research_summary'], 'research_summary'):
        result['research_summary']['value'] = None
    for field in ['topics', 'research_keywords', 'current_members', 'alumni', 'research_style', 'industry_partners']:
        result[field] = [node for index, node in enumerate(result[field]) if verified(node, f'{field}/{index}')]
    for item in result['recruitment']:
        if not verified(item, 'recruitment/' + item['course']):
            item.update(accepts_course=None, conditions=None, required_docs=[], evidence_kinds=[])
        if item['accepts_course'] is not None and not item['evidence_kinds']:
            item['accepts_course'] = None
            corrections.append({'field': 'recruitment/' + item['course'], 'action': 'Support basis missing; set unknown'})
        # A temporary opening closure must never become a course rejection.
        if item['accepts_course'] is False and 'EXPLICIT_NON_SUPPORT' not in item['evidence_kinds']:
            item['accepts_course'] = None
        if item['accepts_course'] is False and len(lab['professors']) > 1:
            item['accepts_course'] = None
            corrections.append({'field': 'recruitment/' + item['course'], 'action': 'Shared-lab negative scope unresolved; retained candidate'})

    degree_patterns = {
        'PHD': r'ph\.?\s*d\.?|doctor|박사', 'MS': r'm\.?\s*s\.?\b|master|석사',
        'MS_PHD': r'integrated|combined|ms\s*[/&-]\s*ph|석박|통합',
        'INTERN': r'intern|undergrad|학부|인턴'}
    for member in result['current_members']:
        course = member['course']
        proof = ' '.join(e['quote'] for e in member['evidence'])
        if course and not re.search(degree_patterns[course], proof, re.I):
            member['course'] = None
            corrections.append({'field': 'current_members/' + member['name'], 'action': 'No explicit degree evidence; course unknown'})
    # Deduplicate names within current/alumni roles; do not infer absent students.
    for field in ['current_members', 'alumni']:
        seen = set()
        unique = []
        for member in result[field]:
            key = re.sub(r'\W', '', member['name']).casefold()
            if key and key not in seen:
                seen.add(key)
                unique.append(member)
        result[field] = unique
    for field, key in [('topics', 'topic_id'), ('research_keywords', 'keyword'),
                       ('research_style', 'value'), ('industry_partners', 'company_name')]:
        result[field] = list({r[key]: r for r in result[field]}.values())
    report = x.validate_evidence(result, documents, lab['lab_id'])
    report['corrections'] = corrections
    if not report['passed']:
        raise ValueError('Unresolved validation errors: ' + json.dumps(report['issues'], ensure_ascii=False))
    return result, report


def sql_array(values):
    return 'ARRAY[' + ','.join(db.lit(v) for v in values) + ']::text[]'


def import_profile(lab, raw, accepted, documents, report, usage, cost, run_id):
    lab_id = lab['lab_id']
    by_id = {d['doc_id']: d for d in documents}
    status = 'READY_WITH_NOTES' if report['corrections'] or accepted['review_notes'] else 'READY'
    if not accepted['topics']:
        existing = x.read_json('SELECT count(*) FROM lab_topics WHERE lab_id=' + db.lit(lab_id))
        status = 'READY_WITH_NOTES' if existing else 'INSUFFICIENT_RESEARCH'
    now = datetime.now(ZoneInfo('Asia/Seoul')).isoformat()
    sql = ['BEGIN;']
    sql.append(db.upsert('lab_profile_extractions', 'run_id', {
        'run_id': run_id, 'lab_id': lab_id, 'model': usage['extraction_model'], 'policy_version': POLICY,
        'raw_result': raw, 'accepted_result': accepted, 'validation': report,
        'source_documents': [{'doc_id': d['doc_id'], 'snapshot_id': d['snapshot_id'],
                              'source_url': d['source_url']} for d in documents],
        'usage': usage, 'cost': cost}))
    members = accepted['current_members']
    count = len(members) if members else None
    scale = None if count is None else 'SMALL' if count < 10 else 'MEDIUM' if count < 20 else 'LARGE'
    styles = [r['value'] for r in accepted['research_style']]
    companies = [r['company_name'] for r in accepted['industry_partners']]
    keywords = [r['keyword'] for r in accepted['research_keywords']]
    summary = accepted['research_summary']['value']
    sql.append('UPDATE labs SET '
        + 'research_summary=coalesce(' + db.lit(summary) + ',research_summary),'
        + 'research_keywords=' + (sql_array(keywords) if keywords else 'NULL') + ','
        + 'research_style=' + (sql_array(styles) if styles else 'NULL') + ','
        + 'industry_partners=' + (sql_array(companies) if companies else 'NULL') + ','
        + 'member_count=' + db.lit(count) + ',lab_scale=' + db.lit(scale) + ','
        + 'member_count_note=' + db.lit('수집 페이지에 공개된 현재 학생 명단 기준; 비공개 구성원 미포함' if count else None) + ','
        + 'profile_status=' + db.lit(status) + ',updated_at=' + db.lit(now)
        + ' WHERE lab_id=' + db.lit(lab_id) + ';')
    # Preserve existing official topic evidence if this pass cannot classify the lab.
    if accepted['topics']:
        sql.append('DELETE FROM lab_topics WHERE lab_id=' + db.lit(lab_id) + ';')
        for topic in accepted['topics']:
            proof = topic['evidence'][0]
            sql.append(f"INSERT INTO lab_topics(lab_id,topic_id,source_url,quote) VALUES ({db.lit(lab_id)},"
                       f"{topic['topic_id']},{db.lit(by_id[proof['doc_id']]['source_url'])},{db.lit(proof['quote'])});")
    for item in accepted['recruitment']:
        proof = item['evidence'][0] if item['evidence'] else None
        values = {'lab_id': lab_id, 'course': item['course'], 'is_recruiting': None,
                  'accepts_course': item['accepts_course'], 'conditions': item['conditions'],
                  'source_url': by_id[proof['doc_id']]['source_url'] if proof else None,
                  'quote': proof['quote'] if proof else None, 'checked_at': now}
        columns = list(values) + ['required_docs', 'evidence_kinds']
        literals = [db.lit(v) for v in values.values()] + [sql_array(item['required_docs']), sql_array(item['evidence_kinds'])]
        sql.append('INSERT INTO lab_recruitment(' + ','.join(columns) + ') VALUES (' + ','.join(literals)
                   + ') ON CONFLICT(lab_id,course) DO UPDATE SET '
                   + ','.join(f'{c}=EXCLUDED.{c}' for c in columns if c not in {'lab_id', 'course'}) + ';')
    sql.append('DELETE FROM lab_members WHERE lab_id=' + db.lit(lab_id) + ' AND extraction_run_id IS NOT NULL;')
    for role, field in [('CURRENT', 'current_members'), ('ALUMNI', 'alumni')]:
        for member in accepted[field]:
            proof = member['evidence'][0]
            name_key = re.sub(r'\W', '', member['name']).casefold()
            course = member.get('course')
            sql.append(db.upsert('lab_members', 'member_id', {
                'member_id': 'profile-' + sha(lab_id + '|' + role + '|' + name_key),
                'lab_id': lab_id, 'name': member['name'], 'member_type': role, 'course': course,
                'status': 'ALUMNI' if role == 'ALUMNI' else course or 'CURRENT',
                'grad_year': member.get('grad_year'), 'career_track': member.get('career_track'),
                'current_affiliation': member.get('affiliation'),
                'source_url': by_id[proof['doc_id']]['source_url'], 'extraction_run_id': run_id}))
    sql.append('DELETE FROM lab_fact_evidence WHERE run_id=' + db.lit(run_id) + ';')

    def evidence(node, path=''):
        if isinstance(node, dict):
            for index, proof in enumerate(node.get('evidence', [])):
                sql.append(db.upsert('lab_fact_evidence', 'evidence_id', {
                    'evidence_id': sha(run_id + '|' + path + '|' + str(index)), 'run_id': run_id,
                    'lab_id': lab_id, 'field_path': path,
                    'snapshot_id': by_id[proof['doc_id']]['snapshot_id'], 'quote': proof['quote']}))
            for key, value in node.items():
                if key != 'evidence':
                    evidence(value, path + '/' + key)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                evidence(value, path + '/' + str(index))

    evidence(accepted)
    sql.append('COMMIT;')
    with DB_LOCK:
        db.psql('\n'.join(sql))
    return {'lab_id': lab_id, 'lab': lab['lab_name'], 'status': status,
            'topics': len(accepted['topics']), 'members': count, 'alumni': len(accepted['alumni']),
            'corrections': len(report['corrections']), 'usd': cost['total_usd']}


def make_payload(lab, documents, topics):
    user_input = {'reference_date': datetime.now(ZoneInfo('Asia/Seoul')).date().isoformat(),
                  'lab': lab, 'topic_definitions': topics,
                  'documents': [{'doc_id': d['doc_id'], 'source_url': d['source_url'],
                                 'content': d['cleaned_content']} for d in documents]}
    return {'model': x.DEFAULT_MODEL, 'store': False, 'service_tier': 'default',
            'temperature': 0, 'reasoning': {'effort': 'none'}, 'max_output_tokens': 24000,
            'input': [{'role': 'system', 'content': x.SYSTEM_PROMPT},
                      {'role': 'user', 'content': json.dumps(user_input, ensure_ascii=False)}],
            'text': {'format': {'type': 'json_schema', 'name': 'lab_profile', 'strict': True, 'schema': x.SCHEMA}}}


def process_lab(lab_id, vectors, topics, key, import_only=False):
    lab, pages = x.load_lab(lab_id)
    documents, retrieval = x.search_pages(lab_id, vectors, pages, 5)
    payload = make_payload(lab, documents, topics)
    tokens = x.web.token_count(x.web.tiktoken.get_encoding('cl100k_base'), json.dumps(payload, ensure_ascii=False))
    if tokens > 60000:
        raise ValueError(f'Context too large ({tokens}); requires a smaller page selection')
    # Dates don't change a participation-history extraction; keep cache stable across days.
    signature = copy.deepcopy(payload)
    signature['input'][1]['content'] = json.dumps({'lab': lab, 'documents': documents}, ensure_ascii=False, sort_keys=True)
    run_id = sha(POLICY + json.dumps(signature, ensure_ascii=False, sort_keys=True))
    output = CACHE / lab_id / run_id
    output.mkdir(parents=True, exist_ok=True)
    x.write_json(output / 'context.json', {'documents': documents, 'retrieval': retrieval})
    x.write_json(output / 'request.json', payload)
    response_path = output / 'response.json'
    if response_path.exists():
        response = json.loads(response_path.read_text())
    elif import_only:
        raise ValueError('No cached extraction for ' + lab_id)
    else:
        with x.requests.Session() as session:
            session.trust_env = False
            for attempt in range(3):
                try:
                    response = x.request_extraction(session, key, payload)
                    break
                except RuntimeError as error:
                    if not any(code in str(error) for code in ['429', '500', '502', '503']) or attempt == 2:
                        raise
                    time.sleep(2 ** (attempt + 1))
        x.write_json(response_path, response)
    previous_usage = []
    incomplete_path = output / 'response-incomplete.json'
    if response.get('status') == 'incomplete' and not import_only:
        # A large shared group may trigger repetitive output at reasoning=none.
        # Retry this lab once, explicitly accounting for both billed attempts.
        x.write_json(incomplete_path, response)
        retry = copy.deepcopy(payload)
        retry['reasoning'] = {'effort': 'low'}
        retry.pop('temperature', None)  # Sampling controls aren't supported with reasoning.
        retry['max_output_tokens'] = 32000
        retry['input'][0]['content'] += (
            '\n중요: 입력 연구실은 lab.professors에 명시된 교수들의 공유·통합 관리 단위다. '
            '제공된 문서는 이 교수들의 허용된 하위 그룹 자료를 포함한다. '
            'lab_id가 같은 JSON 객체를 여러 번 출력하지 말고, 각 교수 하위 그룹의 확인된 정보를 '
            '하나의 최종 JSON 객체로 통합한다. 같은 필드나 구성원을 반복하지 않는다. '
            '연구 소개는 2문장 이내, 키워드는 핵심 12개 이내로 정리한다.')
        x.write_json(output / 'request-retry.json', retry)
        with x.requests.Session() as session:
            session.trust_env = False
            response = x.request_extraction(session, key, retry)
        x.write_json(response_path, response)
    if incomplete_path.exists():
        previous_usage = [json.loads(incomplete_path.read_text()).get('usage') or {}]
    usage = {'embedding': {'total_tokens': 0}, 'extraction': response.get('usage'),
             'extraction_model': response.get('model') or x.DEFAULT_MODEL, 'selected_pages': len(documents)}
    if previous_usage:
        attempts = previous_usage + [response.get('usage') or {}]
        usage['attempts'] = attempts
        usage['extraction'] = {
            'input_tokens': sum(u.get('input_tokens', 0) for u in attempts),
            'output_tokens': sum(u.get('output_tokens', 0) for u in attempts),
            'input_tokens_details': {
                key: sum((u.get('input_tokens_details') or {}).get(key, 0) for u in attempts)
                for key in ['cached_tokens', 'cache_write_tokens']}}
    x.write_json(output / 'usage.json', usage)
    cost = x.estimate_cost(usage)
    x.write_json(output / 'cost.json', cost)
    raw = x.parse_response(response)
    accepted, report = clean_result(raw, documents, lab)
    x.write_json(output / 'result.json', accepted)
    x.write_json(output / 'validation.json', report)
    return import_profile(lab, raw, accepted, documents, report, usage, cost, run_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lab')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--workers', type=int, default=3, choices=range(1, 5))
    parser.add_argument('--import-only', action='store_true')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    key = x.web.api_key()
    if not args.import_only and not key:
        raise ValueError('Set OPENAI_API_KEY in project .env')
    query_hash = sha(x.web.MODEL + json.dumps(x.QUERIES, ensure_ascii=False))
    query_path = CACHE / ('queries-' + query_hash + '.json')
    if query_path.exists():
        query_response = json.loads(query_path.read_text())
    elif args.import_only:
        raise ValueError('No cached search queries')
    else:
        with x.requests.Session() as session:
            session.trust_env = False
            query_response = x.web.request_embeddings(session, key, list(x.QUERIES.values()))
        x.write_json(query_path, query_response)
    vectors = x.web.validate_vectors(query_response, len(x.QUERIES))
    topics = x.read_json('SELECT jsonb_agg(t ORDER BY topic_id) FROM topic_definitions t')
    labs = x.read_json("SELECT jsonb_agg(l.lab_id ORDER BY l.lab_id) FROM labs l WHERE identity_status='IDENTIFIED'")
    if args.lab:
        labs = [lab for lab in labs if lab == args.lab]
    if args.limit:
        labs = labs[:args.limit]
    if not labs:
        raise ValueError('No matching labs')
    failed = []
    with futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = {pool.submit(process_lab, lab, vectors, topics, key, args.import_only): lab for lab in labs}
        for future in futures.as_completed(jobs):
            lab_id = jobs[future]
            try:
                print(json.dumps(future.result(), ensure_ascii=False), flush=True)
            except Exception as error:
                # Do not echo attached HTTP request/header objects or source text.
                failed.append(lab_id)
                detail = str(error) if isinstance(error, (ValueError, RuntimeError)) else type(error).__name__
                print(json.dumps({'lab_id': lab_id, 'error': detail[:1200]}, ensure_ascii=False), flush=True)
    print(json.dumps({'processed': len(labs) - len(failed), 'failed': failed,
                      'query_embedding_tokens_once': query_response.get('usage', {}).get('total_tokens')}, ensure_ascii=False))
    if failed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
