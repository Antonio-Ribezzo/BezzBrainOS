'use strict';
const api=acquireVsCodeApi();
const by=id=>document.getElementById(id);
const send=(op,fields={})=>api.postMessage({op,...fields});
const status=text=>by('status').textContent=text;
function turn(role,text,meta){
  const section=document.createElement('section');section.className='turn';
  const title=document.createElement('strong');title.textContent=role;section.append(title);
  const body=document.createElement('pre');body.textContent=text;section.append(body);
  if(meta){const info=document.createElement('small');info.textContent=meta;section.append(info);}
  by('chat').append(section);
}
function clearPreview(){by('preview').hidden=true;by('preview').textContent='';}
function scroll(){window.scrollTo(0,document.body.scrollHeight);}
for(const op of ['setup','refresh','new','local','boundary','usage'])by(op).onclick=()=>send(op);
by('cloud').onclick=()=>send('cloud',{tier:by('tier').value});
by('sessions').onchange=()=>send('select',{session:by('sessions').value});
by('send').onclick=()=>{const question=by('prompt').value;if(question.trim())send('ask',{question});};
by('prompt').onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();if(!by('send').disabled)by('send').click();}};
by('stop').onclick=()=>{send('cancel');status('Cancellation requested…');};
window.addEventListener('message',({data:m})=>{
  if(m.type==='busy'){
    for(const id of ['setup','refresh','new','local','cloud','boundary','usage','sessions','tier','send'])by(id).disabled=m.value;
    if(!m.value)by('stop').disabled=true;
    if(m.value)status('Working…');
  }else if(m.type==='cancellable'){by('stop').disabled=!m.value;}else if(m.type==='status'){status(m.text);}
  else if(m.type==='error'){clearPreview();status(m.text);}
  else if(m.type==='sessions'){
    by('sessions').replaceChildren();for(const s of m.sessions){const option=document.createElement('option');option.value=s.id;option.textContent=s.title;by('sessions').append(option);}by('sessions').value=m.selected;
  }else if(m.type==='history'){
    clearPreview();by('chat').replaceChildren();
    status(`${m.session.private?'Private':m.session.cloud?'Cloud enabled':'Cloud off'} · max ${m.session.tier} · ${m.total} saved turns`);
    by('tier').value=m.session.tier;for(const t of m.turns){turn('You',t.question);turn('BezzBrainOS',t.answer,`${t.model} · ${t.seconds.toFixed(2)}s`);}scroll();
  }else if(m.type==='pending'){clearPreview();turn('You (pending)',m.question);by('prompt').value='';scroll();}
  else if(m.type==='preview'){by('preview').hidden=false;by('preview').textContent=`${m.model} · provisional\n\n${m.text}`;scroll();}
  else if(m.type==='answer'){clearPreview();turn('BezzBrainOS',m.result.text,`${m.result.model} · ${m.result.seconds.toFixed(2)}s · ${m.result.calls.length} cloud call(s)`);scroll();}
});
send('refresh');
