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
by('workspace-auto').onclick=()=>{if(!busy)send('workspace_auto',{question:by('prompt').value});};
by('workspace-ask').onclick=()=>{if(!busy)send('workspace_ask');};
by('cloud').onclick=()=>send('cloud',{tier:by('tier').value});
by('sessions').onchange=()=>{resetStream();send('select',{session:by('sessions').value});};
by('send').onclick=()=>{const question=by('prompt').value;if(question.trim())send('ask',{question});};
by('prompt').onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();if(!by('send').disabled)by('send').click();}};
by('stop').onclick=()=>{send('cancel');status('Cancellation requested…');};
window.addEventListener('message',({data:m})=>{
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
});
send('refresh');
