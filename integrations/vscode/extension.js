'use strict';
const vscode=require('vscode');
const crypto=require('node:crypto');
const fs=require('node:fs');
const path=require('node:path');
const {runBridge,launchSpec,replacement}=require('./bridge');
const {capture,createProposal,validate,matchesDiff,applyReviewed,lineSummary}=require('./edit_review');
const workspaceContext=require('./workspace_context');
const gitContext=require('./git_context');
const autoContext=require('./autonomous_context');
const libraryUI=require('./library_ui');
let provider;

class Assistant {
  constructor(context){this.context=context;this.root=context.globalState.get('trustedCore');this.key=null;this.run=null;this.busy=false;this.view=null;this.diffs=new Map();this.proposal=null;this.proposalTimer=null;this.workspacePreview=null;this.workspaceTimer=null;this.libraryPending=null;this.libraryTimer=null;}
  send(message){if(this.view)this.view.webview.postMessage(message);}
  clearProposal(){
    if(this.proposalTimer){clearTimeout(this.proposalTimer);this.proposalTimer=null;}
    this.proposal=null;this.send({type:'pending_edit',proposal:null});
  }
  publishProposal(){
    const p=this.proposal;
    if(!p){this.send({type:'pending_edit',proposal:null});return;}
    try{validate(p,vscode.workspace.isTrusted);}catch{this.clearProposal();return;}
    // Only metadata is sent to the webview, not source text or an absolute path.
    this.send({type:'pending_edit',proposal:{id:p.id,file:path.basename(p.document.fileName),
      start:p.range.start.line+1,end:p.range.end.line+1,expires:p.expires,...lineSummary(p.original,p.after)}});
  }
  setProposal(p){
    this.clearProposal();this.proposal=p;
    this.proposalTimer=setTimeout(()=>{if(this.proposal===p){this.clearProposal();this.send({type:'edit_feedback',text:'Replacement expired. Generate a fresh preview.'});}},Math.max(0,p.expires-Date.now()));
    this.proposalTimer.unref?.();this.publishProposal();
  }
  invalidateDocument(document){
    const p=this.proposal;
    if(p&&p.document===document&&!p.used){
      try{validate(p,vscode.workspace.isTrusted);}catch{this.clearProposal();this.send({type:'edit_feedback',text:'Original document changed or closed. Generate a fresh preview.'});}
    }
  }
  requireProposal(id){
    const p=this.proposal;
    if(!p||(id!==undefined&&p.id!==id))throw Error('No matching pending replacement. Review the current proposal.');
    try{validate(p,vscode.workspace.isTrusted);}catch(e){this.clearProposal();throw e;}
    return p;
  }
  async reviewProposal(id){
    if(this.busy)throw Error('Another operation is in progress.');
    const p=this.requireProposal(id);
    this.busy=true;this.send({type:'busy',value:true});
    try{await vscode.commands.executeCommand('vscode.diff',p.a,p.b,'BezzBrainOS: selected excerpt (review before apply)');}
    finally{this.busy=false;this.publishProposal();this.send({type:'busy',value:false});}
  }
  clearWorkspace(){
    if(this.workspaceTimer){clearTimeout(this.workspaceTimer);this.workspaceTimer=null;}
    this.workspacePreview=null;this.publishWorkspace();
  }
  publishWorkspace(){
    const p=this.workspacePreview;
    this.send({type:'pending_workspace',proposal:p?{id:p.id,files:p.files,kind:p.kind,reviewed:p.reviewed}:null});
  }
  requireWorkspace(id){
    const p=this.workspacePreview;
    if(!p||p.id!==id)throw Error('No matching workspace evidence. Prepare a new request.');
    if(p.expires<=Date.now()||p.session!==this.key||p.core!==this.root||!vscode.workspace.isTrusted||vscode.env.remoteName||!vscode.workspace.workspaceFolders?.some(f=>f.uri.scheme==='file'&&path.relative(f.uri.fsPath,p.folder)==='')){this.clearWorkspace();throw Error('Workspace evidence is no longer authorized. Prepare it again.');}
    return p;
  }
  async stageWorkspace(question,files,folder,kind='Workspace context'){
    this.clearWorkspace();
    if(!this.key){const s=await this.call({op:'sessions'});this.key=s.active;}
    if(!this.key)throw Error('Select a conversation first.');
    const id=crypto.randomUUID(),uri=vscode.Uri.parse(`bezzbrainos-evidence:${id}/review.txt`);
    const p={id,uri:uri.toString(),text:question,files,kind,folder,session:this.key,core:this.root,reviewed:false,expires:Date.now()+600000};
    this.workspacePreview=p;this.workspaceTimer=setTimeout(()=>{if(this.workspacePreview===p)this.clearWorkspace();},600000);this.workspaceTimer.unref?.();
    try{await this.openWorkspace(p);this.publishWorkspace();}catch(e){this.clearWorkspace();throw e;}
  }
  async openWorkspace(p){
    const doc=await vscode.workspace.openTextDocument(vscode.Uri.parse(p.uri));
    await vscode.window.showTextDocument(doc,{preview:true});
    this.requireWorkspace(p.id);p.reviewed=true;
  }
  async workspaceAction(op,id){
    if(this.busy)throw Error('Another operation is in progress.');
    const p=this.requireWorkspace(id);
    if(op==='workspace_discard'){this.clearWorkspace();this.send({type:'workspace_feedback',text:'Evidence discarded. Nothing sent.'});return;}
    this.busy=true;this.send({type:'busy',value:true});
    try{
      if(op==='workspace_review'){await this.openWorkspace(p);return;}
      if(op!=='workspace_send'||!p.reviewed)throw Error('Review the exact evidence first.');
      // A one-use authorization for this immutable snapshot and session only.
      this.requireWorkspace(id);this.clearWorkspace();
      this.send({type:'pending',question:p.text});
      const result=await this.call({op:'ask',session:p.session,question:p.text,share_current:true,confirmed:true},true);
      this.send({type:'answer',result});await this.refresh();
    }finally{this.busy=false;this.publishWorkspace();this.send({type:'busy',value:false});}
  }
  async configure(){
    if(this.busy)return;
    if(!vscode.workspace.isTrusted)throw Error('Trust this workspace before using BezzBrainOS.');
    this.busy=true;this.send({type:'busy',value:true});
    try{
    const picked=await vscode.window.showOpenDialog({canSelectFiles:false,canSelectFolders:true,canSelectMany:false,openLabel:'Select trusted BezzBrainOS installation'});
    if(!picked)return;
    if(picked[0].scheme!=='file')throw Error('Choose a local BezzBrainOS installation.');
    const root=fs.realpathSync(picked[0].fsPath);launchSpec(root);
    const choice=await vscode.window.showWarningMessage('Execute the local BezzBrainOS core from this directory?',{modal:true,detail:root+'\nOnly choose an installation you trust. Do not select an arbitrary project.'},'Trust installation');
    if(choice!=='Trust installation')return;
    if(!fs.existsSync(path.join(root,'data','conversations.sqlite3'))){
      throw Error('Missing default data store. Check the installation folder. Only for a new installation, run --init from its root and repeat Setup.');
    }
    this.root=root;this.key=null;this.clearProposal();this.clearWorkspace();libraryUI.clearReview(this);await this.context.globalState.update('trustedCore',root);
    if(this.view)await this.refresh();
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  resolveWebviewView(view){
    this.view=view;
    const media=vscode.Uri.joinPath(this.context.extensionUri,'media');
    view.webview.options={enableScripts:true,localResourceRoots:[media]};
    const nonce=crypto.randomBytes(24).toString('base64');
    const uri=name=>view.webview.asWebviewUri(vscode.Uri.joinPath(media,name));
    view.webview.html=`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src ${view.webview.cspSource}; style-src ${view.webview.cspSource}; script-src 'nonce-${nonce}';"><link rel="stylesheet" href="${uri('chat.css')}"></head><body><header><span class="chat-brand-icon" aria-hidden="true"></span><strong>BezzBrainOS</strong></header><nav class="toolbar" aria-label="BezzBrainOS sections"><button id="tab-assistant">Assistant</button><button id="tab-memory" class="secondary">Memory</button><button id="tab-knowledge" class="secondary">Knowledge</button></nav><section id="assistant-view"><div class="toolbar"><button id="setup">Setup</button><button id="refresh">Refresh</button><button id="new">New</button></div><label for="sessions">Conversation</label><select id="sessions"></select><div class="toolbar"><select id="tier" aria-label="Maximum cloud tier"><option>luna</option><option>terra</option><option selected>sol</option><option>astra</option></select><button id="cloud">Enable cloud</button><button id="local">Disable cloud</button><button id="boundary">Reset public context</button><button id="usage">Budget</button><button id="planner" class="secondary">Planner</button><button id="economics" class="secondary">Economics</button><button id="workspace-ask" class="secondary">Ask workspace…</button><button id="workspace-auto" class="secondary">Auto context…</button><button id="git-review" class="secondary">Review staged diff…</button><button id="run-test" class="secondary">Run test task…</button></div><div id="status" role="status" aria-live="polite"></div><details id="stream-status" hidden><summary id="stream-summary"></summary><small id="stream-details"></small></details><div id="context-recovery" hidden><small>Earlier restricted context remains local. Restate any needed public details before retrying.</small><button id="recover-context" class="secondary">Reset public context…</button></div><div id="conversation-scroll"><main id="chat" aria-label="Conversation"></main><div id="preview" hidden></div></div><section id="approval-panel" aria-label="Pending change"><strong>Pending change</strong><div id="edit-empty">No pending changes</div><div id="edit-details" hidden><div id="edit-file"></div><small id="edit-summary"></small><div class="toolbar"><button id="review-edit" class="secondary" disabled>Review diff</button><button id="apply-edit" disabled>Apply</button><button id="discard-edit" class="secondary" disabled>Discard</button></div></div><div id="edit-feedback" role="status" aria-live="polite"></div></section><section id="workspace-panel" aria-label="Workspace context" hidden><strong id="workspace-title">Workspace context</strong><small id="workspace-files"></small><small>Review the exact snapshot. Send authorizes one transfer to Luna and local conversation storage; no automatic reuse.</small><div class="toolbar"><button id="workspace-review" class="secondary">Review context</button><button id="workspace-send">Send reviewed evidence</button><button id="workspace-discard" class="secondary">Cancel</button></div></section><small id="workspace-feedback" role="status" aria-live="polite"></small><div id="composer"><label for="prompt">Request</label><textarea id="prompt" rows="4" placeholder="Ask a question…"></textarea><div class="toolbar"><button id="send">Send</button><button id="stop" disabled>Stop</button></div><small id="copy-feedback" role="status" aria-live="polite"></small></div></section><section id="library-view" hidden aria-label="Local library"><strong id="library-title"></strong><small>Local catalog · No automatic cloud sharing</small><label for="library-filter">Search catalog</label><input id="library-filter" type="search" maxlength="400" placeholder="Filter by text or title"><label for="library-domain">Domain or project</label><select id="library-domain"></select><label for="library-category">Memory category</label><select id="library-category"></select><div class="toolbar"><button id="library-reload" class="secondary">Refresh</button><button id="library-create">Add</button><button id="library-audit" class="secondary">Audit memory</button><button id="library-search" class="secondary">Search excerpts</button><button id="library-skills" class="secondary">Skills</button><button id="library-ask" class="secondary">Ask using evidence</button></div><div id="library-approval" hidden><strong>Reviewed evidence</strong><small>Read library-review.txt before authorizing one transfer to Luna.</small><div class="toolbar"><button id="library-review" class="secondary">Review context</button><button id="library-send">Send reviewed evidence</button><button id="library-discard" class="secondary">Cancel</button></div></div><small id="library-feedback" role="status" aria-live="polite"></small><div id="library-rows"></div></section><script nonce="${nonce}" src="${uri('markdown.js')}"></script><script nonce="${nonce}" src="${uri('chat.js')}"></script></body></html>`;
    const sub=view.webview.onDidReceiveMessage(m=>this.handle(m).catch(e=>this.error(e)));
    view.onDidDispose(()=>{sub.dispose();if(this.view===view)this.view=null;});
  }
  error(e){this.send({type:'error',text:String(e.message||e),code:e.code==='context_boundary_required'?e.code:undefined});vscode.window.showWarningMessage('BezzBrainOS: '+String(e.message||e));}
  async call(req,preview=false){
    if(!vscode.workspace.isTrusted)throw Error('Workspace Trust required.');
    if(!this.root)throw Error('Use Setup to select your trusted core installation.');
    this.run=runBridge(this.root,req,event=>{if(preview)this.send(event);});
    this.send({type:'cancellable',value:['ask','memory_send','knowledge_send'].includes(req.op)});
    try{return await this.run.promise;}finally{this.run=null;this.send({type:'cancellable',value:false});}
  }
  async refresh(){
    if(!this.root){this.send({type:'status',text:'Select the trusted core installation using Setup.'});return;}
    const data=await this.call({op:'sessions'});
    if(!data.sessions.some(s=>s.id===this.key)){if(this.key!==data.active){this.clearProposal();this.clearWorkspace();libraryUI.clearReview(this);}this.key=data.active;}
    this.send({type:'sessions',sessions:data.sessions,selected:this.key});
    await this.history();
  }
  async history(){
    if(!this.key)return;
    const data=await this.call({op:'history',session:this.key});
    this.send({type:'history',...data});
  }
  async handle(m){
    if(!m||typeof m!=='object')return;
    if(m.op==='cancel'){if(this.run)this.run.cancel();return;}
    if(m.op==='copy_code'){
      if(typeof m.text!=='string'||m.text.length>120000)throw Error('Invalid or oversized clipboard text.');
      await vscode.env.clipboard.writeText(m.text);
      this.send({type:'copy_feedback',text:'Code copied to clipboard.'});return;
    }
    if(m.op==='refresh'){this.send({type:'busy',value:this.busy});this.publishProposal();this.publishWorkspace();libraryUI.publishReview(this);}
    if(['workspace_review','workspace_send','workspace_discard'].includes(m.op)){if(typeof m.id!=='string')throw Error('Missing evidence identifier.');try{await this.workspaceAction(m.op,m.id);}finally{this.publishWorkspace();this.send({type:'busy',value:this.busy});}return;}
    if(['review_edit','apply_edit','discard_edit'].includes(m.op)){
      try{
        if(typeof m.id!=='string'||!m.id)throw Error('Missing proposal identifier.');
        if(m.op==='review_edit')await this.reviewProposal(m.id);
        if(m.op==='apply_edit')await this.applyProposal(m.id);
        if(m.op==='discard_edit')this.discardProposal(m.id);
      }catch(e){this.publishProposal();this.send({type:'edit_feedback',text:String(e.message||e)});throw e;}
      finally{this.send({type:'busy',value:this.busy});}
      return;
    }
    if(this.busy){this.send({type:'status',text:'Another operation is in progress.'});return;}
    if(m.op==='setup'){await this.configure();return;}
    if(m.op==='workspace_ask'){await this.askWorkspace();return;}
    if(m.op==='workspace_auto'){await this.askWorkspaceAuto(typeof m.question==='string'?m.question:'');return;}
    if(m.op==='git_review'){await this.reviewGit();return;}
    if(m.op==='run_test'){await this.runTestTask();return;}
    this.busy=true;this.send({type:'busy',value:true});
    try{
      if(libraryUI.ops.has(m.op)){await libraryUI.handleLibrary(this,m,vscode);return;}
      if(m.op==='planner'||m.op==='economics'){await libraryUI.localTools(this,m.op,vscode);return;}
      if(m.op==='refresh'){await this.refresh();return;}
      if(m.op==='new'){
        const title=await vscode.window.showInputBox({prompt:'New conversation title',value:'New conversation',validateInput:v=>v.trim()&&v.length<=120?null:'Enter 1–120 characters.'});
        if(title){const s=await this.call({op:'new',title});this.clearProposal();this.clearWorkspace();libraryUI.clearReview(this);this.key=s.id;await this.refresh();}return;
      }
      if(m.op==='select'&&typeof m.session==='string'){await this.call({op:'resume',session:m.session});if(this.key!==m.session){this.clearProposal();this.clearWorkspace();libraryUI.clearReview(this);}this.key=m.session;await this.history();return;}
      if(!this.key)throw Error('Select a conversation first.');
      if(m.op==='usage'){
        let b=await this.call({op:'budget'});
        if(b.adaptive){
          const a=b.adaptive,w=a.windows;
          const detail=`Daily: ${b.calls_started}/${b.daily_calls} attempts; ${b.budget_tokens}/${b.daily_tokens} raw units. Local pressure: ${(a.pressure_basis_points/100).toFixed(1)}%. Rolling weighted units: 5h ${w['5h'].units}/${w['5h'].limit||'off'}, 7d ${w['7d'].units}/${w['7d'].limit||'off'}. Not official Plus quota.`;
          this.send({type:'status',text:detail+` Profile: ${a.profile}.`});
          const choices=['balanced','saver','off'].map(label=>({label,description:label===a.profile?'Current profile':'',detail:label==='balanced'?'Reduce escalation under local budget pressure':label==='saver'?'More conservative; no Astra escalation':'Legacy routing; hard limits remain active'}));
          const picked=await vscode.window.showQuickPick(choices,{title:'Local adaptive quota profile',placeHolder:'Select profile or Escape to keep current. Rolling limits: CLI /quota-windows.'});
          if(picked&&picked.label!==a.profile&&await vscode.window.showInformationMessage(`Change shared local quota profile to ${picked.label}?`,{modal:true},'Change profile')==='Change profile'){
            b=await this.call({op:'quota_profile',profile:picked.label,confirmed:true});
            this.send({type:'status',text:`Local quota profile: ${b.adaptive.profile}. Existing limits and cloud authorization unchanged.`});
          }
        }else this.send({type:'status',text:`Local budget: ${b.calls_started}/${b.daily_calls} attempts; ${b.budget_tokens}/${b.daily_tokens} estimated tokens. Not official Plus quota.`});
        return;
      }
      if(m.op==='boundary'){
        if(await vscode.window.showWarningMessage('Reset the public context window?',{modal:true,detail:'Previous turns remain local and will not be sent to a model.'},'Reset context')!=='Reset context')return;
        await this.call({op:'public_boundary',session:this.key,confirmed:true});this.clearProposal();this.clearWorkspace();libraryUI.clearReview(this);await this.history();return;
      }
      if(m.op==='cloud'||m.op==='local'){
        const tier=m.op==='local'?'luna':m.tier;
        if(!['luna','terra','sol','astra'].includes(tier))throw Error('Unknown tier.');
        if(m.op==='cloud'&&await vscode.window.showWarningMessage('Authorize eligible non-confidential requests and public history through OpenCode?',{modal:true,detail:`Maximum tier: ${tier}. Up to two calls per prompt. Verify subscription sign-in and billing. No quota exemption.`},'Authorize')!=='Authorize')return;
        await this.call({op:'consent',session:this.key,enabled:m.op==='cloud',tier,confirmed:true});if(m.op==='local'){this.clearProposal();this.clearWorkspace();libraryUI.clearReview(this);}await this.history();return;
      }
      if(m.op==='ask'&&typeof m.question==='string'&&m.question.trim()&&m.question.length<=12000){
        this.clearWorkspace();libraryUI.clearReview(this);this.send({type:'pending',question:m.question,restoreDraft:true});
        const result=await this.call({op:'ask',session:this.key,question:m.question,share_current:false,confirmed:false},true);
        if(result.discovery){await libraryUI.reviewDiscovery(this,result.discovery,vscode);return;}
        this.send({type:'answer',result});await this.history();if(result.isolated_turns)this.send({type:'context_notice',text:`Privacy: ${result.isolated_turns} earlier turn(s) excluded from cloud context.`});return;
      }
      throw Error('Invalid operation.');
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  async chooseFolder(){
    if(!vscode.workspace.isTrusted||vscode.env.remoteName)throw Error('A trusted local desktop workspace is required.');
    const folders=(vscode.workspace.workspaceFolders||[]).filter(f=>f.uri.scheme==='file');
    if(!folders.length)throw Error('Open a local source folder first.');
    return folders.length===1?folders[0]:(await vscode.window.showQuickPick(folders.map(f=>({label:f.name,folder:f})),{placeHolder:'Choose one workspace folder'}))?.folder;
  }
  async reviewGit(){
    if(this.busy)throw Error('Another operation is in progress.');
    if(!this.root)throw Error('Use Setup first.');
    this.busy=true;this.send({type:'busy',value:true});
    try{
      const folder=await this.chooseFolder();if(!folder)return;
      const labels=await gitContext.inventory(folder.uri.fsPath);
      if(!labels.length)throw Error('No eligible staged source changes. Stage disposable changes yourself first.');
      const items=labels.map(label=>({label}));
      const picked=await vscode.window.showQuickPick(items,{canPickMany:true,placeHolder:'Choose up to four staged files for review. No Git writes.'});
      if(!picked?.length)return;
      if(picked.some(p=>!items.includes(p))||picked.length>workspaceContext.MAX_FILES)throw Error('Invalid staged selection.');
      const task=await vscode.window.showInputBox({prompt:'Question about staged changes',value:'Review these changes for bugs and missing tests.',validateInput:v=>v.trim()&&v.length<=700?null:'Enter 1–700 characters.'});if(!task)return;
      if(!vscode.workspace.isTrusted||vscode.env.remoteName)throw Error('Workspace Trust required.');
      const question=await gitContext.buildRequest(folder.uri.fsPath,task,picked.map(p=>p.label));
      await this.stageWorkspace(question,picked.map(p=>({label:p.label,lines:'staged diff'})),folder.uri.fsPath,'Staged Git review');
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  async runTestTask(){
    if(this.busy)throw Error('Another operation is in progress.');
    this.busy=true;this.send({type:'busy',value:true});
    try{
      const folder=await this.chooseFolder();if(!folder)return;
      // Only existing workspace-scoped test tasks. The model never supplies commands or arguments.
      const tasks=(await vscode.tasks.fetchTasks()).filter(t=>t.group?.id==='test'&&t.scope?.uri?.scheme==='file'&&path.relative(t.scope.uri.fsPath,folder.uri.fsPath)==='');
      if(!tasks.length)throw Error('No configured test-group task in this folder. Configure and inspect a test task in VS Code first.');
      const items=tasks.map(task=>({label:task.name,description:task.source,task}));
      const item=await vscode.window.showQuickPick(items,{placeHolder:'Select an existing test task to run locally'});if(!item)return;
      if(!items.includes(item))throw Error('Unknown test task.');
      if(await vscode.window.showWarningMessage('Run the selected local VS Code test task?',{modal:true,detail:`${item.task.name} (${item.task.source})\nTasks execute workspace-defined code and may modify files, access data or use the network. Inspect the task configuration first. No output is shared with a model.`},'Run task')!=='Run task')return;
      if(!vscode.workspace.isTrusted||vscode.env.remoteName||!vscode.workspace.workspaceFolders?.some(f=>path.relative(f.uri.fsPath,folder.uri.fsPath)===''))throw Error('Workspace Trust required.');
      await vscode.tasks.executeTask(item.task);
      this.send({type:'status',text:'Test task launched locally. Inspect the VS Code task terminal for results; no output sent to GPT.'});
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  async askWorkspaceAuto(draft=''){
    if(this.busy)throw Error('Another operation is in progress.');
    if(!this.root)throw Error('Use Setup to select your trusted core installation.');
    this.busy=true;this.send({type:'busy',value:true});
    try{
      const folder=await this.chooseFolder();if(!folder)return;
      const task=await vscode.window.showInputBox({prompt:'Question for automatic local source retrieval (no sensitive details)',value:draft.slice(0,700),validateInput:v=>v.trim()&&v.length<=700&&workspaceContext.safeText(v)?null:'Enter 1–700 non-sensitive characters.'});if(!task)return;
      if(!workspaceContext.safeText(task)||!task.trim()||task.length>700)throw Error('Invalid workspace question.');
      const consent=await vscode.window.showWarningMessage('Authorize bounded local source reading?',{modal:true,detail:`Folder: ${folder.name}\nInspect up to ${autoContext.MAX_SCAN} eligible files (64 KiB each) for relevant text. Unsaved, linked, unsupported and credential-looking sources are skipped. This is a local read, not cloud consent. Do not authorize confidential or third-party source. You will separately review the exact excerpts before any model call.`},'Read locally');
      if(consent!=='Read locally')return;
      const stillTrusted=()=>vscode.workspace.isTrusted&&!vscode.env.remoteName&&vscode.workspace.workspaceFolders?.some(f=>f.uri.scheme==='file'&&path.relative(f.uri.fsPath,folder.uri.fsPath)==='');
      if(!stillTrusted())throw Error('Workspace Trust required.');
      const root=folder.uri.fsPath;
      const found=await vscode.workspace.findFiles(new vscode.RelativePattern(folder,`**/*.{${workspaceContext.EXTENSIONS}}`),'**/{.git,.venv,node_modules,vendor,dist,build,target,data,logs,coverage,__pycache__,venv,secrets,credentials,private,backups}/**',workspaceContext.MAX_CANDIDATES+1);
      if(!stillTrusted())throw Error('Workspace Trust required.');
      const result=autoContext.retrieve(root,task,found.filter(u=>u.scheme==='file').map(u=>u.fsPath),{dirty:file=>vscode.workspace.textDocuments.some(d=>d.uri.scheme==='file'&&path.relative(d.uri.fsPath,file)===''&&d.isDirty)});
      // The exact immutable request is shown before any one-use cloud consent.
      const question=workspaceContext.buildRequest(task,result.sources);
      await this.stageWorkspace(question,result.sources.map(source=>{const e=workspaceContext.excerpt(source,task);return {label:e.label,lines:`${e.start}–${e.end}`};}),root,'Automatic workspace context');
      this.send({type:'workspace_feedback',text:`Local retrieval: ${result.attempted} read attempt(s), ${result.skipped} skipped, ${result.sources.length} selected${result.truncated?' · bounded inventory':''}. Review all excerpts before sending.`});
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  async askWorkspace(){
    if(this.busy)throw Error('Another operation is in progress.');
    if(!vscode.workspace.isTrusted||vscode.env.remoteName)throw Error('A trusted local desktop workspace is required.');
    if(!this.root)throw Error('Use Setup to select your trusted core installation.');
    const folders=(vscode.workspace.workspaceFolders||[]).filter(f=>f.uri.scheme==='file');
    if(!folders.length)throw Error('Open a local source folder first.');
    this.busy=true;this.send({type:'busy',value:true});
    try{
      const folder=folders.length===1?folders[0]:(await vscode.window.showQuickPick(folders.map(f=>({label:f.name,description:f.uri.fsPath,folder:f})),{placeHolder:'Choose one workspace folder'}))?.folder;
      if(!folder)return;
      const task=await vscode.window.showInputBox({prompt:'Question about selected workspace files (no sensitive details)',validateInput:v=>v.trim()&&v.length<=700?null:'Enter 1–700 characters.'});
      if(!task)return;
      const root=folder.uri.fsPath;
      const found=await vscode.workspace.findFiles(new vscode.RelativePattern(folder,`**/*.{${workspaceContext.EXTENSIONS}}`),'**/{.git,.venv,node_modules,vendor,dist,build,target,data,logs,coverage,__pycache__,venv,secrets,credentials,private,backups}/**',workspaceContext.MAX_CANDIDATES+1);
      const words=workspaceContext.terms(task),candidates=[];
      for(const uri of found.slice(0,workspaceContext.MAX_CANDIDATES)){
        if(uri.scheme!=='file')continue;
        try{const label=workspaceContext.relative(root,uri.fsPath);candidates.push({label,uri,score:workspaceContext.score(label,words)});}catch{/* excluded path */}
      }
      candidates.sort((a,b)=>b.score-a.score||a.label.localeCompare(b.label));
      if(!candidates.length)throw Error('No eligible source files in this bounded inventory.');
      const picked=await vscode.window.showQuickPick(candidates.map(c=>Object.assign(c,{picked:c.score>0&&candidates.indexOf(c)<workspaceContext.MAX_FILES})),{canPickMany:true,matchOnDescription:true,placeHolder:`Select 1–${workspaceContext.MAX_FILES} files to read locally${found.length>workspaceContext.MAX_CANDIDATES?' (inventory truncated)':''}. Nothing is sent yet.`});
      if(!picked?.length)return;
      if(picked.length>workspaceContext.MAX_FILES)throw Error('Select at most four source files.');
      const choice=await vscode.window.showQuickPick(['Source excerpts only','Include diagnostics for selected files'],{placeHolder:'Choose evidence type'});
      if(!choice)return;
      const sources=[];
      for(const item of picked){
        if(!candidates.includes(item)||!vscode.workspace.isTrusted)throw Error('Workspace selection is no longer authorized.');
        if(vscode.workspace.textDocuments.some(d=>d.uri.scheme==='file'&&path.relative(d.uri.fsPath,item.uri.fsPath)===''&&d.isDirty))throw Error('Selected file has unsaved changes. Save it yourself or deselect it.');
        const source=workspaceContext.readSource(root,item.uri.fsPath);
        if(choice==='Include diagnostics for selected files')source.diagnostics=workspaceContext.diagnostics(vscode.languages.getDiagnostics(item.uri));
        sources.push(source);
      }
      const question=workspaceContext.buildRequest(task,sources);
      // Read-only snapshot. Authorization is separate and visible in the sidebar.
      await this.stageWorkspace(question,sources.map(source=>{const e=workspaceContext.excerpt(source,task);return {label:e.label,lines:`${e.start}–${e.end}`,diagnostics:source.diagnostics?.length||0};}),root);
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  async selectedCode(propose){
    if(this.busy)throw Error('Another operation is in progress.');
    if(!vscode.workspace.isTrusted)throw Error('Workspace Trust required.');
    if(!this.root)throw Error('Open the BezzBrainOS sidebar and select your installation.');
    const editor=vscode.window.activeTextEditor;
    if(!editor||editor.document.uri.scheme!=='file'||editor.selections.length!==1||editor.selection.isEmpty)throw Error('Select one code region in a local file first.');
    const selection=capture(editor.document,new vscode.Range(editor.selection.start,editor.selection.end));
    const original=selection.original;
    this.clearWorkspace();if(propose)this.clearProposal();
    this.busy=true;this.send({type:'busy',value:true});
    try{
      const task=await vscode.window.showInputBox({prompt:propose?'Describe the replacement to preview':'Question about the selected code',validateInput:v=>v.trim()&&v.length<=1000?null:'Enter 1–1000 characters.'});
      if(!task)return;
      const question=(propose?'Suggest a replacement for the following selected code. Return exactly one fenced code block with the replacement, no surrounding prose. Do not claim to edit anything.\n':'Answer the following question about the supplied excerpt only.\n')+task+'\nSelected excerpt:\n'+original;
      const consent=await vscode.window.showWarningMessage('Send this exact excerpt and request to Luna?',{modal:true,detail:question+'\n\nOne-time sharing only. The text is stored in the local conversation; no automatic reuse. Do not send secrets or third-party confidential code.'},'Send selected text');
      if(consent!=='Send selected text')return;
      await vscode.commands.executeCommand('bezzbrainos.chat.focus');
      if(!this.key){const s=await this.call({op:'sessions'});this.key=s.active;}
      this.send({type:'pending',question});
      const result=await this.call({op:'ask',session:this.key,question,share_current:true,confirmed:true},true);
      this.send({type:'answer',result});
      await this.refresh();
      if(propose){
        const after=replacement(result.text);
        const proposal=createProposal(selection,after);
        // Read-only virtual documents; applying requires separate explicit approval.
        this.diffs.clear();const id=crypto.randomUUID();
        const a=vscode.Uri.parse(`bezzbrainos-preview:${id}/original.txt`),b=vscode.Uri.parse(`bezzbrainos-preview:${id}/proposed.txt`);
        this.diffs.set(a.toString(),original);this.diffs.set(b.toString(),after);
        await vscode.commands.executeCommand('vscode.diff',a,b,'BezzBrainOS: selected excerpt (review before apply)');
        validate(proposal,vscode.workspace.isTrusted);
        this.setProposal({...proposal,id,a,b});
        this.send({type:'edit_feedback',text:'Review the diff before applying.'});
      }
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  async applyProposal(id){
    if(this.busy)throw Error('Another operation is in progress.');
    const p=this.requireProposal(id);
    const active=vscode.window.tabGroups.activeTabGroup.activeTab?.input;
    if(!matchesDiff(active,p.a,p.b))throw Error('Use Review diff to open the current proposal before applying.');
    this.busy=true;this.send({type:'busy',value:true});
    try{
      const applied=await applyReviewed(p,{
        trusted:()=>vscode.workspace.isTrusted,
        confirm:async()=>await vscode.window.showWarningMessage('Apply this reviewed replacement to the original editor?',{modal:true,detail:`${p.document.fileName}\nLines ${p.range.start.line+1}–${p.range.end.line+1}\nOnly the selected region is replaced. Review the diff first. BezzBrainOS does not request a save; your VS Code Auto Save settings still apply. Use Undo to revert this edit.`},'Apply replacement')==='Apply replacement',
        openEditor:document=>vscode.window.showTextDocument(document,{preview:false})
      });
      if(applied){this.clearProposal();this.send({type:'edit_feedback',text:'Replacement applied to '+path.basename(p.document.fileName)+'. Review, save if needed, or Undo.'});vscode.window.showInformationMessage('Replacement applied. Review, save if needed, or Undo.');}
      else {this.publishProposal();this.send({type:'edit_feedback',text:this.proposal===p?'Approval declined. No edit applied; proposal retained.':'Approval declined. No edit applied; proposal no longer valid.'});}
    }finally{if(p.used&&this.proposal===p)this.clearProposal();this.busy=false;this.publishProposal();this.send({type:'busy',value:false});}
  }
  discardProposal(id){
    if(this.busy)throw Error('Another operation is in progress.');
    if(id!==undefined&&this.proposal?.id!==id)throw Error('No matching pending replacement.');
    this.clearProposal();
    this.send({type:'edit_feedback',text:'Pending replacement discarded. No edit applied.'});
    vscode.window.showInformationMessage('Pending BezzBrainOS replacement discarded. No edit applied.');
  }
}
function activate(context){
  provider=new Assistant(context);
  context.subscriptions.push(vscode.window.registerWebviewViewProvider('bezzbrainos.chat',provider,{webviewOptions:{retainContextWhenHidden:true}}),
    vscode.workspace.registerTextDocumentContentProvider('bezzbrainos-preview',{provideTextDocumentContent:uri=>provider.diffs.get(uri.toString())||''}),
    vscode.workspace.registerTextDocumentContentProvider('bezzbrainos-evidence',{provideTextDocumentContent:uri=>provider.workspacePreview?.uri===uri.toString()?provider.workspacePreview.text:''}),
    vscode.commands.registerCommand('bezzbrainos.reviewGit',()=>provider.reviewGit().catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.planner',()=>provider.handle({op:'planner'}).catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.economics',()=>provider.handle({op:'economics'}).catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.runTestTask',()=>provider.runTestTask().catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.askWorkspaceAuto',()=>provider.askWorkspaceAuto().catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.askWorkspace',()=>provider.askWorkspace().catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.configure',()=>provider.configure().catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.askSelection',()=>provider.selectedCode(false).catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.proposeSelection',()=>provider.selectedCode(true).catch(e=>provider.error(e))),
    vscode.workspace.onDidChangeTextDocument(e=>provider.invalidateDocument(e.document)),
    vscode.workspace.onDidCloseTextDocument(d=>provider.invalidateDocument(d)),
    vscode.commands.registerCommand('bezzbrainos.reviewProposal',()=>provider.reviewProposal().catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.applyProposal',()=>provider.applyProposal().catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.discardProposal',()=>{try{provider.discardProposal();}catch(e){provider.error(e);}}));
}
function deactivate(){if(provider?.run)provider.run.cancel();provider?.diffs.clear();if(provider){provider.clearProposal();provider.clearWorkspace();libraryUI.clearReview(provider);}}
module.exports={activate,deactivate};
