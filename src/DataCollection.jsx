import React,{useEffect,useState} from 'react';
import {ArrowRight,ChevronDown,ExternalLink} from 'lucide-react';
import './data-collection.css';

const sources=[
 ['인공지능대학원','전임·참여교수 명단','https://ai.postech.ac.kr/sub020101/index'],
 ['CSRankings','POSTECH · AI 관련 5개 분야 · 2022–2026','https://csrankings.org/'],
 ['연구실 공식 홈페이지','연구·구성원·진로·지원 안내',null],
 ['OpenAlex','교수별 논문 메타데이터·초록','https://openalex.org/']
];
const storage=[
 ['professors · lab_professors','교수 정보·연구실 소속 관계'],
 ['labs · lab_topics','연구실 소개·키워드·12개 분야 태그·규모·연구 성격'],
 ['lab_recruitment','과정별 참여·지원 근거·조건·제출 서류'],
 ['lab_members','현재 학생·졸업생·과정·진로·기관'],
 ['papers · professor_papers','논문 제목·초록·연도·학회·교수 연결·소속 확인 상태'],
 ['source_snapshots','원문 전체·정리된 본문·출처·수집 시점·원본 파일 경로·해시'],
 ['web_document_chunks','청크 원문·원문 내 위치·본문 해시'],
 ['web_chunk_embeddings','본문 해시·임베딩 모델·1,536차원 벡터'],
 ['lab_profile_extractions · lab_fact_evidence','추출 원본·검증 결과·항목별 근거 인용·출처 연결']
];

function Section({number,title,children}){
 return <section className="collection-section"><div className="collection-section-heading"><span>{number}</span><h2>{title}</h2></div>{children}</section>;
}

