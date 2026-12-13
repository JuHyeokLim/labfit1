import React from 'react';
import {LoaderCircle,RotateCcw} from 'lucide-react';

export default function DetailAnalysisStatus({analysis,onAnalyze,onEdit}){
 const running=analysis.status==='running';
 const progress=analysis.total?Math.min(100,Math.round(100*(analysis.completed||0)/analysis.total)):0;
 return <section className="analysis-wait" aria-busy={running} aria-live="polite">
  {running?<><div className="analysis-wait-icon"><LoaderCircle className="analysis-spinner" size={25}/></div><h1>연구실 분석 중</h1><p>관심 분야·상세 조건 검토</p><progress aria-label="연구실 분석 진행" value={progress||undefined} max={100}/></>
   :<><h1>{analysis.status==='idle'?'상세 조건 분석':'분석을 완료하지 못했어요'}</h1><p>{analysis.status==='idle'?'조건에 맞는 연구실 확인':'다시 시도하거나 조건을 수정해 주세요.'}</p><button className="button primary" onClick={onAnalyze}><RotateCcw size={14}/>{analysis.status==='idle'?'분석 시작':'다시 분석'}</button></>}
  <button className="text-button" onClick={onEdit}>조건 수정</button>
 </section>;
}
