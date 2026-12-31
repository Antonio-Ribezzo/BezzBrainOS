'use strict';
const {test}=require('node:test');const assert=require('node:assert/strict');
const fs=require('node:fs');const path=require('node:path');const vm=require('node:vm');
const {render,selectionRequest}=require('../media/markdown');
const root=path.resolve(__dirname,'..');
class Element {
  constructor(tag,text=''){this.tag=tag;this.children=[];this.attrs={};this.literal=text;this.className='';}
  append(...children){for(const c of children)c.parent=this;this.children.push(...children);}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(c=>c!==this);this.parent=null;}
  replaceChildren(...children){this.literal='';this.children=children;}
  setAttribute(k,v){this.attrs[k]=v;}
  set textContent(v){this.literal=String(v);this.children=[];}
  get textContent(){return this.literal+this.children.map(c=>c.textContent).join('');}
  find(tag){return [...(this.tag===tag?[this]:[]),...this.children.flatMap(c=>c.find(tag))];}
  // Model output must never go through a DOM HTML parser.
  set innerHTML(_){throw Error('Unsafe HTML assignment');}
  insertAdjacentHTML(){throw Error('Unsafe HTML insertion');}
}
const document={createElement:tag=>new Element(tag),createTextNode:text=>new Element('#text',text)};
function example(text,copy){const parent=new Element('div');render(document,parent,text,copy);return parent;}
test('headings, emphasis, inline code, paragraphs and lists render as native nodes',()=>{
  const p=example('# Title\n\n**bold** and *italic* and `x` and ~~old~~\n\n- a\n- b\n\n3. three\n4. four\n\n> quoted\n\n---');
  assert.equal(p.find('h2')[0].textContent,'Title');assert.equal(p.find('strong')[0].textContent,'bold');assert.equal(p.find('em')[0].textContent,'italic');assert.equal(p.find('code')[0].textContent,'x');assert.equal(p.find('s')[0].textContent,'old');assert.equal(p.find('li').length,4);assert.equal(p.find('ol')[0].start,3);assert.equal(p.find('blockquote')[0].textContent,'quoted');assert.equal(p.find('hr').length,1);
});
test('comparison table is scrollable and column headers are accessible',()=>{
  const p=example('| A | B |\n| --- | :---: |\n| **one** | two |');assert.equal(p.find('table').length,1);assert.equal(p.find('th').length,2);assert.equal(p.find('th')[0].attrs.scope,'col');assert.equal(p.find('td')[0].textContent,'one');assert.equal(p.children[0].className,'table-scroll');
});
test('code is highlighted but copied verbatim as displayed, without Markdown fences',()=>{
  const code='def f():\n    # comment\n    return "text" + str(12)';let copied=null;const p=example('```python\n'+code+'\n```',v=>copied=v);
  assert.equal(p.find('pre')[0].textContent,code);const spans=p.find('span');for(const kind of ['keyword','comment','string','number'])assert.ok(spans.some(s=>s.className==='syntax-'+kind));
  assert.equal(copied,null);p.find('button')[0].onclick();assert.equal(copied,code);
});
test('unknown language and incomplete fences preserve literal text',()=>{
  assert.equal(example('```unknown\n<hello>\n```').find('pre')[0].textContent,'<hello>');const partial='```python\nprint(1)';assert.equal(example(partial).textContent,partial);
});
test('raw HTML, commands, remote images and links remain inert literal text',()=>{
  const hostile='<img src=x onerror=alert(1)>\n<script>alert(1)</script>\n[run](command:workbench.action.files.saveAll)\n![image](https://example.invalid/x)\n**<iframe>**';const p=example(hostile);
  for(const tag of ['img','script','iframe','a','object','form'])assert.equal(p.find(tag).length,0);
  assert.match(p.textContent,/command:workbench/);assert.match(p.textContent,/<script>/);assert.match(p.textContent,/<iframe>/);
});
test('oversized response is preserved without parsing or truncation',()=>{const text='x'.repeat(120001);const p=example(text);assert.equal(p.textContent,text);assert.equal(p.find('pre').length,1);assert.equal(p.find('button').length,0);});
test('selected-code display extracts the task only for exact known envelopes',()=>{
  const a='Answer the following question about the supplied excerpt only.\nExplain f\nSelected excerpt:\ndef f(): pass';assert.deepEqual(selectionRequest(a),{task:'Explain f',kind:'Selected code question'});
  const b='Suggest a replacement for the following selected code. Return exactly one fenced code block with the replacement, no surrounding prose. Do not claim to edit anything.\nAdd docstring\nSelected excerpt:\ndef f(): pass';assert.deepEqual(selectionRequest(b),{task:'Add docstring',kind:'Replacement request'});
  assert.equal(selectionRequest('Ordinary prompt\nSelected excerpt:\nx'),null);assert.equal(selectionRequest('Answer the following question about the supplied excerpt only.\nNo marker'),null);
});
function webview(){
  const elements=new Map(),messages=[];let receive;
  const by=id=>{if(!elements.has(id)){const e=new Element('div');e.scrollHeight=300;e.scrollTop=0;elements.set(id,e);}return elements.get(id);};
  vm.runInNewContext(fs.readFileSync(path.join(root,'media/chat.js'),'utf8'),{BezzMarkdown:require('../media/markdown'),acquireVsCodeApi:()=>({postMessage:m=>messages.push(m)}),document:{...document,getElementById:by},window:{addEventListener:(event,fn)=>receive=fn}});
  return {by,messages,receive:m=>receive({data:m})};
}
test('chat renders compact selected request and expandable exact original, final Markdown and copy',()=>{
  const w=webview(),question='Answer the following question about the supplied excerpt only.\nExplain f\nSelected excerpt:\ndef f(): pass';
  w.receive({type:'history',session:{tier:'luna',cloud:true},total:1,turns:[{question,answer:'**Answer**\n\n```py\nreturn 1\n```',model:'luna',seconds:1}]});
  const chat=w.by('chat');assert.equal(chat.find('details').length,1);assert.equal(chat.find('details')[0].find('pre')[0].textContent,question);assert.ok(chat.find('div').some(e=>e.className==='user-text'&&e.textContent==='Explain f'));assert.ok(chat.find('strong').some(e=>e.textContent==='Answer'));chat.find('button')[0].onclick();assert.equal(w.messages.at(-1).op,'copy_code');assert.equal(w.messages.at(-1).text,'return 1');
});
test('provisional output stays literal and is cleared by final response',()=>{const w=webview();w.receive({type:'preview',model:'luna',text:'<script>**pending**'});assert.match(w.by('preview').textContent,/<script>/);assert.equal(w.by('preview').hidden,false);w.receive({type:'answer',result:{text:'**Done**',model:'luna',seconds:1,calls:[]}});assert.equal(w.by('preview').hidden,true);assert.ok(w.by('chat').find('strong').some(e=>e.textContent==='Done'));});
test('webview loads renderer locally before chat under unchanged nonce CSP',()=>{const s=fs.readFileSync(path.join(root,'extension.js'),'utf8');assert.ok(s.indexOf("uri('markdown.js')")<s.indexOf("uri('chat.js')"));assert.match(s,/default-src 'none'/);assert.doesNotMatch(s,/unsafe-inline|unsafe-eval/);});


