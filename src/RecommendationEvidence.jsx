import React from 'react';
import {ChevronDown,ExternalLink} from 'lucide-react';
import {BASE_WEIGHTS,BASE_LABELS,VERDICT_LABEL} from './pipeline-v1.js';
export const signed=n=>`${n>0?'+':''}${n}`;
export function ScoreDetails({lab,compact=false}){return <details className={'score-details policy-score '+(compact?'compact':'')}><summary>적합도 산정 내역 <ChevronDown size={15}/></summary><div className="score-content"><div className="policy-totals"><div><span>기본</span><strong>{lab.baseScore??'—'}</strong></div><div><span>상세 보정</span><strong>{signed(lab.detailAdjustment)}</strong></div><div><span>최종</span><strong>{lab.score??'—'}</strong></div></div>{Object.entries(lab.baseWeights).filter(([,w])=>w>0).map(([key,w])=><div className="score-row" key={key}><span>{BASE_LABELS[key]}<small>기준 {BASE_WEIGHTS[key]}점 · 반영 {Math.round(w*1000)/10}%</small></span><div className="track"><i style={{width:Math.round(lab.features[key]*100)+'%'}}/></div><strong>{Math.round(lab.features[key]*100)}</strong></div>)}{lab.excluded.length>0&&<div className="score-exclusions"><span>계산 제외</span>{lab.excluded.map(x=><small key={x.key}>{BASE_LABELS[x.key]} · {x.reason}</small>)}</div>}<p className="micro">확인된 항목 기준 · 연구 관심 상세 최대 ±10점</p>{lab.assessments.some(a=>a.source==='example')&&<p className="score-example-note">상세 조건에 고정 예시 판정 포함</p>}{lab.assessments.some(a=>a.source==='pending')&&<p className="score-example-note">{lab.dataset==='public'?'상세 입력 판정 대기 · 보정 미반영':'예시 외 상세 입력은 판정 대기 · 보정 미반영'}</p>}{!lab.eligible&&<p className="score-example-note">해당 과정 미지원 · 종합 추천 제외</p>}{lab.baseScore==null&&<p className="score-example-note">분야 자료 부족 · 순위 산출 보류</p>}</div></details>}
export function DetailSummary({lab}){const list=lab.assessments.filter(a=>a.field.startsWith('topics:'));if(!list.length)return null;const pending=list.every(a=>a.verdict==='PENDING');return <div className="detail-summary"><span>{pending?'연구 관심 상세 · 판정 대기':`연구 관심 상세 · ${signed(lab.detailAdjustment)}점`}</span><small>{pending?(lab.dataset==='public'?'분석 대기':'예시 외 입력 · 분석 대기'):(lab.dataset==='public'?'근거 대조 판정':'고정 예시 판정')}</small></div>}
const fieldLabel=field=>field.startsWith('topics:')?field.slice(7):({course:'희망 과정',career:'진로 목표',environment:'선호 환경'}[field]||field);
export function AssessmentPanel({lab}){
 const live=lab.dataset==='public';
 return <section className="panel assessment-panel"><details className="assessment-disclosure"><summary><span>상세 조건 분석</span><ChevronDown size={16}/></summary><div className="assessment-disclosure-body">
  {lab.assessments.length?lab.assessments.map(a=><article className="assessment-item" key={a.field}>
   <header><strong>{fieldLabel(a.field)}</strong><span className={'verdict-badge '+a.verdict}>{VERDICT_LABEL[a.verdict]}</span></header>
   <p className="assessment-input">{a.input}</p><p>{a.reason}</p>
   {a.evidence.map((e,index)=>{const doc=lab.evidenceDocuments?.find(d=>d.doc_id===e.doc_id);return <blockquote key={index}><p>{e.quote}</p><cite>{live&&doc?.source_url?<a href={doc.source_url} target="_blank" rel="noreferrer">근거 원문<ExternalLink size={12}/></a>:`예시 자료 · ${e.doc_id}`}</cite></blockquote>})}
   {a.source==='example'&&a.field.startsWith('topics:')&&<small className="assessment-foot">고정 예시 판정 · 관심 분야 평균에 반영</small>}
  </article>):<div className="assessment-empty">입력한 상세 조건 없음</div>}
  </div></details>
 </section>;
}
