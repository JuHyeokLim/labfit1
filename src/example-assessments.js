import {topics} from './taxonomy.js';
import {emptyDetails,validateAssessment} from './pipeline-v1.js';
export const EXAMPLE_INPUT={dataset:'example',course:'학부 인턴',topics:[topics[1],topics[2]],goal:'대기업·AI 연구소 취업',experience:'구현·프로젝트 중심',major:'관련 전공',scale:'소형',style:'산학·응용 중심',details:{...emptyDetails(),course:'학기 중 수업과 병행하고, 구현 프로젝트에 참여하고 싶습니다.',topics:{[topics[1]]:'RAG와 도구를 사용하는 AI Agent에 관심이 있습니다.',[topics[2]]:'이미지와 언어를 함께 이해하는 모델에 관심이 있습니다.'},career:'추론 최적화와 서비스 구현 직무를 희망합니다.',environment:'정기적인 개별 면담과 협업 프로젝트를 선호합니다.',background:'RAG 서비스 구현 경험이 있으며 논문 작성 경험은 없습니다.'}};
// Fictional documents and reviewed, fixed verdicts for the exact example input only.
const research={
 mind:[['PARTIAL','언어 모델의 외부 지식 검색을 연구합니다.','RAG 관련 검색은 확인, 도구 사용 Agent는 미확인'],['SUPPORTED','이미지와 언어를 함께 이해하는 모델을 연구합니다.','이미지·언어 통합 연구 확인']],
 edge:[['UNKNOWN','저비트 양자화와 모델 압축을 연구합니다.','RAG·도구 사용 Agent 자료 없음'],['PARTIAL','멀티모달 모델의 온디바이스 추론을 연구합니다.','멀티모달 추론 확인, 이미지·언어 이해 모델 학습은 미확인']],
 move:[['UNKNOWN','로봇 행동 정책의 환경 전이를 연구합니다.','요청한 언어 연구 주제 자료 없음'],['SUPPORTED','시각과 언어 지시를 함께 이해하는 로봇 모델을 연구합니다.','시각·언어 통합 모델 연구 확인']],
 lang:[['SUPPORTED','검색 증강 생성(RAG)과 외부 도구 호출 기반 언어 모델 Agent를 연구합니다.','RAG·도구 호출 Agent 모두 확인'],['PARTIAL','문서 이미지와 텍스트의 공동 표현을 연구합니다.','문서 이미지·텍스트 결합 확인, 일반 이미지 이해 범위는 미확인']],
 vision:[['UNKNOWN','3D 복원과 장면 생성을 연구합니다.','언어 모델 세부 주제 자료 없음'],['SUPPORTED','이미지와 언어를 결합한 장면 이해 모델을 연구합니다.','이미지·언어 결합 연구 확인']],
 trust:[['PARTIAL','검색 증강 생성 모델의 환각을 평가합니다.','RAG 평가 확인, 도구 사용 Agent는 미확인'],['UNKNOWN','언어 모델 안전성과 강건성을 평가합니다.','이미지·언어 통합 연구 자료 없음']],
 bio:[['UNKNOWN','의료 영상과 임상 기록을 분석합니다.','RAG·Agent 자료 없음'],['SUPPORTED','의료 이미지와 임상 텍스트를 함께 이해하는 모델을 연구합니다.','의료 이미지·텍스트 통합 연구 확인']],
 graph:[['PARTIAL','외부 지식 검색과 그래프 검색을 연구합니다.','검색 관련 연구 확인, 도구 사용 Agent는 미확인'],['UNKNOWN','개인화 추천과 관계 추론을 연구합니다.','이미지·언어 통합 자료 없음']],
 audio:[['UNKNOWN','음성 인식과 오디오 생성을 연구합니다.','RAG·Agent 자료 없음'],['CONFLICT','이 예시 프로젝트는 음성과 텍스트만 다루며 이미지 입력은 지원하지 않습니다.','요청한 이미지 입력과 명시적 상충']],
 core:[['UNKNOWN','일반화 이론과 학습 최적화를 연구합니다.','세부 언어 주제 자료 없음'],['UNKNOWN','순차 의사결정의 이론적 성질을 분석합니다.','이미지·언어 통합 자료 없음']],
 gen:[['CONFLICT','이 예시 연구 트랙에서는 RAG와 도구 호출 Agent를 다루지 않습니다.','요청한 세부 연구 주제와 명시적 상충'],['PARTIAL','이미지·언어 조건을 결합한 영상 생성을 연구합니다.','이미지·언어 결합 확인, 이해 과제는 미확인']],
 adapt:[['UNKNOWN','적응형 로봇 제어를 연구합니다.','세부 언어 주제 자료 없음'],['PARTIAL','시각·언어 지시에 따른 로봇 정책을 연구합니다.','시각·언어 활용 확인, 이해 모델 자체 연구는 미확인']]
};
const context={
 course:{lang:['SUPPORTED','학기 중 인턴은 수업 일정에 맞추어 시간을 협의하며 시스템 구현 프로젝트에 참여합니다.','수업 병행·구현 참여 모두 확인'],mind:['PARTIAL','인턴은 모델 구현 프로젝트에 참여합니다.','구현 참여 확인, 학기 중 일정 미확인'],audio:['CONFLICT','인턴은 방학 중 전일제로만 참여합니다.','학기 중 참여 희망과 상충']},
 career:{edge:['SUPPORTED','예시 졸업생은 추론 엔진 최적화와 모델 서빙 개발 직무로 진출했습니다.','추론 최적화·서빙 직무 사례 확인'],lang:['PARTIAL','예시 졸업생은 AI 서비스 구현 직무로 진출했습니다.','서비스 구현 확인, 추론 최적화 직무 미확인']},
 environment:{lang:['PARTIAL','구성원은 협업 프로젝트에 참여합니다.','협업 확인, 정기 개별 면담 여부 미확인'],edge:['SUPPORTED','정기 개별 면담과 공동 구현 프로젝트를 운영합니다.','개별 면담·협업 모두 확인']}
};
export function exampleAssessments(lab,profile){
 const out=[],docs=[];
 function add(field,text,tuple,expected,selectionMatches=true){
  if(!text?.trim())return;
  if(text!==expected||!selectionMatches){out.push({field,input:text,verdict:'PENDING',reason:'등록된 예시 외 입력 · 자동 판정 연결 전',evidence:[],source:'pending'});return;}
  const [verdict,quote,reason]=tuple||['UNKNOWN','', '해당 요청을 판단할 예시 자료 없음'];
  const doc={doc_id:`${lab.slug}-${field}`,lab_id:lab.id,content:quote,source_url:null};if(quote)docs.push(doc);
  const result=validateAssessment({verdict,reason,evidence:verdict==='UNKNOWN'?[]:[{doc_id:doc.doc_id,quote}]},docs,lab.id);
  out.push({...result,field,input:text,source:'example'});
 }
 profile.topics.forEach(t=>{const idx=[topics[1],topics[2]].indexOf(t);add('topics:'+t,profile.details?.topics?.[t],idx<0?null:research[lab.slug]?.[idx],EXAMPLE_INPUT.details.topics[t]);});
 ['course','career','environment'].forEach(field=>{const matches=field==='course'?profile.course===EXAMPLE_INPUT.course:field==='career'?profile.goal===EXAMPLE_INPUT.goal:profile.scale===EXAMPLE_INPUT.scale&&profile.style===EXAMPLE_INPUT.style;add(field,profile.details?.[field],context[field][lab.slug],EXAMPLE_INPUT.details[field],matches);});
 return {assessments:out,documents:docs};
}
