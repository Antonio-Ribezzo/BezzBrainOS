'use strict';
// Bounded deterministic retrieval; explicit local read consent precedes this operation.
const context=require('./workspace_context');
const MAX_SCAN=32;
function retrieve(root,task,paths,{dirty=()=>false,read=context.readSource}={}){
  if(typeof task!=='string'||!task.trim()||task.length>700||!context.safeText(task))throw Error('Invalid workspace question.');
  const words=context.terms(task);
  if(!words.length)throw Error('Enter specific source identifiers or keywords, or use manual workspace selection.');
  const candidates=[],seen=new Set();
  for(const file of paths.slice(0,context.MAX_CANDIDATES)){
    try{const label=context.relative(root,file);if(!seen.has(label)){seen.add(label);candidates.push({file,label,rank:context.score(label,words)});}}catch{/* excluded path */}
  }
  candidates.sort((a,b)=>b.rank-a.rank||a.label.localeCompare(b.label));
  let attempted=0,skipped=0;const matches=[];
  for(const c of candidates.slice(0,MAX_SCAN)){
    if(dirty(c.file)){skipped++;continue;}
    attempted++;
    try{
      const source=read(root,c.file);
      // Name and content are both evidence of relevance. Zero-score files stay local.
      const contentScore=context.score(source.body,words),rank=3*contentScore+c.rank;
      if(rank>0)matches.push({source,rank});
    }catch{skipped++;}
  }
  matches.sort((a,b)=>b.rank-a.rank||a.source.label.localeCompare(b.source.label));
  const sources=matches.slice(0,context.MAX_FILES).map(m=>m.source);
  if(!sources.length)throw Error('No relevant safe source found in the bounded local scan. Try specific identifiers or select files manually.');
  return {sources,attempted,skipped,candidates:candidates.length,truncated:paths.length>context.MAX_CANDIDATES||candidates.length>MAX_SCAN};
}
module.exports={MAX_SCAN,retrieve};
