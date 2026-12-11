// Local-only scoring policy. No DB, network, embedding, or LLM calls.
export const BASE_WEIGHTS={topic:60,activity:15,career:15,scale:5,style:5};
export const BASE_LABELS={topic:'관심 분야',activity:'최근 연구 활동',career:'진로 목표',scale:'선호 규모',style:'선호 연구 성격'};
export const VERDICT_VALUE={SUPPORTED:1,PARTIAL:.5,CONFLICT:-1};
export const VERDICT_LABEL={SUPPORTED:'부합',PARTIAL:'일부 부합',CONFLICT:'상충',UNKNOWN:'확인 불가',PENDING:'판정 대기'};
export const MAX_DETAIL_ADJUSTMENT=10;
export const RETRIEVAL_LIMIT=3;
export const emptyDetails=()=>({course:'',topics:{},career:'',background:'',environment:''});
export function normalizeDetails(profile){const d=profile.details||{};return {course:d.course||'',topics:Object.fromEntries(profile.topics.map(t=>[t,d.topics?.[t]||''])),career:d.career||'',background:d.background||'',environment:d.environment||''};}
const clamp=x=>Math.max(0,Math.min(1,x));
export const round=x=>Math.round((x+Number.EPSILON)*10)/10;
export function calculateBase(features,active={}){
 const keys=Object.keys(BASE_WEIGHTS);
 const included=keys.filter(k=>active[k]!==false&&Number.isFinite(features[k]));
 const availableWeight=included.reduce((sum,k)=>sum+BASE_WEIGHTS[k],0);
 const requestedWeight=keys.filter(k=>active[k]!==false).reduce((sum,k)=>sum+BASE_WEIGHTS[k],0);
 const weights=Object.fromEntries(keys.map(k=>[k,included.includes(k)&&availableWeight?BASE_WEIGHTS[k]/availableWeight:0]));
 const base=!Number.isFinite(features.topic)||availableWeight===0?null:round(100*included.reduce((sum,k)=>sum+clamp(features[k])*weights[k],0));
 return {base,weights,availableWeight,requestedWeight,coverage:requestedWeight?round(100*availableWeight/requestedWeight):0};
}
export function detailAdjustment(assessments=[]){
 const valid=assessments.filter(a=>typeof a.field==='string'&&a.field.startsWith('topics:')&&Object.hasOwn(VERDICT_VALUE,a.verdict));
 return valid.length?round(10*valid.reduce((sum,a)=>sum+VERDICT_VALUE[a.verdict],0)/valid.length):0;
}
export function finalizeScore(base,assessments=[]){const adjustment=base==null?0:detailAdjustment(assessments);return {base,adjustment,final:base==null?null:round(Math.max(0,Math.min(100,base+adjustment)))};}
export function validateAssessment(result,documents,labId){
 const unknown={verdict:'UNKNOWN',reason:'응답 형식 또는 근거 검증 실패',evidence:[]};
 if(!result||!['SUPPORTED','PARTIAL','CONFLICT','UNKNOWN'].includes(result.verdict)||typeof result.reason!=='string'||!Array.isArray(result.evidence))return unknown;
 if(result.verdict==='UNKNOWN')return {verdict:result.verdict,reason:result.reason,evidence:[]};
 if(!result.evidence.length)return unknown;
 return result.evidence.every(e=>{if(!e||typeof e.quote!=='string'||!e.quote.trim())return false;const doc=documents.find(d=>d.doc_id===e.doc_id&&d.lab_id===labId);return doc&&typeof doc.content==='string'&&doc.content.includes(e.quote);})?result:unknown;
}
