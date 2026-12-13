import React from 'react';
import {ChevronDown,ExternalLink,FileText} from 'lucide-react';
import {researchStyle} from './profile-presentation.js';
import {requiredDocsForCourse} from './data.js';

const basisLabels={MEMBER_RECORD:'참여 기록',PAST_NOTICE:'과거 공고',OFFICIAL_GUIDE:'지원 안내',EXPLICIT_NON_SUPPORT:'미지원 안내'};
export function SupportStatus({value}){
 if(value==null)return <span className="support-inquiry">참여 조건 문의</span>;
 return <span className={`status ${value===true?'yes':value===false?'no':'unknown'}`}>{value===true?'참여 이력·안내 있음':value===false?'미지원':'미확인'}</span>;
}

export function ResearchOverview({lab}){
 const keywords=lab.researchKeywords?.length?lab.researchKeywords:lab.summary.split(', ');
 return <section className="panel"><div className="panel-title"><h2>연구실 소개</h2></div>
  {lab.description&&<p className="lab-description">{lab.description}</p>}
  <div className="research-keywords">{keywords.map(keyword=><span key={keyword}>{keyword}</span>)}</div>
  {lab.styles?.length>0&&<div className="profile-info-row"><span>연구 성격</span><strong>{lab.styles.map(researchStyle).join(' · ')}</strong></div>}
  {lab.industryPartners?.length>0&&<div className="profile-info-row"><span>협력 기업</span><strong>{lab.industryPartners.join(' · ')}</strong></div>}
 </section>;
}

export function MemberNames({lab}){
 if(!lab.currentMembers?.length)return null;
 return <>
  <details className="member-names"><summary>구성원 명단<ChevronDown size={14}/></summary><div className="member-name-list">{lab.currentMembers.map((member,index)=><div key={index}><strong>{member.name}</strong>{member.course&&member.course!=='과정 미확인'&&<span>{member.course}</span>}{member.sourceUrl&&<a href={member.sourceUrl} target="_blank" rel="noreferrer" aria-label={`${member.name} 구성원 출처`}><ExternalLink size={13}/></a>}</div>)}</div></details>
 </>;
}

export function CourseSupport({lab,profile}){
 const docs=requiredDocsForCourse(lab,profile);
 const courses=lab.recruitment.filter(item=>item.status!=null||item.requirement||item.sourceUrl);
 return <>{courses.length>0?<section className="panel"><div className="panel-title"><h2>과정별 참여·지원</h2><span>참여 이력·공식 안내</span></div>
  <div className="recruitment-list">{courses.map(item=><div key={item.course}>
   <div><h3>{item.course}</h3><SupportStatus value={item.status}/></div>
   {item.evidenceKinds?.length>0&&<div className="support-basis">{item.evidenceKinds.map(kind=><span key={kind}>{basisLabels[kind]||kind}</span>)}</div>}
   {item.requirement&&<p>{item.requirement}</p>}
   {item.requiredDocs?.length>0&&<small>제출 서류 · {item.requiredDocs.join(' · ')}</small>}
   {item.sourceUrl&&<a className="source-link" href={item.sourceUrl} target="_blank" rel="noreferrer">근거 원문<ExternalLink size={12}/></a>}
  </div>)}</div><p className="micro">과거 참여 기록 또는 지원 안내 기준 · 현재 모집 여부와 일정은 별도 확인</p>
 </section>:<p className="quiet-availability">참여 조건·모집 일정은 연구실 문의</p>}
 {docs.length>0&&<section className="panel"><div className="panel-title"><h2>지원 서류</h2><span>{profile.course} 기준</span></div>
  <div className="document-chips">{docs.map(doc=><span key={doc}><FileText size={15}/>{doc}</span>)}</div>
 </section>}</>;
}

export function MemberOverview({lab}){
 const groups=(lab.memberGroups||[]).filter(g=>g.count>0);
 const showChart=groups.length>1&&groups.some(g=>!g.label.includes('미확인'));
 if(lab.members==null&&!lab.currentMembers?.length)return <p className="quiet-availability">구성원 정보는 연구실 홈페이지 참고</p>;
 return <section className="panel"><div className="panel-title"><h2>구성원</h2>{lab.members!=null&&<span>학생 {lab.members}명</span>}</div>
 {showChart&&<div className="members-distribution">{groups.map(g=><div key={g.label}><span>{g.label.includes('미확인')?'과정 미표기':g.label}</span><div className="track"><i style={{width:Math.min(100,g.count/Math.max(lab.members||0,1)*100)+'%'}}/></div><strong>{g.count}<small>명</small></strong></div>)}</div>}
 <MemberNames lab={lab}/></section>;
}
