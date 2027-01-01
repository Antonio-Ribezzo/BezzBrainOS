'use strict';
const {test}=require('node:test');const assert=require('node:assert/strict');
const {handleLibrary,reviewDiscovery,clearReview,localTools}=require('../library_ui');
function fixture(t){
  const calls=[],events=[],decisions=[],inputs=[],picks=[];
  const row={id:'record',snapshot:'snapshot',domain:'study',category:'preferences',content:'Prefer accounting exercises.',visibility:'restricted'};
  const host={key:'session',root:'trusted',diffs:new Map(),clearWorkspace(){},async history(){},send(m){events.push(m);},async call(req){calls.push(req);if(req.op.endsWith('_catalog'))return {rows:[row]};if(req.op.endsWith('_prepare'))return {payload:'Exact reviewed text',snapshot:'digest'};if(req.op.endsWith('_send'))return {text:'answer',calls:['luna']};return {};}};
  const vscode={env:{},Uri:{parse:s=>({toString:()=>s})},workspace:{isTrusted:true,async openTextDocument(uri){return {getText:()=>host.diffs.get(uri.toString())};}},window:{async showTextDocument(){},async showInputBox(){return inputs.shift();},async showQuickPick(){return picks.shift();},async showWarningMessage(_msg,_opts,label){return decisions.shift()?label:undefined;},async showOpenDialog(){return [{scheme:'file',fsPath:'/local/example.md'}];}}};
  t.after(()=>clearReview(host));return {host,vscode,calls,events,decisions,inputs,picks,row};
}
test('planner requires an approved native preview and rechecks the installation',async t=>{
  const f=fixture(t);
  f.host.call=async req=>{f.calls.push(req);return req.op==='planner_preview'?{snapshot:'v1',report:'New plan'}:{report:'Saved'};};
  const action={key:'plan study'};
  f.picks.push(action,action,action);
  f.inputs.push('today','Exam','today','Exam','today','Exam');
  f.decisions.push(false,true);
  await localTools(f.host,'planner',f.vscode);
  assert.equal(f.calls.length,1);
  await localTools(f.host,'planner',f.vscode);
  assert.deepEqual(f.calls.at(-1),{op:'planner_apply',command:'plan study today Exam',snapshot:'v1',confirmed:true});
  f.vscode.window.showWarningMessage=async()=>{f.host.root='changed';return 'Update planner';};
  await assert.rejects(localTools(f.host,'planner',f.vscode),/Installation changed/);
  assert.equal(f.calls.filter(r=>r.op==='planner_apply').length,1);
});
test('document skill keeps local drills offline and binds a cloud review to the original mode',async t=>{
  const f=fixture(t);
  f.picks.push({id:'drill'},{id:'quiz'});f.inputs.push('costs','costs');
  const m={kind:'knowledge',op:'library_skill',category:'study'};
  await handleLibrary(f.host,m,f.vscode);
  assert.deepEqual(f.calls[0],{op:'local_skill',skill:'drill',category:'study',document_id:null,question:'costs'});
  await handleLibrary(f.host,m,f.vscode);
  assert.equal(f.calls[1].skill,'quiz');
  f.decisions.push(true);
  await handleLibrary(f.host,{kind:'knowledge',op:'library_send',id:f.host.libraryPending.id,skill:'venture'},f.vscode);
  assert.equal(f.calls[2].skill,'quiz');
  assert.equal(f.calls[2].snapshot,'digest');
});
test('planner collects a title separately and cancellation never prepares a change',async t=>{
  const f=fixture(t);
  f.picks.push({key:'task'},{key:'goal'});
  f.inputs.push('-',undefined,'2027-05-01','Review notes');
  await localTools(f.host,'planner',f.vscode);
  assert.equal(f.calls.length,0);
  await localTools(f.host,'planner',f.vscode);
  assert.deepEqual(f.calls,[{op:'planner_preview',command:'goal 2027-05-01 Review notes'}]);
});
test('invalid scopes never widen a request to the entire library',async t=>{
  const f=fixture(t);
  for(const scope of [{kind:'knowledge',category:'x'.repeat(81)},{kind:'memory',domain:'invalid'},
      {kind:'knowledge',id:'',snapshot:'old'}]){
    f.inputs.push('costs');
    await assert.rejects(handleLibrary(f.host,{op:'library_ask',...scope},f.vscode),/filter|catalog record/);
  }
  assert.equal(f.calls.length,0);
  const category='📖'.repeat(45);
  f.inputs.push('costs');
  await handleLibrary(f.host,{op:'library_ask',kind:'knowledge',category},f.vscode);
  assert.equal(f.calls[0].category,category);
});
test('local catalog mutation invalidates pending evidence immediately',async t=>{
  const f=fixture(t);f.inputs.push('Study habits');
  await handleLibrary(f.host,{kind:'memory',op:'library_ask'},f.vscode);
  f.decisions.push(true);
  await handleLibrary(f.host,{kind:'memory',op:'library_delete',id:f.row.id,snapshot:f.row.snapshot},f.vscode);
  assert.equal(f.host.libraryPending,null);
  assert.equal(f.host.diffs.size,0);
});
test('catalog is local and delete requires exact record and explicit confirmation',async t=>{
  const f=fixture(t),m={kind:'memory',op:'library_delete',id:f.row.id,snapshot:f.row.snapshot};
  await handleLibrary(f.host,{kind:'memory',op:'library_list'},f.vscode);assert.equal(f.events.at(-1).rows[0].content,f.row.content);
  await assert.rejects(handleLibrary(f.host,{...m,snapshot:'stale'},f.vscode),/Record changed/);
  f.decisions.push(false);await handleLibrary(f.host,m,f.vscode);assert.equal(f.calls.filter(r=>r.op==='memory_delete').length,0);
  f.decisions.push(true);await handleLibrary(f.host,m,f.vscode);assert.deepEqual(f.calls.find(r=>r.op==='memory_delete'),{op:'memory_delete',id:'record',snapshot:'snapshot',confirmed:true});
});
test('review stage sends nothing; cancel or wrong ID does not invoke cloud',async t=>{
  const f=fixture(t);f.inputs.push('Explain accounting');await handleLibrary(f.host,{kind:'memory',op:'library_ask',domain:'study'},f.vscode);
  const p=f.host.libraryPending;assert.equal(f.host.diffs.get(p.uri),'Exact reviewed text');assert.equal(p.reviewed,true);
  assert.deepEqual(f.calls.map(x=>x.op),['memory_prepare']);
  await assert.rejects(handleLibrary(f.host,{kind:'memory',op:'library_send',id:'wrong'},f.vscode),/No matching/);
  await handleLibrary(f.host,{kind:'memory',op:'library_discard',id:p.id},f.vscode);assert.equal(f.host.libraryPending,null);assert.equal(f.host.diffs.size,0);assert.equal(f.calls.length,1);
});
test('explicit send uses bridge digest and original scope once; no client-supplied payload',async t=>{
  const f=fixture(t);f.inputs.push('Explain accounting');await handleLibrary(f.host,{kind:'memory',op:'library_ask',domain:'study'},f.vscode);
  const m={kind:'memory',op:'library_send',id:f.host.libraryPending.id,payload:'untrusted'};
  f.decisions.push(false);await handleLibrary(f.host,m,f.vscode);assert.equal(f.calls.length,1);
  f.decisions.push(true);await handleLibrary(f.host,m,f.vscode);assert.deepEqual(f.calls[1],{op:'memory_send',session:'session',question:'Explain accounting',domain:'study',snapshot:'digest',confirmed:true});
  await assert.rejects(handleLibrary(f.host,m,f.vscode),/No matching/);assert.equal(f.calls.length,2);
});
test('cross-session and expired review cannot send',async t=>{
  const f=fixture(t);f.inputs.push('Explain accounting');await handleLibrary(f.host,{kind:'memory',op:'library_ask'},f.vscode);let id=f.host.libraryPending.id;
  f.host.key='other';await assert.rejects(handleLibrary(f.host,{kind:'memory',op:'library_send',id},f.vscode),/expired or conversation changed/);
  f.inputs.push('Explain accounting');await handleLibrary(f.host,{kind:'memory',op:'library_ask'},f.vscode);id=f.host.libraryPending.id;f.host.libraryPending.expires=0;
  await assert.rejects(handleLibrary(f.host,{kind:'memory',op:'library_send',id},f.vscode),/expired or conversation changed/);assert.ok(f.calls.every(r=>r.op==='memory_prepare'));
});
test('discovery ignores or saves only after local explicit confirmation',async t=>{
  const f=fixture(t),candidate={domain:'study',category:'preferences',content:'I prefer learning through practical examples.'},result={message:'Local only',candidates:[candidate]};
  f.picks.push('Ignore');await reviewDiscovery(f.host,result,f.vscode);assert.equal(f.calls.length,0);
  f.picks.push('Save');f.decisions.push(false);await reviewDiscovery(f.host,result,f.vscode);assert.equal(f.calls.length,0);
  f.picks.push('Save');f.decisions.push(true);await reviewDiscovery(f.host,result,f.vscode);assert.deepEqual(f.calls[0],{op:'discovery_save',session:'session',...candidate,confirmed:true});
});
test('remote or untrusted workspace cannot read or mutate library',async t=>{
  const f=fixture(t);f.vscode.env.remoteName='ssh';await assert.rejects(handleLibrary(f.host,{kind:'memory',op:'library_list'},f.vscode),/Trusted local desktop/);assert.equal(f.calls.length,0);
});

