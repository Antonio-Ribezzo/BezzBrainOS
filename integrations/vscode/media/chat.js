'use strict';
const api=acquireVsCodeApi();
const by=id=>document.getElementById(id);
const send=(op,fields={})=>api.postMessage({op,...fields});
let lastStatus='';
const renderStatus=()=>by('status').textContent=busy?`${lastStatus}${lastStatus?' · ':''}Working…`:lastStatus;
const status=text=>{lastStatus=text;renderStatus();};
function turn(role,text,meta){
  const section=document.createElement('section');section.className='turn';
  const title=document.createElement('strong');title.textContent=role;section.append(title);
  const body=document.createElement('div');body.className='message-body';
  if(role==='BezzBrainOS'){
    BezzMarkdown.render(document,body,text,code=>send('copy_code',{text:code}));
  }else{
    const selected=BezzMarkdown.selectionRequest(text);
    const message=document.createElement('div');message.className='user-text';message.textContent=selected?selected.task:text;body.append(message);
    if(selected){const details=document.createElement('details');const summary=document.createElement('summary');summary.textContent=selected.kind+' · View full request';const original=document.createElement('pre');original.textContent=text;details.append(summary,original);body.append(details);}
  }
  section.append(body);
  if(meta){const info=document.createElement('small');info.textContent=meta;section.append(info);}
  by('chat').append(section);return section;
}
function clearPreview(){by('preview').hidden=true;by('preview').textContent='';}
function scroll(){const panel=by('conversation-scroll');panel.scrollTop=panel.scrollHeight;}
let proposal=null,busy=false,pending=null,previewUpdates=0;
function resetStream(){previewUpdates=0;by('stream-status').hidden=true;by('stream-summary').textContent='';by('stream-details').textContent='';}
function reportStream(result){
  const report=result.stream;
  if(!result.calls.length||!report||!Number.isSafeInteger(report.updates)||!Array.isArray(report.runs))return;
  const observed=previewUpdates;
  by('stream-summary').textContent=observed>0?`Live preview: ${observed} update(s)`:'Final response only · streaming diagnostics';
  const fields=['observer_state','ready_event','subscription_ms','event_frames','matched_frames','delta_updates','marked_preview_updates','final_marked_answer','final_control_frame'];
  const lines=report.runs.slice(0,2).map((r,i)=>`Run ${i+1}: `+fields.filter(k=>typeof r[k]==='boolean'||Number.isSafeInteger(r[k])||(k==='observer_state'&&['starting','receiving','ended','read_error','spawn_failed'].includes(r[k]))).map(k=>`${k}=${r[k]}`).join(', '));
  by('stream-details').textContent=`Bridge updates: ${report.updates}; webview updates: ${observed}\n`+lines.join('\n');
  by('stream-status').hidden=false;
}
function clearPending(restore=false){
  if(!pending)return;
  pending.node.remove();
  if(restore&&pending.restoreDraft&&!by('prompt').value)by('prompt').value=pending.question;
  pending=null;
}
function recovery(show){by('context-recovery').hidden=!show;by('recover-context').disabled=busy||!show;}
const editButtons=['review-edit','apply-edit','discard-edit'];
function syncEditButtons(){for(const id of editButtons)by(id).disabled=busy||!proposal;}
function showProposal(p){
  const changed=proposal?.id!==p?.id;
  proposal=p||null;
  by('edit-empty').hidden=!!proposal;by('edit-details').hidden=!proposal;
  if(changed)by('edit-feedback').textContent='';
  if(proposal){
    by('edit-file').textContent=proposal.file;
    const counts=proposal.added===null?`${proposal.originalLines} → ${proposal.proposedLines} lines`:`+${proposal.added} / −${proposal.removed} lines`;
    by('edit-summary').textContent=`Lines ${proposal.start}–${proposal.end} · ${counts} · Awaiting approval`;
  }else{by('edit-file').textContent='';by('edit-summary').textContent='';}
  syncEditButtons();
}
for(const [id,op] of [['review-edit','review_edit'],['apply-edit','apply_edit'],['discard-edit','discard_edit']]){
  by(id).onclick=()=>{if(!busy&&proposal&&!by(id).disabled){for(const button of editButtons)by(button).disabled=true;send(op,{id:proposal.id});}};
}
let workspaceProposal=null;
const workspaceButtons=['workspace-review','workspace-send','workspace-discard'];
function syncWorkspace(){for(const id of workspaceButtons)by(id).disabled=busy||!workspaceProposal||(id==='workspace-send'&&!workspaceProposal.reviewed);}
function showWorkspace(p){workspaceProposal=p||null;by('workspace-panel').hidden=!p;by('workspace-title').textContent=p?.kind||'Workspace context';by('workspace-files').textContent=p?p.files.map(f=>`${f.label} · ${f.lines}${f.diagnostics?' · '+f.diagnostics+' diagnostics':''}`).join('\n'):'';if(p)by('workspace-feedback').textContent='';syncWorkspace();}
for(const [id,op] of [['workspace-review','workspace_review'],['workspace-send','workspace_send'],['workspace-discard','workspace_discard']])by(id).onclick=()=>{if(!busy&&workspaceProposal&&!by(id).disabled){for(const b of workspaceButtons)by(b).disabled=true;send(op,{id:workspaceProposal.id});}};
for(const op of ['setup','refresh','new','local','boundary','usage'])by(op).onclick=()=>{if(['setup','refresh','new'].includes(op))resetStream();send(op);};
by('recover-context').onclick=()=>{if(!busy&&!by('context-recovery').hidden)send('boundary');};
by('git-review').onclick=()=>{if(!busy)send('git_review');};
by('run-test').onclick=()=>{if(!busy)send('run_test');};
for(const id of ['planner','economics'])by(id).onclick=()=>{if(!busy)send(id);};
by('workspace-auto').onclick=()=>{if(!busy)send('workspace_auto',{question:by('prompt').value});};
by('workspace-ask').onclick=()=>{if(!busy)send('workspace_ask');};
by('cloud').onclick=()=>send('cloud',{tier:by('tier').value});
by('sessions').onchange=()=>{resetStream();send('select',{session:by('sessions').value});};
by('send').onclick=()=>{const question=by('prompt').value;if(question.trim())send('ask',{question});};
by('prompt').onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();if(!by('send').disabled)by('send').click();}};
by('stop').onclick=()=>{send('cancel');status('Cancellation requested…');};
function receiveChat(m){
  if(m.type==='busy'){
    busy=m.value;syncEditButtons();syncWorkspace();by('recover-context').disabled=busy||by('context-recovery').hidden;
    for(const id of ['setup','refresh','new','local','cloud','boundary','usage','workspace-ask','workspace-auto','git-review','run-test','sessions','tier','send'])by(id).disabled=m.value;
    if(!m.value)by('stop').disabled=true;
    renderStatus();
  }else if(m.type==='pending_edit'){showProposal(m.proposal);}
  else if(m.type==='pending_workspace'){showWorkspace(m.proposal);}
  else if(m.type==='workspace_feedback'){by('workspace-feedback').textContent=m.text;}
  else if(m.type==='copy_feedback'){by('copy-feedback').textContent=m.text;}
  else if(m.type==='edit_feedback'){by('edit-feedback').textContent=m.text;}
  else if(m.type==='cancellable'){by('stop').disabled=!m.value;}else if(m.type==='status'){status(m.text);}
  else if(m.type==='error'){resetStream();clearPreview();clearPending(true);recovery(m.code==='context_boundary_required');status(m.text);}
  else if(m.type==='context_notice'){status(lastStatus+' · '+m.text);}
  else if(m.type==='sessions'){
    by('sessions').replaceChildren();for(const s of m.sessions){const option=document.createElement('option');option.value=s.id;option.textContent=s.title;by('sessions').append(option);}by('sessions').value=m.selected;
  }else if(m.type==='history'){
    clearPreview();clearPending();recovery(false);by('copy-feedback').textContent='';by('chat').replaceChildren();
    status(`${m.session.private?'Private':m.session.cloud?'Cloud enabled':'Cloud off'} · max ${m.session.tier} · ${m.total} saved turns`);
    by('tier').value=m.session.tier;for(const t of m.turns){turn('You',t.question);turn('BezzBrainOS',t.answer,`${t.model} · ${t.seconds.toFixed(2)}s`);}scroll();
  }else if(m.type==='pending'){resetStream();clearPreview();clearPending();recovery(false);by('copy-feedback').textContent='';pending={node:turn('You (pending)',m.question),question:m.question,restoreDraft:m.restoreDraft===true};if(pending.restoreDraft)by('prompt').value='';scroll();}
  else if(m.type==='preview'){previewUpdates++;by('preview').hidden=false;by('preview').textContent=`${m.model} · provisional\n\n${m.text}`;scroll();}
  else if(m.type==='answer'){reportStream(m.result);clearPreview();if(pending){const q=pending.question;clearPending();turn('You',q);}turn('BezzBrainOS',m.result.text,`${m.result.model} · ${m.result.seconds.toFixed(2)}s · ${m.result.calls.length} cloud call(s)${m.result.quota_limited?' · quota-limited':''}`);scroll();}
}

