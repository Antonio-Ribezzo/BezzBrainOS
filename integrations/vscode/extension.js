'use strict';
const vscode=require('vscode');
const crypto=require('node:crypto');
const fs=require('node:fs');
const {runBridge,launchSpec,replacement}=require('./bridge');
let provider;

class Assistant {
  constructor(context){this.context=context;this.root=context.globalState.get('trustedCore');this.key=null;this.run=null;this.busy=false;this.view=null;this.diffs=new Map();}
  send(message){if(this.view)this.view.webview.postMessage(message);}
  async configure(){
    if(this.busy)return;
    if(!vscode.workspace.isTrusted)throw Error('Trust this workspace before using BezzBrainOS.');
    this.busy=true;this.send({type:'busy',value:true});
    try{
    const picked=await vscode.window.showOpenDialog({canSelectFiles:false,canSelectFolders:true,canSelectMany:false,openLabel:'Select trusted BezzBrainOS installation'});
    if(!picked)return;
    const root=fs.realpathSync(picked[0].fsPath);launchSpec(root);
    const choice=await vscode.window.showWarningMessage('Execute the local BezzBrainOS core from this directory?',{modal:true,detail:root+'\nOnly choose an installation you trust. Do not select an arbitrary project.'},'Trust installation');
    if(choice!=='Trust installation')return;
    this.root=root;this.key=null;await this.context.globalState.update('trustedCore',root);
    if(this.view)await this.refresh();
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  resolveWebviewView(view){
    this.view=view;
    const media=vscode.Uri.joinPath(this.context.extensionUri,'media');
    view.webview.options={enableScripts:true,localResourceRoots:[media]};
    const nonce=crypto.randomBytes(24).toString('base64');
    const uri=name=>view.webview.asWebviewUri(vscode.Uri.joinPath(media,name));
    view.webview.html=`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src ${view.webview.cspSource}; style-src ${view.webview.cspSource}; script-src 'nonce-${nonce}';"><link rel="stylesheet" href="${uri('chat.css')}"></head><body><header><img src="${uri('icon.png')}" alt="BezzBrainOS"><strong>BezzBrainOS</strong></header><div class="toolbar"><button id="setup">Setup</button><button id="refresh">Refresh</button><button id="new">New</button></div><label for="sessions">Conversation</label><select id="sessions"></select><div class="toolbar"><select id="tier" aria-label="Maximum cloud tier"><option>luna</option><option>terra</option><option selected>sol</option><option>astra</option></select><button id="cloud">Enable cloud</button><button id="local">Disable cloud</button><button id="boundary">Reset public context</button><button id="usage">Budget</button></div><div id="status" role="status" aria-live="polite"></div><main id="chat" aria-label="Conversation"></main><div id="preview" hidden></div><label for="prompt">Request</label><textarea id="prompt" rows="4" placeholder="Ask a question…"></textarea><div class="toolbar"><button id="send">Send</button><button id="stop" disabled>Stop</button></div><script nonce="${nonce}" src="${uri('chat.js')}"></script></body></html>`;
    const sub=view.webview.onDidReceiveMessage(m=>this.handle(m).catch(e=>this.error(e)));
    view.onDidDispose(()=>{sub.dispose();if(this.view===view)this.view=null;});
  }
  error(e){this.send({type:'error',text:String(e.message||e)});vscode.window.showWarningMessage('BezzBrainOS: '+String(e.message||e));}
  async call(req,preview=false){
    if(!vscode.workspace.isTrusted)throw Error('Workspace Trust required.');
    if(!this.root)throw Error('Use Setup to select your trusted core installation.');
    this.run=runBridge(this.root,req,event=>{if(preview)this.send(event);});
    this.send({type:'cancellable',value:req.op==='ask'});
    try{return await this.run.promise;}finally{this.run=null;this.send({type:'cancellable',value:false});}
  }
  async refresh(){
    if(!this.root){this.send({type:'status',text:'Select the trusted core installation using Setup.'});return;}
    const data=await this.call({op:'sessions'});
    if(!data.sessions.some(s=>s.id===this.key))this.key=data.active;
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
    if(this.busy){this.send({type:'status',text:'Another operation is in progress.'});return;}
    if(m.op==='setup'){await this.configure();return;}
    this.busy=true;this.send({type:'busy',value:true});
    try{
      if(m.op==='refresh'){await this.refresh();return;}
      if(m.op==='new'){
        const title=await vscode.window.showInputBox({prompt:'New conversation title',value:'New conversation',validateInput:v=>v.trim()&&v.length<=120?null:'Enter 1–120 characters.'});
        if(title){const s=await this.call({op:'new',title});this.key=s.id;await this.refresh();}return;
      }
      if(m.op==='select'&&typeof m.session==='string'){await this.call({op:'resume',session:m.session});this.key=m.session;await this.history();return;}
      if(!this.key)throw Error('Select a conversation first.');
      if(m.op==='usage'){const b=await this.call({op:'budget'});this.send({type:'status',text:`Local budget: ${b.calls_started}/${b.daily_calls} attempts; ${b.budget_tokens}/${b.daily_tokens} estimated tokens. Not official Plus quota.`});return;}
      if(m.op==='boundary'){
        if(await vscode.window.showWarningMessage('Reset the public context window?',{modal:true,detail:'Previous turns remain local and will not be sent to a model.'},'Reset context')!=='Reset context')return;
        await this.call({op:'public_boundary',session:this.key,confirmed:true});await this.history();return;
      }
      if(m.op==='cloud'||m.op==='local'){
        const tier=m.op==='local'?'luna':m.tier;
        if(!['luna','terra','sol','astra'].includes(tier))throw Error('Unknown tier.');
        if(m.op==='cloud'&&await vscode.window.showWarningMessage('Authorize eligible non-confidential requests and public history through OpenCode?',{modal:true,detail:`Maximum tier: ${tier}. Up to two calls per prompt. Verify subscription sign-in and billing. No quota exemption.`},'Authorize')!=='Authorize')return;
        await this.call({op:'consent',session:this.key,enabled:m.op==='cloud',tier,confirmed:true});await this.history();return;
      }
      if(m.op==='ask'&&typeof m.question==='string'&&m.question.trim()&&m.question.length<=12000){
        this.send({type:'pending',question:m.question});
        const result=await this.call({op:'ask',session:this.key,question:m.question,share_current:false,confirmed:false},true);
        this.send({type:'answer',result});await this.history();return;
      }
      throw Error('Invalid operation.');
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
  async selectedCode(propose){
    if(this.busy)throw Error('Another operation is in progress.');
    if(!vscode.workspace.isTrusted)throw Error('Workspace Trust required.');
    if(!this.root)throw Error('Open the BezzBrainOS sidebar and select your installation.');
    const editor=vscode.window.activeTextEditor;
    if(!editor||editor.document.uri.scheme!=='file'||editor.selections.length!==1||editor.selection.isEmpty)throw Error('Select one code region in a local file first.');
    const original=editor.document.getText(editor.selection);
    if(original.length>6000)throw Error('Select at most 6000 characters.');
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
        // Read-only virtual documents; never write a file or execute a command from model output.
        this.diffs.clear();const id=crypto.randomUUID();
        const a=vscode.Uri.parse(`bezzbrainos-preview:${id}/original.txt`),b=vscode.Uri.parse(`bezzbrainos-preview:${id}/proposed.txt`);
        this.diffs.set(a.toString(),original);this.diffs.set(b.toString(),after);
        await vscode.commands.executeCommand('vscode.diff',a,b,'BezzBrainOS: selected excerpt (preview only)');
      }
    }finally{this.busy=false;this.send({type:'busy',value:false});}
  }
}
function activate(context){
  provider=new Assistant(context);
  context.subscriptions.push(vscode.window.registerWebviewViewProvider('bezzbrainos.chat',provider),
    vscode.workspace.registerTextDocumentContentProvider('bezzbrainos-preview',{provideTextDocumentContent:uri=>provider.diffs.get(uri.toString())||''}),
    vscode.commands.registerCommand('bezzbrainos.configure',()=>provider.configure().catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.askSelection',()=>provider.selectedCode(false).catch(e=>provider.error(e))),
    vscode.commands.registerCommand('bezzbrainos.proposeSelection',()=>provider.selectedCode(true).catch(e=>provider.error(e))));
}
function deactivate(){if(provider?.run)provider.run.cancel();provider?.diffs.clear();}
module.exports={activate,deactivate};
