#!/usr/bin/env python3
"""Prepare homepage chunks offline; call OpenAI only with the explicit `run` command."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.local/crawler-deps'))
import requests
import tiktoken
from dotenv import dotenv_values

os.environ.setdefault('TIKTOKEN_CACHE_DIR', str(ROOT / '.local/tiktoken'))
spec = importlib.util.spec_from_file_location('db', ROOT / 'scripts/db.py')
db = importlib.util.module_from_spec(spec)
spec.loader.exec_module(db)
MODEL = 'text-embedding-3-small'
DIMENSIONS = 1536
VERSION = 'web-char800-overlap100-token512-v1'
CACHE = ROOT / '.local/embedding-cache' / MODEL


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def token_count(encoding, text):
    # Treat strings resembling model control tokens as ordinary source text.
    return len(encoding.encode(text, disallowed_special=()))


def chunks(text, encoding, max_chars=800, overlap=100, max_tokens=512):
    """Literal Unicode-safe source slices, preferring paragraph/sentence boundaries."""
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            lower = start + max_chars // 2
            boundary = text.rfind('\n', lower, end)
            if boundary >= lower:
                end = boundary + 1
            else:
                sentences = list(re.finditer(r'[.!?。]\s+', text[lower:end]))
                if sentences:
                    end = lower + sentences[-1].end()
        # Shorten long token-heavy slices without splitting a Unicode character.
        while token_count(encoding, text[start:end]) > max_tokens:
            end = start + max(1, (end - start) * 3 // 4)
        content = text[start:end]
        if content.strip():
            yield {'start_char': start, 'end_char': end, 'content': content,
                   'content_sha256': digest(content),
                   'token_count': token_count(encoding, content)}
        if end == len(text):
            break
        start = max(start + 1, end - overlap)


def query_json(sql):
    return json.loads(db.psql(sql, tuples=True))


def prepare():
    encoding = tiktoken.get_encoding('cl100k_base')
    pages = query_json("""SELECT coalesce(json_agg(p),'[]') FROM (
      SELECT DISTINCT s.snapshot_id, s.cleaned_content
      FROM source_snapshots s JOIN lab_webpages w USING(snapshot_id)
      WHERE w.status='SAVED' AND s.source_kind='LINKED_HOMEPAGE'
        AND nullif(trim(s.cleaned_content),'') IS NOT NULL
      ORDER BY s.snapshot_id) p""")
    sql = ['BEGIN;']
    for page in pages:
        # Rebuilding text chunks never removes the reusable embedding cache.
        sql.append('DELETE FROM web_document_chunks WHERE snapshot_id='
                   + db.lit(page['snapshot_id']) + ' AND chunk_version=' + db.lit(VERSION) + ';')
        for index, chunk in enumerate(chunks(page['cleaned_content'], encoding)):
            record = {'chunk_id': digest(f"{VERSION}|{page['snapshot_id']}|{index}"),
                      'snapshot_id': page['snapshot_id'], 'chunk_version': VERSION,
                      'chunk_index': index, **chunk}
            sql.append(db.upsert('web_document_chunks', 'chunk_id', record))
    sql.append('COMMIT;')
    db.psql('\n'.join(sql))
    print(f'Prepared homepage text from {len(pages)} pages. No API calls.', flush=True)
    status()


def pending():
    return query_json("""SELECT coalesce(json_agg(p),'[]') FROM (
      SELECT DISTINCT c.content_sha256,c.content,c.token_count
      FROM lab_web_chunk_corpus c
      LEFT JOIN web_chunk_embeddings e
        ON e.content_sha256=c.content_sha256 AND e.model=""" + db.lit(MODEL) + """
      WHERE c.chunk_version=""" + db.lit(VERSION) + """ AND e.content_sha256 IS NULL
      ORDER BY c.content_sha256) p""")


def status():
    result = query_json("""SELECT json_build_object(
      'labs',count(DISTINCT lab_id),'pages',count(DISTINCT snapshot_id),
      'chunks',count(DISTINCT chunk_id),'unique_inputs',count(DISTINCT content_sha256))
      FROM lab_web_chunk_corpus WHERE chunk_version=""" + db.lit(VERSION))
    remaining = pending()
    result.update(model=MODEL, dimensions=DIMENSIONS,
                  pending_inputs=len(remaining),
                  pending_tokens=sum(r['token_count'] for r in remaining))
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


def validate_vectors(payload, count):
    if payload.get('model') != MODEL:
        raise ValueError('Unexpected embedding model in response/cache')
    rows = payload.get('data', [])
    if len(rows) != count or sorted(r.get('index', -1) for r in rows) != list(range(count)):
        raise ValueError('Embedding count/index mismatch')
    vectors = [r['embedding'] for r in sorted(rows, key=lambda r: r['index'])]
    for vector in vectors:
        if len(vector) != DIMENSIONS or not all(
                type(v) in (int, float) and math.isfinite(v) for v in vector):
            raise ValueError('Invalid embedding dimensions/values')
        if not any(vector):
            raise ValueError('Zero embedding vector')
    return vectors


def request_embeddings(session, key, inputs):
    for attempt in range(6):
        try:
            response = session.post('https://api.openai.com/v1/embeddings',
                headers={'Authorization': 'Bearer ' + key},
                json={'model': MODEL, 'input': inputs, 'encoding_format': 'float',
                      'dimensions': DIMENSIONS}, timeout=(15, 120))
        except (requests.Timeout, requests.ConnectionError):
            if attempt == 5:
                raise RuntimeError('OpenAI network error; rerun to resume.') from None
            time.sleep(min(2 ** (attempt + 1), 30))
            continue
        if response.status_code == 200:
            payload = response.json()
            validate_vectors(payload, len(inputs))
            return payload
        try:
            code = response.json().get('error', {}).get('code')
        except (ValueError, AttributeError):
            code = None
        if code == 'insufficient_quota':
            raise RuntimeError('OpenAI quota unavailable; check API billing and rerun.')
        if response.status_code == 429 or response.status_code >= 500:
            if attempt < 5:
                try:
                    delay = float(response.headers.get('Retry-After', 2 ** (attempt + 1)))
                except ValueError:
                    delay = 2 ** (attempt + 1)
                time.sleep(min(max(delay, 1), 30))
                continue
        # Do not echo response bodies, headers, or secret values into logs.
        raise RuntimeError(f'OpenAI request failed (HTTP {response.status_code}); '
                           'check API key, permissions, and billing. Rerun to resume.')


def save_vectors(rows, vectors):
    sql = ['BEGIN;']
    for row, vector in zip(rows, vectors):
        literal = db.lit(json.dumps(vector, separators=(',', ':'))) + '::vector'
        sql.append('INSERT INTO web_chunk_embeddings(content_sha256,model,dimensions,embedding) VALUES ('
                   + db.lit(row['content_sha256']) + ',' + db.lit(MODEL) + ','
                   + str(DIMENSIONS) + ',' + literal
                   + ') ON CONFLICT(content_sha256,model) DO NOTHING;')
    sql.append('COMMIT;')
    db.psql('\n'.join(sql))


def api_key(env_path=None):
    path = Path(env_path) if env_path is not None else ROOT / '.env'
    # A project .env takes priority, including an empty value: never silently
    # substitute an unrelated key inherited from the execution environment.
    if path.exists():
        return (dotenv_values(path, interpolate=False).get('OPENAI_API_KEY') or '').strip()
    return os.environ.get('OPENAI_API_KEY', '').strip()


def run(batch_size=32, limit=None):
    key = api_key()
    if not key:
        raise RuntimeError('Set OPENAI_API_KEY in the project .env (or terminal if no .env exists), then run again.')
    rows = pending()
    if limit is not None:
        rows = rows[:limit]
    if not rows:
        print('No pending inputs. Run prepare first if no chunks exist.')
        status()
        return
    CACHE.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session:
        # Only explicitly supplied API credentials are used; no ambient netrc/proxy auth.
        session.trust_env = False
        completed = 0
        fresh = []
        for row in rows:
            cache = CACHE / (row['content_sha256'] + '.json')
            if cache.exists():
                payload = json.loads(cache.read_text())
                vector = validate_vectors(payload, 1)[0]
                save_vectors([row], [vector])
                completed += 1
            else:
                fresh.append(row)
        for offset in range(0, len(fresh), batch_size):
            batch = fresh[offset:offset + batch_size]
            payload = request_embeddings(session, key, [r['content'] for r in batch])
            vectors = validate_vectors(payload, len(batch))
            # Save successful responses before DB import so a DB interruption is resumable.
            for row, vector in zip(batch, vectors):
                path = CACHE / (row['content_sha256'] + '.json')
                temporary = path.with_suffix('.tmp')
                temporary.write_text(json.dumps({'model': MODEL,
                    'data': [{'index': 0, 'embedding': vector}]}, separators=(',', ':')))
                temporary.replace(path)
            save_vectors(batch, vectors)
            completed += len(batch)
            print(json.dumps({'saved': completed, 'total': len(rows),
                              'batch_api_tokens': payload.get('usage', {}).get('total_tokens')}), flush=True)
    status()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'run', 'status'])
    parser.add_argument('--batch-size', type=int, choices=range(1, 65), default=32)
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    try:
        if args.command == 'prepare':
            prepare()
        elif args.command == 'run':
            run(args.batch_size, args.limit)
        else:
            status()
    except (RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
