import {isPreprintSource} from './venue-label.js';
import {researchText} from './profile-presentation.js';
import {emptyDetails,calculateBase,finalizeScore} from './pipeline-v1.js';
import {topics} from './taxonomy.js';
import {exampleAssessments} from './example-assessments.js';
import {publicLabs,publicAssessments} from './public-data.js';
export {topics} from './taxonomy.js';
export const goals=['대기업·AI 연구소 취업','스타트업·창업','해외 포닥·학계 진출','미정 · 연구 몰입'];
export const initial={dataset:'public',course:'석사',topics:[topics[1],topics[2],topics[4]],goal:goals[0],experience:'구현·프로젝트 중심',major:'관련 전공',scale:'무관',style:'무관',details:emptyDetails()};
const rows=[
['MIND','Multimodal Intelligence Lab','김하준','인공지능대학원',[2,0,1],22,18,11,0,'대형','원천·이론 중심',true,'시각·언어 통합 모델, 멀티모달 추론, 효율적 학습','VLM, VLA, 비전 언어, 이미지 이해','Efficient Visual-Language Reasoning','CVPR'],
['EDGE','Efficient AI Systems Lab','이서윤','컴퓨터공학과',[4,2,11],14,15,8,0,'중형','산학·응용 중심',true,'모델 압축, 저비트 양자화, 온디바이스 추론','4-bit 양자화, 온디바이스, 모델 압축, VLA','Low-bit Models for On-device Intelligence','MLSys'],
['MOVE','Embodied Intelligence Lab','박도현','전자전기공학과',[5,2,7],11,12,7,1,'소형','산학·응용 중심',null,'시각·언어·행동 모델, 로봇 학습, 환경 일반화','VLA, 로봇, 행동 모델, embodied','Learning Generalizable Vision-Language Actions','CoRL'],
['LANG','Language & Knowledge Lab','정유진','컴퓨터공학과',[1,2,8],18,21,13,0,'중형','원천·이론 중심',true,'검색 증강 생성, 외부 지식 결합, 언어 추론','RAG, 검색증강생성, LLM, 추론','Grounded Retrieval for Language Models','ACL'],
['VISION','Visual Computing Lab','최지우','컴퓨터공학과',[0,3,2],26,25,16,2,'대형','원천·이론 중심',false,'3D 표현, 시각 지능, 이미지·공간 생성','3D, diffusion, 비전, 생성','Structured 3D Generation with Diffusion','ICCV'],
['TRUST','Trustworthy AI Lab','윤서진','인공지능대학원',[9,1,11],9,10,6,2,'소형','원천·이론 중심',true,'언어 모델 안전성, 강건성 평가, 신뢰성','안전성, hallucination, 신뢰성','Evaluating Robustness in Foundation Models','NeurIPS'],
['BIO','AI for Health Lab','한수빈','인공지능대학원',[6,0,2],16,16,7,0,'중형','산학·응용 중심',null,'의료 영상 분석, 임상 데이터, 멀티모달 학습','의료, 바이오, 영상, 임상','Multimodal Learning for Clinical Data','MICCAI'],
['GRAPH','Graph & Data Intelligence Lab','오민준','컴퓨터공학과',[8,1,7],12,13,7,0,'중형','산학·응용 중심',true,'그래프 학습, 추천 시스템, 데이터 마이닝','추천, 그래프, 데이터마이닝','Graph Learning for Personalized Discovery','KDD'],
['AUDIO','Speech & Audio Lab','임채원','전자전기공학과',[10,1,2],8,9,5,1,'소형','산학·응용 중심',true,'음성·언어 통합 모델, 오디오 생성, 음성 처리','음성, 오디오, speech','Unified Speech and Language Representations','ICASSP'],
['CORE','Learning & Optimization Lab','서준호','인공지능대학원',[11,7,4],10,14,10,2,'소형','원천·이론 중심',null,'학습 최적화, 안정적 학습, 의사결정 이론','최적화, 강화학습, 이론','Stable Optimization for Adaptive Learning','ICML'],
['GEN','Generative Intelligence Lab','강다은','컴퓨터공학과',[3,0,2],20,19,12,1,'대형','원천·이론 중심',true,'이미지·영상 생성, 생성 제어, 모달리티 결합','diffusion, 생성모델, video','Controllable Video Generation','ICLR'],
['ADAPT','Adaptive Robotics Lab','조시우','전자전기공학과',[5,7,4],13,11,6,1,'중형','산학·응용 중심',false,'적응형 로봇 학습, 강화학습, 제어 모델','로봇, 제어, 강화학습','Adaptive Policies for Real-world Robotics','ICRA']];
const venues=[['CVPR','ICCV','NeurIPS'],['MLSys','ICLR','NeurIPS'],['CoRL','ICRA','RSS'],['ACL','EMNLP','NAACL'],['ICCV','CVPR','SIGGRAPH'],['NeurIPS','ICLR','ACL'],['MICCAI','CVPR','NeurIPS'],['KDD','WWW','ICLR'],['ICASSP','Interspeech','ACL'],['ICML','NeurIPS','ICLR'],['ICLR','CVPR','NeurIPS'],['ICRA','CoRL','RSS']];
const details=[
['시각·언어 정보를 결합해 이미지에 대한 질문에 답하고 복합적인 추론을 수행하는 모델을 연구합니다. 비전·언어 모델의 학습 효율과 실제 환경에서의 활용이 주요 관심사입니다.','Vision-Language Models with Structured Reasoning','Visual Instruction Tuning with Fewer Samples'],
['모델의 크기와 연산량을 줄여 제한된 장치에서도 AI를 실행하는 방법을 연구합니다. 저비트 양자화와 모델 압축, 멀티모달 모델의 온디바이스 추론을 다룹니다.','Quantization-aware Adaptation for Multimodal Models','Memory-efficient Inference on Edge Devices'],
['로봇이 시각과 언어 지시를 이해하고 행동하도록 만드는 모델을 연구합니다. 시각·언어·행동 모델과 새로운 환경으로의 정책 전이가 주요 연구 주제입니다.','Robotic Manipulation from Language Instructions','Adapting Robot Policies to Unseen Environments'],
['언어 모델이 외부 지식을 검색하고 근거에 기반해 답변하는 방법을 연구합니다. 검색 증강 생성, 지식 결합, 복합 질의에 대한 추론을 다룹니다.','Adaptive Retrieval for Grounded Reasoning','Knowledge-aware Generation with Evidence'],
['이미지와 영상에서 3차원 구조를 이해하고 새로운 장면을 생성하는 방법을 연구합니다. 3D 표현과 확산 모델을 통한 공간 생성이 주요 연구 주제입니다.','Consistent Scene Generation from Images','Learning Geometric Representations in the Wild'],
['언어 모델의 안전성과 강건성을 평가하고 개선하는 방법을 연구합니다. 모델의 잘못된 응답을 분석하고 신뢰할 수 있는 평가 체계를 설계합니다.','Measuring Hallucination in Language Models','Robust Alignment under Distribution Shifts'],
['의료 영상과 임상 기록 등 서로 다른 의료 데이터를 함께 활용하는 AI를 연구합니다. 데이터가 제한된 환경에서의 학습과 임상 적용 가능성을 다룹니다.','Learning from Limited Medical Annotations','Joint Representations of Images and Clinical Notes'],
['관계가 연결된 데이터에서 패턴을 발견하는 그래프 학습을 연구합니다. 개인화 추천, 관계 추론, 대규모 데이터 마이닝이 주요 연구 주제입니다.','Scalable Graph Retrieval for Recommendation','Temporal Patterns in Connected Data'],
['음성과 텍스트를 함께 이해하는 모델을 연구합니다. 효율적인 음성 인식, 오디오 생성, 음성·언어 표현 학습을 다룹니다.','Efficient Audio Generation with Shared Representations','Speech Understanding under Noisy Conditions'],
['기계학습 알고리즘이 안정적으로 학습하는 원리와 최적화 방법을 연구합니다. 일반화 이론과 순차 의사결정의 수학적 성질을 다룹니다.','Understanding Generalization in Adaptive Models','Convergence Guarantees for Sequential Decisions'],
['이미지와 영상을 생성하고 사용자의 의도에 맞게 제어하는 모델을 연구합니다. 확산 모델의 제어성과 다양한 모달리티의 결합이 주요 관심사입니다.','Consistent Visual Generation with Sparse Controls','Compositional Diffusion for Multimodal Inputs'],
['환경 변화에 대응하는 로봇의 의사결정과 제어를 연구합니다. 강화학습을 실제 로봇에 적용하고 효율적인 적응 정책을 설계합니다.','Data-efficient Reinforcement Learning for Control','Robust Policies under Dynamic Environments']];
export const careerLabels=['기업·AI 연구소','스타트업·창업','학계·해외 연구'];
const exampleLabs=rows.map((r,i)=>{
 const recentFirst=Math.floor(r[6]*.45), topFirst=Math.floor(r[7]*.45);
 const yearly=[{year:2023,count:Math.round(r[6]*.55),top:Math.round(r[7]*.55)},{year:2024,count:Math.round(r[6]*.7),top:Math.round(r[7]*.7)},{year:2025,count:recentFirst,top:topFirst},{year:2026,count:r[6]-recentFirst,top:r[7]-topFirst}];
 const phd=Math.floor(r[5]*.4),intern=Math.floor(r[5]*.15),integrated=Math.floor(r[5]*.2);
 const alumni=i===2||i===6||i===9?null:careerLabels.map((label,j)=>({label,count:j===r[8]?5+i%3:1+i%2}));
 return {dataset:'example',id:i+publicLabs.length,slug:r[0].toLowerCase(),short:r[0],name:r[1],pi:r[2],dept:r[3],tags:r[4].map(t=>topics[t]),members:r[5],papers:r[6],top:r[7],career:r[8],scale:r[9],style:i===2||i===6?null:r[10],intern:r[11],summary:r[12],keywords:r[13],paper:r[14],venue:r[15],venues:venues[i],color:['blue','mint','violet','orange'][i%4],
 professorPhotoUrl:null,professorPhotoSourceUrl:null,professorPhotoAlt:r[2]+' 교수 사진',photoUrl:null,photoSourceUrl:null,photoAlt:r[1]+' 연구실 사진',labUrl:null,recruitmentUrl:null,contactUrl:null,checkedAt:null,
 recruiting:i===9?false:i===6?null:true,docs:i%2?['CV','성적표','포트폴리오']:['CV','성적표','연구계획서'],description:details[i][0],yearly,alumni,paperCollectionStatus:i===6?'INCOMPLETE':'COMPLETE',
 memberGroups:[{label:'박사',count:phd},{label:'석박통합',count:integrated},{label:'석사',count:r[5]-phd-intern-integrated},{label:'인턴',count:intern}],
 paperExamples:[r[14],details[i][1],details[i][2]].map((title,j)=>({id:`${i}-${j}`,title,venue:venues[i][j],year:j===2?2025:2026,url:null,abstract:details[i][0]})),
 recruitment:[{course:'학부 인턴',status:r[11],period:null,requirement:'지원 동기 · 관심 연구 · 인턴 가능 기간'},{course:'대학원',status:i===9?false:i===6?null:true,period:null,requirement:'관련 분야 기초 · 연구 관심사 · 경험 정리'}]};
});
export const labs=[...publicLabs,...exampleLabs];
export function installPublicCatalog(catalog){
 if(!Array.isArray(catalog)||!catalog.length||catalog.some((l,i)=>l.id!==i||l.dataset!=='public'||!Array.isArray(l.tags)))throw new Error('연구실 데이터 형식 오류');
 catalog=catalog.map(l=>({...l,venues:(l.venues||[]).filter(v=>!isPreprintSource(v)),summary:researchText(l.summary),description:researchText(l.description)}));
 publicLabs.splice(0,publicLabs.length,...catalog);
 const examples=exampleLabs.map((lab,i)=>({...lab,id:catalog.length+i}));
 labs.splice(0,labs.length,...catalog,...examples);
}
export function recruitmentStatus(lab,profile){if(lab.courseSupportByCourse)return lab.courseSupportByCourse[profile.course]??null;return profile.course==='학부 인턴'?lab.intern:lab.recruitingByCourse?lab.recruitingByCourse[profile.course]??null:lab.recruiting;}
export function requiredDocsForCourse(lab,profile){const item=lab.recruitment?.find(r=>r.course===profile.course);return item&&Array.isArray(item.requiredDocs)?item.requiredDocs:lab.docs||[];}
export function matchingTopics(lab,profile){return profile.topics.filter(t=>lab.tags.includes(t));}
export function matchingKeywords(){return [];}
export function careerEvidence(lab,profile){if(lab.careerCollectionStatus==='REVIEW')return {known:false,count:0,total:0,label:'공개 진로 분류 검토 중'};if(!lab.alumni?.length||!lab.alumni.some(a=>a.count>0))return {known:false,count:0,total:0,label:lab.dataset==='public'?'진로 정보 미확인':'진로 정보 미공개'};const goal=goals.indexOf(profile.goal);const total=lab.alumni.reduce((s,x)=>s+x.count,0);if(goal===3)return {known:true,count:total,total,label:`졸업생 진로 사례 ${total}건`};const count=lab.alumni[goal]?.count||0;return {known:true,count,total,label:`${careerLabels[goal]} 진출 ${count}명`};}
export function connection(lab,profile){const kw=matchingKeywords(lab,profile);if(kw.length)return `${kw.join(' · ')} 관련 연구`;const mt=matchingTopics(lab,profile);return mt.length?`${mt.join(' · ')} 분야 일치`:'직접 일치 분야 없음';}
export function scoreLab(l,profile){
 const tw=[.5,.3,.2].slice(0,profile.topics.length),total=tw.reduce((a,b)=>a+b,0)||1;
 const topic=l.tags?.length&&profile.topics.length?profile.topics.reduce((sum,t,i)=>sum+(l.tags.includes(t)?tw[i]:0),0)/total:null;
 const ce=careerEvidence(l,profile);
 const knownStyle=Boolean(l.styles?.length||l.style?.trim());
 const features={topic,activity:l.paperCollectionStatus==='COMPLETE'&&Number.isFinite(l.papers)?Math.min(l.papers/20,1):null,career:ce.known&&ce.total>0?ce.count/ce.total:null,scale:l.scale==null?null:Number(l.scale===profile.scale),style:knownStyle?Number(l.styles?.length?l.styles.includes(profile.style):l.style===profile.style):null};
 const active={career:profile.goal!==goals[3],scale:profile.scale!=='무관',style:profile.style!=='무관'};
 const calc=calculateBase(features,active),sample=l.dataset==='public'?publicAssessments(l,profile):exampleAssessments(l,profile),final=finalizeScore(calc.base,sample.assessments);
 const excluded=Object.keys(calc.weights).filter(k=>calc.weights[k]===0).map(key=>({key,reason:active[key]===false?'미정·무관':key==='activity'?'집계 미완료':l.dataset==='public'?(key==='career'&&l.careerCollectionStatus==='REVIEW'?'분류 검토 중':key==='scale'&&l.members!=null?'분류 미확정':'미확인'):'미공개'}));
 return {...l,topic:topic==null?null:Math.round(topic*100),momentum:features.activity==null?null:Math.round(features.activity*100),score:final.final,baseScore:calc.base,detailAdjustment:final.adjustment,baseWeights:calc.weights,features,excluded,coverage:calc.coverage,availableWeight:calc.availableWeight,assessments:sample.assessments,evidenceDocuments:sample.documents,eligible:recruitmentStatus(l,profile)!==false};
}
export function compareScores(a,b){return (b.score??-Infinity)-(a.score??-Infinity)||(b.baseScore??-Infinity)-(a.baseScore??-Infinity)||a.id-b.id;}
export function rank(profile,{includeIneligible=false}={}){
 return labs.filter(l=>l.dataset===(profile.dataset||'public')).map(l=>scoreLab(l,profile)).filter(l=>includeIneligible||(l.eligible&&l.score!=null)).sort(compareScores);
}
export function conditionRecommendations(profile,kind,value){
 if(kind==='topic')return rank({...profile,topics:[value]}).filter(l=>l.tags.includes(value)).slice(0,3);
 if(kind==='course'){const p={...profile,course:value};return rank(p).filter(l=>recruitmentStatus(l,p)===true).slice(0,3);}
 if(kind==='career'){if(value===goals[3])return rank({...profile,goal:value}).slice(0,3);const p={...profile,goal:value};return rank(p).filter(l=>{const e=careerEvidence(l,p);return e.known&&e.count>0;}).slice(0,3);}
 return rank(profile).filter(l=>(profile.scale==='무관'||l.scale===profile.scale)&&(profile.style==='무관'||(l.styles?.length?l.styles.includes(profile.style):l.style===profile.style))).slice(0,3);
}