test('document import requires native file selection and confirmation; no inferred path',async t=>{
  const f=fixture(t),m={kind:'knowledge',op:'library_import',path:'/untrusted/injected.md'};
  f.decisions.push(false);await handleLibrary(f.host,m,f.vscode);assert.equal(f.calls.length,0);
  f.decisions.push(true);await handleLibrary(f.host,m,f.vscode);assert.deepEqual(f.calls[0],{op:'document_import',path:'/local/example.md',confirmed:true});
});
test('memory audit is local, scoped, and opens an inert report',async t=>{
  const f=fixture(t),original=f.host.call.bind(f.host);let shown='';
  f.host.call=async req=>{if(req.op==='memory_audit'){f.calls.push(req);return {report:'Local memory audit: <script>not executable</script>'};}return original(req);};
  f.vscode.window.showTextDocument=async doc=>{shown=doc.getText();};
  await handleLibrary(f.host,{kind:'memory',op:'library_audit',domain:'study'},f.vscode);
  assert.deepEqual(f.calls,[{op:'memory_audit',domain:'study',days:90}]);assert.match(shown,/<script>/);assert.equal(f.host.diffs.size,0);
});
test('reaffirm memory needs exact snapshot and explicit native consent',async t=>{
  const f=fixture(t),m={kind:'memory',op:'library_reaffirm',id:f.row.id,snapshot:f.row.snapshot};
  await assert.rejects(handleLibrary(f.host,{...m,snapshot:'stale'},f.vscode),/Record changed/);
  f.decisions.push(false);await handleLibrary(f.host,m,f.vscode);assert.ok(!f.calls.some(c=>c.op==='memory_reaffirm'));
  f.decisions.push(true);await handleLibrary(f.host,m,f.vscode);
  assert.deepEqual(f.calls.find(c=>c.op==='memory_reaffirm'),{op:'memory_reaffirm',id:'record',snapshot:'snapshot',confirmed:true});
  assert.ok(!f.calls.some(c=>c.op.endsWith('_send')));
});
