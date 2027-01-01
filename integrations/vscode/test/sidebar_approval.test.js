'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {createRequire}=require('node:module');
const {capture,createProposal,lineSummary}=require('../edit_review');
const root=path.resolve(__dirname,'..');
test('rendered sidebar declares its policy before resources and authorizes only fresh nonces',t=>{
  const {host}=fixture(t);
  const render=()=>{
    const webview={cspSource:'https://test.invalid',asWebviewUri:v=>v,postMessage(){},onDidReceiveMessage:()=>({dispose(){}})};
    host.resolveWebviewView({webview,onDidDispose(){}});
    const {html}=webview;
    const meta=html.match(/<meta http-equiv="Content-Security-Policy" content="([^"]+)">/);
    assert.ok(meta && meta.index<html.indexOf('<link') && meta.index<html.indexOf('<script'));
    assert.match(meta[1],/^default-src 'none';/);
    const nonce=meta[1].match(/script-src 'nonce-([^']+)';/)[1];
    const scripts=[...html.matchAll(/<script[^>]*>/g)];
    assert.equal(scripts.length,2);
    for(const [tag] of scripts)assert.ok(tag.includes('nonce="'+nonce+'"'));
    return nonce;
  };
  assert.notEqual(render(),render());
});
test('Setup preserves the trusted installation until a local matching core with a store is approved',async t=>{
  const {host,vscode,choice}=fixture(t);
  const folder=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'bezz setup '));
  t.after(()=>fs.rmSync(folder,{recursive:true,force:true}));
  const saved=[];
  host.context.globalState.update=async(...args)=>saved.push(args);
  host.refresh=async()=>{};
  const item={scheme:'vscode-remote',fsPath:folder};
  vscode.window.showOpenDialog=async()=>[item];
  await assert.rejects(host.configure(),/local BezzBrainOS/);
  item.scheme='file';
  fs.mkdirSync(path.join(folder,'bezzbrainos'));
  fs.writeFileSync(path.join(folder,'bezzbrainos','ide_bridge.py'),'');
  fs.writeFileSync(path.join(folder,'VERSION'),require('../package.json').version);
  choice('Trust installation');
  await assert.rejects(host.configure(),/Missing default/);
  fs.mkdirSync(path.join(folder,'data'));
  fs.writeFileSync(path.join(folder,'data','conversations.sqlite3'),'');
  choice(undefined);
  await host.configure();
  assert.equal(host.root,'/trusted/core');
  assert.deepEqual(saved,[]);
  choice('Trust installation');
  await host.configure();
  assert.deepEqual(saved,[['trustedCore',fs.realpathSync(folder)]]);
  assert.equal(host.root,fs.realpathSync(folder));
  assert.equal(host.busy,false);
});
const source=fs.readFileSync(path.join(root,'extension.js'),'utf8');
const uri=s=>({scheme:s.startsWith('file:')?'file':'bezzbrainos-preview',toString:()=>s});
function fixture(t){
  const messages=[],commands=[],registered=new Map(),events={},clipboard=[];let host,edits=0,confirmations=0,choice='Apply replacement',active;
  const original='def f():\n    return 1';const after='def f():\n    """Return one."""\n    return 1';
  const d={uri:uri('file:///demo.py'),fileName:path.join('demo','pricing.py'),version:1,isClosed:false,text:original,getText(){return this.text;}};
  const range={start:{line:0,character:0},end:{line:1,character:12}};
  const editor={document:d,selection:{...range,isEmpty:false},selections:[range],edit:async fn=>{edits++;fn({replace:(r,value)=>{assert.deepEqual(r,range);d.text=value;d.version++;}});events.change({document:d});return true;}};
  const dispose=()=>({dispose(){}});
  const vscode={env:{clipboard:{writeText:async text=>clipboard.push(text)}},Range:function(start,end){this.start=start;this.end=end;},Uri:{parse:uri,joinPath:(a,b)=>a+'/'+b},workspace:{isTrusted:true,registerTextDocumentContentProvider:dispose,onDidChangeTextDocument:fn=>{events.change=fn;return dispose();},onDidCloseTextDocument:fn=>{events.close=fn;return dispose();}},window:{activeTextEditor:editor,tabGroups:{activeTabGroup:{get activeTab(){return {input:active};}}},registerWebviewViewProvider:(id,p)=>{host=p;return dispose();},showWarningMessage:async msg=>{if(msg.startsWith('Send this'))return 'Send selected text';confirmations++;return choice;},showInputBox:async()=> 'Add docstring',showTextDocument:async()=>editor,showInformationMessage(){},showWarningMessageLog:[]},commands:{registerCommand:(id,fn)=>{registered.set(id,fn);return dispose();},executeCommand:async(cmd,a,b)=>{commands.push(cmd);if(cmd==='vscode.diff')active={original:a,modified:b};}}};
  const req=createRequire(path.join(root,'extension.js'));const mod={exports:{}};
  vm.runInNewContext(source,{require:id=>id==='vscode'?vscode:req(id),module:mod,setTimeout,clearTimeout});
  mod.exports.activate({globalState:{get:()=>'/trusted/core'},extensionUri:'extension',subscriptions:[]});
  t.after(()=>mod.exports.deactivate());
  host.view={webview:{postMessage:m=>messages.push(m)}};host.key='session';
  const proposal=(id='p1',now=Date.now())=>({...createProposal(capture(d,range),after,now),id,a:uri('bezzbrainos-preview:'+id+'/original'),b:uri('bezzbrainos-preview:'+id+'/proposed')});
  const set=(id,now)=>{const p=proposal(id,now);host.setProposal(p);active={original:p.a,modified:p.b};return p;};
  const panel=()=>messages.filter(m=>m.type==='pending_edit').at(-1)?.proposal;
  return {host,d,range,original,after,editor,events,commands,registered,messages,clipboard,panel,set,proposal,counts:()=>[confirmations,edits],choice:v=>choice=v,active:v=>active=v,vscode};
}
test('line counts include docstring insertion and bound large inputs',()=>{
  assert.deepEqual(lineSummary('a\nb','a\nx\nb'),{added:1,removed:0,originalLines:2,proposedLines:3});
  assert.deepEqual(lineSummary('a\r\nb','a\nb'),{added:0,removed:0,originalLines:2,proposedLines:2});
  assert.equal(lineSummary('a\n'.repeat(600),'b\n'.repeat(600)).added,null);
});
test('selected-code generation publishes metadata and native diff, not source in panel',async t=>{
  const f=fixture(t);f.host.call=async()=>({text:'```python\n'+f.after+'\n```'});f.host.refresh=async()=>{};
  await f.host.selectedCode(true);const p=f.panel();assert.equal(p.file,'pricing.py');assert.equal(p.added,1);assert.equal(p.removed,0);assert.ok(p.id);assert.equal(p.original,undefined);assert.equal(p.after,undefined);assert.equal(f.d.text,f.original);assert.ok(f.commands.includes('vscode.diff'));
});
test('review reopens the exact current diff without another inference or edit',async t=>{const f=fixture(t);f.set();f.active({});await f.host.handle({op:'review_edit',id:'p1'});assert.deepEqual(f.commands,['vscode.diff']);assert.deepEqual(f.counts(),[0,0]);assert.equal(f.panel().id,'p1');});
test('Apply requires current diff, native confirmation, then clears panel',async t=>{const f=fixture(t);f.set();f.active({});await assert.rejects(f.host.handle({op:'apply_edit',id:'p1'}),/Review diff/);assert.deepEqual(f.counts(),[0,0]);await f.host.handle({op:'review_edit',id:'p1'});f.choice(undefined);await f.host.handle({op:'apply_edit',id:'p1'});assert.equal(f.panel().id,'p1');assert.equal(f.d.text,f.original);f.choice('Apply replacement');await f.host.handle({op:'apply_edit',id:'p1'});assert.equal(f.panel(),null);assert.equal(f.d.text,f.after);assert.deepEqual(f.counts(),[2,1]);await assert.rejects(f.host.handle({op:'apply_edit',id:'p1'}),/matching/);});
test('discard clears state without editing or confirmation',async t=>{const f=fixture(t);f.set();await f.host.handle({op:'discard_edit',id:'p1'});assert.equal(f.panel(),null);assert.deepEqual(f.counts(),[0,0]);assert.equal(f.d.text,f.original);});
test('stale identifiers cannot review, apply or discard a newer proposal',async t=>{const f=fixture(t);f.set('old');f.set('new');for(const op of ['review_edit','apply_edit','discard_edit'])await assert.rejects(f.host.handle({op,id:'old'}),/matching/);assert.equal(f.panel().id,'new');assert.deepEqual(f.counts(),[0,0]);});
test('document change or closure clears panel; no edit',async t=>{const f=fixture(t);f.set();f.d.version++;f.events.change({document:f.d});assert.equal(f.panel(),null);f.set();f.d.isClosed=true;f.events.close(f.d);assert.equal(f.panel(),null);assert.deepEqual(f.counts(),[0,0]);});
test('expiration timer clears proposal without waiting for user action',async t=>{const f=fixture(t);f.set('p1',Date.now()-600000+30);await new Promise(r=>setTimeout(r,80));assert.equal(f.panel(),null);});
test('refresh republishes panel, session change invalidates it',async t=>{const f=fixture(t);f.set();f.host.refresh=async()=>{};f.messages.length=0;await f.host.handle({op:'refresh'});assert.equal(f.panel().id,'p1');f.host.call=async()=>{};f.host.history=async()=>{};await f.host.handle({op:'select',session:'other'});assert.equal(f.panel(),null);});
test('busy host and untrusted workspace cannot apply pending proposal',async t=>{const f=fixture(t);f.set();f.host.busy=true;await assert.rejects(f.host.handle({op:'apply_edit',id:'p1'}),/progress/);f.host.busy=false;f.vscode.workspace.isTrusted=false;await assert.rejects(f.host.handle({op:'apply_edit',id:'p1'}),/Trust/);assert.equal(f.panel(),null);assert.deepEqual(f.counts(),[0,0]);});
function webview(){
  const elements=new Map(),messages=[];let receive;
  const by=id=>{if(!elements.has(id))elements.set(id,{textContent:'',disabled:false,hidden:false,append(){},replaceChildren(){},scrollHeight:300,scrollTop:0});return elements.get(id);};
  vm.runInNewContext(fs.readFileSync(path.join(root,'media','chat.js'),'utf8'),{BezzMarkdown:require('../media/markdown'),acquireVsCodeApi:()=>({postMessage:m=>messages.push(m)}),document:{getElementById:by,createElement:()=>({append(){}})},window:{addEventListener:(event,fn)=>receive=fn}});
  return {by,messages,receive:m=>receive({data:m})};
}
test('webview renders pending metadata, sends identified actions, clears and disables controls',()=>{
  const w=webview(),p={id:'p',file:'<demo>.py',start:1,end:2,added:1,removed:0};w.receive({type:'pending_edit',proposal:null});assert.equal(w.by('edit-empty').hidden,false);assert.equal(w.by('apply-edit').disabled,true);
  w.receive({type:'pending_edit',proposal:p});assert.equal(w.by('edit-file').textContent,'<demo>.py');assert.match(w.by('edit-summary').textContent,/\+1 \/ −0/);assert.equal(w.by('edit-details').hidden,false);
  for(const [id,op] of [['review-edit','review_edit'],['apply-edit','apply_edit'],['discard-edit','discard_edit']]){w.by(id).onclick();assert.equal(w.messages.at(-1).op,op);assert.equal(w.messages.at(-1).id,'p');w.receive({type:'busy',value:false});}
  w.receive({type:'busy',value:true});assert.equal(w.by('apply-edit').disabled,true);const count=w.messages.length;w.by('apply-edit').onclick();assert.equal(w.messages.length,count);
  w.receive({type:'pending_edit',proposal:null});w.receive({type:'busy',value:false});assert.equal(w.by('edit-details').hidden,true);assert.equal(w.by('apply-edit').disabled,true);
  w.receive({type:'edit_feedback',text:'Discarded'});assert.equal(w.by('edit-feedback').textContent,'Discarded');
});
test('webview scrolls transcript not full view on streaming updates',()=>{const w=webview();w.receive({type:'preview',model:'luna',text:'live'});assert.equal(w.by('conversation-scroll').scrollTop,300);assert.equal(w.by('preview').hidden,false);});

