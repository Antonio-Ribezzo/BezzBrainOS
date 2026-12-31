'use strict';
const crypto=require('node:crypto');
const domains=['general','life','study','work','business'];
const categories=['identity','goals','projects','preferences','ideas'];
const visibilities=['restricted','personal','public'];
const ops=new Set(['library_audit','library_reaffirm','library_list','library_add','library_edit','library_delete','library_import','library_refresh','library_meta','library_search','library_ask','library_review','library_send','library_discard']);
const valid=(value,limit)=>typeof value==='string'&&value.trim()&&value.length<=limit;
function localOnly(vscode){if(!vscode.workspace.isTrusted||vscode.env.remoteName)throw Error('Trusted local desktop required for library management.');}
async function pick(vscode,values,title){return vscode.window.showQuickPick(values,{title});}
async function input(vscode,prompt,value='',limit=400){return vscode.window.showInputBox({prompt,value,validateInput:v=>valid(v,limit)?null:`Enter 1–${limit} characters.`});}
async function confirm(vscode,message,detail,label){return await vscode.window.showWarningMessage(message,{modal:true,detail},label)===label;}
async function memoryFields(vscode,row={}){
  const domain=await pick(vscode,domains,'Memory domain'+(row.domain?` (current: ${row.domain})`:''));if(!domain)return;
  const category=await pick(vscode,categories,'Memory category'+(row.category?` (current: ${row.category})`:''));if(!category)return;
  const content=await input(vscode,'Memory statement',row.content||'');if(!content)return;
  return {domain,category,content};
}
async function chooseFile(vscode){
  const picked=await vscode.window.showOpenDialog({canSelectFiles:true,canSelectFolders:false,canSelectMany:false,filters:{Documents:['pdf','docx','md','txt']},openLabel:'Select trusted local document'});
  if(!picked?.length)return;
  if(picked[0].scheme!=='file')throw Error('Choose a local file.');
  return picked[0].fsPath;
}
async function catalog(host,kind){return (await host.call({op:kind==='memory'?'memory_catalog':'document_catalog'})).rows;}
async function showCatalog(host,kind){host.send({type:'library_rows',kind,rows:await catalog(host,kind)});}
async function currentRow(host,m,kind){
  if(!valid(m.id,64)||!valid(m.snapshot,64))throw Error('Select a current catalog record.');
  const row=(await catalog(host,kind)).find(r=>r.id===m.id&&r.snapshot===m.snapshot);
  if(!row)throw Error('Record changed. Refresh the catalog.');return row;
}
async function readonly(host,vscode,text,action){
  const uri=vscode.Uri.parse(`bezzbrainos-preview:${crypto.randomUUID()}/library-review.txt`);
  host.diffs.set(uri.toString(),text);
  try{const doc=await vscode.workspace.openTextDocument(uri);await vscode.window.showTextDocument(doc,{preview:true});if(doc.getText()!==text)throw Error('Review editor did not display the exact snapshot.');return await action();}
  finally{host.diffs.delete(uri.toString());}
}
function publishReview(host){const p=host.libraryPending;host.send({type:'library_pending',proposal:p?{id:p.id,kind:p.kind,reviewed:p.reviewed}:null});}
function clearReview(host){
  if(host.libraryTimer){clearTimeout(host.libraryTimer);host.libraryTimer=null;}
  if(host.libraryPending?.uri)host.diffs.delete(host.libraryPending.uri);
  host.libraryPending=null;publishReview(host);
}
function requireReview(host,m,vscode){
  localOnly(vscode);const p=host.libraryPending;
  if(!p||p.id!==m.id||p.kind!==m.kind)throw Error('No matching library review.');
  if(p.session!==host.key||p.root!==host.root||Date.now()>=p.expires){clearReview(host);throw Error('Library review expired or conversation changed.');}
  return p;
}
async function openReview(host,vscode,p){
  const uri=vscode.Uri.parse(`bezzbrainos-preview:${p.id}/library-review.txt`);
  p.uri=uri.toString();host.diffs.set(p.uri,p.review.payload);
  const doc=await vscode.workspace.openTextDocument(uri);await vscode.window.showTextDocument(doc,{preview:true});
  if(doc.getText()!==p.review.payload)throw Error('Review editor did not display the exact snapshot.');
  requireReview(host,p,vscode);p.reviewed=true;
}
async function handleLibrary(host,m,vscode){
  localOnly(vscode);
  if(!['memory','knowledge'].includes(m.kind))throw Error('Unknown library section.');
  const kind=m.kind,isMemory=kind==='memory';
  if(m.op==='library_list'){await showCatalog(host,kind);return;}
  if(m.op==='library_audit'&&isMemory){
    const domain=domains.includes(m.domain)?m.domain:null;
    const result=await host.call({op:'memory_audit',domain,days:90});
    await readonly(host,vscode,result.report,async()=>{});return;
  }else if(m.op==='library_add'&&isMemory){
    const fields=await memoryFields(vscode);if(!fields)return;
    if(!await confirm(vscode,'Save restricted local memory?',`${fields.domain}/${fields.category}\n${fields.content}`,'Save memory'))return;
    localOnly(vscode);await host.call({op:'memory_add',...fields,confirmed:true});
  }else if(m.op==='library_import'&&!isMemory){
    const file=await chooseFile(vscode);if(!file)return;
    if(!await confirm(vscode,'Import trusted document locally?',file+'\nExtracted text is stored as restricted. No cloud call.','Import document'))return;
    localOnly(vscode);await host.call({op:'document_import',path:file,confirmed:true});
  }else if(m.op==='library_search'&&!isMemory){
    const query=await input(vscode,'Search local document excerpts','',1600);if(!query)return;
    const document_id=m.id?(await currentRow(host,m,kind)).id:null;
    const category=!document_id&&valid(m.category,80)?m.category:null;
    const result=await host.call({op:'document_search',query,document_id,category});
    await readonly(host,vscode,result.rows.map(r=>`${r.title} — ${r.location}, passage ${r.chunk_no}\n${r.content}`).join('\n\n---\n\n')||'No matching local excerpts.',async()=>{});return;
  }else if(m.op==='library_ask'){
    const question=await input(vscode,'Question using reviewed '+kind+' evidence','',1600);if(!question)return;
    const session=host.key,root=host.root;
    if(!session)throw Error('Select a conversation first.');
    const domain=isMemory&&domains.includes(m.domain)?m.domain:null;
    const document_id=!isMemory&&m.id?(await currentRow(host,m,kind)).id:null;
    const category=!isMemory&&!document_id&&valid(m.category,80)?m.category:null;
    const prefix=isMemory?'memory':'knowledge';
    const fields=isMemory?{session,question,domain}:{session,question,document_id,category};
    clearReview(host);
    const review=await host.call({op:prefix+'_prepare',...fields});
    const pending={id:crypto.randomUUID(),kind,session,root,fields,prefix,review,expires:Date.now()+600000,reviewed:false};
    host.libraryPending=pending;
    host.libraryTimer=setTimeout(()=>{if(host.libraryPending===pending)clearReview(host);},600000);host.libraryTimer.unref?.();
    try{await openReview(host,vscode,pending);publishReview(host);}catch(e){clearReview(host);throw e;}return;
  }else if(['library_review','library_send','library_discard'].includes(m.op)){
    const pending=requireReview(host,m,vscode);
    if(m.op==='library_discard'){clearReview(host);host.send({type:'library_feedback',text:'Sharing cancelled. No cloud call.'});return;}
    if(m.op==='library_review'){await openReview(host,vscode,pending);publishReview(host);return;}
    if(!pending.reviewed)throw Error('Open the exact review first.');
    if(!await confirm(vscode,'Send the exact reviewed request to Luna once?','Only share information you may disclose. The request and answer remain local and excluded from automatic cloud reuse.','Send reviewed evidence'))return;
    requireReview(host,m,vscode);clearReview(host);
    host.clearWorkspace();host.send({type:'library_open',kind:'assistant'});
    host.send({type:'pending',question:pending.review.payload});
    const result=await host.call({op:pending.prefix+'_send',...pending.fields,snapshot:pending.review.snapshot,confirmed:true},true);
    host.send({type:'answer',result});await host.history();return;
  }else{
    const row=await currentRow(host,m,kind),base={id:row.id,snapshot:row.snapshot,confirmed:true};
    if(m.op==='library_reaffirm'&&isMemory){
      if(!await confirm(vscode,'Confirm memory is still current?',`${row.domain}/${row.category}\n${row.content}\nOnly the local review date changes.`, 'Reaffirm memory'))return;
      localOnly(vscode);await host.call({op:'memory_reaffirm',...base});
    }else if(m.op==='library_edit'&&isMemory){
      const fields=await memoryFields(vscode,row);if(!fields)return;
      if(!await confirm(vscode,'Replace memory?',`Before: ${row.domain}/${row.category}\n${row.content}\n\nAfter: ${fields.domain}/${fields.category}\n${fields.content}\nLinked conversations may be locked locally.`,'Save changes'))return;
      localOnly(vscode);await host.call({op:'memory_edit',...base,...fields});
    }else if(m.op==='library_delete'){
      if(!await confirm(vscode,'Delete local '+(isMemory?'memory':'document')+'?',`${isMemory?row.content:row.title}\nRemoves the active library record; original files and prior conversations are not erased. Linked conversations are locked locally.`,'Delete record'))return;
      localOnly(vscode);await host.call({op:isMemory?'memory_delete':'document_delete',...base});
    }else if(m.op==='library_meta'&&!isMemory){
      const category=await input(vscode,'Document category',row.category,80);if(!category)return;
      const visibility=await pick(vscode,visibilities,`Document visibility (current: ${row.visibility})`);if(!visibility)return;
      if(!await confirm(vscode,'Change document metadata?',`${row.title}\n${category} | ${visibility}\nPersonal/public permit individually reviewed excerpts; restricted blocks sharing.`,'Save metadata'))return;
      localOnly(vscode);await host.call({op:'document_meta',...base,category,visibility});
    }else if(m.op==='library_refresh'&&!isMemory){
      const file=await chooseFile(vscode);if(!file)return;
      if(!await confirm(vscode,'Replace indexed document?',`${row.title}\n${file}\nNew content becomes restricted. Original files are unchanged.`,'Refresh document'))return;
      localOnly(vscode);await host.call({op:'document_refresh',...base,path:file});
    }else throw Error('Invalid library action.');
  }
  await showCatalog(host,kind);host.send({type:'library_feedback',text:'Local library updated. No cloud call.'});
}
async function reviewDiscovery(host,result,vscode){
  host.send({type:'discovery_result',text:result.message});
  localOnly(vscode);
  const session=host.key,root=host.root;
  for(const candidate of result.candidates){
    const action=await pick(vscode,['Save','Edit','Ignore'],`${candidate.domain}/${candidate.category}: ${candidate.content}`);
    if(!action||action==='Ignore')continue;
    const fields=action==='Edit'?await memoryFields(vscode,candidate):candidate;
    if(!fields)continue;
    if(!await confirm(vscode,'Save restricted local memory?',`${fields.domain}/${fields.category}\n${fields.content}`,'Save memory'))continue;
    localOnly(vscode);if(host.key!==session||host.root!==root)throw Error('Conversation changed.');await host.call({op:'discovery_save',session,...fields,confirmed:true});
  }
  host.send({type:'status',text:result.message});
}
module.exports={ops,handleLibrary,reviewDiscovery,clearReview,publishReview};
