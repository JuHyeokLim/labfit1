import snapshot from './collected/postech-pilot.json' assert {type:'json'};
import {topics} from './taxonomy.js';
import {validateAssessment} from './pipeline-v1.js';
export const publicLabs=snapshot.labs.map(l=>({...l,tags:l.tagIndices.map(i=>topics[i]),sourceDocuments:l.sourceDocuments.map(d=>({...d,lab_id:l.id}))}));
export const PUBLIC_CHECKED_AT=snapshot.checkedAt;
const liveAssessments=new Map();
export function detailInputs(profile){
 const d=profile.details||{},items=profile.topics.map(t=>({field:'topics:'+t,selection:t,input:d.topics?.[t]||''}));
 items.push({field:'course',selection:profile.course,input:d.course||''},
  {field:'career',selection:profile.goal,input:d.career||''},
  {field:'environment',selection:{scale:profile.scale,style:profile.style},input:d.environment||''});
 return items.filter(i=>i.input.trim()).map(i=>({...i,input:i.input.trim()}));
}
const assessmentKey=(labId,item)=>JSON.stringify([labId,item.field,item.selection,item.input]);
export function installPublicAssessments(profile,payload){
 const inputs=detailInputs(profile);
 for(const row of payload.results||[]){
  for(const assessment of row.assessments||[]){
   const input=inputs.find(i=>i.field===assessment.field);
   if(!input||input.input!==assessment.input)continue;
   liveAssessments.set(assessmentKey(row.lab_id,input),{assessment,documents:row.documents||[]});
  }
 }
}
export function publicAssessments(lab,profile){
 const documents=[];
 const assessments=detailInputs(profile).map(input=>{
  const live=liveAssessments.get(assessmentKey(lab.dbId,input));
  if(!live)return {...input,verdict:'PENDING',reason:'상세 조건 분석 대기',evidence:[],source:'pending'};
  const docs=live.documents.map(d=>({...d,lab_id:lab.id}));
  documents.push(...docs);
  return {...input,...validateAssessment(live.assessment,docs,lab.id),source:'live'};
 });
 return {assessments,documents:[...new Map(documents.map(d=>[d.doc_id,d])).values()]};
}
