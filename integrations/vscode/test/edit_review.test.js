'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {capture,createProposal,validate,matchesDiff,applyReviewed}=require('../edit_review');
function fixture(){
  const uri={scheme:'file',toString:()=> 'file:///demo.py'};
  const range={start:{line:1,character:0},end:{line:1,character:8}};
  const d={uri,version:1,isClosed:false,text:'return 1',getText:r=>{assert.equal(r,range);return d.text;}};
  const p=createProposal(capture(d,range),'return 2',100);
  let edits=0,confirmations=0,opened=0,clock=101,trust=true;
  const editor={document:d,edit:async(fn,options)=>{edits++;assert.deepEqual(options,{undoStopBefore:true,undoStopAfter:true});fn({replace:(r,text)=>{assert.equal(r,range);d.text=text;d.version++;}});return true;}};
  const deps={trusted:()=>trust,confirm:async()=>{confirmations++;return true;},openEditor:async doc=>{opened++;assert.equal(doc,d);return editor;},now:()=>clock};
  return {d,p,range,editor,deps,counts:()=>[confirmations,opened,edits],time:n=>clock=n,trust:v=>trust=v};
}
test('reviewed edit replaces exact range once with native undo boundary',async()=>{const f=fixture();assert.equal(await applyReviewed(f.p,f.deps),true);assert.equal(f.d.text,'return 2');assert.deepEqual(f.counts(),[1,1,1]);await assert.rejects(applyReviewed(f.p,f.deps),/unused/);});
test('decline does not open editor or write',async()=>{const f=fixture();f.deps.confirm=async()=>false;assert.equal(await applyReviewed(f.p,f.deps),false);assert.equal(f.p.used,false);assert.equal(f.d.text,'return 1');assert.deepEqual(f.counts(),[0,0,0]);});
test('changed version, including unrelated changes, blocks before approval',async()=>{const f=fixture();f.d.version++;await assert.rejects(applyReviewed(f.p,f.deps),/changed/);assert.deepEqual(f.counts(),[0,0,0]);});
test('changed selection text or closed document blocks edit',async()=>{for(const modify of [f=>f.d.text='changed',f=>f.d.isClosed=true]){const f=fixture();modify(f);await assert.rejects(applyReviewed(f.p,f.deps),/changed or closed/);assert.deepEqual(f.counts(),[0,0,0]);}});
test('stale during inference rejects proposal',()=>{const f=fixture();const s=capture(f.d,f.range);f.d.version++;assert.throws(()=>createProposal(s,'return 3'),/changed/);});
test('change during confirmation rejects before opening editor',async()=>{const f=fixture();f.deps.confirm=async()=>{f.d.version++;return true;};await assert.rejects(applyReviewed(f.p,f.deps),/changed/);assert.deepEqual(f.counts(),[0,0,0]);});
test('change during editor opening rejects after consuming proposal',async()=>{const f=fixture();f.deps.openEditor=async()=>{f.d.version++;return f.editor;};await assert.rejects(applyReviewed(f.p,f.deps),/changed/);assert.equal(f.p.used,true);assert.equal(f.counts()[2],0);});
test('editor document identity must match, even with same URI',async()=>{const f=fixture();f.editor.document={...f.d};await assert.rejects(applyReviewed(f.p,f.deps),/original editor/);assert.equal(f.counts()[2],0);});
test('expired before approval or during confirmation never edits',async()=>{for(const when of ['before','during']){const f=fixture();if(when==='before')f.time(f.p.expires);else f.deps.confirm=async()=>{f.time(f.p.expires);return true;};await assert.rejects(applyReviewed(f.p,f.deps),/unexpired/);assert.equal(f.counts()[2],0);}});
test('workspace trust enforced before and after confirmation',async()=>{for(const when of ['before','during']){const f=fixture();if(when==='before')f.trust(false);else f.deps.confirm=async()=>{f.trust(false);return true;};await assert.rejects(applyReviewed(f.p,f.deps),/Workspace Trust/);assert.equal(f.counts()[2],0);}});
test('VS Code rejection consumes the proposal without retry',async()=>{const f=fixture();f.editor.edit=async()=>false;await assert.rejects(applyReviewed(f.p,f.deps),/rejected/);assert.equal(f.p.used,true);await assert.rejects(applyReviewed(f.p,f.deps),/unused/);});
test('unsafe, no-op and oversized replacements rejected',()=>{const f=fixture();const s=capture(f.d,f.range);for(const after of ['','return 1','a\u202eb','a\x00b','x'.repeat(12001)])assert.throws(()=>createProposal(s,after));});
test('only matching current native diff qualifies',()=>{const a={toString:()=> 'bezzbrainos-preview:a'},b={toString:()=> 'bezzbrainos-preview:b'};assert.equal(matchesDiff({original:a,modified:b},a,b),true);for(const i of [undefined,{original:b,modified:a},{original:a},{uri:a}])assert.equal(matchesDiff(i,a,b),false);});