// Catalog data is local, never HTML and never an input to an ordinary ask.
let libraryKind='assistant',libraryRows=[],libraryPage=0,libraryPending=null;
function syncLibraryApproval(){const p=libraryPending,show=!!p&&p.kind===libraryKind;by('library-approval').hidden=!show;for(const id of ['library-review','library-send','library-discard'])by(id).disabled=busy||!show||(id==='library-send'&&!p.reviewed);}
for(const [id,op] of [['library-review','library_review'],['library-send','library_send'],['library-discard','library_discard']])by(id).onclick=()=>{if(!busy&&libraryPending&&!by(id).disabled)send(op,{kind:libraryKind,id:libraryPending.id});};
const libraryActions=['library-reload','library-create','library-audit','library-search','library-ask','library-skills','planner','economics'];
function optionList(id,values){
  const select=by(id),previous=select.value;
  select.replaceChildren();
  for(const [value,label] of values){const o=document.createElement('option');o.value=value;o.textContent=label;select.append(o);}
  select.value=values.some(v=>v[0]===previous)?previous:'';
}
function libraryMessage(op,row,extra={}){
  if(busy||libraryKind==='assistant')return;
  send(op,{kind:libraryKind,...(row?{id:row.id,snapshot:row.snapshot}:{}),...extra});
}
function libraryScope(){return libraryKind==='memory'?{domain:by('library-domain').value}:{category:by('library-domain').value};}
function renderLibrary(){
  const list=by('library-rows');list.replaceChildren();
  if(libraryKind==='assistant')return;
  const memory=libraryKind==='memory',q=(by('library-filter').value||'').toLowerCase(),domain=by('library-domain').value,cat=by('library-category').value;
  const rows=libraryRows.filter(r=>(!domain||(memory?r.domain:r.category)===domain)&&(!memory||!cat||r.category===cat)&&(!q||String(memory?r.content:r.title+' '+r.source_name).toLowerCase().includes(q)));
  libraryPage=Math.min(libraryPage,Math.max(0,Math.ceil(rows.length/30)-1));
  const count=document.createElement('small');count.textContent=`${rows.length} matching local record(s)`;list.append(count);
  const button=(container,label,fn)=>{const b=document.createElement('button');b.textContent=label;b.className='secondary library-action';b.disabled=busy;b.onclick=()=>{if(!busy)fn();};container.append(b);};
  for(const r of rows.slice(libraryPage*30,libraryPage*30+30)){
    const card=document.createElement('section');card.className='library-record';
    const meta=document.createElement('small');meta.textContent=memory?`${r.domain}/${r.category} · ${r.visibility}`:`${r.category} · ${r.visibility} · ${r.chunks} passages`;card.append(meta);
    const title=document.createElement('div');title.className='library-content';title.textContent=memory?r.content:r.title;card.append(title);
    const details=document.createElement('small');details.textContent=memory?`ID ${r.id} · ${r.manual_source?'Manual source':'Conversation source'} · Updated ${r.updated}${r.reviewed_at?' · Reviewed '+r.reviewed_at:''}`:`ID ${r.id} · ${r.source_type} · ${r.characters} characters · Updated ${r.updated}${r.warnings?' · '+r.warnings:''}`;card.append(details);
    const toolbar=document.createElement('div');toolbar.className='toolbar';card.append(toolbar);
    if(memory){button(toolbar,'Edit',()=>libraryMessage('library_edit',r));button(toolbar,'Still current',()=>libraryMessage('library_reaffirm',r));}
    else{button(toolbar,'Metadata',()=>libraryMessage('library_meta',r));button(toolbar,'Refresh file',()=>libraryMessage('library_refresh',r));button(toolbar,'Search',()=>libraryMessage('library_search',r));button(toolbar,'Ask',()=>libraryMessage('library_ask',r));button(toolbar,'Skills',()=>libraryMessage('library_skill',r));}
    button(toolbar,'Delete',()=>libraryMessage('library_delete',r));list.append(card);
  }
  if(rows.length>30){const nav=document.createElement('div');nav.className='toolbar';if(libraryPage>0)button(nav,'Previous',()=>{libraryPage--;renderLibrary();});if((libraryPage+1)*30<rows.length)button(nav,'Next',()=>{libraryPage++;renderLibrary();});list.append(nav);}
}
function openLibrary(kind,request=true){
  if(!['assistant','memory','knowledge'].includes(kind))return;
  libraryKind=kind;syncLibraryApproval();libraryRows=[];libraryPage=0;by('assistant-view').hidden=kind!=='assistant';by('library-view').hidden=kind==='assistant';
  for(const name of ['assistant','memory','knowledge'])by('tab-'+name).className=name===kind?'':'secondary';
  by('library-feedback').textContent='';by('library-filter').value='';
  if(kind==='assistant'){renderLibrary();return;}
  const memory=kind==='memory';by('library-title').textContent=memory?'Personal Memory':'Knowledge Library';by('library-create').textContent=memory?'Add memory':'Import document';by('library-search').hidden=memory;by('library-audit').hidden=!memory;by('library-category').hidden=!memory;
  optionList('library-domain',[['','All'],...(memory?['general','life','study','work','business'].map(x=>[x,x]):[])]);
  optionList('library-category',[['','All categories'],...['identity','goals','projects','preferences','ideas'].map(x=>[x,x])]);
  by('library-skills').hidden=memory;
  renderLibrary();if(request)libraryMessage('library_list');
}
for(const kind of ['assistant','memory','knowledge'])by('tab-'+kind).onclick=()=>{if(!busy)openLibrary(kind);};
by('library-reload').onclick=()=>libraryMessage('library_list');
by('library-create').onclick=()=>libraryMessage(libraryKind==='memory'?'library_add':'library_import');
by('library-audit').onclick=()=>libraryMessage('library_audit',null,libraryScope());
by('library-search').onclick=()=>libraryMessage('library_search',null,libraryScope());
by('library-ask').onclick=()=>libraryMessage('library_ask',null,libraryScope());
by('library-skills').onclick=()=>libraryMessage('library_skill',null,libraryScope());
for(const id of ['library-filter','library-domain','library-category'])by(id).oninput=()=>{libraryPage=0;renderLibrary();};
window.addEventListener('message',({data:m})=>{
  receiveChat(m);
  if(m.type==='library_rows'&&m.kind===libraryKind){libraryRows=m.rows;libraryPage=0;if(libraryKind==='knowledge')optionList('library-domain',[['','All projects'],...[...new Set(libraryRows.map(r=>r.category))].sort().map(x=>[x,x])]);renderLibrary();}
  else if(m.type==='library_pending'){libraryPending=m.proposal;syncLibraryApproval();}
  else if(m.type==='library_open')openLibrary(m.kind,false);
  else if(m.type==='library_feedback')by('library-feedback').textContent=m.text;
  else if(m.type==='discovery_result'){clearPending();clearPreview();status(m.text);}
  else if(m.type==='error'&&libraryKind!=='assistant')by('library-feedback').textContent=m.text;
  else if(m.type==='busy'){syncLibraryApproval();for(const id of [...libraryActions,'tab-assistant','tab-memory','tab-knowledge'])by(id).disabled=m.value;renderLibrary();}
});

send('refresh');
