# 로컬 DB

PostgreSQL 17 / DB 이름 `labfit`. Python 3와 설치된 PostgreSQL 실행 파일을 사용하며 별도 Python 패키지는 필요 없다.

## 실행

프로젝트 루트에서 실행한다.

```sh
python3 scripts/db.py start
python3 scripts/db.py list
python3 scripts/db.py verify
```

처음 만들거나 다른 환경에서 재구축할 때:

```sh
python3 scripts/db.py setup
python3 scripts/db.py import
python3 scripts/db.py verify
```

`setup`은 번호순 SQL 마이그레이션 적용, `import`는 수집 파일 적재다. 동일 파일을 다시 적재해도 고유 키 기준으로 갱신하므로 중복 행을 만들지 않는다. 적재는 하나의 트랜잭션이며 실패하면 전체 롤백된다. 최종 명단이 있으면 소속 관계를 해당 근거에 맞게 갱신하고, 명시한 임시 중복 연구실 3개를 통합한다. 통합 대상에 후속 구조화 데이터가 있으면 삭제하지 않고 실행을 중단하므로 별도의 데이터 이관이 필요하다. 과거 원문 스냅샷은 보존한다.

```sh
python3 scripts/db.py shell
python3 scripts/db.py query "SELECT * FROM lab_directory;"
python3 scripts/db.py status
python3 scripts/db.py stop
```

[queries.sql](./queries.sql)에 확인용 SQL을 모았다. 대화형 셸에서 `\i db/queries.sql`로 실행할 수 있다.

## 현재 저장 결과 — 2026-12-12

| 항목 | 건수 |
|---|---:|
| 교수 | 54 |
| 교수별 원본 후보 | 54 |
| 정리된 연구실 | 44 |
| 공식 자료로 이름·소속 관계 확인 | 44 |
| 공동 관계 검토 미완료 | 0 |
| 교수–연구실 연결 | 54 |
| 연구실명 미확인 교수, 연결 보류 | 0 |
| 출처 페이지 스냅샷 | 70 |
| 홈페이지 본문 청크 | 334 |
| 서비스 분야 정의 | 12 |
| 검토 이력 | 8건 모두 RESOLVED |

최초 적재의 연구실 후보 37개에서 미확인 연구실명 10건을 보완하고, 중복된 교수별 임시 연구실 3개를 공동 연구실로 통합하여 44개로 정리했다. 교수 54명의 소속 연결을 모두 완료했다. 공식 공동 연구실은 한 번 표시하며 교수별 전용 사이트는 `lab_professors.group_url`과 원본 후보에 보존한다. 연구실 단위는 `data/collection/roster-resolutions.json`을 기준으로 한다.

공동 연구실: CV 3명, MIP 2명, CG 3명, ML 4명, PL 2명, CAOS 2명. 구성원 페이지에 나타난 다른 교수는 조사 기준에 자동 편입하지 않았다. 이는 포스텍의 모든 AI 연구실을 완전히 망라했다는 뜻은 아니다.

원문 청크는 해당 링크를 제공한 교수와 근거로 확인한 소속 연구실에 연결한다. 교수별 팀 페이지의 사실을 공동 연구실 전체의 사실로 자동 확대하지 않는다. 저장한 HTML의 SHA-256을 확인한 후 본문을 추출하고, 청크가 저장된 원문에 실제 포함되는지 검사한다. 본문 추출 시 스크립트·스타일·메뉴 등을 제거하고 PostgreSQL에 저장할 수 없는 NUL을 제거한다. 원본 HTML은 변경하지 않는다. HTML 구조에 따른 본문·표 추출 정확성은 상세 수집 단계에서 추가 확인한다.

현재 청크는 **확보한 홈페이지 원문**이다. Research·Members·Join 등의 하위 페이지를 전수 탐색한 자료가 아니며, 모집·진로 등의 구조화된 사실로 자동 해석하지 않았다.

## 테이블 역할

