import assert from 'node:assert/strict';
import {BASE_WEIGHTS,calculateBase,detailAdjustment,finalizeScore,validateAssessment,normalizeDetails} from '../src/pipeline-v1.js';
import {topics} from '../src/taxonomy.js';
import {EXAMPLE_INPUT} from '../src/example-assessments.js';
import {initial,rank,labs,scoreLab,conditionRecommendations} from '../src/data.js';
assert.equal(topics.length,12);assert.equal(new Set(topics).size,12);
assert.deepEqual(BASE_WEIGHTS,{topic:60,activity:15,career:15,scale:5,style:5});
const missing=calculateBase({topic:.8,activity:.6,career:null,scale:null,style:null});
assert.equal(missing.base,76);assert.equal(missing.availableWeight,75);assert.equal(missing.weights.career,0);
assert.equal(calculateBase({topic:.8,activity:.6,career:0,scale:0,style:0}).base,57);
assert.equal(calculateBase({topic:.8,activity:.6,career:0,scale:0,style:0},{career:false,scale:false,style:false}).base,76);
assert.equal(calculateBase({topic:null,activity:1,career:1,scale:1,style:1}).base,null);
assert.equal(detailAdjustment([]),0);
assert.equal(detailAdjustment([{field:'course',verdict:'SUPPORTED'},{field:'career',verdict:'SUPPORTED'},{field:'environment',verdict:'SUPPORTED'},{field:'background',verdict:'SUPPORTED'}]),0);
assert.equal(detailAdjustment([{field:'topics:a',verdict:'SUPPORTED'},{field:'topics:b',verdict:'PARTIAL'},{field:'topics:c',verdict:'UNKNOWN'}]),7.5);
assert.equal(detailAdjustment([{field:'topics:a',verdict:'UNKNOWN'}]),0);
assert.equal(finalizeScore(98,[{field:'topics:a',verdict:'SUPPORTED'}]).final,100);
assert.equal(finalizeScore(2,[{field:'topics:a',verdict:'CONFLICT'}]).final,0);
const documents=[{doc_id:'a',lab_id:'A',content:'학기 중 참여 가능'}],valid={verdict:'SUPPORTED',reason:'일정 확인',evidence:[{doc_id:'a',quote:'학기 중 참여 가능'}]};
assert.equal(validateAssessment(valid,documents,'A').verdict,'SUPPORTED');
for(const result of [{...valid,evidence:[]},{...valid,evidence:[null]},{...valid,evidence:[{doc_id:'a',quote:'없는 문구'}]},{...valid,verdict:'toString'}])assert.equal(validateAssessment(result,documents,'A').verdict,'UNKNOWN');
assert.equal(validateAssessment(valid,documents,'B').verdict,'UNKNOWN');
assert.deepEqual(normalizeDetails({topics:[topics[1]],details:{topics:{[topics[1]]:'RAG',old:'제거'}}}).topics,{[topics[1]]:'RAG'});
const baseLab=labs[0];
const knownZero=scoreLab({...baseLab,papers:0,paperCollectionStatus:'COMPLETE'},initial),failed=scoreLab({...baseLab,papers:0,paperCollectionStatus:'FAILED'},initial);
assert.equal(knownZero.baseWeights.activity>0,true);assert.equal(knownZero.features.activity,0);assert.equal(failed.baseWeights.activity,0);
assert.equal(scoreLab({...baseLab,tags:[]},initial).score,null);
const sample=rank(EXAMPLE_INPUT);
assert.ok(sample.some(l=>l.detailAdjustment!==0));assert.ok(sample.some(l=>l.assessments.some(a=>a.verdict==='CONFLICT')));
assert.ok(sample.every(l=>!l.assessments.some(a=>a.verdict==='PENDING')));
for(const l of sample){assert.equal(l.detailAdjustment,detailAdjustment(l.assessments.filter(a=>a.field.startsWith('topics:'))));assert.ok(l.score>=0&&l.score<=100);}
const altered={...EXAMPLE_INPUT,details:{...EXAMPLE_INPUT.details,topics:{[topics[1]]:'사용자가 새로 입력한 조건'}}};
assert.ok(rank(altered).every(l=>l.detailAdjustment===0&&l.assessments.find(a=>a.field==='topics:'+topics[1]).verdict==='PENDING'));
assert.deepEqual(rank(initial).map(x=>[x.id,x.score]),rank({...initial,details:{...initial.details,course:'새로운 참여 조건'}}).map(x=>[x.id,x.score]));
assert.ok(conditionRecommendations(initial,'course','학부 인턴').every(l=>l.intern===true));
assert.ok(conditionRecommendations({...initial,scale:'소형',style:'산학·응용 중심'},'style').every(l=>l.scale==='소형'&&l.style==='산학·응용 중심'));
for(const l of labs)assert.ok(l.tags.every(t=>topics.includes(t)));
for(const l of [...rank(initial),...sample]){const weights=Object.values(l.baseWeights).reduce((a,b)=>a+b,0);assert.ok(Math.abs(weights-1)<1e-9);}
console.log('통과: 12개 태그, 배점·결측·미정 재정규화, 자료 부족·수집 실패, 연구 상세 전용 보정·범위, 근거 검증, 예시/자유입력 구분, 조건별 후보');
console.log('예시 TOP 3:',sample.slice(0,3).map(l=>`${l.short} ${l.baseScore} ${l.detailAdjustment>=0?'+':''}${l.detailAdjustment} = ${l.score}`).join(' / '));
// Public snapshots and fictional assessments must never leak into one another.
const publicRows=rank(initial,{includeIneligible:true});
assert.equal(publicRows.length,5);
assert.ok(publicRows.every(l=>l.dataset==='public'&&l.sourceDocuments.length&&l.labUrl.startsWith('https://')));
assert.ok(rank(EXAMPLE_INPUT).every(l=>l.dataset==='example'));
for(const l of publicRows){
 assert.equal(l.detailAdjustment,0);
 assert.ok(l.sourceDocuments.every(d=>d.source_url.startsWith('https://')&&d.checked_at==='2026-12-12'));
 assert.ok(l.paperExamples.every(p=>p.url.startsWith('https://')&&p.abstract===null));
 if(l.paperCollectionStatus==='COMPLETE')assert.equal(l.yearly.reduce((n,y)=>n+y.count,0),l.papers);
 else assert.equal(l.baseWeights.activity,0);
}
assert.equal(scoreLab(labs.find(l=>l.slug==='postech-mlv'),{...initial,course:'석박통합'}).eligible,true);
const liveInput={...initial,details:{...initial.details,topics:{[initial.topics[0]]:'RAG'}}};
assert.ok(rank(liveInput).every(l=>l.detailAdjustment===0&&l.assessments.every(a=>a.verdict==='PENDING')));
console.log('통과: 공개 5곳/가상 자료 격리, 출처·확인일, 집계 검산, 미집계 제외, 세부 과정 미확인 유지, 자동 판정 대기');