test('copy code writes only bounded explicit text, without calling the bridge',async t=>{const f=fixture(t);f.host.call=async()=>{throw Error('Unexpected inference');};await f.host.handle({op:'copy_code',text:'return 1'});assert.deepEqual(f.clipboard,['return 1']);assert.ok(f.messages.some(m=>m.type==='copy_feedback'));for(const text of [123,'x'.repeat(120001)])await assert.rejects(f.host.handle({op:'copy_code',text}),/clipboard/);assert.deepEqual(f.clipboard,['return 1']);});


test('context reset uses explicit confirmation and never resubmits an ask',async t=>{
  const f=fixture(t),calls=[];f.host.call=async req=>{calls.push(req);return {};};f.host.history=async()=>{};
  f.choice(undefined);await f.host.handle({op:'boundary'});assert.equal(calls.length,0);
  f.choice('Reset context');await f.host.handle({op:'boundary'});assert.equal(calls.length,1);assert.equal(calls[0].op,'public_boundary');assert.equal(calls[0].confirmed,true);
});
test('ordinary ask publishes isolated-turn metadata after refreshing history',async t=>{
  const f=fixture(t);f.host.call=async()=>({text:'Answer',model:'luna',seconds:1,calls:['luna'],isolated_turns:2});f.host.history=async()=>{f.messages.push({type:'history'});};
  await f.host.handle({op:'ask',question:'What is ACID?'});assert.equal(f.messages.find(m=>m.type==='pending').restoreDraft,true);assert.match(f.messages.find(m=>m.type==='context_notice').text,/2 earlier turn/);assert.ok(f.messages.findIndex(m=>m.type==='history')<f.messages.findIndex(m=>m.type==='context_notice'));
});

