// Display labels only. Keep the original bibliographic name in the database.
export function shortVenue(value){
 const name=typeof value==='string'?value.trim():'';
 if(!name)return '—';
 const normalized=name.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
 // Official abbreviation: https://ubicomp.hosting.acm.org/ubicompiswc2026_wp/imwut-papers/
 if(/\bimwut\b/.test(normalized)||/^(?:proceedings of (?:the )?(?:acm|association for computing machinery) on )?interactive mobile wearable (?:and )?ubiquitous technologies$/.test(normalized))return 'IMWUT';
 // Use an abbreviation already present in the source rather than inventing one.
 const abbreviation=[...name.matchAll(/\(([A-Za-z][A-Za-z0-9&/.-]{1,14})\)/g)].at(-1)?.[1];
 return abbreviation||name;
}

export function isPreprintSource(value){
 return /\b(?:arxiv|biorxiv|medrxiv|ssrn)\b|research\s*square/i.test(String(value||''));
}
