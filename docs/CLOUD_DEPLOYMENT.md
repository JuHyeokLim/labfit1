# 실제 분석을 포함한 클라우드 배포

## 이전 범위

React 화면 + 실제 Python API + PostgreSQL·pgvector를 함께 실행한다. 새 상세 입력은 실제 임베딩·LLM 호출로 분석한다. 촬영 시나리오나 고정 RAG 입력으로 제한하지 않는다.

이전 파일은 `deploy/data/`에 있다.

| 파일 | 내용 |
|---|---|
| `labfit.dump` | 전체 24개 테이블, 뷰·인덱스·관계·본문·논문·벡터 |
| `source-files.tar.gz` | DB가 참조하는 HTML/PDF/OpenAlex 원본 파일 1,470개 |
| `manifest.json` | 테이블별 건수·버전·파일 크기·SHA-256 |

현재 이전본: 연구실 44곳, 교수 54명, 논문 1,108편, 청크 4,527개, 벡터 4,391개. 원본 파일 누락 0개. API 키와 `.env`는 포함하지 않는다.

별도 임시 PostgreSQL에 전체 복원 후 24개 테이블 건수, 벡터 차원, 청크와 본문의 일치를 검증했다. 원본 DB는 변경하지 않았다.

## 빠른 배포 — Render Blueprint

1. 코드 묶음을 풀고 **앱 폴더를 저장소 루트**로 GitHub 저장소에 올린다. `Dockerfile`, `render.yaml`, `deploy/data/`가 루트에 있어야 한다. GitHub Desktop 또는 `git push` 사용.
2. [Render](https://dashboard.render.com/)에서 GitHub 계정을 연결한다.
3. **New → Blueprint**에서 해당 저장소를 선택한다.
4. `OPENAI_API_KEY`를 Render 입력창에 설정한다. 채팅·GitHub·프론트 코드에 넣지 않는다.
5. Blueprint가 웹 서비스와 PostgreSQL 17을 생성한다. 첫 시작 시 비어 있는 DB에 전체 이전본을 자동 복원한다. 기존 테이블이 있는 DB는 덮어쓰지 않는다.
6. 배포 로그에서 복원 건수 확인 후 Render가 발급한 HTTPS 주소 접속.
7. 팀원용 로그인: 사용자명 `labfit`, 비밀번호는 웹 서비스 환경변수 `LABFIT_ACCESS_PASSWORD`의 자동 생성값. API 키가 아니라 이 접속 비밀번호만 팀원에게 전달한다.
8. 팀원과 임의의 새로운 상세 입력으로 한 번 분석해 실제 결과를 확인한다.

`render.yaml`은 앱과 DB 모두 무료 플랜으로 정의했다. Render 무료 웹 서비스는 유휴 상태에서 잠들 수 있고 무료 DB는 생성 후 30일에 만료된다. 임시 과제용 배포 기간을 확인하고, 유료 플랜 변경은 대시보드에서 직접 선택한다. LLM·임베딩 호출 비용은 별도다.

- [Render 무료 플랜의 한도](https://render.com/docs/free)
- [Render pgvector 지원](https://render.com/docs/postgresql-extensions)
- [Render Blueprint 설정](https://render.com/docs/blueprint-spec)

현재 환경에는 Docker 엔진과 Render 로그인·배포 연결이 없어 컨테이너 빌드 및 실제 클라우드 업로드는 아직 실행하지 않았다. DB 복원과 Python·React 검증은 별도로 수행했다.

## Docker가 있는 PC·서버에서 실행

```sh
cp .env.cloud.example .env.cloud
```

`.env.cloud`에 다음 세 값을 넣는다.

```text
OPENAI_API_KEY=사용할 API 키
LABFIT_ACCESS_PASSWORD=팀원 접속 비밀번호
LABFIT_DB_PASSWORD=DB 비밀번호
```

실행:

```sh
docker compose --env-file .env.cloud up --build -d
```

접속: `http://localhost:8000/`, 사용자명 `labfit`. DB는 외부 포트를 열지 않고 Docker 내부에서만 연결한다. DB·실행 캐시는 이름 있는 볼륨에 저장한다. 외부 서버에서는 HTTPS 프록시를 앞에 둔다.

## 다른 클라우드에 배포

PostgreSQL 17과 `vector` 확장을 사용할 수 있는 DB를 만들고 Dockerfile로 앱을 실행한다.

| 환경변수 | 설정 |
|---|---|
| `DATABASE_URL` | 클라우드 PostgreSQL 연결 주소 |
| `OPENAI_API_KEY` | 실제 임베딩·LLM 호출용 서버 키 |
| `LABFIT_ACCESS_PASSWORD` | 팀원 접속 비밀번호 |
| `LABFIT_RESTORE_ON_START` | 처음 비어 있는 DB에 복원하려면 `1` |
| `PORT` | 플랫폼이 지정한 HTTP 포트, 기본 8000 |
| `LABFIT_ALLOWED_ORIGINS` | 별도 프론트 도메인을 쓰는 경우만 지정 |

DB 연결 암호는 프로세스 인자나 로그에 출력하지 않는다. 인증 없이 공개 운영하려면 `LABFIT_ALLOW_PUBLIC_ACCESS=1`이 필요하며, 이 경우 접근한 사람이 실제 분석 호출을 실행할 수 있다. 팀원 촬영에는 기본 비밀번호 방식을 사용한다.

## 데이터 갱신·수동 복원

현재 로컬 DB를 다시 내보내기:

```sh
python3 scripts/export-cloud-data.py
```

별도의 빈 클라우드 DB에 연결하는 `DATABASE_URL`을 터미널 환경변수로 설정한 뒤:

```sh
python3 scripts/restore-cloud-data.py
python3 scripts/restore-cloud-data.py --verify-only
```

복원은 새 빈 DB에만 수행한다. 기존 DB를 삭제하거나 덮어쓰는 옵션은 없다. 이전본은 이미 만든 벡터까지 포함하므로 재수집·재임베딩 비용이 발생하지 않는다.
