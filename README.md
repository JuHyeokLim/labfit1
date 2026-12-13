# Labfit — POSTECH 연구실 탐색

React + PostgreSQL 기반 과제 발표용 웹앱. 실제 DB의 연구실 44개·교수 54명을 조회한다.

## 실행

```sh
npm run dev
```

브라우저: **http://127.0.0.1:5173/**

DB 시작 → API(8000) → React(5173)를 함께 실행한다. 종료는 터미널에서 Ctrl+C. PostgreSQL은 별도로 유지되며 `python3 scripts/db.py stop`으로 종료할 수 있다.

빌드한 화면을 실행할 때는 개발 서버를 종료한 뒤:

```sh
npm run build
npm start
```

브라우저: http://127.0.0.1:8000/

## 현재 동작

- PostgreSQL의 연구실 44곳·교수 54명, 연구 분야 태그 확보 43곳.
- 조건별 추천, TOP 3, 전체 연구실, 비교·저장, 독립 상세 페이지.
- 선택 항목 기반 기본 점수와 실제 상세 입력 임베딩·LLM 근거 판정.
- 상세 분석 완료 후 결과 표시. 관심 분야 상세만 최대 ±10점 보정.
- 학회·저널별 전체 수집 논문 집계, 논문 더보기·Abstract 펼치기.
- 수집·저장 방식과 추천 기준 페이지.
- SDS 촬영 케이스: 공식 현재 학생 9명(박사 4·석사 5), DB 대조 완료.

## 클라우드 배포·팀원 공유

- [실제 분석 포함 배포 방법](docs/CLOUD_DEPLOYMENT.md)
- [데이터 수집 및 추천 파이프라인](docs/PRESENTATION_PIPELINE.md)
- [참고용 촬영 순서·멘트](docs/RECORDING_SCENARIO.md)

`Dockerfile`과 `render.yaml`로 React + 실제 Python API + PostgreSQL·pgvector를 배포한다. `deploy/data/`에는 전체 DB와 원본 파일이 포함되어 있어 재수집·재임베딩 없이 시작한다. 새 상세 입력은 실제 API로 분석하며 시나리오나 고정 문장으로 제한하지 않는다.

코드를 GitHub 저장소 루트에 올리고 Render의 New → Blueprint에서 선택한 뒤 `OPENAI_API_KEY`를 서버 환경변수에 입력한다. 앱·PostgreSQL이 생성되고 빈 DB에만 전체 자료를 자동 복원한다. 팀원 로그인은 사용자명 `labfit`, 서버 환경변수 `LABFIT_ACCESS_PASSWORD`에 표시된 접속 비밀번호다.

Docker가 있는 PC·서버에서는 `.env.cloud.example`을 `.env.cloud`로 복사하고 값을 채운 뒤:

```sh
docker compose --env-file .env.cloud up --build -d
```

전체 DB 이전·복원 검증은 완료했다. Docker 엔진·클라우드 계정 연결이 없는 현재 환경에서는 실제 이미지 빌드·클라우드 배포를 완료한 것은 아니다.

로컬 촬영 참고 조건: `http://127.0.0.1:5173/?case=sds#/`. 이 주소는 초기 입력만 설정하며 추천 점수·순위는 실제 코드가 계산한다.

기존 `npm run share`는 Mac을 켜두는 임시 촬영 도구로, 제한된 기존 분석만 재사용한다. **현재 준비한 실제 분석 클라우드 배포와는 별개**이며 클라우드는 `scripts/cloud-start.py`로 실행한다.

## 검증

```sh
npm test
# 서버 실행 중
npm run test:live
python3 scripts/db.py verify
npm run build
```

## DB 자료 재적재

기존 수집 원본이 있는 현재 프로젝트에서:

```sh
npm run db:setup
npm run db:import
```

원본 HTML은 Git에서 제외되어 있다. 다른 컴퓨터에서 원본 없이 재구축하려면 수집 원본 또는 DB 백업을 함께 준비해야 한다.

## 주요 파일

- `scripts/server.py`: DB 조회 API, 빌드 파일 서빙.
- `scripts/prepare-webapp-data.py`: 근거 기반 초기 태그·기존 공개 자료 적재.
- `scripts/db.py`, `db/`: DB 실행·적재·검증·스키마.
- `src/main.jsx`, `src/data.js`: React 화면 및 확정한 추천 점수 계산.
- `tests/live-api.test.mjs`: 실제 API와 추천 계산 통합 검증.

[수집·추천 파이프라인](docs/PRESENTATION_PIPELINE.md) · [DB 안내](db/README.md) · [연구실 목록 CSV](data/collection/resolved-labs.csv) · [실제 분석 클라우드 배포](docs/CLOUD_DEPLOYMENT.md)
