import {researchStyle} from './profile-presentation.js';
import {careerEvidence,goals,matchingTopics} from './data.js';

// Explain existing scores and verified verdicts; never invent new claims or API calls.
export function recommendationReasons(lab,profile,limit=3){
 const reasons=[];
 const research=(lab.assessments||[]).filter(a=>a.field.startsWith('topics:')&&['SUPPORTED','PARTIAL'].includes(a.verdict));
 const strongest=research.find(a=>a.verdict==='SUPPORTED')||research[0];
 if(strongest){
  const evidence=strongest.evidence?.[0];
  const doc=lab.evidenceDocuments?.find(d=>d.doc_id===evidence?.doc_id);
  reasons.push({label:strongest.verdict==='SUPPORTED'?'세부 관심':'연구 접점',text:strongest.reason,sourceUrl:doc?.source_url});
 }else{
  const matched=matchingTopics(lab,profile);
  if(matched.length)reasons.push({label:'관심 분야',text:matched.join(' · ')+' 분야 일치'});
 }
 const career=careerEvidence(lab,profile);
 if(goals.includes(profile.goal)&&profile.goal!==goals[3]&&career.known&&career.count>0){
  const label=['기업·AI 연구소','스타트업·창업','학계·연구'][goals.indexOf(profile.goal)];
  reasons.push({label:'진로',text:`${label} 진출 ${career.count}명 · 졸업생 진로 ${career.total}명 기준`});
 }
 const environment=[];
 if(profile.scale&&profile.scale!=='무관'&&lab.scale===profile.scale)environment.push(`${lab.scale} 연구실${lab.members!=null?` · 학생 ${lab.members}명`:''}`);
 if(profile.style&&profile.style!=='무관'&&(lab.styles?.includes(profile.style)||lab.style===profile.style))environment.push(researchStyle(profile.style));
 if(environment.length)reasons.push({label:'선호 환경',text:environment.join(' / ')});
 if(reasons.length<limit&&profile.goal===goals[2]&&lab.paperCollectionStatus==='COMPLETE'&&lab.papers>0){
  reasons.push({label:'연구 활동',text:`최근 2년 현재 교수진 논문 ${lab.papers}편`});
 }
 return reasons.slice(0,limit);
}
