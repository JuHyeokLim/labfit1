import React from 'react';
import {ChevronDown,ExternalLink} from 'lucide-react';
export function PublicSources({lab}){
 const sources=lab.sourceDocuments||[];
 return <section className="panel public-sources"><details className="source-disclosure"><summary><span>근거·출처 <small>{sources.length}건</small></span><ChevronDown size={16}/></summary><div className="source-disclosure-body">
  {sources.map(d=><article key={d.doc_id}><header><strong>{d.title}</strong><a href={d.source_url} target="_blank" rel="noreferrer">원문<ExternalLink size={12}/></a></header><blockquote>{d.quote||d.content}</blockquote></article>)}
  <div className="source-audit"><strong>자료 기준</strong><p>{lab.paperCountBasis}</p><a href={lab.directoryUrl} target="_blank" rel="noreferrer">공식 연구실 정보<ExternalLink size={12}/></a></div>
 </div></details></section>;
}
const trackLabels={BIG_TECH:'기업·AI 연구소',STARTUP:'스타트업·창업',ACADEMIA:'학계·연구',OTHER:'기타'};
function CareerRow({reference}){
 if(typeof reference==='string')return <div className="career-reference"><span>{reference}</span></div>;
 return <div className="career-reference"><div><strong>{reference.name}</strong><small>{reference.year?`${reference.year}년 · `:''}{trackLabels[reference.track]||''}</small></div><span>{reference.affiliation||''}</span>{reference.sourceUrl&&<a href={reference.sourceUrl} target="_blank" rel="noreferrer" aria-label={`${reference.name} 진로 출처`}><ExternalLink size={13}/></a>}</div>;
}
export function CareerReferences({lab}){
 const refs=lab.careerReferences||[];
 if(!refs.length)return null;
 return <div className="public-career"><div className="career-reference-list">{refs.slice(0,5).map((r,i)=><CareerRow key={i} reference={r}/>)}</div>{refs.length>5&&<details className="member-names"><summary>진로 사례 {refs.length-5}건 더 보기<ChevronDown size={14}/></summary><div className="career-reference-list">{refs.slice(5).map((r,i)=><CareerRow key={i} reference={r}/>)}</div></details>}</div>;
}
export const PUBLIC_PRESETS=[
 {label:'언어·멀티모달',topics:[1,2,5],course:'석사',detail:'RAG와 도구를 사용하는 AI Agent에 관심이 있습니다.'},
 {label:'LLM 경량화',topics:[4,1,3],course:'석사',detail:'저비트 양자화와 KV 캐시 압축에 관심이 있습니다.'},
 {label:'비전·로보틱스',topics:[5,0,2],course:'학부 인턴',detail:'시각과 언어 지시를 활용하는 로봇 조작 연구에 관심이 있습니다.'}
];