test('Budget reports local rolling units and changes profile only with explicit confirmation',async t=>{
  const f=fixture(t),calls=[];
  const report={calls_started:4,daily_calls:50,budget_tokens:3000,daily_tokens:50000,adaptive:{profile:'balanced',pressure_basis_points:800,windows:{'5h':{units:3000,limit:0},'7d':{units:9000,limit:50000}}}};
  f.host.call=async req=>{calls.push(req);return req.op==='quota_profile'?{...report,adaptive:{...report.adaptive,profile:req.profile}}:report;};
  f.vscode.window.showQuickPick=async choices=>{assert.equal(choices.length,3);return choices.find(c=>c.label==='saver');};
  f.vscode.window.showInformationMessage=async()=>undefined;
  await f.host.handle({op:'usage'});assert.equal(calls.length,1);assert.equal(calls[0].op,'budget');assert.ok(f.messages.some(m=>m.type==='status'&&m.text.includes('Not official Plus quota.')));
  f.vscode.window.showInformationMessage=async()=> 'Change profile';
  await f.host.handle({op:'usage'});assert.equal(calls.length,3);assert.equal(calls[2].op,'quota_profile');assert.equal(calls[2].profile,'saver');assert.equal(calls[2].confirmed,true);
  assert.ok(calls.every(r=>['budget','quota_profile'].includes(r.op)));
});
test('Budget picker cancellation keeps the current profile',async t=>{
  const f=fixture(t),calls=[];
  f.host.call=async req=>{calls.push(req);return {calls_started:0,daily_calls:50,budget_tokens:0,daily_tokens:50000,adaptive:{profile:'balanced',pressure_basis_points:0,windows:{'5h':{units:0,limit:0},'7d':{units:0,limit:0}}}};};
  f.vscode.window.showQuickPick=async()=>undefined;
  f.vscode.window.showInformationMessage=async()=>{throw Error('Unexpected confirmation');};
  await f.host.handle({op:'usage'});assert.equal(calls.length,1);assert.equal(calls[0].op,'budget');
});
