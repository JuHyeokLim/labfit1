import React,{useEffect,useRef,useState} from 'react';
import {ChevronDown,ExternalLink} from 'lucide-react';
import VenueName from './VenueName.jsx';
import {isPreprintSource} from './venue-label.js';
import {researchText} from './profile-presentation.js';
import './research-publications.css';

export function ResearchActivity({lab}){
 const [expanded,setExpanded]=useState(false);
 const venues=(lab.venues||[]).filter(venue=>!isPreprintSource(venue));
 const summary=researchText(lab.description||lab.summary);
 const sentences=summary.split(/(?<=[.!?。])\s+|\n+/u).filter(Boolean);
 const keywords=[...new Set(lab.researchKeywords||[])];
 if(!summary&&!keywords.length&&!venues.length)return null;
 return <section className="panel research-activity">
  {venues.length>0&&<div className="research-venues"><span>주요 학회·저널</span><div>{(expanded?venues:venues.slice(0,10)).map(venue=><div className="research-venue-count" key={venue}><VenueName as="span" values={[venue]}/>{lab.venueCounts?.find(v=>v.name===venue)&&<span>{lab.venueCounts.find(v=>v.name===venue).count}<small>편</small></span>}</div>)}{venues.length>10&&<button type="button" className="venue-count-more" onClick={()=>setExpanded(!expanded)} aria-expanded={expanded}>{expanded?'접기':'더보기'}<ChevronDown size={13}/></button>}</div></div>}
  {(sentences.length>0||keywords.length>0)&&<div className="research-content"><h2>연구 내용</h2>{sentences.length>0&&<ul>{sentences.map(sentence=><li key={sentence}>{sentence}</li>)}</ul>}{keywords.length>0&&<div className="research-keywords">{keywords.map(keyword=><span key={keyword}>{keyword}</span>)}</div>}</div>}
 </section>;
}

export function PaperList({lab,compact=false,onMore}){
 const [extra,setExtra]=useState(null),[loading,setLoading]=useState(false),[error,setError]=useState(false);
 const request=useRef(null);
 useEffect(()=>()=>request.current?.abort(),[]);
 const items=compact?lab.paperExamples.slice(0,3):(extra?.items||lab.paperExamples);
 const total=extra?.total??lab.paperTotal??lab.paperExamples.length;
 async function more(){
  if(loading)return;
  setLoading(true);setError(false);
  request.current=new AbortController();
  try{
   const response=await fetch('/api/labs/'+encodeURIComponent(lab.dbId||lab.slug)+'/papers?offset='+(extra?.items.length||0),{signal:request.current.signal});
   if(!response.ok)throw new Error('조회 실패');
   const page=await response.json();
   setExtra(previous=>({total:page.total,items:[...(previous?.items||[]),...page.items]}));
  }catch(error){if(error.name!=='AbortError')setError(true)}
  finally{setLoading(false)}
 }
 if(!items.length&&!total)return null;
 return <section className="panel research-publications"><div className="panel-title"><h2>{extra?'전체 논문':'대표 논문'}</h2><span>{extra?`${items.length} / ${total}편`:`${items.length}편`}</span></div>
  <div className="publication-list">{items.map(paper=><article key={paper.id}>
   <h3>{paper.url?<a href={paper.url} target="_blank" rel="noreferrer">{paper.title}<ExternalLink size={13}/></a>:paper.title}</h3>
   <div className="publication-meta">{paper.venue&&!isPreprintSource(paper.venue)&&<VenueName as="span" values={[paper.venue]}/>}<span>{paper.year}</span></div>
   {!compact&&paper.abstract?.trim()&&<details className="publication-abstract"><summary>Abstract<ChevronDown size={14}/></summary><p>{paper.abstract}</p></details>}
  </article>)}</div>
  {compact&&onMore&&total>items.length&&<div className="publication-more"><button type="button" className="button secondary" onClick={onMore}>더보기<ChevronDown size={14}/></button></div>}
  {!compact&&lab.dataset==='public'&&(!extra||items.length<total)&&total>lab.paperExamples.length&&<div className="publication-more"><button type="button" className="button secondary" onClick={more} disabled={loading} aria-busy={loading}>{loading?'불러오는 중':error?'다시 시도':'더보기'}<ChevronDown size={14}/></button>{error&&<span role="status">논문 조회 실패 · 다시 시도</span>}</div>}
 </section>;
}