export default function DataCollection({initialInfo=null}){
 const [info,setInfo]=useState(initialInfo),[failed,setFailed]=useState(false);
 useEffect(()=>{
  if(initialInfo)return;
  const controller=new AbortController();
  fetch('/api/collection',{signal:controller.signal}).then(async response=>{
   if(!response.ok)throw new Error('조회 실패');
   setInfo(await response.json());
  }).catch(error=>{if(error.name!=='AbortError')setFailed(true)});
  return()=>controller.abort();
 },[initialInfo]);
 const count=key=>info?.[key]!=null?info[key].toLocaleString('ko-KR'):'—';
 return <div className="collection-page">
  <header className="collection-header"><h1>데이터 수집</h1><p>수집 범위·처리 과정·저장 구조</p></header>
  <div className="collection-stats">{[['labs','연구실','곳'],['webPages','홈페이지 본문','페이지'],['papers','논문','편']].map(([key,label,unit])=><div key={key}><span>{label}</span><strong>{count(key)}<small>{unit}</small></strong></div>)}</div>
  {failed&&<p className="collection-load-error">저장 건수 조회 불가 · DB 연결 확인</p>}
  <div className="collection-flow" aria-label="데이터 처리 흐름">{['출처 확보','본문 추출','청킹·임베딩','정형 정보 추출','DB 저장'].map((step,index)=><React.Fragment key={step}><span>{step}</span>{index<4&&<ArrowRight size={13}/>}</React.Fragment>)}</div>

  <Section number="01" title="조사 대상 선정">
   <p>인공지능대학원 공식 교수 명단과 CSRankings의 POSTECH 연구자를 합쳐 조사 대상 구성.</p>
   <div className="collection-source-list">{sources.map(([name,description,url])=><div key={name}><strong>{name}</strong><span>{description}</span>{url&&<a href={url} target="_blank" rel="noreferrer" aria-label={name+' 출처'}><ExternalLink size={13}/></a>}</div>)}</div>
   <p className="collection-note">공식 HTML·CSV를 코드로 추출한 뒤 이름·소속·홈페이지 대조. 명예교수·외부 소속 제외, 공동 연구실 중복 통합.</p>
   <div className="collection-inline-fact">교수 {count('professors')}명<ArrowRight size={13}/>연구실 {count('labs')}곳</div>
   <details className="collection-more"><summary>범위 상세<ChevronDown size={14}/></summary><div>CSRankings 분야: AI·컴퓨터비전·머신러닝/데이터마이닝·자연어처리·로보틱스. 선정 출처에 포함된 연구실 기준이며, 컴퓨터공학과·전자전기공학과 공식 자료로 소속과 주소 보완.</div></details>
  </Section>

  <Section number="02" title="홈페이지·논문 수집">
   <div className="collection-two-columns"><div><h3>홈페이지</h3><p>연구·구성원·졸업생·지원 안내 링크를 코드로 탐색. HTML에서 스크립트·스타일·태그를 제거하고 텍스트 추출.</p><small>curl · BeautifulSoup · Trafilatura</small></div><div><h3>논문</h3><p>교수의 OpenAlex Author ID를 확인한 뒤 API 조회. 제목·초록·학회·연도·원문 링크 수집.</p><small>수집 기간 2024.01.01–2026.12.12</small></div></div>
   <details className="collection-more"><summary>수집·보존 기준<ChevronDown size={14}/></summary><div><ul><li>연구실당 최대 24페이지·링크 깊이 2단계. 접속 실패·빈 본문 별도 기록.</li><li>HTML/PDF 원본 파일과 전체 텍스트 보존. 본문 추출 결과에 메뉴 일부 포함 가능.</li><li>OpenAlex 동명이인 확인·중복 논문 정리. 확인된 교수 ID 범위에서 수집.</li><li>과거 타 기관 소속 논문도 보존하되 소속 상태 구분. 활동 점수는 현재 교수진의 2025–2026년 논문 수 기준.</li></ul></div></details>
  </Section>

  <Section number="03" title="본문 청킹·임베딩">
   <p><code>cleaned_content</code>를 문단·문장 경계에 맞춰 분할한 뒤 벡터 생성.</p>
   <div className="collection-settings"><div><span>청크 크기</span><strong>최대 800자</strong></div><div><span>중복 구간</span><strong>100자</strong></div><div><span>토큰 상한</span><strong>512토큰</strong></div><div><span>임베딩</span><strong>text-embedding-3-small</strong></div></div>
   <p className="collection-note">청크 {count('chunks')}개 → 동일 본문 중복 제거 → 벡터 {count('embeddings')}개 저장. 원문 위치·출처·연구실 연결 유지.</p>
   <p className="collection-note">현재 임베딩 대상은 홈페이지 본문. 논문 초록 {count('abstracts')}편은 원문 저장까지만 진행.</p>
  </Section>

  <Section number="04" title="정형 정보 추출·검증">
   <p>연구실별 벡터 검색으로 관련 청크를 찾고, 연결된 페이지 전체를 LLM에 전달. 구성원 페이지는 인원 누락을 줄이기 위해 별도로 포함.</p>
   <div className="collection-settings"><div><span>추출 모델</span><strong>gpt-6-luna</strong></div><div><span>응답 형식</span><strong>Structured Outputs</strong></div></div>
   <ul className="collection-rules"><li>연구 분야·과정별 지원·구성원·진로·연구 성격·협력 기업 추출</li><li>문서 ID·원문 인용 검증 후 저장. 근거 부족은 <code>NULL</code></li><li>과정 지원은 참여 이력·과거 공고·공식 안내 기준. 현재 모집 여부와 구분</li><li>구성원 과정은 명시된 경우만 기록. 규모는 공개 명단 기준으로 코드에서 분류</li></ul>
   {info?.example&&<details className="collection-more"><summary>실제 저장 예시<ChevronDown size={14}/></summary><div><strong>{info.example.lab}</strong><blockquote>{info.example.quote}</blockquote><p>학부 연구 참여·지원 근거: {info.example.acceptsCourse===true?'확인':info.example.acceptsCourse===false?'명시적 미지원':'미확인'}</p><p>{info.example.conditions}</p>{info.example.sourceUrl&&<a href={info.example.sourceUrl} target="_blank" rel="noreferrer">근거 원문<ExternalLink size={12}/></a>}</div></details>}
  </Section>

  <Section number="05" title="저장 구조">
   <p>PostgreSQL에 정형 정보·본문·근거를 저장하고, pgvector로 임베딩 벡터 보관. HTML/PDF 원본은 파일로 보관하고 DB에서 경로 연결.</p>
   <div className="collection-storage-table">{storage.map(([table,description])=><div key={table}><code>{table}</code><span>{description}</span></div>)}</div>
   <p className="collection-note">정형 정보는 기본 추천 점수에 사용. 벡터는 상세 입력과 관련된 근거 검색에 사용하며, 유사도 자체는 추천 점수에 미반영.</p>
  </Section>
  {info?.collectedAt&&<p className="collection-date">원문 수집 기준 {info.collectedAt}</p>}
 </div>;
}
