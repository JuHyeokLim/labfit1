import React from 'react';
import {ExternalLink} from 'lucide-react';
export function PublicSources({lab}){return <section className="panel public-sources"><div className="panel-title"><h2>공개 자료·출처</h2><span>{lab.checkedAt} 확인</span></div>{lab.assessments?.length>0&&<div className="public-inputs"><strong>입력한 상세 조건</strong>{lab.assessments.map(a=><p key={a.field}>{a.input}</p>)}<small>자동 판정 대기 · 상세 보정 0점</small></div>}<p className="micro">공식 페이지의 요약·발췌. 상세 자동 판정 및 임베딩 검색은 연결 전.</p>{lab.sourceDocuments.map(d=><article key={d.doc_id}><header><strong>{d.title}</strong><a href={d.source_url} target="_blank" rel="noreferrer">원문<ExternalLink size={12}/></a></header><p>{d.content}</p><blockquote>{d.quote}</blockquote></article>)}<div className="source-audit"><strong>수집 범위</strong><p>{lab.paperCountBasis}</p><a href={lab.publicationUrl} target="_blank" rel="noreferrer">공식 논문 목록<ExternalLink size={12}/></a><a href={lab.directoryUrl} target="_blank" rel="noreferrer">AI 대학원 연구실 소개<ExternalLink size={12}/></a></div></section>}
export function CareerReferences({lab}){return <>{lab.careerReferences?.length>0&&<div className="public-career"><p className="micro">홈페이지 공개 소속 · 경로 분류 전으로 점수 미반영</p><div className="document-chips">{lab.careerReferences.map(x=><span key={x}>{x}</span>)}</div><a className="source-link" href={lab.memberSourceUrl} target="_blank" rel="noreferrer">구성원·진로 원문<ExternalLink size={12}/></a></div>}</>}
export const PUBLIC_PRESETS=[
 {label:'언어·멀티모달',topics:[1,2,5],course:'석사',detail:'RAG와 도구를 사용하는 AI Agent에 관심이 있습니다.'},
 {label:'LLM 경량화',topics:[4,1,3],course:'석사',detail:'저비트 양자화와 KV 캐시 압축에 관심이 있습니다.'},
 {label:'비전·로보틱스',topics:[5,0,2],course:'학부 인턴',detail:'시각과 언어 지시를 활용하는 로봇 조작 연구에 관심이 있습니다.'}
];
