import React from 'react';
import {ExternalLink} from 'lucide-react';
import {recommendationReasons} from './recommendation-reasons.js';

export default function RecommendationReasons({lab,profile,limit=3,compact=false}){
 const reasons=recommendationReasons(lab,profile,limit);
 const caution=lab.assessments?.find(a=>a.field.startsWith('topics:')&&a.verdict==='CONFLICT')||lab.assessments?.find(a=>a.verdict==='CONFLICT');
 if(!reasons.length&&!caution)return null;
 return <div className={'recommendation-reasons '+(compact?'compact':'')}>
  {compact&&<span className="reasons-caption">나와 맞는 점</span>}
  <ul>{reasons.map(reason=><li key={reason.label}><span>{reason.label}</span><p>{reason.text}{reason.sourceUrl&&<a href={reason.sourceUrl} target="_blank" rel="noreferrer" aria-label={reason.label+' 근거 원문'}><ExternalLink size={11}/></a>}</p></li>)}</ul>
  {caution&&<p className="fit-caution"><span>확인할 점</span>{caution.reason}</p>}
 </div>;
}
