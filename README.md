# Labfit
React 18 + Vite 기반 연구실 맞춤 분석 프로토타입.

## 실행
```sh
npm install
npm run dev
```

## 빌드
```sh
npm run build
```

## 화면
- 메인: 추천 조건 → 분야별 후보·모집 확인 → 연구실 목록 → 후보 비교 분석
- 목록: 교수 사진 영역, 연구실·교수·학과, 대표 주제, 관심과의 접점, 최근 2년 논문·주요 학회, 구성원·모집
- 독립 상세: `/#/labs/edge` 등. 개요 / 연구 실적 / 구성원·진로 / 모집·지원
- 비교: 최대 3개, 공개 근거 우선. 분석 점수는 접힌 상태로 제공
- 전체 연구실 / 북마크(localStorage), 분야·모집 필터, 검색·정렬, 모바일 대응

## 데이터 범위
모든 인물·연구실·논문·수치는 가상이며 실제 POSTECH 소속 정보를 의미하지 않습니다.
실제 수집, DB 구축, 임베딩, LLM 연결은 진행하지 않았습니다. 화면 동작 검토용 정적 예시 데이터와 규칙 기반 추천을 사용합니다.
진로는 공개 사례 수를 표시하며 전체 졸업생 진출 비율을 의미하지 않습니다. 모집 미확인 후보는 유지하고 명시적 모집 없음 후보만 제외합니다. 대학원 모집은 과정별 세부 여부를 보장하지 않습니다. 기간·필수 요건은 자동 검증하지 않습니다.

## 사진·출처 필드
`src/data.js`에서 아래 필드를 실제 수집 단계에 교체할 수 있습니다.
- `professorPhotoUrl`, `professorPhotoSourceUrl`, `professorPhotoAlt`: 목록·상세 교수 사진
- `photoUrl`, `photoSourceUrl`, `photoAlt`: 상세 연구실 사진
- `labUrl`, `recruitmentUrl`, `contactUrl`, `checkedAt`: 공식 링크·확인일
- `paperExamples[].url`: 논문 원문

현재 URL은 모두 null이며 등록 예정 또는 미연결 상태를 표시합니다. 임의의 실제 인물 사진이나 가짜 출처를 사용하지 않습니다. 이미지 로드 실패 시 대체 표시를 제공합니다.

## 헤더 이미지
POSTECH 공식 로고: https://www.postech.ac.kr/eng/about/logo.do
사용 파일: public/images/postech-logo.png
원본: https://www.postech.ac.kr/_res/postech/kor/img/sub/postech_default_logo.png

추가 조건은 기본값 없이 시작하며 자유 입력 안내는 placeholder로 제공합니다. 관심 분야 선택 안내와 경고는 해당 단계에만 표시합니다.
