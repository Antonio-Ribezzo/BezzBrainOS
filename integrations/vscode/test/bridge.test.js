'use strict';
const {test}=require('node:test');const assert=require('node:assert/strict');
const fs=require('node:fs');const os=require('node:os');const path=require('node:path');const {spawn}=require('node:child_process');
const {runBridge,launchSpec,replacement}=require('../bridge');
function fixture(t){const root=fs.mkdtempSync(path.join(os.tmpdir(),'bezz test '));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));fs.mkdirSync(path.join(root,'bezzbrainos'));fs.writeFileSync(path.join(root,'bezzbrainos','ide_bridge.py'),'');return root;}
function synthetic(script){return (exe,args,opts)=>{assert.equal(opts.shell,false);assert.equal(opts.env.PYTHONPATH,undefined);return spawn(process.execPath,['-e',script],opts);};}
test('requires explicitly selected installation',()=>{assert.throws(()=>launchSpec('relative'));assert.throws(()=>launchSpec(os.tmpdir()));});
test('selects venv and module without shell wrapper',t=>{const root=fixture(t);const v=path.join(root,'.venv','Scripts');fs.mkdirSync(v,{recursive:true});fs.writeFileSync(path.join(v,'python.exe'),'');const s=launchSpec(root,'win32');assert.equal(s.exe,path.join(v,'python.exe'));assert.deepEqual(s.args,['-B','-m','bezzbrainos.ide_bridge']);});
test('streamed split JSON and unicode; verified answer after preview',async t=>{const root=fixture(t);const updates=[];const script=`process.stdin.once('data',()=>{process.stdout.write('{"type":"preview","model":"luna","text":"cia');setTimeout(()=>{console.log('o"}');setTimeout(()=>{console.log(JSON.stringify({type:'result',data:{text:'ciao ✓'}}));process.exit(0)},10)},10)})`;const run=runBridge(root,{op:'ask'},e=>updates.push(e.text),synthetic(script));assert.deepEqual(await run.promise,{text:'ciao ✓'});assert.deepEqual(updates,['ciao']);});
test('error is not treated as verified result',async t=>{const root=fixture(t);const r=runBridge(root,{op:'ask'},()=>{},synthetic(`process.stdin.once('data',()=>{console.log(JSON.stringify({type:'error',message:'Blocked'}));process.exit(1)})`));await assert.rejects(r.promise,/Blocked/);});
test('cancel is cooperative over stdin',async t=>{const root=fixture(t);const r=runBridge(root,{op:'ask'},()=>{},synthetic(`let text='';process.stdin.on('data',c=>{text+=c;if(text.includes('CANCEL')){console.log(JSON.stringify({type:'error',message:'Interrupted locally'}));process.exit(1)}})`));r.cancel();await assert.rejects(r.promise,/Interrupted locally/);});
test('strict replacement format only',()=>{assert.equal(replacement('```python\nreturn 1\n```'),'return 1');for(const text of ['hello','Text\n```py\nx\n```','```\nx\n```\n```\ny\n```','```\n\n```'])assert.throws(()=>replacement(text));});

test('real Node to Python bridge and persistent local session',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'bezz real '));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const repo=path.resolve(__dirname,'../../..');
  for(const name of ['bezzbrainos','cloud-workspace'])fs.cpSync(path.join(repo,name),path.join(root,name),{recursive:true});
  const spec=launchSpec(root);
  const result=require('node:child_process').spawnSync(spec.exe,['-B','-m','bezzbrainos','--init'],{cwd:root,encoding:'utf8',timeout:20000});
  assert.equal(result.status,0,result.stdout+result.stderr);
  const sessions=await runBridge(root,{op:'sessions'}).promise;
  const session=sessions.active;
  const answer=await runBridge(root,{op:'ask',session,question:'3*57?',share_current:false,confirmed:false}).promise;
  assert.equal(answer.text,'= 171');assert.equal(answer.calls.length,0);
  const history=await runBridge(root,{op:'history',session}).promise;
  assert.equal(history.turns.at(-1).answer,'= 171');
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
