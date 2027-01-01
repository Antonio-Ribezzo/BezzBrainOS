'use strict';
// Entry point for VS Code --extensionTestsPath. Run with an isolated user profile.
const vscode = require('vscode');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');

async function exerciseEditor(folder, runtime) {
  const {capture,createProposal,applyReviewed,matchesDiff} = require(path.join(runtime,'edit_review'));
  const file = path.join(folder,'example.txt');
  fs.writeFileSync(file,'alpha',{flag:'wx'});
  const doc = await vscode.workspace.openTextDocument(vscode.Uri.file(file));
  await vscode.window.showTextDocument(doc,{preview:false});
  const range = new vscode.Range(0,0,0,5);
  const proposal = createProposal(capture(doc,range),'beta');
  const stale = createProposal(capture(doc,range),'gamma');
  const resource = vscode.workspace.registerTextDocumentContentProvider('bezz-acceptance',{
    provideTextDocumentContent:uri=>uri.path.endsWith('before')?'alpha':'beta'
  });
  try {
    const a = vscode.Uri.parse('bezz-acceptance:/before');
    const b = vscode.Uri.parse('bezz-acceptance:/after');
    await vscode.commands.executeCommand('vscode.diff',a,b,'Synthetic diff');
    const active = ()=>matchesDiff(vscode.window.tabGroups.activeTabGroup.activeTab?.input,a,b);
    for (let i=0;i<30 && !active();i++) await new Promise(resolve=>setTimeout(resolve,100));
    assert.ok(active());
    const apply = (p,approved)=>applyReviewed(p,{
      trusted:()=>vscode.workspace.isTrusted,confirm:async()=>approved,
      openEditor:d=>vscode.window.showTextDocument(d)
    });
    assert.equal(await apply(proposal,false),false);
    assert.equal(doc.getText(),'alpha');
    assert.equal(await apply(proposal,true),true);
    assert.equal(doc.getText(),'beta');
    await vscode.commands.executeCommand('undo');
    assert.equal(doc.getText(),'alpha');
    await assert.rejects(apply(stale,true),/changed or closed/);
  } finally { resource.dispose(); }
}

async function exercisePlanner(folder, runtime) {
  const {handleLibrary,localTools} = require(path.join(runtime,'library_ui'));
  const {runBridge,launchSpec} = require(path.join(runtime,'bridge'));
  const repo = path.resolve(__dirname,'../../..');
  for (const name of ['bezzbrainos','cloud-workspace','VERSION']) {
    fs.cpSync(path.join(repo,name),path.join(folder,name),{recursive:true});
  }
  const python = launchSpec(folder).exe;
  const cli = args=> {
    const r = spawnSync(python,['-B',...args],{cwd:folder,timeout:30000,encoding:'utf8'});
    assert.equal(r.status,0,r.stderr || r.error?.message);
    return r.stdout;
  };
  cli(['-m','bezzbrainos','--init']);
  const call = request=>runBridge(folder,request).promise;
  const session = (await call({op:'sessions'})).active;
  const answer = await call({op:'ask',session,question:'3*57?',share_current:false,confirmed:false});
  assert.equal(answer.text,'= 171');
  const host = {key:session,root:folder,diffs:new Map(),call,send(){}};
  const provider = vscode.workspace.registerTextDocumentContentProvider('bezz-test-report',{
    provideTextDocumentContent:uri=>host.diffs.get(uri.toString())
  });
  // Script user choices while leaving the editor, bridge and database real.
  const picks = ['plan study','agenda'];
  const inputs = ['today','Study fixture'];
  const api = {
    workspace:vscode.workspace, env:vscode.env,
    Uri:{parse:s=>vscode.Uri.parse(s.replace('bezzbrainos-preview:','bezz-test-report:'))},
    window:{
      showTextDocument:(...args)=>vscode.window.showTextDocument(...args),
      showQuickPick:async rows=>{const key=picks.shift();return rows.find(r=>r.key===key);},
      showInputBox:async()=>inputs.shift(),
      showWarningMessage:async(_message,options,label)=>{
        assert.match(options.detail,/Study fixture/);
        return label;
      }
    }
  };
  try {
    await localTools(host,'planner',api);
    await localTools(host,'planner',api);
    assert.match(vscode.window.activeTextEditor.document.getText(),/Study fixture/);
    await handleLibrary(host,{op:'library_audit',kind:'memory'},api);
    assert.match(vscode.window.activeTextEditor.document.getText(),/Local memory audit/);
    const result = cli(['-c',[
      'from pathlib import Path','from bezzbrainos.runtime.core import Core',
      'from bezzbrainos.cli import history, command','c=Core(Path("data"),None)',
      'history(c,c.active())','command(c,c.active(),"/planner goals")'
    ].join('\n')]);
    assert.match(result,/171/);
    assert.match(result,/0\/4 tasks done/);
    assert.equal((await call({op:'budget'})).calls_started,0);
  } finally { provider.dispose(); }
}

exports.run = async function() {
  const extension = vscode.extensions.getExtension('bezzbrainos-local.bezzbrainos');
  assert.ok(extension);
  assert.equal(extension.packageJSON.version,require('../package.json').version);
  await extension.activate();
  const commands = await vscode.commands.getCommands();
  for (const entry of extension.packageJSON.contributes.commands) assert.ok(commands.includes(entry.command));
  await vscode.commands.executeCommand('bezzbrainos.chat.focus');
  const folder = fs.mkdtempSync(path.join(os.tmpdir(),'bezz-desktop-'));
  try {
    await exerciseEditor(folder, extension.extensionPath);
    await exercisePlanner(folder, extension.extensionPath);
    console.log('BezzBrainOS desktop checks passed.');
  } finally { fs.rmSync(folder,{recursive:true,force:true}); }
};
