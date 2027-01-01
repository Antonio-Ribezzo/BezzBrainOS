'use strict';
const {test}=require('node:test');const assert=require('node:assert/strict');
const fs=require('node:fs');const os=require('node:os');const path=require('node:path');const {spawn}=require('node:child_process');
const {runBridge,launchSpec,replacement}=require('../bridge');
function fixture(t){const root=fs.mkdtempSync(path.join(os.tmpdir(),'bezz test '));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));fs.mkdirSync(path.join(root,'bezzbrainos'));fs.writeFileSync(path.join(root,'bezzbrainos','ide_bridge.py'),'');fs.copyFileSync(path.resolve(__dirname,'../../../VERSION'),path.join(root,'VERSION'));return root;}
function synthetic(script){return (exe,args,opts)=>{assert.equal(opts.shell,false);assert.equal(opts.env.PYTHONPATH,undefined);return spawn(process.execPath,['-e',script],opts);};}
test('requires explicitly selected installation',()=>{assert.throws(()=>launchSpec('relative'));assert.throws(()=>launchSpec(os.tmpdir()));});
test('selects venv and module without shell wrapper',t=>{const root=fixture(t);const v=path.join(root,'.venv','Scripts');fs.mkdirSync(v,{recursive:true});fs.writeFileSync(path.join(v,'python.exe'),'');const s=launchSpec(root,'win32');assert.equal(s.exe,path.join(v,'python.exe'));assert.deepEqual(s.args,['-B','-u','-m','bezzbrainos.ide_bridge']);});
test('streamed split JSON and unicode; verified answer after preview',async t=>{const root=fixture(t);const updates=[];const script=`process.stdin.once('data',()=>{process.stdout.write('{"type":"preview","model":"luna","text":"cia');setTimeout(()=>{console.log('o"}');setTimeout(()=>{console.log(JSON.stringify({type:'result',data:{text:'ciao ✓'}}));process.exit(0)},10)},10)})`;const run=runBridge(root,{op:'ask'},e=>updates.push(e.text),synthetic(script));assert.deepEqual(await run.promise,{text:'ciao ✓'});assert.deepEqual(updates,['ciao']);});
test('error is not treated as verified result',async t=>{const root=fixture(t);const r=runBridge(root,{op:'ask'},()=>{},synthetic(`process.stdin.once('data',()=>{console.log(JSON.stringify({type:'error',message:'Blocked'}));process.exit(1)})`));await assert.rejects(r.promise,/Blocked/);});
test('cancel is cooperative over stdin',async t=>{const root=fixture(t);const r=runBridge(root,{op:'ask'},()=>{},synthetic(`let text='';process.stdin.on('data',c=>{text+=c;if(text.includes('CANCEL')){console.log(JSON.stringify({type:'error',message:'Interrupted locally'}));process.exit(1)}})`));r.cancel();await assert.rejects(r.promise,/Interrupted locally/);});
test('strict replacement format only',()=>{assert.equal(replacement('```python\nreturn 1\n```'),'return 1');for(const text of ['hello','Text\n```py\nx\n```','```\nx\n```\n```\ny\n```','```\n\n```'])assert.throws(()=>replacement(text));});

test('real Node to Python bridge and persistent local session',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'bezz real '));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const repo=path.resolve(__dirname,'../../..');
  for(const name of ['bezzbrainos','cloud-workspace','VERSION'])fs.cpSync(path.join(repo,name),path.join(root,name),{recursive:true});
  const spec=launchSpec(root);
  const result=require('node:child_process').spawnSync(spec.exe,['-B','-m','bezzbrainos','--init'],{cwd:root,encoding:'utf8',timeout:20000});
  assert.equal(result.status,0,result.stdout+result.stderr);
  const sessions=await runBridge(root,{op:'sessions'}).promise;
  const session=sessions.active;
  const answer=await runBridge(root,{op:'ask',session,question:'3*57?',share_current:false,confirmed:false}).promise;
  assert.equal(answer.text,'= 171');assert.equal(answer.calls.length,0);
  const history=await runBridge(root,{op:'history',session}).promise;
  assert.equal(history.turns.at(-1).answer,'= 171');
  const command='plan launch today Synthetic pilot';
  const plan=await runBridge(root,{op:'planner_preview',command}).promise;
  assert.equal((await runBridge(root,{op:'planner_items'}).promise).items.length,0);
  await runBridge(root,{op:'planner_apply',command,snapshot:plan.snapshot,confirmed:true}).promise;
  const items=(await runBridge(root,{op:'planner_items'}).promise).items;
  assert.equal(items.length,5);
  assert.equal(items.filter(row=>row.parent===items.find(r=>r.kind==='goal').id).length,4);
  assert.equal((await runBridge(root,{op:'history',session}).promise).total,1);
});

// The Activity Bar uses a monochrome alpha mask, not the opaque product logo.
test('navigation uses the dedicated brain icon',()=>{
  const root=path.resolve(__dirname,'..');
  const manifest=JSON.parse(fs.readFileSync(path.join(root,'package.json'),'utf8'));
  const icon='media/activity-brain.svg';
  assert.equal(manifest.icon,'media/icon.png');
  assert.equal(manifest.contributes.viewsContainers.activitybar[0].icon,icon);
  assert.equal(manifest.contributes.views.bezzbrainos[0].icon,icon);
  const svg=fs.readFileSync(path.join(root,icon),'utf8');
  assert.match(svg,/viewBox="0 0 24 24"/);
  assert.match(svg,/<path fill="#000000" fill-rule="evenodd"/);
  assert.doesNotMatch(svg,/<(?:rect|image|script)\b/);
  assert.ok(fs.existsSync(path.join(root,'media/activity-brain-source.png')));
});


