import {detailInputs} from './public-data.js';

export function shouldWaitForAnalysis(profile,analysis){
 return profile.dataset==='public'&&detailInputs(profile).length>0
  &&(analysis.status!=='completed'||Boolean(analysis.errors));
}
