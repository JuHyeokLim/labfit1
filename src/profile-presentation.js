// Presentation only: keep source records and recommendation features unchanged.
export function researchText(value=''){
 return String(value||'').split(/(?<=[.!?。])\s+|\n+/u).filter(sentence=>!/(?:자료|정보|내용|근거|방법론|프로젝트).{0,60}(?:확인되지|확인할 수 없|부족|미확인|명시되어 있지|제공되지)|(?:확인되지 않|자료가 없|자료에 없)/u.test(sentence)).join(' ').trim();
}
export function researchStyle(value=''){
 return String(value).replaceAll('원천·이론 중심','이론 연구').replaceAll('산학·응용 중심','산학·응용 연구');
}