- `professors`, `labs`, `lab_professors`: 교수·연구실·연결 관계.
- `research_group_candidates`: 미확정 항목을 포함한 수집 원본.
- `source_snapshots`, `documents`: 출처 URL·확인 시각·해시·본문·청크.
- `topic_definitions`, `lab_topics`: 확정한 12개 분야와 향후 근거 기반 분류.
- `lab_recruitment`, `lab_members`, `papers`, `lab_papers`: 후속 상세 수집용. 현재 비어 있다.
- `collection_review`, `collection_audit`: 검토 항목과 제외 후보를 포함한 처리 이력.

논문 미수집은 `NOT_COLLECTED`이며 논문 0편으로 간주하지 않는다. 모집 정보가 없으면 모집 레코드가 없거나 값이 NULL이다. 분야 12개는 정의만 저장했고 연구실에 자동 배정하지 않았다. 점수 계산 준비가 완료된 데이터셋은 아니다.

## 저장 위치와 연결

- 데이터 파일: `.local/postgres/`
- 실행 로그: `.local/postgres.log`
- 적재 집계: `.local/db-import-summary.json`
- 스키마: [001_schema.sql](./001_schema.sql)
- 연결: `scripts/db.py`가 생성하는 개인 Unix 소켓, 포트 번호 `55432`, DB `labfit`.
- TCP 수신은 끄고 소켓 디렉터리 권한을 `0700`으로 제한했다.

기존 Homebrew PostgreSQL의 누락된 share/lib 경로를 우회하기 위해 `.local/pg-runtime/`에 프로젝트 전용 실행 파일·리소스 연결을 구성했다. 시스템 설치는 변경하지 않았다. `.local/`은 Git에서 제외했다.

`pgvector`·임베딩·LLM은 아직 연결하지 않았다. 임베딩 모델 선택 후 벡터 컬럼과 인덱스를 추가한다. 웹앱은 현재 `scripts/server.py`의 `/api/labs`를 통해 이 DB를 조회한다. `npm run dev`로 함께 실행한다.

## 검증

실제 적재·동일 데이터 재적재·건수 유지·외래키 제약·12개 분야 범위 제약·청크 출처 일치·미확인 값 유지·제외 기록 보존을 확인했다. `db.py verify`는 이 초기 적재 단계의 기대 상태를 검증하며, 모집·태그·논문을 추가하는 후속 단계에서는 검증 기준도 갱신해야 한다.

## 명단 정리 근거와 재현

- 최종 연구실 목록: `data/collection/resolved-labs.csv` (44개).
- 교수별 연결 목록: `data/collection/research-group-directory.csv` (54명).
- 근거·연결 기준: `data/collection/roster-resolutions.json`.
- 원문 보존: `scripts/fetch-roster-review.py`.
- 검증: `python3 scripts/verify-roster-resolutions.py`.
- 스키마 보완: `002_roster_resolution.sql`에 관계 근거·교수별 URL·페이지 표제·검토 결과 컬럼 추가.
- 변경 전 백업: `.local/backups/labfit-20261212-173746.dump`.
- 추가 백업: `python3 scripts/db.py backup`.

기존 8개 검토 기록은 삭제하지 않고 `RESOLVED` 및 근거를 저장했다. 현재 추천용 구조화 데이터(태그 배정·모집·논문 등)는 여전히 비어 있으며 목록 정리와 별개로 수집해야 한다.

## 웹앱용 자료 적재

`003_webapp.sql`과 `scripts/prepare-webapp-data.py`를 추가했다. 분야 연결 49개(30개 연구실), 과정별 모집 사실 5개, 대표 논문 6개를 저장했다. 14개 미분류 연구실은 데이터 부족으로 순위 보류다. 기존에 확인한 LIL·MLV의 논문 수 21·7은 `paper_count_status`·기간·출처에 별도로 저장하며, 대표 논문만 있는 `paper_collection_status=PARTIAL`과 구분한다.

```sh
npm run db:setup
npm run db:import
```

기존 백업의 `presentation`, 논문 수 집계 필드가 없는 경우 위 마이그레이션을 먼저 적용한다. `db.py verify`는 더 이상 상세 테이블이 비어 있어야 한다고 검사하지 않고, 근거 존재와 관계 무결성을 검사한다.
