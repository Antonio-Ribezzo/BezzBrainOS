'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {StringDecoder} = require('node:string_decoder');
const extensionVersion = require('./package.json').version;

// Only the explicitly selected installation is executed; never the open workspace.
function launchSpec(root, platform=process.platform) {
  if (typeof root !== 'string' || !path.isAbsolute(root)) throw Error('Select a trusted BezzBrainOS installation first.');
  if (!fs.existsSync(path.join(root,'bezzbrainos','ide_bridge.py'))) {
    throw Error('In Setup, select the BezzBrainOS root containing bezzbrainos/ide_bridge.py and VERSION.');
  }
  const versionPath = path.join(root,'VERSION');
  let version;
  try { version = fs.readFileSync(versionPath,'utf8').trim(); }
  catch { throw Error('Cannot read VERSION. Select the complete BezzBrainOS installation in Setup.'); }
  if (version !== extensionVersion) {
    throw Error(`Core and extension versions differ. Select the BezzBrainOS ${extensionVersion} core in Setup or install the matching VSIX.`);
  }
  const venv = platform === 'win32' ? path.join(root,'.venv','Scripts','python.exe') : path.join(root,'.venv','bin','python');
  return {exe:fs.existsSync(venv)?venv:(platform==='win32'?'python':'python3'), args:['-B','-u','-m','bezzbrainos.ide_bridge'], cwd:root};
}

function runBridge(root, request, onPreview=()=>{}, spawnFn=spawn) {
  const spec = launchSpec(root);
  // Avoid inheriting workspace-specific Python injection paths.
  const env = {...process.env};
  for (const key of Object.keys(env)) if (['PYTHONPATH','PYTHONHOME','PYTHONSTARTUP','PYTHONINSPECT'].includes(key.toUpperCase())) delete env[key];
  env.PYTHONNOUSERSITE='1';
  const child = spawnFn(spec.exe,spec.args,{cwd:spec.cwd,env,shell:false,windowsHide:true,stdio:['pipe','pipe','pipe']});
  const decoder = new StringDecoder('utf8');
  let buffer='', final=null, failure=null, failureCode=null, stopped=false, size=0;
  const cancel = () => {
    if(stopped) return;
    stopped=true;
    // Cooperative cancellation. Do not kill unrelated provider sessions or retry.
    if(!child.stdin.destroyed) child.stdin.end('CANCEL\n');
  };
  const promise = new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>{ failure='Bridge exceeded its local deadline. Cancellation requested; check history before retrying.'; cancel(); },300000);
    child.on('error',()=>{clearTimeout(timer);reject(Error('Could not launch Python. Check the trusted installation and interpreter.'));});
    child.stdin.on('error',()=>{});
    child.stderr.resume(); // No raw provider or personal content in extension logs.
    function consume(chunk){
      size+=chunk.length;
      if(size>24_000_000){failure='Bridge output exceeded limit.';cancel();return;}
      if(failure) return;
      buffer+=chunk;
      let i;
      while((i=buffer.indexOf('\n'))!==-1){
        const line=buffer.slice(0,i);buffer=buffer.slice(i+1);
        if(!line.trim())continue;
        let event;
        try{event=JSON.parse(line);}catch{failure='Invalid bridge protocol.';cancel();return;}
        if(event.type==='preview' && !final && typeof event.text==='string' && typeof event.model==='string'){
          if(!stopped)onPreview(event);
        }else if(event.type==='result' && !final){ final=event; }
        else if(event.type==='error'){ failure=typeof event.message==='string'?event.message:'Bridge failed.'; failureCode=event.code==='context_boundary_required'?event.code:null; }
        else{failure='Unexpected bridge event.';cancel();return;}
      }
    }
    child.stdout.on('data',chunk=>consume(decoder.write(chunk)));
    child.on('close',code=>{
      clearTimeout(timer);consume(decoder.end());
      if(code===0 && final && !failure && !buffer.trim())resolve(final.data);
      else {const e=Error(failure||'Bridge ended without a verified result. Check history before retrying.');if(failureCode)e.code=failureCode;reject(e);}
    });
    child.stdin.write(JSON.stringify(request)+'\n','utf8');
  });
  return {promise,cancel};
}

function replacement(text){
  // Exact single fenced block only, no prose; parsing alone never applies it.
  const m=/^```[^\r\n`]*\r?\n([\s\S]*?)\r?\n```\s*$/.exec(text.trim());
  if(!m || !m[1].trim() || m[1].length>12000 || /(^|\n)```/.test(m[1]))throw Error('No single replacement block was returned. No diff created.');
  return m[1];
}
module.exports={launchSpec,runBridge,replacement};
