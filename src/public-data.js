import snapshot from './collected/postech-pilot.json' assert {type:'json'};
import {topics} from './taxonomy.js';
export const publicLabs=snapshot.labs.map(l=>({...l,tags:l.tagIndices.map(i=>topics[i]),sourceDocuments:l.sourceDocuments.map(d=>({...d,lab_id:l.id}))}));
export const PUBLIC_CHECKED_AT=snapshot.checkedAt;
export function publicAssessments(lab,profile){
 const inputs=profile.topics.map(t=>({field:'topics:'+t,input:profile.details?.topics?.[t]})).concat(['course','career','environment'].map(k=>({field:k,input:profile.details?.[k]})));
 return {assessments:inputs.filter(a=>a.input?.trim()).map(a=>({...a,verdict:'PENDING',reason:'자동 부합 판정 연결 전 · 아래 공식 자료에서 직접 확인',evidence:[],source:'pending'})),documents:lab.sourceDocuments};
}