test('blocked ordinary request restores draft, removes pending placeholder, offers explicit reset',()=>{
  const w=webview();w.by('prompt').value='Continue.';w.receive({type:'busy',value:true});
  w.receive({type:'pending',question:'Continue.',restoreDraft:true});assert.equal(w.by('prompt').value,'');assert.match(w.by('chat').textContent,/You \(pending\)/);
  w.receive({type:'error',text:'Context unavailable',code:'context_boundary_required'});
  assert.equal(w.by('chat').children.length,0);assert.equal(w.by('prompt').value,'Continue.');assert.equal(w.by('context-recovery').hidden,false);assert.equal(w.by('recover-context').disabled,true);
  w.receive({type:'busy',value:false});w.by('recover-context').onclick();assert.equal(w.messages.at(-1).op,'boundary');assert.equal(w.messages.filter(m=>m.op==='ask').length,0);
  w.receive({type:'history',session:{tier:'luna',cloud:true},total:0,turns:[]});assert.equal(w.by('context-recovery').hidden,true);assert.equal(w.by('prompt').value,'Continue.');
});
test('error never overwrites a newly typed draft or inserts a selected-code envelope',()=>{
  const w=webview();w.receive({type:'pending',question:'Original question',restoreDraft:true});w.by('prompt').value='New draft';w.receive({type:'error',text:'Failed'});assert.equal(w.by('prompt').value,'New draft');assert.equal(w.by('context-recovery').hidden,true);
  w.by('prompt').value='';w.receive({type:'pending',question:'Selected excerpt: LOCAL_SOURCE'});w.receive({type:'error',text:'Failed'});assert.equal(w.by('prompt').value,'');assert.equal(w.by('chat').children.length,0);
});
test('successful answer replaces pending label and shows isolation notice',()=>{
  const w=webview();w.receive({type:'pending',question:'What is ACID?',restoreDraft:true});w.receive({type:'answer',result:{text:'**Answer**',model:'luna',seconds:1,calls:['luna']}});
  assert.doesNotMatch(w.by('chat').textContent,/pending/);assert.match(w.by('chat').textContent,/What is ACID/);assert.match(w.by('chat').textContent,/Answer/);
  w.receive({type:'context_notice',text:'Privacy: 2 earlier turn(s) excluded from cloud context.'});assert.match(w.by('status').textContent,/2 earlier turn/);
});