test('typed context boundary failure survives bridge transport',async t=>{const root=fixture(t);const r=runBridge(root,{op:'ask'},()=>{},synthetic(`process.stdin.once('data',()=>{console.log(JSON.stringify({type:'error',message:'Earlier exchanges are unavailable',code:'context_boundary_required'}));process.exit(1)})`));await assert.rejects(r.promise,{code:'context_boundary_required'});});

// A real Python bridge must deliver both partial snapshots before the simulated
// provider is allowed to return. File gates are test-only, never production tools.
test('real stdio bridge delivers live snapshots before the final answer',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'bezz streaming '));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const repo=path.resolve(__dirname,'../../..');
  for(const name of ['bezzbrainos','cloud-workspace','VERSION'])fs.cpSync(path.join(repo,name),path.join(root,name),{recursive:true});
  const spec=launchSpec(root);
  const init=require('node:child_process').spawnSync(spec.exe,['-B','-m','bezzbrainos','--init'],{cwd:root,encoding:'utf8',timeout:20000});
  assert.equal(init.status,0,init.stdout+init.stderr);
  const session=(await runBridge(root,{op:'sessions'}).promise).active;
  await runBridge(root,{op:'consent',session,enabled:true,tier:'luna',confirmed:true}).promise;
  const script=String.raw`from pathlib import Path
import time
import bezzbrainos.ide_bridge as b
from bezzbrainos.providers.model_adapter import Response
from bezzbrainos.providers.streaming import preview_answer
class Fake:
    def __init__(self,*args,on_preview,on_stream_debug,**kwargs):
        self.preview=on_preview; self.debug=on_stream_debug
    def __call__(self,model,prompt):
        assert prompt.startswith('BezzBrainOS ')
        for i,raw in enumerate(('BEZZ_ANSWER_V1\nFirst', 'BEZZ_ANSWER_V1\nFirst second')):
            self.preview(model,preview_answer(raw))
            deadline=time.monotonic()+5
            while not Path('ack'+str(i)).exists():
                if time.monotonic()>deadline: raise ValueError('Preview did not reach Node before completion.')
                time.sleep(.01)
            time.sleep(.06)
        self.debug({'delta_updates':2,'marked_preview_updates':2,'final_marked_answer':True,'observer_state':'receiving','secret':'never forward','sessionID':'private'})
        return Response('BEZZ_ANSWER_V1\nFirst second final',None)
b.OpenCodeAdapter=Fake
raise SystemExit(b.main())`;
  const updates=[];
  const run=runBridge(root,{op:'ask',session,question:'Explain ACID.',share_current:false,confirmed:false},e=>{updates.push(e.text);fs.writeFileSync(path.join(root,'ack'+(updates.length-1)),'');},(exe,args,opts)=>spawn(exe,['-B','-u','-c',script],opts));
  const result=await run.promise;
  assert.deepEqual(updates,['First','First second']);assert.equal(result.text,'First second final');assert.equal(result.stream.updates,2);assert.equal(result.stream.runs[0].delta_updates,2);assert.equal(result.stream.runs[0].secret,undefined);assert.equal(result.stream.runs[0].sessionID,undefined);assert.equal(result.calls.length,1);
});

test('real stdio library catalog and mutation share persistent local data without inference',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'bezz library '));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const repo=path.resolve(__dirname,'../../..');
  for(const name of ['bezzbrainos','cloud-workspace','VERSION'])fs.cpSync(path.join(repo,name),path.join(root,name),{recursive:true});
  const spec=launchSpec(root);
  const init=require('node:child_process').spawnSync(spec.exe,['-B','-m','bezzbrainos','--init'],{cwd:root,encoding:'utf8',timeout:20000});
  assert.equal(init.status,0,init.stdout+init.stderr);
  const call=req=>runBridge(root,req).promise;
  await call({op:'memory_add',domain:'study',category:'preferences',content:'Prefer accounting exercises.',confirmed:true});
  const row=(await call({op:'memory_catalog'})).rows[0];assert.equal(row.content,'Prefer accounting exercises.');assert.equal(row.visibility,'restricted');
  const session=(await call({op:'sessions'})).active;
  const discovery=await call({op:'ask',session,question:'I prefer learning through practical examples.',share_current:false,confirmed:false});assert.equal(discovery.discovery.candidates.length,1);
  await call({op:'memory_delete',id:row.id,snapshot:row.snapshot,confirmed:true});assert.deepEqual((await call({op:'memory_catalog'})).rows,[]);
  assert.equal((await call({op:'budget'})).calls_started,0);
});

test('requires a readable matching version before starting Python',t=>{
  const root=fixture(t);
  const marker=path.join(root,'VERSION');
  assert.equal(fs.readFileSync(marker,'utf8').trim(),require('../package.json').version);
  fs.writeFileSync(marker,'1.0.0-rc.2');
  assert.throws(()=>runBridge(root,{op:'sessions'}),/versions differ/);
  fs.unlinkSync(marker);
  assert.throws(()=>launchSpec(root),/Cannot read VERSION/);
});
