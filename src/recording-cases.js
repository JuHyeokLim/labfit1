import {initial,goals} from './data.js';
import {topics} from './taxonomy.js';
import {emptyDetails} from './pipeline-v1.js';
export const RAG_RECORDING_INPUT='RAG로 외부 지식을 검색하고, 도구를 호출하는 AI Agent를 구현하는 연구에 관심이 있습니다.';
export function recordingProfile(){
 const name=typeof location==='undefined'?null:new URLSearchParams(location.search||'').get('case');
 if(name==='sds')return {...initial,course:'석사',topics:[topics[11],topics[6]],goal:goals[2],scale:'소형',style:'원천·이론 중심',details:emptyDetails()};
 if(name==='rag')return {...initial,course:'학부 인턴',topics:[topics[1]],goal:goals[3],scale:'무관',style:'산학·응용 중심',details:emptyDetails()};
 return null;
}