test('stream diagnostics distinguish live delivery from final-only and survive history refresh',()=>{
  const w=webview();w.receive({type:'pending',question:'Explain ACID.'});
  w.receive({type:'preview',model:'luna',text:'First'});assert.match(w.by('preview').textContent,/First/);
  w.receive({type:'preview',model:'luna',text:'First second'});assert.match(w.by('preview').textContent,/First second/);
  const result={text:'**Done**',model:'luna',seconds:1,calls:['luna'],stream:{updates:2,runs:[{delta_updates:2,final_marked_answer:true,observer_state:'receiving',secret:'private'}]}};
  w.receive({type:'answer',result});assert.match(w.by('stream-summary').textContent,/2 update/);assert.match(w.by('stream-details').textContent,/Bridge updates: 2; webview updates: 2/);assert.doesNotMatch(w.by('stream-details').textContent,/private/);
  w.receive({type:'history',session:{tier:'luna',cloud:true},total:0,turns:[]});assert.equal(w.by('stream-status').hidden,false);
  w.receive({type:'pending',question:'Explain MVC.'});assert.equal(w.by('stream-status').hidden,true);
  w.receive({type:'answer',result:{...result,stream:{updates:0,runs:[{delta_updates:0,final_marked_answer:false}]}}});assert.match(w.by('stream-summary').textContent,/Final response only/);assert.match(w.by('stream-details').textContent,/webview updates: 0/);
});
test('chat header reuses the theme-aware Activity Bar silhouette',()=>{
  const html=fs.readFileSync(path.join(root,'extension.js'),'utf8'),css=fs.readFileSync(path.join(root,'media/chat.css'),'utf8');
  assert.match(html,/<header><span class="chat-brand-icon"/);assert.match(css,/mask:url\("activity-brain\.svg"\)/);assert.match(css,/background-color:var\(--vscode-foreground\)/);assert.match(html,/retainContextWhenHidden:true/);
});

test('workspace panel shows metadata and sends only snapshot identifier',()=>{const w=webview();w.receive({type:'pending_workspace',proposal:{id:'demo',reviewed:true,kind:'Workspace context',files:[{label:'pricing.py',lines:'1–6'}]}});assert.equal(w.by('workspace-panel').hidden,false);assert.match(w.by('workspace-files').textContent,/pricing.py/);w.by('workspace-send').onclick();assert.equal(w.messages.at(-1).op,'workspace_send');assert.equal(w.messages.at(-1).id,'demo');assert.equal(w.messages.at(-1).question,undefined);w.receive({type:'pending_workspace',proposal:null});assert.equal(w.by('workspace-panel').hidden,true);});

test('library catalog renders hostile text inertly and sends only identifiers for mutations',()=>{
  const w=webview();w.by('tab-memory').onclick();assert.equal(w.messages.at(-1).op,'library_list');
  w.receive({type:'library_rows',kind:'memory',rows:[{id:'one',snapshot:'hash',domain:'study',category:'preferences',content:'<script>private statement</script>',visibility:'restricted',manual_source:true,updated:'today'}]});
  assert.match(w.by('library-rows').textContent,/<script>private statement<\/script>/);assert.equal(w.by('library-rows').find('script').length,0);
  w.by('library-rows').find('button').find(b=>b.textContent==='Delete').onclick();assert.equal(w.messages.at(-1).op,'library_delete');assert.equal(w.messages.at(-1).id,'one');assert.equal(w.messages.at(-1).snapshot,'hash');assert.equal(w.messages.at(-1).content,undefined);
  w.by('tab-assistant').onclick();assert.equal(w.by('library-rows').children.length,0);
});
test('library review panel requires matching snapshot ID; discovery removes pending turn',()=>{
  const w=webview();w.by('tab-knowledge').onclick();w.receive({type:'library_pending',proposal:{id:'proposal',kind:'knowledge',reviewed:true}});
  assert.equal(w.by('library-approval').hidden,false);w.by('library-send').onclick();assert.equal(w.messages.at(-1).op,'library_send');assert.equal(w.messages.at(-1).id,'proposal');
  w.receive({type:'library_pending',proposal:null});assert.equal(w.by('library-approval').hidden,true);
  w.by('tab-assistant').onclick();w.receive({type:'pending',question:'I prefer learning.',restoreDraft:true});w.receive({type:'discovery_result',text:'Local only'});assert.equal(w.by('chat').children.length,0);
});
test('memory quality controls are scoped and reaffirmation passes only record identity',()=>{
  const w=webview();w.by('tab-memory').onclick();w.by('library-domain').value='study';w.by('library-audit').onclick();
  assert.equal(w.messages.at(-1).op,'library_audit');assert.equal(w.messages.at(-1).domain,'study');
  w.receive({type:'library_rows',kind:'memory',rows:[{id:'one',snapshot:'hash',domain:'study',category:'preferences',content:'Statement',visibility:'restricted',manual_source:true,updated:'today',reviewed_at:'confirmed today'}]});
  assert.match(w.by('library-rows').textContent,/Reviewed confirmed today/);
  w.by('library-rows').find('button').find(b=>b.textContent==='Still current').onclick();assert.equal(w.messages.at(-1).op,'library_reaffirm');assert.equal(w.messages.at(-1).snapshot,'hash');assert.equal(w.messages.at(-1).content,undefined);
  w.by('tab-knowledge').onclick();assert.equal(w.by('library-audit').hidden,true);
});
